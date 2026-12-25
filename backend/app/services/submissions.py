"""การส่งโค้ด

นักศึกษาเห็นเฉพาะของตนเอง อาจารย์เห็นเฉพาะกลุ่มที่สอน ผู้ดูแลระบบเห็นทั้งหมด
"""
import hashlib
import io
import re
import zipfile
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, exists, func, select, true
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, aliased, joinedload

from app.models import (
    Assignment,
    Enrollment,
    ExecutionJob,
    Grade,
    Schedule,
    Section,
    Submission,
    SubmissionFile,
    User,
)
from app.schemas.assignment import (
    FileContentOut,
    FileOut,
    RosterRow,
    SubmissionDetailOut,
    SubmissionOut,
)
from app.schemas.common import PageParams
from app.schemas.course import StudentOut
from app.schemas.judging import AnalysisOut
from app.services import audit, grading, judging, storage
from app.services.assignments import get_for_student, phase, server_time
from app.services.audit import Action
from app.services.courses import Forbidden, NotFound, Rejected, visible_sections
from app.services.pagination import paginate
from app.services.uploads import SourceFile
from app.services.users import matches

MAX_SHOWN_BYTES = 512 * 1024

CLOSED = {
    "upcoming": "งานนี้ยังไม่เปิดรับ",
    "ended": "งานนี้ปิดรับแล้ว",
}


def check_open(
    db: Session, user: User, assignment_id: int, language: str | None = None
) -> tuple[Assignment, Schedule, bool]:
    """ตรวจกับเวลาของเซิร์ฟเวอร์ คืน True ถ้าส่งตอนนี้นับว่าช้า"""
    assignment, schedule = get_for_student(db, user, assignment_id)
    now_phase = phase(assignment, schedule, server_time(db))
    if now_phase in CLOSED:
        raise Rejected(CLOSED[now_phase])
    if language and language not in assignment.allowed_languages.split(","):
        raise Rejected("งานนี้ไม่รับภาษาที่เลือก")
    return assignment, schedule, now_phase == "late"


def create(
    db: Session, user: User, assignment_id: int, language: str, files: list[SourceFile], ip: str
) -> Submission:
    # ล็อกแถวงานกันการปิดงานระหว่างบันทึก และล็อกคู่ (งาน, ผู้ส่ง) ให้เลขครั้งไม่ชนกัน
    db.execute(select(Assignment.id).where(Assignment.id == assignment_id)
               .with_for_update(read=True))
    db.execute(select(func.pg_advisory_xact_lock(assignment_id, user.id)))
    db.expire_all()
    # ตรวจอีกครั้งหลังได้รับไฟล์ครบ เวลาส่งคือเวลานี้ ไม่ใช่เวลาที่เริ่มอัปโหลด
    assignment, schedule, is_late = check_open(db, user, assignment_id, language)
    last = db.scalar(select(func.max(Submission.attempt)).where(
        Submission.assignment_id == assignment_id, Submission.user_id == user.id)) or 0
    if assignment.max_attempts and last >= assignment.max_attempts:
        raise Rejected(f"ส่งครบ {assignment.max_attempts} ครั้งแล้ว")
    submission = Submission(
        assignment_id=assignment_id, user_id=user.id, section_id=schedule.section_id,
        attempt=last + 1, language=language, is_late=is_late,
        late_penalty_percent=assignment.late_penalty_percent if is_late else 0,
        submitted_at=server_time(db),
    )
    saved: list[str] = []
    try:
        for file in files:
            saved.append(storage.save(file.content))
            submission.files.append(SubmissionFile(
                path=file.path, storage_name=saved[-1], size=len(file.content),
                sha256=hashlib.sha256(file.content).hexdigest(),
            ))
        db.add(submission)
        db.flush()
        job = ExecutionJob(submission_id=submission.id)
        db.add(job)
        _record(db, Action.SUBMISSION_CREATED, user, submission, ip)
        db.commit()
        job_id = job.id
    except BaseException:
        db.rollback()
        storage.discard(saved)
        raise
    judging.enqueue([job_id])
    return submission


# ---------- ดูการส่ง ----------

def _visible(user: User) -> ColumnElement[bool]:
    if user.role == "admin":
        return true()
    if user.role == "teacher":
        return Submission.section_id.in_(visible_sections(user).with_only_columns(Section.id))
    return Submission.user_id == user.id


