"""การแจ้งเตือนในระบบ เก็บเพียงชนิดและเลขของสิ่งที่เกิดขึ้น หน้าเว็บสร้างลิงก์ภายในเอง

เรื่องงานใหม่และใกล้กำหนดส่งคำนวณตอนที่นักศึกษาเปิดดู จึงไม่ขึ้นกับ worker และไม่แจ้งเรื่องที่ผ่านไปแล้ว
"""
from collections.abc import Iterable
from datetime import timedelta
from typing import Any

from sqlalchemy import Integer, and_, exists, func, literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    Assignment,
    Course,
    Enrollment,
    Notification,
    Schedule,
    Section,
    SimilarityRun,
    Submission,
    User,
)
from app.schemas.common import PageParams
from app.services import system_settings
from app.services.courses import NotFound
from app.services.pagination import paginate

KEY = [Notification.user_id, Notification.kind, Notification.target_id]


def notify(
    db: Session, user_ids: Iterable[int], kind: str, target_id: int, data: dict[str, Any]
) -> None:
    """อยู่ใน transaction ของเหตุการณ์ ผู้เรียกเป็นคน commit"""
    rows = [{"user_id": user_id, "kind": kind, "target_id": target_id, "data": data}
            for user_id in sorted(set(user_ids))]
    if rows:
        stmt = insert(Notification).values(rows)
        db.execute(stmt.on_conflict_do_update(index_elements=KEY, set_={
            "data": stmt.excluded.data, "created_at": func.now(), "read_at": None}))


def submission_changed(db: Session, submission: Submission, kind: str) -> None:
    assignment = submission.assignment
    notify(db, [submission.user_id], kind, submission.id, {
        "assignment": assignment.title, "course": assignment.course.code,
        "attempt": submission.attempt})


def similarity_finished(db: Session, run: SimilarityRun) -> None:
    """ผู้ที่สั่ง หรือผู้สอนของวิชาและกลุ่มที่ได้รับงานเมื่อระบบเริ่มเอง"""
    if run.created_by:
        people = [run.created_by]
    else:
        people = [run.assignment.course.teacher_id, *db.scalars(
            select(Section.teacher_id).join(Schedule, Schedule.section_id == Section.id)
            .where(Schedule.assignment_id == run.assignment_id))]
    notify(db, people, "similarity", run.id, {
        "assignment": run.assignment.title, "course": run.assignment.course.code,
        "language": run.language, "failed": run.status == "failed"})


def _add_current_work(db: Session, user: User) -> None:
    hours = timedelta(hours=system_settings.load(db).reminder_hours)
    sent = exists().where(
        Submission.assignment_id == Assignment.id, Submission.user_id == user.id)
    # เวลาที่แสดงคือเวลาที่เรื่องนั้นเกิด ไม่ใช่เวลาที่เปิดดู
    for kind, when, condition in (
        ("assignment", Schedule.opens_at, Schedule.opens_at <= func.now()),
        ("deadline", func.greatest(Schedule.due_at - hours, Schedule.opens_at),
         Schedule.due_at <= func.now() + hours),
    ):
        source = (
            select(
                literal(user.id, Integer), literal(kind), Assignment.id,
                func.jsonb_build_object(
                    "assignment", Assignment.title, "course", Course.code,
                    "due_at", Schedule.due_at),
                when)
            .join(Schedule, Schedule.assignment_id == Assignment.id)
            .join(Enrollment, and_(Enrollment.section_id == Schedule.section_id,
                                   Enrollment.user_id == user.id))
            .join(Course, Course.id == Assignment.course_id)
            .where(Assignment.status == "published", Schedule.opens_at <= func.now(),
                   func.coalesce(Schedule.due_at >= func.now(), True), condition, ~sent)
        )
        db.execute(insert(Notification).from_select(
            ["user_id", "kind", "target_id", "data", "created_at"], source)
            .on_conflict_do_nothing(index_elements=KEY))
    db.commit()


def unread_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).where(
        Notification.user_id == user.id, Notification.read_at.is_(None))) or 0


def list_for(
    db: Session, user: User, page: PageParams
) -> tuple[list[Notification], int, int]:
    if user.role == "student":
        _add_current_work(db, user)
    items, total = paginate(db, select(Notification).where(Notification.user_id == user.id)
                            .order_by(Notification.created_at.desc(), Notification.id.desc()),
                            page)
    return items, total, unread_count(db, user)


def mark_read(db: Session, user: User, notification_id: int | None = None) -> None:
    """ไม่ระบุเลขคืออ่านทั้งหมด"""
    stmt = update(Notification).where(Notification.user_id == user.id)
    if notification_id is not None:
        if not db.scalar(select(exists().where(
                Notification.id == notification_id, Notification.user_id == user.id))):
            raise NotFound
        stmt = stmt.where(Notification.id == notification_id)
    db.execute(stmt.where(Notification.read_at.is_(None)).values(read_at=func.now()))
    db.commit()
