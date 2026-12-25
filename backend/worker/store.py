"""สถานะของงานตรวจใน PostgreSQL

ทุกการบันทึกต้องใช้ token ที่ได้ตอนจอง worker ที่ถูกแย่งงานไปแล้วจึงเขียนทับผลใหม่ไม่ได้
"""
import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy import and_, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased, joinedload, selectinload

from app.core.database import SessionLocal
from app.models import (
    AiCheck,
    Assignment,
    CodeAnalysis,
    ExecutionJob,
    Grade,
    ReportExport,
    RubricPreview,
    SimilarityDetail,
    SimilarityResult,
    SimilarityRun,
    Submission,
    SubmissionFile,
    TestCase,
    TestResult,
)
from app.services import (
    grading,
    judging,
    notifications,
    rubrics,
    similarity,
    storage,
    system_settings,
)
from app.services.courses import Forbidden, NotFound
from worker import reports
from worker.assess import Assessment, apply
from worker.judge import Case, Result, shorten
from worker.similarity import LEVELS_VERSION, MIN_NODES, Outcome
from worker.structure import Structure

LEASE = timedelta(seconds=30)
MAX_TRIES = 3
ANALYSIS_LEASE = timedelta(seconds=150)
ANALYSIS_TRIES = 2
PREVIEW_LEASE = timedelta(seconds=300)  # หนึ่งรอบของตัวอ่านโครงสร้างต่อภาษา
RUNNING = ("compiling", "running")

type File = tuple[str, str, str | None]  # ชื่อเดิม, ชื่อบนดิสก์, sha256


@dataclass
class Claimed:
    id: int
    token: str
    language: str
    files: list[File]
    cases: list[Case]
    time_limit: float
    memory_mb: int
    tests_version: int
    max_score: int
    late_penalty_percent: int
    rubric: dict[str, Any] | None = None
    rubric_version: int = 0
    base: list[File] = field(default_factory=list)
    references: list[list[File]] = field(default_factory=list)
    known_issues: int | None = None  # ผลคุณภาพที่มีอยู่แล้ว โค้ดของการส่งไม่เปลี่ยน

    def read_files(self) -> dict[str, bytes]:
        return _read(self.files)

    def read_given(self) -> tuple[dict[str, bytes], list[dict[str, bytes]]]:
        return read_all(self.base, self.references)


def read_all(
    base: list[File], references: list[list[File]]
) -> tuple[dict[str, bytes], list[dict[str, bytes]]]:
    """โค้ดตั้งต้น และเฉลยอ้างอิงแต่ละแบบ"""
    return _read(base), [_read(files) for files in references]


def _read(files: list[File]) -> dict[str, bytes]:
    content = {}
    for path, storage_name, sha256 in files:
        data = storage.path(storage_name).read_bytes()
        if sha256 and hashlib.sha256(data).hexdigest() != sha256:
            raise OSError("stored file does not match its checksum")
        content[path] = data
    return content


def claim(job_id: int | None = None) -> Claimed | None:
    """จองงานที่ระบุ หรืองานที่รอนานที่สุด รวมถึงงานที่ worker เดิมหายไปจนหมดเวลาจอง"""
    with SessionLocal() as db:
        while job := _next(db, job_id):
            if job.tries >= MAX_TRIES:
                _fail(db, job)
                db.commit()
                continue
            job.token = uuid.uuid4().hex
            job.status = "compiling"
            job.tries += 1
            job.done_tests = 0
            job.lease_until = func.now() + LEASE
            claimed = _load(db, job)
            job.total_tests = len(claimed.cases)
            db.commit()
            return claimed
    return None


def _next(db: Session, job_id: int | None) -> ExecutionJob | None:
    stmt = (
        select(ExecutionJob)
        .where(
            or_(
                and_(ExecutionJob.status == "queued", ExecutionJob.available_at <= func.now()),
                and_(ExecutionJob.status.in_(RUNNING), ExecutionJob.lease_until < func.now()),
            ),
        )
        .order_by(ExecutionJob.available_at, ExecutionJob.id).limit(1)
        .with_for_update(of=ExecutionJob, skip_locked=True)
    )
    if job_id is not None:
        stmt = stmt.where(ExecutionJob.id == job_id)
    return db.scalar(stmt)