def get(db: Session, user: User, submission_id: int) -> Submission:
    """ทุก endpoint ของการส่งต้องผ่านฟังก์ชันนี้"""
    if db.get(Submission, submission_id) is None:
        raise NotFound
    submission = db.scalar(
        select(Submission).where(Submission.id == submission_id, _visible(user)))
    if submission is None:
        raise Forbidden
    return submission


def _is_latest() -> ColumnElement[bool]:
    newer = aliased(Submission)
    return ~exists().where(
        newer.assignment_id == Submission.assignment_id,
        newer.user_id == Submission.user_id, newer.attempt > Submission.attempt)


# ต้องเชื่อม Assignment กับ ExecutionJob ไว้ก่อน ใช้ทั้งตอนนับและตอนแสดงรายการ
CHECK_STATES: dict[str, ColumnElement[bool]] = {
    "waiting": Submission.status == "queued",
    "error": Submission.status == "system_error",
    "outdated": and_(Submission.status != "queued",
                     ExecutionJob.tests_version < Assignment.tests_version),
}


def list_submissions(
    db: Session, user: User, page: PageParams, *,
    assignment_id: int | None = None, user_id: int | None = None,
    check: str | None = None, within: Select[Any] | None = None,
) -> tuple[list[SubmissionOut], int]:
    """check กรองการส่งครั้งล่าสุดตาม CHECK_STATES ส่วน within คือเลขการส่งที่คัดตามสิทธิ์มาแล้ว"""
    stmt = (
        select(Submission).where(_visible(user) if within is None else Submission.id.in_(within))
        .options(
            joinedload(Submission.assignment).joinedload(Assignment.course),
            joinedload(Submission.user), joinedload(Submission.section),
            joinedload(Submission.job), joinedload(Submission.grade),
        )
        .order_by(Submission.submitted_at.desc(), Submission.id.desc())
    )
    if check:
        stmt = (stmt.join(Assignment, Assignment.id == Submission.assignment_id)
                .outerjoin(ExecutionJob, ExecutionJob.submission_id == Submission.id)
                .where(_is_latest(), CHECK_STATES[check]))
    if assignment_id:
        stmt = stmt.where(Submission.assignment_id == assignment_id)
    if user_id:
        stmt = stmt.where(Submission.user_id == user_id)
    items, total = paginate(db, stmt, page)
    return [out(db, item) for item in items], total


def out(db: Session, item: Submission) -> SubmissionOut:
    newer = exists().where(
        Submission.assignment_id == item.assignment_id, Submission.user_id == item.user_id,
        Submission.attempt > item.attempt,
    )
    grade, job = item.grade, item.job
    return SubmissionOut(
        id=item.id, assignment_id=item.assignment_id, assignment_title=item.assignment.title,
        course_code=item.assignment.course.code, max_score=item.assignment.max_score,
        section_name=item.section.name if item.section else None,
        student=StudentOut.model_validate(item.user), attempt=item.attempt,
        is_latest=not db.scalar(select(newer)), language=item.language, status=item.status,
        score=grade.score if grade else None,
        auto_score=grade.auto_score if grade else None,
        is_overridden=grade is not None and grade.override_score is not None,
        outdated=job is not None and job.tests_version is not None
        and job.tests_version < item.assignment.tests_version,
        is_late=item.is_late,
        late_penalty_percent=item.late_penalty_percent, submitted_at=item.submitted_at,
    )


def detail(db: Session, user: User, submission_id: int) -> SubmissionDetailOut:
    db.expire_all()
    item = get(db, user, submission_id)
    grade = item.grade
    return SubmissionDetailOut(
        **out(db, item).model_dump(),
        files=[FileOut.model_validate(file) for file in item.files],
        check=judging.check_out(
            item.job, item.assignment.tests_version, reveal=user.role != "student"),
        analysis=AnalysisOut.model_validate(item.analysis) if item.analysis else None,
        breakdown=_breakdown(user, grade),
        override_reason=grade.override_reason if grade else "",
        feedback=grade.feedback if grade else "",
    )


def _breakdown(user: User, grade: Grade | None) -> dict[str, Any] | None:
    if grade is None:
        return None
    return grading.for_student(grade.breakdown) if user.role == "student" else grade.breakdown


