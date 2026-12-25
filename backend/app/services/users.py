from sqlalchemy import ColumnElement, delete, func, or_, select, text, true, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.security import hash_password, temporary_password
from app.models import AuditLog, Avatar, Notification, Role, User
from app.schemas.common import PageParams
from app.schemas.user import RegisterIn, RoleName, UserCreate, UserEdit
from app.services import audit, rate_limit, storage
from app.services.pagination import paginate

_ADMIN_LOCK = 7201  # เลขประจำ advisory lock ของการเปลี่ยนสถานะ admin


class EmailTaken(Exception):
    pass


class StudentCodeTaken(Exception):
    pass


class LastAdmin(Exception):
    pass


class HasHistory(Exception):
    """ข้อความบอกว่ามีประวัติอะไรที่ต้องเก็บไว้"""


# ตารางที่ไม่มีในรายการนี้ก็กันการลบด้วยเช่นกัน เพียงแต่บอกเหตุผลแบบกว้าง ๆ
HISTORY = {
    "submissions": "การส่งงาน", "grades": "การให้คะแนน", "enrollments": "กลุ่มเรียนที่ลงทะเบียน",
    "courses": "วิชาที่รับผิดชอบ", "sections": "กลุ่มเรียนที่สอน",
    "audit_logs": "ประวัติการใช้งาน",
}


def get_role(db: Session, name: RoleName) -> Role:
    return db.scalars(select(Role).where(Role.name == name)).one()


def create_user(db: Session, data: RegisterIn, role: RoleName) -> User:
    """สร้างบัญชีที่ผู้ใช้ตั้งรหัสผ่านเอง"""
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role_ref=get_role(db, role),
    )
    db.add(user)
    _commit(db)
    return user


def create_with_temporary_password(
    db: Session, admin: User, data: UserCreate, ip: str
) -> tuple[User, str]:
    password = temporary_password()
    user = User(
        email=data.email,
        full_name=data.full_name,
        student_code=data.student_code,
        password_hash=hash_password(password),
        must_change_password=True,
        role_ref=get_role(db, data.role),
    )
    db.add(user)
    _flush(db)
    audit.record(
        db, audit.Action.USER_CREATED, ip=ip, actor_id=admin.id, target_user_id=user.id,
        detail={"role": data.role},
    )
    db.commit()
    return user, password


def update_user(db: Session, admin: User, user_id: int, data: UserEdit, ip: str) -> User | None:
    user = db.get(User, user_id)
    if user is None:
        return None
    changed = [key for key, value in data.model_dump().items() if getattr(user, key) != value]
    if changed:
        for key in changed:
            setattr(user, key, getattr(data, key))
        audit.record(
            db, audit.Action.USER_UPDATED, ip=ip, actor_id=admin.id, target_user_id=user.id,
            detail={"fields": changed},
        )
        _commit(db)
    return user


def reset_to_temporary_password(
    db: Session, admin: User, user_id: int, ip: str
) -> tuple[User, str] | None:
    user = db.get(User, user_id)
    if user is None:
        return None
    password = temporary_password()
    user.password_hash = hash_password(password)
    user.must_change_password = True
    user.token_version = User.token_version + 1
    audit.record(
        db, audit.Action.PASSWORD_RESET, ip=ip, actor_id=admin.id, target_user_id=user.id,
        detail={"reason": "admin"},
    )
    db.commit()
    rate_limit.clear_account(user.email, user.id)
    return user, password


def list_users(
    db: Session, page: PageParams, search: str, role: RoleName | None, active: bool | None,
    sort: str | None = None,
) -> tuple[list[User], int]:
    order = {
        "name": User.full_name.asc(),
        "student_code": User.student_code.asc().nulls_last(),
        "newest": User.created_at.desc(),
    }.get(sort or "")
    stmt = select(User).order_by(*([order] if order is not None else []), User.id)
    if role:
        stmt = stmt.join(User.role_ref).where(Role.name == role)
    if active is not None:
        stmt = stmt.where(User.is_active.is_(active))
    return paginate(db, stmt.where(matches(search)), page)


def matches(search: str) -> ColumnElement[bool]:
    """ค้นจากชื่อ อีเมล หรือรหัสนักศึกษา โดยถือว่า % และ _ เป็นตัวอักษรธรรมดา"""
    word = search.strip()
    if not word:
        return true()
    return or_(*(
        column.icontains(word, autoescape=True)
        for column in (User.full_name, User.email, User.student_code)
    ))


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise taken_error(error) from error