def _load(db: Session, job: ExecutionJob) -> Claimed:
    submission, trial = job.submission, job.trial
    source = submission or trial
    # ล็อกแบบอ่าน เลขเวอร์ชันกับ test case ที่อ่านได้จึงมาจากช่วงเวลาเดียวกัน
    assignment = db.scalar(
        select(Assignment).where(Assignment.id == source.assignment_id)
        .with_for_update(read=True))
    cases = db.scalars(
        select(TestCase).where(TestCase.assignment_id == assignment.id)
        .order_by(TestCase.position, TestCase.id))
    files = (
        [(file.path, file.storage_name, file.sha256) for file in submission.files]
        if submission else [(file["path"], file["storage_name"], None) for file in trial.files]
    )
    rubric = assignment.rubric if submission else None
    base, references, issues = (
        _given(db, assignment.id, source.language, submission) if rubric else ([], [], None))
    return Claimed(
        rubric=rubric, rubric_version=assignment.rubric_version, base=base,
        references=references, known_issues=issues,
        id=job.id, token=job.token, language=source.language, files=files,
        cases=[
            Case(id=item.id, position=number, input_data=item.input_data,
                 expected_output=item.expected_output, is_hidden=item.is_hidden,
                 weight=item.weight, compare_mode=item.compare_mode, tolerance=item.tolerance)
            for number, item in enumerate(cases, 1)
        ],
        time_limit=assignment.time_limit_ms / 1000, memory_mb=assignment.memory_limit_mb,
        tests_version=assignment.tests_version, max_score=assignment.max_score,
        late_penalty_percent=submission.late_penalty_percent if submission else 0,
    )


def _given(
    db: Session, assignment_id: int, language: str, submission: Submission | None
) -> tuple[list[File], list[list[File]], int | None]:
    solutions: dict[int, list[File]] = {}
    for file in rubrics.references(db, assignment_id, language):
        solutions.setdefault(file.solution, []).append(
            (file.path, file.storage_name, file.sha256))
    base = [(file.path, file.storage_name, file.sha256)
            for file in similarity.base_files(db, assignment_id).get(language, [])]
    analysis = submission.analysis if submission else None
    issues = len(analysis.issues) if analysis and analysis.status == "done" else None
    return base, list(solutions.values()), issues


def renew(jobs: dict[int, str]) -> set[int]:
    """ต่อเวลาจอง คืนเลขงานที่ยังเป็นของ worker นี้"""
    kept = set()
    with SessionLocal() as db:
        for job_id, token in jobs.items():
            if _update(db, job_id, token, lease_until=func.now() + LEASE):
                kept.add(job_id)
        db.commit()
    return kept


def progress(job: Claimed, done: int) -> None:
    with SessionLocal() as db:
        _update(db, job.id, job.token, status="running", done_tests=done)
        db.commit()


def _update(db: Session, job_id: int, token: str, **values) -> bool:
    return db.execute(
        update(ExecutionJob).where(ExecutionJob.id == job_id, ExecutionJob.token == token)
        .values(**values).execution_options(synchronize_session=False)
    ).rowcount == 1


