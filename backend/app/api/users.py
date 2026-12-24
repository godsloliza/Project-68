from fastapi import APIRouter, HTTPException

from app.api.deps import Admin, Db, Ip, Paging
from app.models import User
from app.schemas.common import Page
from app.schemas.user import RoleIn, StatusIn, UserOut
from app.services import users as user_service

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=Page[UserOut])
def list_users(_admin: Admin, db: Db, page: Paging):
    items, total = user_service.list_users(db, page)
    return {"items": items, "total": total, **page.model_dump()}


@router.patch("/{user_id}/role", response_model=UserOut)
def set_role(user_id: int, data: RoleIn, admin: Admin, db: Db, ip: Ip):
    try:
        return _found(user_service.set_role(db, admin, user_id, data.role, ip))
    except user_service.LastAdmin:
        raise HTTPException(409, "ต้องมีผู้ดูแลระบบที่ใช้งานได้อย่างน้อยหนึ่งคน") from None


@router.patch("/{user_id}/status", response_model=UserOut)
def set_status(user_id: int, data: StatusIn, admin: Admin, db: Db, ip: Ip):
    try:
        return _found(user_service.set_active(db, admin, user_id, data.is_active, ip))
    except user_service.LastAdmin:
        raise HTTPException(409, "ต้องมีผู้ดูแลระบบที่ใช้งานได้อย่างน้อยหนึ่งคน") from None


def _found(user: User | None) -> User:
    if user is None:
        raise HTTPException(404, "ไม่พบผู้ใช้")
    return user
