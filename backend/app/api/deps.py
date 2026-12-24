from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import SessionToken, read_token
from app.models import User
from app.schemas.common import PageParams, page_params

SESSION_COOKIE = "oj_session"

Db = Annotated[Session, Depends(get_db)]
Paging = Annotated[PageParams, Depends(page_params)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


Ip = Annotated[str, Depends(client_ip)]


def current_session(
    oj_session: Annotated[str | None, Cookie(include_in_schema=False)] = None,
) -> SessionToken | None:
    return read_token(oj_session) if oj_session else None


MaybeSession = Annotated[SessionToken | None, Depends(current_session)]


def signed_in_user(session: MaybeSession, db: Db) -> User:
    """อ่านสถานะ role และเวอร์ชันจากฐานข้อมูลทุกครั้ง การเปลี่ยนแปลงจึงมีผลทันที"""
    user = db.get(User, session.user_id) if session else None
    if (
        session is None
        or user is None
        or not user.is_active
        or user.token_version != session.version
    ):
        raise HTTPException(401, "กรุณาเข้าสู่ระบบ")
    return user


# ใช้เฉพาะหน้าบัญชีของตัวเอง ส่วนอื่นใช้ CurrentUser
SignedInUser = Annotated[User, Depends(signed_in_user)]


def current_user(user: SignedInUser) -> User:
    if user.must_change_password:
        raise HTTPException(403, "กรุณาตั้งรหัสผ่านใหม่ก่อนใช้งาน")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(*roles: str) -> Callable[[User], User]:
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(403, "ไม่มีสิทธิ์ใช้งานส่วนนี้")
        return user

    return check


Admin = Annotated[User, Depends(require_role("admin"))]
Teacher = Annotated[User, Depends(require_role("teacher", "admin"))]
Student = Annotated[User, Depends(require_role("student"))]