def finish(
    claimed: Claimed, result: Result, assessment: Assessment | None = None
) -> bool:
    """บันทึกผลทั้งหมดใน transaction เดียว คืน False ถ้างานนี้ไม่ใช่ของ worker นี้แล้ว"""
    with SessionLocal() as db:
        job = _owned(db, claimed)
        if job is None:
            return False
        known = set(db.scalars(select(TestCase.id).where(
            TestCase.id.in_([item.case.id for item in result.cases]))
            .with_for_update(read=True, key_share=True)))
        db.execute(delete(TestResult).where(TestResult.job_id == job.id))
        for item in result.cases:
            case = item.case
            db.add(TestResult(
                job_id=job.id, test_case_id=case.id if case.id in known else None,
                position=case.position, is_hidden=case.is_hidden, weight=case.weight,
                verdict=item.verdict, time_ms=item.time_ms, memory_kb=item.memory_kb,
                input_data=shorten(case.input_data),
                expected_output=shorten(case.expected_output),
                output=item.output, error_output=item.error_output,
            ))
        first, old_verdict = job.verdict is None, job.verdict
        job.status, job.verdict = "done", result.verdict
        job.compile_output = result.compile_output
        job.tests_version = claimed.tests_version
        job.done_tests = len(result.cases)
        job.finished_at = func.now()
        job.token = job.lease_until = None
        if job.submission_id:
            db.execute(update(Submission).where(Submission.id == job.submission_id)
                       .values(status=result.verdict))
            grade = db.get(Grade, job.submission_id, with_for_update=True)
            if grade is None:
                grade = Grade(submission_id=job.submission_id)
                db.add(grade)
            before = grade.score
            passed = [(item.case.weight, item.verdict == "accepted") for item in result.cases]
            if claimed.rubric:
                facts = assessment.facts if assessment else grading.Facts(
                    result.verdict != "compile_error", passed, issues=claimed.known_issues)
                grade.auto_score, grade.breakdown = grading.evaluate(
                    claimed.rubric, claimed.rubric_version, claimed.max_score,
                    claimed.late_penalty_percent, facts)
            else:
                grade.auto_score = judging.score(
                    claimed.max_score, claimed.late_penalty_percent, passed)
                grade.breakdown = None
            if first or result.verdict != old_verdict or grade.score != before:
                notifications.submission_changed(db, job.submission, "result")
            _request_ai_check(db, job.submission_id)
            if result.verdict != "compile_error":
                if assessment and assessment.analysis:
                    _save_analysis(db, job.submission_id, *assessment.analysis)
                else:
                    _request_analysis(db, job.submission_id)
        db.commit()
        return True


def _request_ai_check(db: Session, submission_id: int) -> None:
    """รวมงานก่อนหน้าภาษาเดียวกันที่ยังไม่เคยตรวจ ถ้าไม่มีผลก็เทียบสไตล์ไม่ได้"""
    now = db.get(Submission, submission_id)
    newer = aliased(Submission)
    earlier = db.scalars(select(Submission.id).where(
        Submission.user_id == now.user_id, Submission.language == now.language,
        Submission.assignment_id != now.assignment_id,
        Submission.submitted_at < now.submitted_at,
        ~exists().where(newer.assignment_id == Submission.assignment_id,
                        newer.user_id == Submission.user_id, newer.attempt > Submission.attempt),
        ~exists().where(AiCheck.submission_id == Submission.id)))
    db.execute(insert(AiCheck).values([{"submission_id": key} for key in (*earlier, now.id)])
               .on_conflict_do_nothing())


def _request_analysis(db: Session, submission_id: int) -> None:
    """โค้ดของการส่งไม่เปลี่ยน จึงวิเคราะห์ครั้งเดียว เว้นแต่ครั้งก่อนไม่สำเร็จ"""
    db.execute(
        insert(CodeAnalysis).values(submission_id=submission_id)
        .on_conflict_do_update(
            index_elements=[CodeAnalysis.submission_id],
            set_={"status": "queued", "tries": 0}, where=CodeAnalysis.status == "failed"))


def _save_analysis(
    db: Session, submission_id: int, tool: str, version: str, issues: list[dict[str, Any]]
) -> None:
    values = {"status": "done", "tool": tool, "version": version, "issues": issues,
              "token": None, "lease_until": None, "finished_at": func.now()}
    db.execute(insert(CodeAnalysis).values(submission_id=submission_id, **values)
               .on_conflict_do_update(index_elements=[CodeAnalysis.submission_id], set_=values))


def release(claimed: Claimed, *, count: bool) -> None:
    """คืนงานเข้าคิว count เป็นเท็จเมื่อไม่ใช่ปัญหาของงานนี้ เช่น worker หยุดหรือ Docker ปิดอยู่"""
    with SessionLocal() as db:
        job = _owned(db, claimed)
        if job is None:
            return
        if count and job.tries >= MAX_TRIES:
            _fail(db, job)
        else:
            job.status, job.token, job.lease_until = "queued", None, None
            job.done_tests = 0
            if count:
                job.available_at = func.now() + timedelta(seconds=5 * job.tries)
            else:
                job.tries -= 1
        db.commit()


