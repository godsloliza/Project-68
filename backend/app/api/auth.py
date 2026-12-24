from fastapi import APIRouter, HTTPException, Response

from app.api.deps import SESSION_COOKIE, CurrentUser, Db, Ip, MaybeSession, SignedInUser
from app.core.config import settings
from app.core.security import revoke_token
from app.models import User
from app.schemas.report import AuthOptions
from app.schemas.user import LoginIn, PasswordIn, ProfileIn, RegisterIn, UserOut
from app.services import audit, system_settings
from app.services import auth as auth_service
from app.services import users as user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_minutes * 60,
        path="/api",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


@router.get("/options", response_model=AuthOptions)
def options(db: Db):
    """หน้าเข้าสู่ระบบใช้ก่อนมีบัญชี จึงไม่ต้องเข้าสู่ระบบ"""
    return {"allow_registration": system_settings.load(db).allow_registration}


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Db):
    if not system_settings.load(db).allow_registration:
        raise HTTPException(403, "ระบบปิดรับสมัครอยู่ กรุณาติดต่อผู้ดูแลระบบ")
    # สมัครเองได้เฉพาะ student ส่วน teacher และ admin ต้องให้ admin เปลี่ยนให้
    return user_service.create_user(db, data, role="student")


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Db, ip: Ip):
    try:
        user, token = auth_service.login(db, data.email, data.password, ip)
    except auth_service.BadCredentials:
        raise HTTPException(401, "อีเมลหรือรหัสผ่านไม่ถูกต้อง") from None
    except auth_service.AccountDisabled:
        raise HTTPException(403, "บัญชีนี้ถูกปิดใช้งาน กรุณาติดต่อผู้ดูแลระบบ") from None
    set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, session: MaybeSession, db: Db, ip: Ip) -> None:
    if session:
        revoke_token(session)
        if db.get(User, session.user_id):
            audit.record(db, audit.Action.LOGOUT, ip=ip, actor_id=session.user_id)
            db.commit()
    response.delete_cookie(
        SESSION_COOKIE, path="/api", httponly=True,
        secure=settings.cookie_secure, samesite="strict",
    )


@router.get("/me", response_model=UserOut)
def me(user: SignedInUser):
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(data: ProfileIn, user: CurrentUser, db: Db):
    user.full_name = data.full_name
    db.commit()
    return user


@router.post("/password", status_code=204)
def change_password(
    data: PasswordIn, response: Response, user: SignedInUser, db: Db, ip: Ip
) -> None:
    try:
        token = auth_service.change_password(
            db, user, data.current_password, data.new_password, ip
        )
    except auth_service.BadCredentials:
        raise HTTPException(400, "รหัสผ่านปัจจุบันไม่ถูกต้อง") from None
    except auth_service.SamePassword:
        raise HTTPException(400, "รหัสผ่านใหม่ต้องไม่ซ้ำกับรหัสปัจจุบัน") from None
    set_session_cookie(response, token)
