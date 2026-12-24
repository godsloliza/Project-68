from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, false, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# user_id เป็น primary key: ผู้ใช้หนึ่งคนมีหนึ่ง role
user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id"), nullable=False, index=True),
)


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20), unique=True)  # student / teacher / admin


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    student_code: Mapped[str | None] = mapped_column(String(20), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    # จริงเมื่อใช้รหัสผ่านชั่วคราว ผู้ใช้ต้องตั้งรหัสเองก่อนใช้ส่วนอื่น
    must_change_password: Mapped[bool] = mapped_column(default=False, server_default=false())
    # เพิ่มค่าเมื่อเปลี่ยนรหัสผ่าน role หรือปิดบัญชี token เดิมทั้งหมดจะใช้ไม่ได้ทันที
    token_version: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    role_ref: Mapped[Role] = relationship(secondary=user_roles, lazy="joined")

    @property
    def role(self) -> str:
        return self.role_ref.name
