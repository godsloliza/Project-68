"""ไฟล์รายงาน เว็บรับคำขอและส่งไฟล์ให้ worker เป็นผู้สร้าง

ตรวจสิทธิ์สามครั้ง: ตอนขอ ตอนสร้าง และตอนดาวน์โหลด
"""
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Assignment, ReportExport, User
from app.schemas.report import ExportIn, ExportOut
from app.services import audit, rate_limit, reports
from app.services.audit import Action
from app.services.courses import Forbidden, NotFound, Rejected, visible_section_ids

SHOWN = 10
MAX_WAITING = 5


def create(db: Session, user: User, data: ExportIn, ip: str) -> ExportOut:
    rate_limit.attempt(rate_limit.export_limits(user.id))
    if user.role == "student":
        # นักศึกษาขอได้เฉพาะผลของตัวเอง ทุกงานในไฟล์เดียว
        if data.assignment_id or data.section_id:
            raise Forbidden
    elif not data.assignment_id:
        raise Rejected("กรุณาเลือกงาน")
    else:
        assignment = reports.check(db, user, data.assignment_id, data.section_id)
        found = reports.report(db, user, data.assignment_id, data.section_id).sections
        if data.section_id not in (None, *(item.id for item in found)) or not found:
            raise Rejected("งานนี้ยังไม่เปิดให้กลุ่มที่เลือก")
        audit.record(db, Action.REPORT_EXPORTED, ip=ip, actor_id=user.id, detail={
            "course": assignment.course.code, "assignment": assignment.title,
            "format": data.format})
    waiting = db.scalar(select(func.count()).where(
        ReportExport.user_id == user.id, ReportExport.status.in_(("queued", "running")))) or 0
    if waiting >= MAX_WAITING:
        raise Rejected("มีไฟล์ที่กำลังสร้างอยู่หลายไฟล์ กรุณารอให้เสร็จก่อน")
    item = ReportExport(user_id=user.id, **data.model_dump())
    db.add(item)
    db.commit()
    return _out(item)


def list_mine(db: Session, user: User) -> list[ExportOut]:
    db.expire_all()
    items = db.scalars(
        select(ReportExport).where(ReportExport.user_id == user.id)
        .options(joinedload(ReportExport.assignment).joinedload(Assignment.course),
                 joinedload(ReportExport.section))
        .order_by(ReportExport.id.desc()).limit(SHOWN))
    return [_out(item) for item in items]


def _out(item: ReportExport) -> ExportOut:
    return ExportOut(
        id=item.id, format=item.format, status=item.status,
        title=item.assignment.title if item.assignment else "ผลการส่งงานของฉัน",
        section_name=item.section.name if item.section else None,
        created_at=item.created_at, expires_at=item.expires_at, size=item.size)


def get_file(db: Session, user: User, export_id: int) -> tuple[str, str]:
    """คืนชื่อบนดิสก์กับชื่อไฟล์ที่ผู้ใช้เห็น"""
    item = db.scalar(select(ReportExport).where(
        ReportExport.id == export_id, ReportExport.user_id == user.id,
        ReportExport.status == "done", ReportExport.expires_at > func.now()))
    if item is None:
        raise NotFound
    if item.assignment_id is None:
        if user.role != "student":
            raise Forbidden
        name = "my-results"
    else:
        # สิทธิ์อาจเปลี่ยนไปหลังสร้างไฟล์
        if user.role == "student" or not set(item.section_ids) <= set(
                db.scalars(visible_section_ids(user))):
            raise Forbidden
        reports.check(db, user, item.assignment_id, item.section_id)
        name = f"{item.assignment.course.code}-assignment-{item.assignment_id}"
    name = re.sub(r"[^A-Za-z0-9-]+", "_", name)
    return item.storage_name, f"{name}-{item.id}.{item.format}"