def _owned(db: Session, claimed: Claimed) -> ExecutionJob | None:
    return db.scalar(
        select(ExecutionJob)
        .where(ExecutionJob.id == claimed.id, ExecutionJob.token == claimed.token)
        .with_for_update())


def _fail(db: Session, job: ExecutionJob) -> None:
    """ระบบขัดข้อง ไม่แตะคะแนน"""
    job.status, job.token, job.lease_until = "failed", None, None
    job.finished_at = func.now()
    if job.submission_id:
        db.execute(update(Submission).where(Submission.id == job.submission_id)
                   .values(status="system_error"))


# ---------- คุณภาพโค้ด ----------

@dataclass
class Analysis:
    id: int
    token: str
    language: str
    files: list[tuple[str, str, str | None]]

    def read_files(self) -> dict[str, bytes]:
        return _read(self.files)


def claim_analysis() -> Analysis | None:
    """ใช้เวลาจองคงที่ ยาวกว่าเพดานของเครื่องมือ จึงไม่ต้องต่อเวลา"""
    with SessionLocal() as db:
        while item := db.scalar(
            select(CodeAnalysis)
            .where(or_(
                CodeAnalysis.status == "queued",
                and_(CodeAnalysis.status == "running", CodeAnalysis.lease_until < func.now())))
            .order_by(CodeAnalysis.id).limit(1).with_for_update(skip_locked=True)
        ):
            if item.tries >= ANALYSIS_TRIES:
                item.status, item.token, item.finished_at = "failed", None, func.now()
                db.commit()
                continue
            item.status, item.token = "running", uuid.uuid4().hex
            item.tries += 1
            item.lease_until = func.now() + ANALYSIS_LEASE
            submission = db.get(Submission, item.submission_id)
            claimed = Analysis(
                item.id, item.token, submission.language,
                [(file.path, file.storage_name, file.sha256) for file in submission.files])
            db.commit()
            return claimed
    return None


def finish_analysis(claimed: Analysis, **result) -> bool:
    """บันทึกผล หรือคืนเข้าคิวด้วย status="queued" """
    with SessionLocal() as db:
        saved = db.execute(
            update(CodeAnalysis)
            .where(CodeAnalysis.id == claimed.id, CodeAnalysis.token == claimed.token)
            .values(token=None, lease_until=None, finished_at=func.now(), **result)
            .execution_options(synchronize_session=False)).rowcount == 1
        db.commit()
        return saved


# ---------- โอกาสที่ใช้ AI ----------

@dataclass
class AiJob:
    id: int
    token: str
    language: str
    files: list[File]
    base: list[File]

    def read(self) -> tuple[dict[str, bytes], dict[str, bytes]]:
        return _read(self.files), _read(self.base)


def claim_ai_check() -> AiJob | None:
    with SessionLocal() as db:
        while item := db.scalar(
            select(AiCheck)
            .where(or_(
                AiCheck.status == "queued",
                and_(AiCheck.status == "running", AiCheck.lease_until < func.now())))
            .order_by(AiCheck.id).limit(1).with_for_update(skip_locked=True)
        ):
            if item.tries >= ANALYSIS_TRIES:
                item.status, item.token, item.finished_at = "failed", None, func.now()
                db.commit()
                continue
            item.status, item.token = "running", uuid.uuid4().hex
            item.tries += 1
            item.lease_until = func.now() + ANALYSIS_LEASE
            submission = db.get(Submission, item.submission_id)
            base = similarity.base_files(db, submission.assignment_id).get(submission.language, [])
            claimed = AiJob(item.id, item.token, submission.language, *(
                [(file.path, file.storage_name, file.sha256) for file in files]
                for files in (submission.files, base)))
            db.commit()
            return claimed
    return None


def finish_ai_check(claimed: AiJob, **result) -> bool:
    """บันทึกผล หรือคืนเข้าคิวด้วย status="queued" ไม่แตะผลการพิจารณาของผู้สอน"""
    with SessionLocal() as db:
        saved = db.execute(
            update(AiCheck)
            .where(AiCheck.id == claimed.id, AiCheck.token == claimed.token)
            .values(token=None, lease_until=None, finished_at=func.now(), **result)
            .execution_options(synchronize_session=False)).rowcount == 1
        db.commit()
        return saved


