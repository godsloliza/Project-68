"""โอกาสที่ใช้ AI ในฝั่งเว็บ เว็บเพิ่มงานเข้าคิวและอ่านผลเท่านั้น ตัวประเมินอยู่ใน backend/worker

- ผู้สอนเห็นเฉพาะการส่งในกลุ่มที่ตนสอน นักศึกษาไม่เห็นผล
- เป็นค่าประมาณ ไม่แตะคะแนน และไม่แจ้งเตือนใคร
"""
from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.models import AiCheck, Assignment, Course, Submission, User
from app.schemas.ai_check import AiCheckRow, AiReviewIn, AiSummary, AiWork
from app.schemas.common import PageParams
from app.schemas.course import StudentOut
from app.services import audit, submissions
from app.services.audit import Action
from app.services.courses import Forbidden, NotFound, Rejected
from app.services.pagination import paginate

ACTIVE = ("queued", "running")
GROUPS: dict[str, ColumnElement[bool]] = {
    **{level: and_(AiCheck.status == "done", AiCheck.level == level)
       for level in ("high", "some", "low")},
    "unrated": and_(AiCheck.status == "done", AiCheck.level.is_(None)),
    "waiting": AiCheck.status.in_(ACTIVE),
}


def _seen(user: User) -> tuple[ColumnElement[bool], ...]:
    """ทุกการนับและทุกรายการใช้เงื่อนไขนี้ ยอดบนการ์ดจึงเท่ากับรายการที่เปิด"""
    if user.role == "student":
        raise Forbidden
    return submissions.visible(user), submissions.is_latest()


def get(db: Session, user: User, submission_id: int) -> AiCheck | None:
    if user.role == "student":
        raise Forbidden
    submissions.get(db, user, submission_id)
    return db.scalar(select(AiCheck).where(AiCheck.submission_id == submission_id)
                     .options(joinedload(AiCheck.reviewer))
                     .execution_options(populate_existing=True))


def request(db: Session, user: User, submission_id: int) -> AiCheck:
    """ประเมินใหม่ได้เสมอเมื่อไม่มีงานค้าง ผลการพิจารณาเดิมคงอยู่"""
    if (item := get(db, user, submission_id)) and item.status in ACTIVE:
        raise Rejected("กำลังประเมินอยู่แล้ว")
    _queue(db, [submission_id])
    db.commit()
    return get(db, user, submission_id)


def request_all(db: Session, user: User, assignment: Assignment, ip: str) -> int:
    """การส่งครั้งล่าสุดของงานนี้ที่ผู้สอนเห็น ข้ามรายการที่รออยู่"""
    ids = db.scalars(
        select(Submission.id).outerjoin(AiCheck, AiCheck.submission_id == Submission.id)
        .where(*_seen(user), Submission.assignment_id == assignment.id,
               AiCheck.id.is_(None) | AiCheck.status.not_in(ACTIVE))).all()
    if ids:
        _queue(db, list(ids))
        audit.record(db, Action.AI_CHECK_STARTED, ip=ip, actor_id=user.id, detail={
            "course": assignment.course.code, "assignment": assignment.title,
            "count": len(ids)})
        db.commit()
    return len(ids)


def _queue(db: Session, ids: list[int]) -> None:
    db.execute(
        insert(AiCheck).values([{"submission_id": key} for key in ids])
        .on_conflict_do_update(
            index_elements=[AiCheck.submission_id],
            set_={"status": "queued", "tries": 0, "token": None, "lease_until": None},
            where=AiCheck.status.not_in(ACTIVE)))


def set_review(db: Session, user: User, submission_id: int, data: AiReviewIn, ip: str) -> AiCheck:
    item = get(db, user, submission_id)
    if item is None:
        raise NotFound
    before = item.review
    item.review, item.note = data.review, data.note
    item.reviewed_by, item.reviewed_at = user.id, func.now()
    work = item.submission.assignment
    # ไม่เก็บข้อความในบันทึก เพราะอาจพูดถึงเรื่องส่วนตัวของนักศึกษา
    audit.record(db, Action.AI_CHECK_REVIEWED, ip=ip, actor_id=user.id,
                 target_user_id=item.submission.user_id, detail={
                     "course": work.course.code, "assignment": work.title,
                     "attempt": item.submission.attempt,
                     "review_from": before, "review_to": data.review})
    db.commit()
    return get(db, user, submission_id)


def summary(db: Session, user: User, assignment_id: int | None = None) -> AiSummary:
    names = ("submitted", *GROUPS)
    stmt = (
        select(Assignment.id.label("assignment_id"), Assignment.title, Assignment.course_id,
               Course.code.label("course_code"), Course.name.label("course_name"),
               func.count().label("submitted"),
               *(func.count().filter(group).label(name) for name, group in GROUPS.items()))
        .select_from(Submission).outerjoin(AiCheck, AiCheck.submission_id == Submission.id)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
        .where(*_seen(user)).group_by(Assignment.id, Course.id)
        .order_by(Course.code, Assignment.id))
    if assignment_id:
        stmt = stmt.where(Assignment.id == assignment_id)
    found = [AiWork(**row._mapping) for row in db.execute(stmt)]
    return AiSummary(assignments=found, **{
        name: sum(getattr(item, name) for item in found) for name in names})


def listing(
    db: Session, user: User, page: PageParams, *, group: str | None = None,
    course_id: int | None = None, assignment_id: int | None = None, user_id: int | None = None,
) -> tuple[list[AiCheckRow], int]:
    stmt = (
        select(AiCheck).join(Submission, Submission.id == AiCheck.submission_id)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .where(*_seen(user))
        .options(*(joinedload(AiCheck.submission).joinedload(part) for part in (
            Submission.user, Submission.section)),
            joinedload(AiCheck.submission).joinedload(Submission.assignment)
            .joinedload(Assignment.course))
        .order_by(AiCheck.percent.desc().nulls_last(), AiCheck.id))
    if group:
        stmt = stmt.where(GROUPS[group])
    for column, value in ((Assignment.course_id, course_id),
                          (Submission.assignment_id, assignment_id),
                          (Submission.user_id, user_id)):
        if value:
            stmt = stmt.where(column == value)
    items, total = paginate(db, stmt, page)
    return [_row(item) for item in items], total


def for_report(
    db: Session, user: User, assignment_id: int, section_id: int | None
) -> list[AiCheckRow]:
    """เฉพาะที่ประเมินเสร็จแล้ว เรียงตามรหัสนักศึกษา ไม่เรียงตามตัวเลข"""
    stmt = (
        select(AiCheck).join(Submission, Submission.id == AiCheck.submission_id)
        .join(User, User.id == Submission.user_id)
        .where(*_seen(user), Submission.assignment_id == assignment_id, AiCheck.status == "done")
        .order_by(User.student_code.nulls_last(), User.id))
    if section_id:
        stmt = stmt.where(Submission.section_id == section_id)
    return [_row(item) for item in db.scalars(stmt)]


def _row(item: AiCheck) -> AiCheckRow:
    sent = item.submission
    work = sent.assignment
    return AiCheckRow(
        submission_id=sent.id, student=StudentOut.model_validate(sent.user),
        section_name=sent.section.name if sent.section else None, assignment_id=work.id,
        assignment_title=work.title, course_code=work.course.code, course_name=work.course.name,
        policy=work.ai_policy, language=sent.language, status=item.status, outcome=item.outcome,
        percent=item.percent, level=item.level, traces=len(item.traces), review=item.review)