def roster(
    db: Session, user: User, assignment: Assignment, page: PageParams, *,
    section_id: int | None, submitted: bool | None, search: str,
) -> tuple[list[RosterRow], int]:
    """นักศึกษาทุกคนในกลุ่มที่ได้รับงานนี้ พร้อมการส่งครั้งล่าสุด"""
    latest = (
        select(Submission).where(Submission.assignment_id == assignment.id)
        .ext(distinct_on(Submission.user_id))
        .order_by(Submission.user_id, Submission.attempt.desc()).subquery()
    )
    stmt = (
        select(User, Section.name, latest.c.id, latest.c.attempt, latest.c.submitted_at,
               latest.c.is_late, latest.c.status, latest.c.language,
               func.coalesce(Grade.override_score, Grade.auto_score))
        .join(Enrollment, Enrollment.user_id == User.id)
        .join(Section, Section.id == Enrollment.section_id)
        .join(Schedule, and_(
            Schedule.section_id == Section.id, Schedule.assignment_id == assignment.id))
        .outerjoin(latest, latest.c.user_id == User.id)
        .outerjoin(Grade, Grade.submission_id == latest.c.id)
        .where(Section.id.in_(visible_sections(user).with_only_columns(Section.id)),
               matches(search))
    )
    if section_id:
        stmt = stmt.where(Section.id == section_id)
    if submitted is not None:
        stmt = stmt.where(latest.c.id.is_not(None) if submitted else latest.c.id.is_(None))
    total = db.scalar(select(func.count()).select_from(
        stmt.with_only_columns(User.id).subquery())) or 0
    rows = db.execute(
        stmt.order_by(User.student_code.nulls_last(), User.id)
        .limit(page.limit).offset(page.offset)
    ).all()
    return [
        RosterRow(student=StudentOut.model_validate(student), section_name=name,
                  submission_id=submission_id, attempts=attempt or 0,
                  submitted_at=submitted_at, is_late=is_late, status=status,
                  language=language, score=points)
        for (student, name, submission_id, attempt, submitted_at, is_late, status, language,
             points) in rows
    ], total


def latest_counts(db: Session, user: User) -> dict[str, int]:
    """สถานะของการส่งครั้งล่าสุดในทุกงานที่ผู้ใช้เห็น และคะแนนเฉลี่ยเป็นร้อยละ"""
    percent = func.coalesce(Grade.override_score, Grade.auto_score) * 100 / Assignment.max_score
    waiting, failed, outdated, average = db.execute(
        select(
            *(func.count().filter(CHECK_STATES[name]) for name in ("waiting", "error", "outdated")),
            func.round(func.avg(percent)),
        )
        .select_from(Submission)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .outerjoin(ExecutionJob, ExecutionJob.submission_id == Submission.id)
        .outerjoin(Grade, Grade.submission_id == Submission.id)
        .where(_visible(user), _is_latest())
    ).one()
    counts = {"waiting": waiting, "failed": failed, "outdated": outdated}
    return counts if average is None else counts | {"average_percent": int(average)}


# ---------- ไฟล์ ----------

def get_file(submission: Submission, file_id: int) -> SubmissionFile:
    for file in submission.files:
        if file.id == file_id:
            return file
    raise NotFound


def read_file(file: SubmissionFile) -> FileContentOut:
    with open(storage.path(file.storage_name), "rb") as stream:
        content = stream.read(MAX_SHOWN_BYTES + 1)
    truncated = len(content) > MAX_SHOWN_BYTES
    text = content[:MAX_SHOWN_BYTES].decode("utf-8", "ignore" if truncated else "replace")
    return FileContentOut(content=text, truncated=truncated)


def as_zip(submission: Submission) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in submission.files:
            archive.writestr(file.path, storage.path(file.storage_name).read_bytes())
    return buffer.getvalue()


def zip_name(submission: Submission) -> str:
    owner = submission.user.student_code or str(submission.user_id)
    name = f"{submission.assignment.course.code}-{owner}-{submission.attempt}"
    return re.sub(r"[^A-Za-z0-9-]+", "_", name) + ".zip"


def record_download(db: Session, user: User, submission: Submission, ip: str) -> None:
    """บันทึกเมื่อผู้สอนดาวน์โหลดงานของนักศึกษา"""
    if user.id != submission.user_id:
        _record(db, Action.SUBMISSION_DOWNLOADED, user, submission, ip)
        db.commit()


def _record(db: Session, action: Action, user: User, submission: Submission, ip: str) -> None:
    assignment = submission.assignment or db.get(Assignment, submission.assignment_id)
    detail: dict[str, Any] = {
        "course": assignment.course.code, "assignment": assignment.title,
        "attempt": submission.attempt,
    }
    target = submission.user_id if submission.user_id != user.id else None
    audit.record(db, action, ip=ip, actor_id=user.id, target_user_id=target, detail=detail)