# ---------- ความคล้าย ----------

@dataclass
class Comparison:
    id: int
    token: str
    assignment_id: int
    language: str
    programs: dict[int, list[tuple[str, str, str | None]]]
    base: list[tuple[str, str, str | None]]
    base_sha: str | None

    def read(self) -> tuple[dict[int, dict[str, bytes]], dict[str, bytes]]:
        return {key: _read(files) for key, files in self.programs.items()}, _read(self.base)


def start_due_comparisons() -> int:
    with SessionLocal() as db:
        return similarity.start_due(db) if system_settings.load(db).auto_similarity else 0


def claim_comparison() -> Comparison | None:
    with SessionLocal() as db:
        while run := db.scalar(
            select(SimilarityRun)
            .where(or_(
                SimilarityRun.status == "queued",
                and_(SimilarityRun.status == "running",
                     SimilarityRun.lease_until < func.now())))
            .order_by(SimilarityRun.id).limit(1).with_for_update(skip_locked=True)
        ):
            if run.tries >= ANALYSIS_TRIES:
                run.status, run.error, run.token = "failed", "system", None
                run.finished_at = func.now()
                notifications.similarity_finished(db, run)
                db.commit()
                continue
            run.status, run.token = "running", uuid.uuid4().hex
            run.tries += 1
            run.started_at, run.lease_until = func.now(), func.now() + LEASE
            keys = similarity.candidates(db, run.assignment_id).get(run.language, set())
            programs: dict[int, list[tuple[str, str, str | None]]] = {key: [] for key in keys}
            for file in db.scalars(select(SubmissionFile)
                                   .where(SubmissionFile.submission_id.in_(keys))):
                programs[file.submission_id].append((file.path, file.storage_name, file.sha256))
            base = similarity.base_files(db, run.assignment_id).get(run.language, [])
            claimed = Comparison(
                run.id, run.token, run.assignment_id, run.language, programs,
                [(file.path, file.storage_name, file.sha256) for file in base],
                similarity.base_sha(base))
            db.commit()
            return claimed
    return None


def renew_comparison(claimed: Comparison) -> bool:
    return _set_comparison(claimed, lease_until=func.now() + LEASE)


def end_comparison(claimed: Comparison, status: str, error: str | None = None) -> bool:
    """status เป็น failed หรือ queued เพื่อคืนเข้าคิว"""
    return _set_comparison(claimed, status=status, error=error, token=None, lease_until=None,
                           finished_at=func.now() if status == "failed" else None)


def release_comparison(claimed: Comparison) -> bool:
    """worker กำลังหยุด ไม่นับเป็นการลอง"""
    return _set_comparison(claimed, status="queued", token=None, lease_until=None,
                           tries=SimilarityRun.tries - 1)


def _set_comparison(claimed: Comparison, **values) -> bool:
    with SessionLocal() as db:
        kept = db.execute(
            update(SimilarityRun)
            .where(SimilarityRun.id == claimed.id, SimilarityRun.token == claimed.token)
            .values(**values).execution_options(synchronize_session=False)).rowcount == 1
        if kept and values.get("status") == "failed":
            notifications.similarity_finished(db, db.get(SimilarityRun, claimed.id))
        db.commit()
        return kept


