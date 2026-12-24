from sqlalchemy import ForeignKey, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import User


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(255))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # เจ้าของวิชา
    is_closed: Mapped[bool] = mapped_column(default=False, server_default=false())

    teacher: Mapped[User] = relationship()


class Section(Base):
    """กลุ่มเรียนของวิชาในภาคเรียนหนึ่ง"""

    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("course_id", "term", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    term: Mapped[str] = mapped_column(String(20))
    join_code: Mapped[str | None] = mapped_column(String(16), unique=True)  # None = ปิดรหัส
    is_closed: Mapped[bool] = mapped_column(default=False, server_default=false())

    course: Mapped[Course] = relationship()
    teacher: Mapped[User] = relationship()


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("section_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
