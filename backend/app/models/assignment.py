from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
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
from app.models.course import Course, Section
from app.models.user import User

Time = DateTime(timezone=True)


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    allowed_languages: Mapped[str] = mapped_column(String(100))  # คั่นด้วย , เช่น python,cpp
    # draft / published / closed
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    max_score: Mapped[int] = mapped_column(default=100, server_default="100")
    # หักจากคะแนนที่ได้ เมื่อส่งหลัง due_at แต่ไม่เกิน late_until
    late_penalty_percent: Mapped[int] = mapped_column(default=0, server_default="0")
    max_attempts: Mapped[int | None]  # None = ไม่จำกัด
    time_limit_ms: Mapped[int] = mapped_column(default=1000)
    memory_limit_mb: Mapped[int] = mapped_column(default=256)
    # เพิ่มเมื่อแก้สิ่งที่มีผลต่อคะแนน ผลที่ตรวจด้วยเลขเก่าจึงแสดงว่าไม่ล่าสุด
    tests_version: Mapped[int] = mapped_column(default=1, server_default="1")
    # เกณฑ์แยกด้าน รูปแบบอยู่ใน app/schemas/rubric.py ว่างคือให้คะแนนจาก test case อย่างเดียว
    rubric: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    rubric_version: Mapped[int] = mapped_column(default=0, server_default="0")
    # forbidden / declare / allowed ว่างคือยังไม่ได้กำหนด มีผลต่อข้อความที่แสดง ไม่มีผลต่อคะแนน
    ai_policy: Mapped[str | None] = mapped_column(String(10))

    course: Mapped[Course] = relationship()


class Schedule(Base):
    """กำหนดเวลาของงานสำหรับกลุ่มเรียนหนึ่ง กลุ่มที่ไม่มีแถวนี้จะไม่เห็นงาน"""

    __tablename__ = "assignment_schedules"
    __table_args__ = (
        CheckConstraint("due_at > opens_at", name="assignment_schedules_due_check"),
        CheckConstraint("late_until > due_at", name="assignment_schedules_late_check"),
    )
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assignments.id"), primary_key=True, autoincrement=False
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id"), primary_key=True, autoincrement=False, index=True
    )
    opens_at: Mapped[datetime] = mapped_column(Time)
    due_at: Mapped[datetime | None] = mapped_column(Time)  # None = ไม่มีกำหนดส่ง
    late_until: Mapped[datetime | None] = mapped_column(Time)  # None = ไม่รับส่งช้า

    section: Mapped[Section] = relationship()


class TestCase(Base):
    __tablename__ = "test_cases"
    __test__ = False  # ไม่ใช่คลาสทดสอบของ pytest
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    position: Mapped[int] = mapped_column(default=0, server_default="0")
    input_data: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(default=False, server_default=false())
    weight: Mapped[int] = mapped_column(default=1, server_default="1")
    # trim / exact / numeric
    compare_mode: Mapped[str] = mapped_column(String(10), default="trim", server_default="trim")
    tolerance: Mapped[float | None]  # ใช้เมื่อ compare_mode เป็น numeric


class ReferenceFile(Base):
    """ไฟล์ของเฉลยอ้างอิง ใช้เทียบโครงสร้างเพื่อให้คะแนนบางส่วน นักศึกษาไม่เห็น"""

    __tablename__ = "reference_files"
    __table_args__ = (UniqueConstraint("assignment_id", "language", "solution", "path"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"))
    language: Mapped[str] = mapped_column(String(20))
    solution: Mapped[int]  # เฉลยที่เท่าไรของภาษานี้
    path: Mapped[str] = mapped_column(String(200))
    storage_name: Mapped[str] = mapped_column(String(32), unique=True)
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))