def finish_comparison(claimed: Comparison, outcome: Outcome, min_tokens: int) -> bool:
    """บันทึกผลทั้งหมดใน transaction เดียว ผลพิจารณาของคู่เดิมจากครั้งก่อนตามมาด้วย"""
    with SessionLocal() as db:
        run = db.scalar(
            select(SimilarityRun)
            .where(SimilarityRun.id == claimed.id, SimilarityRun.token == claimed.token)
            .with_for_update())
        if run is None:
            return False
        reviewed = {
            (row.first_id, row.second_id): row for row in db.execute(
                select(SimilarityResult.first_id, SimilarityResult.second_id,
                       SimilarityResult.review, SimilarityResult.note,
                       SimilarityResult.reviewed_by, SimilarityResult.reviewed_at)
                .join(SimilarityRun, SimilarityRun.id == SimilarityResult.run_id)
                .where(SimilarityRun.assignment_id == claimed.assignment_id,
                       SimilarityResult.reviewed_at.is_not(None))
                .order_by(SimilarityResult.reviewed_at))
        }
        rows = []
        for pair in outcome.pairs:
            row = {"run_id": run.id, "first_id": pair.first, "second_id": pair.second,
                   "average": pair.average, "maximum": pair.maximum,
                   "is_identical": pair.identical, "is_short": pair.short,
                   "is_partial": pair.partial, "level": pair.level,
                   "signals": pair.signals, "structure": pair.structure,
                   "structure_partial": pair.structure_partial, "review": "new", "note": "",
                   "reviewed_by": None, "reviewed_at": None}
            if old := reviewed.get((pair.first, pair.second)):
                row |= {name: getattr(old, name)
                        for name in ("review", "note", "reviewed_by", "reviewed_at")}
            rows.append(row)
        if rows:
            ids = db.scalars(insert(SimilarityResult).returning(
                SimilarityResult.id, sort_by_parameter_order=True), rows).all()
            files = {(file.submission_id, file.path): file.id for file in db.scalars(
                select(SubmissionFile).where(SubmissionFile.submission_id.in_(claimed.programs)))}
            details = [
                {"result_id": result_id,
                 "first_file_id": files[pair.first, match.first_path],
                 "first_start": match.first_lines[0], "first_end": match.first_lines[1],
                 "second_file_id": files[pair.second, match.second_path],
                 "second_start": match.second_lines[0], "second_end": match.second_lines[1],
                 "tokens": match.tokens}
                for result_id, pair in zip(ids, outcome.pairs, strict=True)
                for match in pair.matches
            ]
            if details:
                db.execute(insert(SimilarityDetail), details)
        run.status, run.error, run.token, run.lease_until = "done", None, None, None
        run.finished_at = func.now()
        run.tool_version, run.min_tokens = outcome.version, min_tokens
        run.base_sha = claimed.base_sha
        run.structure_version = outcome.structure_version
        run.min_nodes = MIN_NODES if outcome.structure_version else 0
        run.members = [
            {"submission_id": key, "state": state, "tokens": tokens,
             "structure": outcome.structure_members.get(key, (None, 0))[0]}
            for key, (state, tokens) in sorted(outcome.members.items())
        ]
        run.clusters = outcome.clusters
        run.levels_version = LEVELS_VERSION if outcome.structure_version else 0
        notifications.similarity_finished(db, run)
        db.commit()
        return True


# ---------- ตัวอย่างผลของเกณฑ์ ----------

@dataclass
class PreviewJob:
    id: int
    token: str
    rubric: dict[str, Any]
    max_score: int
    # เลขการส่ง -> ภาษา, หักส่งช้า, ไฟล์, สิ่งที่ตรวจพบแล้วจากผลครั้งล่าสุด
    submissions: dict[int, tuple[str, int, list[File], grading.Facts]]
    given: dict[str, tuple[list[File], list[list[File]]]]


def claim_preview() -> PreviewJob | None:
    with SessionLocal() as db:
        while item := db.scalar(
            select(RubricPreview)
            .where(or_(
                RubricPreview.status == "queued",
                and_(RubricPreview.status == "running", RubricPreview.lease_until < func.now())))
            .order_by(RubricPreview.id).limit(1).with_for_update(skip_locked=True)
        ):
            if item.tries >= ANALYSIS_TRIES:
                item.status, item.token, item.finished_at = "failed", None, func.now()
                db.commit()
                continue
            item.status, item.token = "running", uuid.uuid4().hex
            item.tries += 1
            item.lease_until = func.now() + PREVIEW_LEASE
            assignment = db.get(Assignment, item.assignment_id)
            submissions = {}
            for row in db.scalars(
                select(Submission).where(
                    Submission.id.in_(rubrics.latest_ids(assignment.id)))
                .options(selectinload(Submission.files), joinedload(Submission.analysis),
                         joinedload(Submission.job).selectinload(ExecutionJob.results))
            ):
                if row.job is None or row.job.verdict is None:
                    continue  # ยังไม่เคยตรวจ
                done = row.analysis is not None and row.analysis.status == "done"
                submissions[row.id] = (
                    row.language, row.late_penalty_percent,
                    [(file.path, file.storage_name, file.sha256) for file in row.files],
                    grading.Facts(
                        row.job.verdict != "compile_error",
                        [(result.weight, result.verdict == "accepted")
                         for result in row.job.results],
                        issues=len(row.analysis.issues) if done else None))
            claimed = PreviewJob(
                item.id, item.token, item.rubric, assignment.max_score, submissions,
                {language: _given(db, assignment.id, language, None)[:2]
                 for language in {entry[0] for entry in submissions.values()}})
            db.commit()
            return claimed
    return None


