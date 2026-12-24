"""สถานะของงานตรวจใน PostgreSQL

ทุกการบันทึกต้องใช้ token ที่ได้ตอนจอง worker ที่ถูกแย่งงานไปแล้วจึงเขียนทับผลใหม่ไม่ได้
"""
import hashlib
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import (
    Assignment,
    CodeAnalysis,
    ExecutionJob,
    Grade,
    Submission,
    TestCase,
    TestResult,
)
from app.services import judging, storage
from worker.judge import Case, Result, shorten

LEASE = timedelta(seconds=30)
MAX_TRIES = 3
ANALYSIS_LEASE = timedelta(seconds=150)
ANALYSIS_TRIES = 2
RUNNING = ("compiling", "running")


@dataclass
class Claimed:
    id: int
    token: str
    language: str
    files: list[tuple[str, str, str | None]]  # ชื่อเดิม, ชื่อบนดิสก์, sha256
    cases: list[Case]
    time_limit: float
    memory_mb: int
    tests_version: int
    max_score: int
    late_penalty_percent: int

    def read_files(self) -> dict[str, bytes]:
        return _read(self.files)


def _read(files: list[tuple[str, str, str | None]]) -> dict[str, bytes]:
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
    return Claimed(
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


def finish(claimed: Claimed, result: Result) -> bool:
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
            grade.auto_score = judging.score(
                claimed.max_score, claimed.late_penalty_percent,
                [(item.case.weight, item.verdict == "accepted") for item in result.cases])
            if result.verdict != "compile_error":
                _request_analysis(db, job.submission_id)
        db.commit()
        return True


def _request_analysis(db: Session, submission_id: int) -> None:
    """โค้ดของการส่งไม่เปลี่ยน จึงวิเคราะห์ครั้งเดียว เว้นแต่ครั้งก่อนไม่สำเร็จ"""
    db.execute(
        insert(CodeAnalysis).values(submission_id=submission_id)
        .on_conflict_do_update(
            index_elements=[CodeAnalysis.submission_id],
            set_={"status": "queued", "tries": 0}, where=CodeAnalysis.status == "failed"))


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
