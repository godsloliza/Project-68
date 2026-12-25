from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.core.database import Base
from app.models.user import User


class Avatar(Base):
    """รูปโปรไฟล์ที่เข้ารหัสใหม่แล้ว คนละหนึ่งรูป"""

    __tablename__ = "avatars"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    storage_name: Mapped[str] = mapped_column(String(32), unique=True)
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


# เลขรุ่นของรูป ว่างเมื่อไม่มีรูป หน้าเว็บใช้รู้ว่ารูปเปลี่ยนแล้ว อ่านพร้อมผู้ใช้จึงไม่ต้องถามทีละคน
User.avatar = column_property(
    select(func.substr(Avatar.sha256, 1, 12)).where(Avatar.user_id == User.id)
    .correlate_except(Avatar).scalar_subquery())
