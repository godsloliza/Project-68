from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.assignment import Assignment, Time
from app.models.course import Section
from app.models.user import User


class ReportExport(Base):
    """ไฟล์รายงานหนึ่งไฟล์ worker เป็นผู้สร้าง งานว่างคือผลการเรียนของผู้ขอเอง"""

    __tablename__ = "report_exports"
    __table_args__ = (
        Index("ix_report_exports_active", "id",
              postgresql_where=text("status IN ('queued', 'running')")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    format: Mapped[str] = mapped_column(String(10))  # xlsx / pdf
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("assignments.id"))
    section_id: Mapped[int | None] = mapped_column(ForeignKey("sections.id"))
    # กลุ่มที่อยู่ในไฟล์จริง ผู้ดาวน์โหลดต้องยังดูแลครบทุกกลุ่ม
    section_ids: Mapped[list[int]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    # queued / running / done / failed / expired
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(Time)
    expires_at: Mapped[datetime | None] = mapped_column(Time)
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    storage_name: Mapped[str | None] = mapped_column(String(32), unique=True)
    size: Mapped[int | None]

    user: Mapped[User] = relationship()
    assignment: Mapped[Assignment | None] = relationship()
    section: Mapped[Section | None] = relationship()


class Notification(Base):
    """เรื่องเดียวกันมีรายการเดียวต่อคน เมื่อเกิดซ้ำรายการเดิมจะกลับมาเป็นยังไม่อ่าน"""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "kind", "target_id"),
        Index("ix_notifications_user_id_created_at", "user_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # result / grade (เลขการส่ง), assignment / deadline (เลขงาน), similarity (เลขการวิเคราะห์)
    kind: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[int]
    data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(Time)


class SystemSetting(Base):
    """เฉพาะค่าที่ผู้ดูแลระบบเปลี่ยนจากค่าเริ่มต้น"""

    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(
        Time, server_default=func.now(), onupdate=func.now())
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