class RubricPreview(Base):
    """ผลของเกณฑ์ที่ยังไม่บันทึก คิดจากการส่งที่มีอยู่ ไม่แตะคะแนนจริง"""

    __tablename__ = "rubric_previews"
    __table_args__ = (
        Index("ix_rubric_previews_active", "id",
              postgresql_where=text("status IN ('queued', 'running')")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    rubric: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # queued / running / done / failed
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    # submission_id, score, breakdown
    results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(Time)


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "user_id", "attempt"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # กลุ่มที่เรียนอยู่ตอนส่ง ใช้ตัดสินว่าอาจารย์คนใดเปิดดูได้
    section_id: Mapped[int | None] = mapped_column(ForeignKey("sections.id"), index=True)
    attempt: Mapped[int]
    language: Mapped[str] = mapped_column(String(20))
    # queued จนกว่าจะตรวจเสร็จ แล้วเป็นผลตรวจ ดูรายการใน app/services/judging.py
    status: Mapped[str] = mapped_column(String(30), default="queued", server_default="queued")
    is_late: Mapped[bool] = mapped_column(default=False, server_default=false())
    late_penalty_percent: Mapped[int] = mapped_column(default=0, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())

    assignment: Mapped[Assignment] = relationship()
    user: Mapped[User] = relationship()
    section: Mapped[Section | None] = relationship()
    files: Mapped[list[SubmissionFile]] = relationship(order_by="SubmissionFile.path")
    job: Mapped[ExecutionJob | None] = relationship(back_populates="submission")
    grade: Mapped[Grade | None] = relationship()
    analysis: Mapped[CodeAnalysis | None] = relationship()


class SubmissionFile(Base):
    __tablename__ = "submission_files"
    __table_args__ = (UniqueConstraint("submission_id", "path"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"))
    path: Mapped[str] = mapped_column(String(200))  # ชื่อเดิม ใช้แสดงผลเท่านั้น
    storage_name: Mapped[str] = mapped_column(String(32), unique=True)  # ชื่อสุ่มบนดิสก์
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))


class CodeAnalysis(Base):
    """คำแนะนำคุณภาพโค้ดของการส่งที่คอมไพล์ผ่าน แยกจากการตรวจ จึงไม่มีผลต่อคะแนน"""

    __tablename__ = "code_analysis"
    __table_args__ = (
        Index("ix_code_analysis_active", "id",
              postgresql_where=text("status IN ('queued', 'running')")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), unique=True)
    # queued / running / done / failed
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    tool: Mapped[str] = mapped_column(String(40), default="", server_default="")
    version: Mapped[str] = mapped_column(String(40), default="", server_default="")
    # path, line, rule, message
    issues: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'"))
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(Time)


class TrialRun(Base):
    """ผู้สอนทดลองรันเฉลย ไม่ใช่การส่งของนักศึกษา"""

    __tablename__ = "trial_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    language: Mapped[str] = mapped_column(String(20))
    files: Mapped[list[dict[str, str]]] = mapped_column(JSONB)  # path, storage_name
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())

    job: Mapped[ExecutionJob] = relationship(
        back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)


class ExecutionJob(Base):
    """งานตรวจหนึ่งรายการ และผลครั้งล่าสุด Redis เก็บเพียงเลขงาน สถานะจริงอยู่ที่นี่"""

    __tablename__ = "execution_jobs"
    __table_args__ = (
        CheckConstraint("(submission_id IS NULL) <> (trial_id IS NULL)", name="one_source"),
        Index("ix_execution_jobs_active", "id",
              postgresql_where=text("status IN ('queued', 'compiling', 'running')")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int | None] = mapped_column(ForeignKey("submissions.id"), unique=True)
    trial_id: Mapped[int | None] = mapped_column(
        ForeignKey("trial_runs.id", ondelete="CASCADE"), unique=True)
    # queued / compiling / running / done / failed
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    created_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    # การจอง: ผู้ที่ถือ token ล่าสุดเท่านั้นที่บันทึกผลได้
    token: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[datetime | None] = mapped_column(Time)
    available_at: Mapped[datetime] = mapped_column(Time, server_default=func.now())
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    done_tests: Mapped[int] = mapped_column(default=0, server_default="0")
    total_tests: Mapped[int] = mapped_column(default=0, server_default="0")
    # ผลครั้งล่าสุดที่ตรวจเสร็จ
    verdict: Mapped[str | None] = mapped_column(String(30))
    tests_version: Mapped[int | None]
    compile_output: Mapped[str] = mapped_column(Text, default="", server_default="")
    finished_at: Mapped[datetime | None] = mapped_column(Time)

    submission: Mapped[Submission | None] = relationship(back_populates="job")
    trial: Mapped[TrialRun | None] = relationship(back_populates="job")
    results: Mapped[list[TestResult]] = relationship(
        order_by="TestResult.position", cascade="all, delete-orphan", passive_deletes=True)


class TestResult(Base):
    """ผลของ test case หนึ่งชุด เก็บข้อมูลตอนตรวจไว้ด้วย เพราะ test case แก้ภายหลังได้"""

    __tablename__ = "test_results"
    __test__ = False
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("execution_jobs.id", ondelete="CASCADE"), index=True)
    test_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_cases.id", ondelete="SET NULL"), index=True)
    position: Mapped[int]
    is_hidden: Mapped[bool]
    weight: Mapped[int]
    verdict: Mapped[str] = mapped_column(String(30))
    time_ms: Mapped[int | None]
    memory_kb: Mapped[int | None]
    input_data: Mapped[str] = mapped_column(Text)  # ตัดให้สั้นสำหรับแสดงผล
    expected_output: Mapped[str] = mapped_column(Text)
    output: Mapped[str] = mapped_column(Text)
    error_output: Mapped[str] = mapped_column(Text)

    test_case: Mapped[TestCase | None] = relationship()


class Grade(Base):
    __tablename__ = "grades"
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id"), primary_key=True, autoincrement=False)
    auto_score: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    # ที่มาของ auto_score เมื่องานใช้เกณฑ์แยกด้าน ดู app/services/grading.py
    breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # คะแนนที่ผู้สอนกำหนด การตรวจซ้ำไม่แตะค่านี้
    override_score: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    override_reason: Mapped[str] = mapped_column(Text, default="", server_default="")
    feedback: Mapped[str] = mapped_column(Text, default="", server_default="")
    graded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    graded_at: Mapped[datetime | None] = mapped_column(Time)

    @property
    def score(self) -> Decimal | None:
        return self.auto_score if self.override_score is None else self.override_score
