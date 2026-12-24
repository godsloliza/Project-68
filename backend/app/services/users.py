from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Role, User
from app.schemas.common import PageParams
from app.schemas.user import RegisterIn, RoleName
from app.services import audit
from app.services.pagination import paginate

_ADMIN_LOCK = 7201  # เลขประจำ advisory lock ของการเปลี่ยนสถานะ admin


class EmailTaken(Exception):
    pass


class LastAdmin(Exception):
    pass


def get_role(db: Session, name: RoleName) -> Role:
    return db.scalars(select(Role).where(Role.name == name)).one()


def create_user(db: Session, data: RegisterIn, role: RoleName) -> User:
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role_ref=get_role(db, role),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise EmailTaken from error
    db.refresh(user)
    return user


def list_users(db: Session, page: PageParams) -> tuple[list[User], int]:
    return paginate(db, select(User).order_by(User.id), page)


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
