from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.assignment import Submission, Time
from app.models.user import User


class AiCheck(Base):
    """ค่าประมาณว่าโค้ดคล้ายที่ AI เขียนแค่ไหน ให้ผู้สอนพิจารณา ไม่ใช่หลักฐานและไม่มีผลต่อคะแนน"""

    __tablename__ = "ai_checks"
    __table_args__ = (
        Index("ix_ai_checks_active", "id",
              postgresql_where=text("status IN ('queued', 'running')")),
        CheckConstraint("percent BETWEEN 0 AND 100", name="ai_checks_percent_check"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), unique=True)
    # queued / running / done / failed
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    model_version: Mapped[str] = mapped_column(String(40), default="", server_default="")
    # ok / short / language / unparsable เฉพาะ ok เท่านั้นที่มีตัวเลขและระดับ
    outcome: Mapped[str | None] = mapped_column(String(20))
    percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    level: Mapped[str | None] = mapped_column(String(10))  # high / some / low
    reasons: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    # ข้อเท็จจริงที่แยกจากตัวเลข: ข้อความที่หลงเหลือ และลักษณะการเขียนที่ใช้เทียบกับงานก่อน ๆ
    traces: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    features: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    review: Mapped[str] = mapped_column(  # new / cleared / talk
        String(20), default="new", server_default="new")
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(Time)

    submission: Mapped[Submission] = relationship()
    reviewer: Mapped[User | None] = relationship()
