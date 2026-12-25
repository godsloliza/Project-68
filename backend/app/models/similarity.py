from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.assignment import Assignment, Submission, Time
from app.models.user import User


class BaseFile(Base):
    """โค้ดตั้งต้นที่ผู้สอนแจกให้ทุกคน ไม่นับเป็นส่วนที่คล้ายกัน"""

    __tablename__ = "base_files"
    __table_args__ = (UniqueConstraint("assignment_id", "language", "path"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"))
    language: Mapped[str] = mapped_column(String(20))
    path: Mapped[str] = mapped_column(String(200))
    storage_name: Mapped[str] = mapped_column(String(32), unique=True)
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))


class SimilarityRun(Base):
    """การวิเคราะห์หนึ่งครั้งของงานหนึ่งในภาษาหนึ่ง ครั้งก่อน ๆ เก็บไว้ทั้งหมด"""

    __tablename__ = "similarity_runs"
    __table_args__ = (
        Index("uq_similarity_runs_active", "assignment_id", "language", unique=True,
              postgresql_where=text("status IN ('queued', 'running')")),
        Index("uq_similarity_runs_auto", "assignment_id", "language", unique=True,
              postgresql_where=text("created_by IS NULL")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    language: Mapped[str] = mapped_column(String(20))
    # queued / running / done / failed
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # None = อัตโนมัติ
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(Time)
    finished_at: Mapped[datetime | None] = mapped_column(Time)
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(String(20))  # base_code / timeout / system
    tool_version: Mapped[str] = mapped_column(String(40), default="", server_default="")
    min_tokens: Mapped[int] = mapped_column(default=0, server_default="0")
    base_sha: Mapped[str | None] = mapped_column(String(64))
    structure_version: Mapped[str] = mapped_column(  # ว่างเมื่อไม่ได้เทียบโครงสร้าง
        String(40), default="", server_default="")
    min_nodes: Mapped[int] = mapped_column(default=0, server_default="0")
    levels_version: Mapped[int] = mapped_column(default=0, server_default="0")  # 0 = ไม่มีระดับ
    # submission_id, state (ok / partial / short / unparsable / too_large), tokens,
    # structure (ok / partial / unparsable หรือว่างเมื่อไม่ได้เทียบ)
    members: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    # average, members (เลขการส่ง)
    clusters: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))

    assignment: Mapped[Assignment] = relationship()
    creator: Mapped[User | None] = relationship()


class SimilarityResult(Base):
    """คู่การส่งหนึ่งคู่ เป็นข้อมูลให้ผู้สอนพิจารณา ไม่มีผลต่อคะแนน"""

    __tablename__ = "similarity_results"
    __table_args__ = (
        UniqueConstraint("run_id", "first_id", "second_id"),
        CheckConstraint("first_id < second_id", name="similarity_results_order_check"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("similarity_runs.id", ondelete="CASCADE"))
    first_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), index=True)
    second_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), index=True)
    # ร้อยละ ว่างเมื่อ JPlag เทียบคู่นี้ไม่ได้
    average: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    maximum: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # ร้อยละของโครงสร้าง (AST) ที่ตรงกัน แยกจาก JPlag เสมอ
    structure: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    structure_partial: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_identical: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_short: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_partial: Mapped[bool] = mapped_column(default=False, server_default=false())
    # check / some / basic / none ว่างในผลที่วิเคราะห์ก่อนมีระดับ
    level: Mapped[str | None] = mapped_column(String(10))
    signals: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # เหตุผลของระดับ
    review: Mapped[str] = mapped_column(  # new / cleared / suspected
        String(20), default="new", server_default="new")
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(Time)

    run: Mapped[SimilarityRun] = relationship()
    first: Mapped[Submission] = relationship(foreign_keys=first_id)
    second: Mapped[Submission] = relationship(foreign_keys=second_id)
    reviewer: Mapped[User | None] = relationship()
    details: Mapped[list[SimilarityDetail]] = relationship(
        order_by="SimilarityDetail.id", passive_deletes=True)


class SimilarityDetail(Base):
    """ช่วงบรรทัดที่ตรงกันหนึ่งช่วง"""

    __tablename__ = "similarity_details"
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("similarity_results.id", ondelete="CASCADE"), index=True)
    first_file_id: Mapped[int] = mapped_column(ForeignKey("submission_files.id"))
    first_start: Mapped[int]
    first_end: Mapped[int]
    second_file_id: Mapped[int] = mapped_column(ForeignKey("submission_files.id"))
    second_start: Mapped[int]
    second_end: Mapped[int]
    tokens: Mapped[int]
