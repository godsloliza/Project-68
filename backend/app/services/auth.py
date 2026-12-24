from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_token, hash_password, verify_password
from app.models import User
from app.services import audit, rate_limit
from app.services.audit import Action


class BadCredentials(Exception):
    pass


class AccountDisabled(Exception):
    pass


class SamePassword(Exception):
    pass


def login(db: Session, email: str, password: str, ip: str) -> tuple[User, str]:
    email = email.strip().lower()
    limits = rate_limit.login_limits(email, ip)
    user = db.scalar(select(User).where(User.email == email))
    user_id = user.id if user else None
    try:
        rate_limit.attempt(limits)
    except rate_limit.TooManyAttempts as error:
        if error.first:
            audit.record(db, Action.LOGIN_BLOCKED, ip=ip, target_user_id=user_id)
            db.commit()
        raise

    if not verify_password(password, user.password_hash if user else None):
        # ไม่เก็บอีเมลที่พิมพ์ เพราะผู้ใช้อาจเผลอพิมพ์รหัสผ่านในช่องอีเมล
        audit.record(
            db, Action.LOGIN_FAILED, ip=ip, target_user_id=user_id,
            detail={"reason": "wrong_password" if user else "unknown_account"},
        )
        db.commit()
        raise BadCredentials
    assert user is not None
    rate_limit.succeeded(limits)
    if not user.is_active:
        audit.record(
            db, Action.LOGIN_FAILED, ip=ip, target_user_id=user.id,
            detail={"reason": "account_disabled"},
        )
        db.commit()
        raise AccountDisabled
    audit.record(db, Action.LOGIN_SUCCESS, ip=ip, actor_id=user.id)
    db.commit()
    return user, create_token(user.id, user.token_version)


def change_password(db: Session, user: User, current: str, new: str, ip: str) -> str:
    """คืน token ใหม่ให้หน้าจอนี้ ส่วน token อื่นทั้งหมดใช้ไม่ได้ทันที"""
    limits = rate_limit.password_limits(user.id)
    rate_limit.attempt(limits)
    if not verify_password(current, user.password_hash):
        audit.record(db, Action.PASSWORD_CHANGE_FAILED, ip=ip, actor_id=user.id)
        db.commit()
        raise BadCredentials
    rate_limit.succeeded(limits)
    if new == current:
        raise SamePassword
    user.password_hash = hash_password(new)
    user.must_change_password = False
    user.token_version = User.token_version + 1
    audit.record(db, Action.PASSWORD_CHANGED, ip=ip, actor_id=user.id)
    db.commit()
    return create_token(user.id, user.token_version)


def reset_password(db: Session, user: User, new: str) -> None:
    """ใช้จากคำสั่งในเครื่องเซิร์ฟเวอร์เท่านั้น ห้ามเปิดเป็น API เพราะไม่ถามรหัสเดิม"""
    user.password_hash = hash_password(new)
    user.must_change_password = False
    user.token_version = User.token_version + 1
    audit.record(
        db, Action.PASSWORD_RESET, ip=None, target_user_id=user.id,
        detail={"reason": "local_command"},
    )
    db.commit()
