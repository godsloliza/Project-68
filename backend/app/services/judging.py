"""คิวตรวจ คะแนน และผลตรวจในฝั่งเว็บ

เว็บไม่เรียก Docker และไม่รันโค้ด ทำเพียงเพิ่มงานเข้าคิวและอ่านผล ตัวตรวจอยู่ใน backend/worker
"""
import json
from collections.abc import Iterable, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from redis.exceptions import RedisError
from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.redis import redis_client
from app.models import Assignment, ExecutionJob, Grade, Submission, TestCase, TrialRun, User
from app.schemas.judging import (
    CheckOut,
    GradeIn,
    JudgeLanguage,
    JudgeOut,
    JudgingOut,
    TestResultOut,
    TrialOut,
)
from app.services import audit, entry, storage
from app.services.audit import Action
from app.services.courses import Rejected
from app.services.uploads import SourceFile

QUEUE = "judge:jobs"
WORKER_KEY = "judge:worker:"
LANGUAGES = ("python", "c", "cpp", "java", "csharp")
SUPPORTED = ("python", "c", "cpp")  # Java และ C# รอ Phase 6
ACTIVE = ("queued", "compiling", "running")
VERDICTS = ("accepted", "wrong_answer", "compile_error", "runtime_error", "time_limit",
            "memory_limit", "output_limit", "system_error")


# ---------- คิว ----------

def enqueue(job_ids: Iterable[int]) -> None:
    """เรียกหลัง commit เท่านั้น ถ้า Redis ล่ม worker จะพบงานจากฐานข้อมูลเอง"""
    ids = list(job_ids)
    if ids:
        try:
            redis_client.rpush(QUEUE, *ids)
        except RedisError:
            pass


def judge_status() -> JudgeOut:
    workers = []
    for key in redis_client.scan_iter(WORKER_KEY + "*"):
        if value := redis_client.get(key):
            workers.append(json.loads(value))
    versions: dict[str, str] = {}
    for worker in workers:
        versions |= worker["versions"]
    return JudgeOut(
        online=any(worker["ready"] for worker in workers),
        languages=[
            JudgeLanguage(language=name, available=name in SUPPORTED,
                          version=versions.get(name), rule=entry.RULES.get(name))
            for name in LANGUAGES
        ],
    )


# ---------- คะแนน ----------

def score(
    max_score: int, late_penalty_percent: int, results: Sequence[tuple[int, bool]]
) -> Decimal:
    """results คือ (น้ำหนัก, ผ่านหรือไม่) ถ้าน้ำหนักทุกชุดเป็น 0 ให้นับเท่ากันทุกชุด"""
    total = sum(weight for weight, _ in results)
    if total == 0:
        results = [(1, passed) for _, passed in results]
        total = len(results)
    if total == 0:
        return Decimal("0.00")
    passed = sum(weight for weight, ok in results if ok)
    value = Decimal(max_score * passed * (100 - late_penalty_percent)) / Decimal(total * 100)
    return value.quantize(Decimal("0.01"), ROUND_HALF_UP)


def update_grade(
    db: Session, user: User, submission: Submission, data: GradeIn, ip: str
) -> None:
    maximum = submission.assignment.max_score
    if data.score is not None and data.score > maximum:
        raise Rejected(f"คะแนนต้องไม่เกิน {maximum}")
    db.execute(select(Submission.id).where(Submission.id == submission.id).with_for_update())
    grade = db.get(Grade, submission.id, with_for_update=True, populate_existing=True)
    if grade is None:
        grade = Grade(submission_id=submission.id)
        db.add(grade)
    before = grade.score
    grade.override_score = data.score
    grade.override_reason = data.reason if data.score is not None else ""
    grade.feedback = data.feedback
    grade.graded_by, grade.graded_at = user.id, func.now()
    _record(db, Action.GRADE_UPDATED, user, submission.assignment, ip,
            target_user_id=submission.user_id, attempt=submission.attempt,
            score_from=_number(before), score_to=_number(grade.score),
            reason=grade.override_reason)
    db.commit()