def _commit(db: Session) -> None:
    _flush(db)
    db.commit()


def taken_error(error: IntegrityError) -> Exception:
    name = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    if name == "users_email_key":
        return EmailTaken()
    if name == "users_student_code_key":
        return StudentCodeTaken()
    return error


def set_role(db: Session, admin: User, user_id: int, role: RoleName, ip: str) -> User | None:
    user = _lock_and_get(db, user_id)
    if user is None or user.role == role:
        return user
    if user.role == "admin":
        _require_another_admin(db, user)
    audit.record(
        db, audit.Action.ROLE_CHANGED, ip=ip, actor_id=admin.id, target_user_id=user.id,
        detail={"from": user.role, "to": role},
    )
    user.role_ref = get_role(db, role)
    user.token_version += 1
    db.commit()
    return user


def set_active(db: Session, admin: User, user_id: int, active: bool, ip: str) -> User | None:
    user = _lock_and_get(db, user_id)
    if user is None or user.is_active == active:
        return user
    if user.role == "admin" and not active:
        _require_another_admin(db, user)
    audit.record(
        db, audit.Action.STATUS_CHANGED, ip=ip, actor_id=admin.id, target_user_id=user.id,
        detail={"is_active": active},
    )
    user.is_active = active
    user.token_version += 1
    db.commit()
    return user


def delete_user(db: Session, admin: User, user_id: int, ip: str) -> User | None:
    """ลบถาวรเฉพาะบัญชีที่ยังไม่มีประวัติ เช่นบัญชีที่สร้างผิดและไม่เคยเข้าใช้

    บันทึกที่ผู้อื่นทำกับบัญชีนี้ยังอยู่ครบ โดยเก็บเลขและชื่อไว้ในรายละเอียดแทนการอ้างถึงบัญชี
    """
    user = _lock_and_get(db, user_id)
    if user is None:
        return None
    if user.role == "admin":
        _require_another_admin(db, user)
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    # ไม่ให้มีรายการใหม่อ้างถึงบัญชีนี้ระหว่างลบ
    if kept := _history(db, user_id):
        raise HasHistory(", ".join(kept))
    gone = {"deleted_user": {"id": user.id, "name": user.full_name}}
    db.execute(update(AuditLog).where(AuditLog.target_user_id == user_id).values(
        target_user_id=None, detail=AuditLog.detail.concat(gone))
        .execution_options(synchronize_session=False))
    audit.record(db, audit.Action.USER_DELETED, ip=ip, actor_id=admin.id,
                 detail={"role": user.role} | gone)
    db.execute(delete(Notification).where(Notification.user_id == user_id))
    images = db.scalars(delete(Avatar).where(Avatar.user_id == user_id)
                        .returning(Avatar.storage_name)).all()
    try:
        db.execute(delete(User).where(User.id == user_id)
                   .execution_options(synchronize_session=False))
        email = user.email
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HasHistory("ข้อมูลอื่นในระบบ") from error
    rate_limit.clear_account(email, user_id)
    storage.discard(list(images))
    return user


def _history(db: Session, user_id: int) -> list[str]:
    """ทุกคอลัมน์ที่อ้างถึงบัญชี ยกเว้นสิทธิ์และการแจ้งเตือนของตัวเอง กับบันทึกที่ผู้อื่นทำ"""
    found = []
    for table in Base.metadata.sorted_tables:
        if table.name in ("user_roles", "notifications", "avatars"):
            continue
        for column in table.columns:
            if column.name == "target_user_id" or not any(
                    key.column.table.name == "users" for key in column.foreign_keys):
                continue
            if db.scalar(select(column).where(column == user_id).limit(1)):
                found.append(HISTORY.get(table.name, "ข้อมูลอื่นในระบบ"))
    return list(dict.fromkeys(found))


def _lock_and_get(db: Session, user_id: int) -> User | None:
    # ให้การเปลี่ยน role และสถานะทำทีละรายการ admin สองคนจึงถอดกันเองพร้อมกันไม่ได้
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _ADMIN_LOCK})
    return db.get(User, user_id, populate_existing=True)


def _require_another_admin(db: Session, user: User) -> None:
    others = db.scalar(
        select(func.count())
        .select_from(User)
        .join(User.role_ref)
        .where(Role.name == "admin", User.is_active, User.id != user.id)
    )
    if not others:
        raise LastAdmin
