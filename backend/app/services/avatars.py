"""รูปโปรไฟล์

รูปที่รับมาไม่เคยถูกเก็บหรือส่งต่อ เก็บเฉพาะรูปที่ถอดรหัสแล้ววาดใหม่ จึงไม่มีข้อมูลแฝงเช่นพิกัด GPS
"""
import hashlib
import io
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.models import Avatar, Course, Enrollment, Section, Submission, User
from app.services import audit, storage
from app.services.audit import Action
from app.services.courses import NotFound, visible_courses, visible_section_ids
from app.services.uploads import BadUpload

MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 6000
MAX_PIXELS = 24_000_000
MIN_SIDE = 32
SIDE = 512
FORMATS = ("JPEG", "PNG", "WEBP")
UNREADABLE = "อ่านรูปนี้ไม่ได้ ใช้รูป JPEG, PNG หรือ WebP"


def clean(content: bytes) -> bytes:
    """ตรวจด้วยการถอดรหัสจริง ไม่เชื่อชื่อไฟล์หรือ Content-Type"""
    if len(content) > MAX_BYTES:
        raise BadUpload(f"รูปใหญ่เกิน {MAX_BYTES // 1024 // 1024} MB", 413)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content), formats=FORMATS) as image:
                width, height = image.size  # อ่านจากหัวไฟล์ ยังไม่ได้ถอดรหัส
                if min(width, height) < MIN_SIDE:
                    raise BadUpload(f"รูปเล็กเกินไป ต้องกว้างและสูงอย่างน้อย {MIN_SIDE} พิกเซล")
                if max(width, height) > MAX_SIDE or width * height > MAX_PIXELS:
                    raise BadUpload("รูปมีความละเอียดสูงเกินไป ลองย่อรูปก่อน")
                image.draft("RGB", (SIDE * 2, SIDE * 2))  # JPEG ใหญ่ถอดแบบย่อ
                image.load()
                turned = ImageOps.exif_transpose(image).convert("RGBA")
    except BadUpload:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning,
            OSError, SyntaxError, ValueError, EOFError, MemoryError):
        raise BadUpload(UNREADABLE) from None
    square = ImageOps.fit(turned, (SIDE, SIDE), Image.Resampling.LANCZOS)
    flat = Image.new("RGB", square.size, "white")
    flat.paste(square, mask=square.getchannel("A"))
    out = io.BytesIO()
    flat.save(out, "WEBP", quality=86, method=4)
    return out.getvalue()


def save(db: Session, user: User, content: bytes, ip: str) -> None:
    image = clean(content)
    name = storage.save(image)
    try:
        db.execute(select(User.id).where(User.id == user.id).with_for_update())
        old = db.scalar(select(Avatar).where(Avatar.user_id == user.id))
        unused = [old.storage_name] if old else []
        item = old or Avatar(user_id=user.id)
        item.storage_name, item.size = name, len(image)
        item.sha256 = hashlib.sha256(image).hexdigest()
        db.add(item)
        audit.record(db, Action.AVATAR_UPDATED, ip=ip, actor_id=user.id)
        db.commit()
    except BaseException:
        db.rollback()
        storage.discard([name])
        raise
    storage.discard(unused)
    db.refresh(user)


def remove(db: Session, actor: User, user: User, ip: str) -> None:
    item = db.scalar(select(Avatar).where(Avatar.user_id == user.id).with_for_update())
    if item is None:
        return
    name = item.storage_name
    db.delete(item)
    audit.record(db, Action.AVATAR_REMOVED, ip=ip, actor_id=actor.id,
                 target_user_id=None if actor.id == user.id else user.id)
    db.commit()
    storage.discard([name])
    db.refresh(user)


def _may_see(db: Session, viewer: User, user: User) -> bool:
    """เห็นรูปได้เท่าที่เห็นชื่อ นักศึกษาไม่เห็นรูปของเพื่อนร่วมชั้น"""
    if viewer.role == "admin" or viewer.id == user.id:
        return True
    teaches = db.scalar(select(or_(
        exists().where(Course.teacher_id == user.id, Course.id.in_(
            visible_courses(viewer).order_by(None).with_only_columns(Course.id))),
        exists().where(Section.teacher_id == user.id, Section.course_id.in_(
            visible_courses(viewer).order_by(None).with_only_columns(Course.id))))))
    return bool(teaches) or viewer.role == "teacher" and is_my_student(db, viewer, user.id)


def is_my_student(db: Session, teacher: User, student_id: int) -> bool:
    """อยู่ในกลุ่มที่สอน หรือเคยส่งงานในกลุ่มที่สอน"""
    mine = visible_section_ids(teacher)
    return bool(db.scalar(select(or_(
        exists().where(Enrollment.user_id == student_id, Enrollment.section_id.in_(mine)),
        exists().where(Submission.user_id == student_id, Submission.section_id.in_(mine))))))


def find(db: Session, viewer: User, user_id: int) -> tuple[Path, str]:
    """ไม่มีรูปกับไม่มีสิทธิ์ตอบเหมือนกัน"""
    user = db.get(User, user_id)
    item = user and db.scalar(select(Avatar).where(Avatar.user_id == user_id))
    if item is None or not _may_see(db, viewer, user):
        raise NotFound
    return storage.path(item.storage_name), item.sha256