def _number(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


# ---------- ตรวจซ้ำ ----------

def latest_submissions(assignment_id: int, section_ids: Any):
    """เลขการส่งครั้งล่าสุดของแต่ละคน เฉพาะกลุ่มที่ระบุ"""
    latest = (
        select(Submission.id, Submission.section_id)
        .where(Submission.assignment_id == assignment_id)
        .ext(distinct_on(Submission.user_id))
        .order_by(Submission.user_id, Submission.attempt.desc()).subquery()
    )
    return select(latest.c.id).where(latest.c.section_id.in_(section_ids))


def _outdated():
    return ExecutionJob.tests_version < Assignment.tests_version


def summary(db: Session, assignment: Assignment, section_ids: Any) -> JudgingOut:
    unfinished = Submission.status == "queued"
    supported = Submission.language.in_(SUPPORTED)
    row = db.execute(
        select(
            func.count(),
            func.count().filter(unfinished, supported),
            func.count().filter(unfinished, ~supported),
            func.count().filter(Submission.status == "system_error"),
            func.count().filter(~unfinished, supported, _outdated()),
        )
        .select_from(Submission)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .outerjoin(ExecutionJob, ExecutionJob.submission_id == Submission.id)
        .where(Submission.id.in_(latest_submissions(assignment.id, section_ids)))
    ).one()
    return JudgingOut(latest=row[0], waiting=row[1], unsupported=row[2], failed=row[3],
                      outdated=row[4])


def recheck(db: Session, user: User, submission: Submission, ip: str) -> None:
    if submission.language not in SUPPORTED:
        raise Rejected("ยังไม่มีตัวตรวจของภาษานี้")
    ids = _requeue(db, [submission.id])
    _record(db, Action.SUBMISSION_RECHECKED, user, submission.assignment, ip,
            target_user_id=submission.user_id, attempt=submission.attempt)
    db.commit()
    enqueue(ids)


def recheck_all(
    db: Session, user: User, assignment: Assignment, section_ids: Any, ip: str
) -> int:
    submissions = db.scalars(
        select(Submission.id).where(
            Submission.id.in_(latest_submissions(assignment.id, section_ids)),
            Submission.language.in_(SUPPORTED))
    ).all()
    ids = _requeue(db, submissions)
    if ids:
        _record(db, Action.ASSIGNMENT_RECHECKED, user, assignment, ip, count=len(ids))
    db.commit()
    enqueue(ids)
    return len(ids)


def _requeue(db: Session, submission_ids: Sequence[int]) -> list[int]:
    """ผลเดิมยังอยู่จนกว่าผลใหม่จะมา token ที่ว่างทำให้ worker ที่กำลังตรวจอยู่บันทึกผลเก่าไม่ได้"""
    for submission_id in submission_ids:
        if not db.scalar(select(exists().where(ExecutionJob.submission_id == submission_id))):
            db.add(ExecutionJob(submission_id=submission_id))
    db.flush()
    ids = db.scalars(
        update(ExecutionJob).where(ExecutionJob.submission_id.in_(submission_ids))
        .values(status="queued", token=None, lease_until=None, tries=0, done_tests=0,
                available_at=func.now())
        .returning(ExecutionJob.id)
    ).all()
    db.execute(update(Submission).where(Submission.id.in_(submission_ids))
               .values(status="queued"))
    return sorted(ids)


# ---------- ผลตรวจ ----------

def check_out(job: ExecutionJob | None, current_version: int, *, reveal: bool) -> CheckOut | None:
    """reveal เป็นจริงเฉพาะผู้สอน นักศึกษาได้เพียงผ่านหรือไม่ผ่านของ test case ที่ซ่อน"""
    if job is None:
        return None
    return CheckOut(
        status=job.status, done_tests=job.done_tests, total_tests=job.total_tests,
        verdict=job.verdict, compile_output=job.compile_output, finished_at=job.finished_at,
        outdated=job.tests_version is not None and job.tests_version < current_version,
        results=[_result_out(item, reveal=reveal) for item in job.results],
    )


def _result_out(item, *, reveal: bool) -> TestResultOut:
    # ชุดที่ผู้สอนเพิ่งเปลี่ยนเป็นซ่อน ต้องซ่อนในผลเก่าด้วย
    hidden = item.is_hidden or (item.test_case is not None and item.test_case.is_hidden)
    result = TestResultOut(
        position=item.position, is_hidden=hidden, weight=item.weight, verdict=item.verdict)
    if reveal or not hidden:
        for name in ("time_ms", "memory_kb", "input_data", "expected_output", "output",
                     "error_output"):
            setattr(result, name, getattr(item, name))
    return result


# ---------- ทดลองรันด้วยเฉลย ----------

def create_trial(
    db: Session, user: User, assignment: Assignment, language: str, files: list[SourceFile],
    ip: str,
) -> TrialRun:
    if language not in assignment.allowed_languages.split(","):
        raise Rejected("งานนี้ไม่รับภาษาที่เลือก")
    if language not in SUPPORTED:
        raise Rejected("ยังไม่มีตัวตรวจของภาษานี้")
    if not db.scalar(select(exists().where(TestCase.assignment_id == assignment.id))):
        raise Rejected("เพิ่ม test case อย่างน้อยหนึ่งชุดก่อนทดลองรัน")
    # เก็บเฉพาะครั้งล่าสุดของแต่ละคนในแต่ละงาน
    old = db.scalars(select(TrialRun).where(
        TrialRun.assignment_id == assignment.id, TrialRun.user_id == user.id)).all()
    unused = [file["storage_name"] for trial in old for file in trial.files]
    for trial in old:
        db.delete(trial)
    saved: list[str] = []
    try:
        for file in files:
            saved.append(storage.save(file.content))
        trial = TrialRun(
            assignment_id=assignment.id, user_id=user.id, language=language,
            files=[{"path": file.path, "storage_name": name}
                   for file, name in zip(files, saved, strict=True)],
            job=ExecutionJob())
        db.add(trial)
        _record(db, Action.TRIAL_STARTED, user, assignment, ip)
        db.commit()
    except BaseException:
        db.rollback()
        storage.discard(saved)
        raise
    storage.discard(unused)
    enqueue([trial.job.id])
    return trial


def latest_trial(db: Session, user: User, assignment: Assignment) -> TrialOut | None:
    trial = db.scalar(
        select(TrialRun).where(
            TrialRun.assignment_id == assignment.id, TrialRun.user_id == user.id)
        .order_by(TrialRun.id.desc()).limit(1))
    if trial is None:
        return None
    return TrialOut(
        id=trial.id, language=trial.language, created_at=trial.created_at,
        check=check_out(trial.job, assignment.tests_version, reveal=True))


def _record(
    db: Session, action: Action, user: User, assignment: Assignment, ip: str,
    target_user_id: int | None = None, **detail: Any,
) -> None:
    audit.record(
        db, action, ip=ip, actor_id=user.id, target_user_id=target_user_id,
        detail={"course": assignment.course.code, "assignment": assignment.title, **detail})