def finish_preview(claimed: PreviewJob, found: dict[int, Structure]) -> bool:
    results = []
    for key, (_, late, _, facts) in claimed.submissions.items():
        apply(facts, found.get(key))
        score, breakdown = grading.evaluate(
            claimed.rubric, 0, claimed.max_score, late, facts)
        results.append({"submission_id": key, "score": float(score), "breakdown": breakdown})
    return _set_preview(claimed, status="done", results=results, finished_at=func.now())


def requeue_preview(claimed: PreviewJob, *, count: bool) -> None:
    _set_preview(claimed, status="queued", tries=RubricPreview.tries - (not count))


def _set_preview(claimed: PreviewJob, **values) -> bool:
    with SessionLocal() as db:
        saved = db.execute(
            update(RubricPreview)
            .where(RubricPreview.id == claimed.id, RubricPreview.token == claimed.token)
            .values(token=None, lease_until=None, **values)
            .execution_options(synchronize_session=False)).rowcount == 1
        db.commit()
        return saved


# ---------- ไฟล์รายงาน ----------

@dataclass
class Export:
    id: int
    token: str
    format: str


def claim_export() -> tuple[Export, reports.Content] | None:
    """อ่านตัวเลขด้วยสิทธิ์ของผู้ขอ ณ ตอนที่สร้างไฟล์"""
    with SessionLocal() as db:
        while item := db.scalar(
            select(ReportExport)
            .where(or_(
                ReportExport.status == "queued",
                and_(ReportExport.status == "running", ReportExport.lease_until < func.now())))
            .order_by(ReportExport.id).limit(1).with_for_update(skip_locked=True)
        ):
            item.tries += 1
            try:
                if item.tries > ANALYSIS_TRIES or not item.user.is_active:
                    raise NotFound
                content = reports.gather(db, item)
            except (NotFound, Forbidden):
                item.status, item.token, item.finished_at = "failed", None, func.now()
                db.commit()
                continue
            item.status, item.token = "running", uuid.uuid4().hex
            item.lease_until = func.now() + ANALYSIS_LEASE
            item.section_ids = content.section_ids
            claimed = Export(item.id, item.token, item.format)
            db.commit()
            return claimed, content
    return None


def finish_export(claimed: Export, content: bytes) -> bool:
    name = storage.save(content)
    with SessionLocal() as db:
        days = timedelta(days=system_settings.load(db).export_days)
        saved = _set_export(db, claimed, status="done", storage_name=name, size=len(content),
                            finished_at=func.now(), expires_at=func.now() + days)
    if not saved:
        storage.discard([name])
    return saved


def requeue_export(claimed: Export, *, count: bool) -> None:
    with SessionLocal() as db:
        _set_export(db, claimed, status="queued", tries=ReportExport.tries - (not count))


def _set_export(db: Session, claimed: Export, **values) -> bool:
    saved = db.execute(
        update(ReportExport)
        .where(ReportExport.id == claimed.id, ReportExport.token == claimed.token)
        .values(token=None, lease_until=None, **values)
        .execution_options(synchronize_session=False)).rowcount == 1
    db.commit()
    return saved


def expire_exports() -> int:
    """ลบเฉพาะไฟล์รายงานที่ครบอายุ รายการยังอยู่และขอใหม่ได้"""
    with SessionLocal() as db:
        old = db.scalars(select(ReportExport).where(
            ReportExport.status == "done", ReportExport.expires_at < func.now())
            .with_for_update(skip_locked=True)).all()
        names = [item.storage_name for item in old]
        for item in old:
            item.status, item.storage_name = "expired", None
        db.commit()
    storage.discard(names)
    return len(names)
