from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.api.deps import Admin, Db, Ip, Paging
from app.models import User
from app.schemas.common import MAX_ID, Id, Page, Search
from app.schemas.user import (
    ImportPreview,
    RoleIn,
    RoleName,
    StatusIn,
    TemporaryPasswordOut,
    UserCreate,
    UserEdit,
    UserOut,
)
from app.services import courses as course_service
from app.services import user_import
from app.services import users as user_service

router = APIRouter(prefix="/api/users", tags=["users"])

NO_STORE = {"Cache-Control": "no-store"}


@router.get("", response_model=Page[UserOut])
def list_users(
    _admin: Admin, db: Db, page: Paging, search: Search = "",
    role: RoleName | None = None, status: Literal["active", "disabled"] | None = None,
    sort: Literal["name", "student_code", "newest"] | None = None,
):
    active = None if status is None else status == "active"
    items, total = user_service.list_users(db, page, search, role, active, sort)
    return {"items": items, "total": total, **page.model_dump()}


@router.post("", response_model=TemporaryPasswordOut, status_code=201)
def create_user(data: UserCreate, admin: Admin, db: Db, ip: Ip, response: Response):
    user, password = user_service.create_with_temporary_password(db, admin, data, ip)
    response.headers.update(NO_STORE)
    return {"user": user, "temporary_password": password}


# ---------- นำเข้าจาก CSV ----------

async def csv_body(request: Request, _admin: Admin) -> bytes:
    """อ่านไฟล์ทีละส่วนและหยุดทันทีที่เกินขนาด ไม่รอรับทั้งไฟล์ก่อน"""
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > user_import.MAX_BYTES:
            raise HTTPException(413, f"ไฟล์ใหญ่เกิน {user_import.MAX_BYTES // 1024} KB")
    return bytes(content)


CsvBody = Annotated[bytes, Depends(csv_body)]


@router.get("/import/template")
def import_template(_admin: Admin):
    return _csv(user_import.template(), "students-template.csv")


@router.post("/import/preview", response_model=ImportPreview)
def preview_import(content: CsvBody, db: Db):
    return user_import.preview(db, content)


@router.post("/import")
def import_users(
    content: CsvBody, admin: Admin, db: Db, ip: Ip,
    section_id: Annotated[int | None, Query(ge=1, le=MAX_ID)] = None,
):
    section = course_service.lock_open_section(db, section_id) if section_id else None
    return _csv(user_import.run(db, admin, content, section, ip), "temporary-passwords.csv")


def _csv(content: bytes, filename: str) -> Response:
    disposition = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content, media_type="text/csv; charset=utf-8", headers=disposition | NO_STORE)


# ---------- บัญชีเดียว ----------

@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: Id, data: UserEdit, admin: Admin, db: Db, ip: Ip):
    return _found(user_service.update_user(db, admin, user_id, data, ip))


@router.patch("/{user_id}/role", response_model=UserOut)
def set_role(user_id: Id, data: RoleIn, admin: Admin, db: Db, ip: Ip):
    return _found(_keep_an_admin(
        lambda: user_service.set_role(db, admin, user_id, data.role, ip)))


@router.patch("/{user_id}/status", response_model=UserOut)
def set_status(user_id: Id, data: StatusIn, admin: Admin, db: Db, ip: Ip):
    return _found(_keep_an_admin(
        lambda: user_service.set_active(db, admin, user_id, data.is_active, ip)))


@router.post("/{user_id}/temporary-password", response_model=TemporaryPasswordOut)
def reset_password(user_id: Id, admin: Admin, db: Db, ip: Ip, response: Response):
    if user_id == admin.id:
        raise HTTPException(409, "เปลี่ยนรหัสผ่านของตัวเองได้ที่หน้าบัญชีของฉัน")
    result = user_service.reset_to_temporary_password(db, admin, user_id, ip)
    if result is None:
        raise HTTPException(404, "ไม่พบผู้ใช้")
    response.headers.update(NO_STORE)
    return {"user": result[0], "temporary_password": result[1]}


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: Id, admin: Admin, db: Db, ip: Ip) -> None:
    if user_id == admin.id:
        raise HTTPException(409, "ลบบัญชีของตัวเองไม่ได้")
    try:
        _found(_keep_an_admin(lambda: user_service.delete_user(db, admin, user_id, ip)))
    except user_service.HasHistory as error:
        raise HTTPException(
            409, f"ลบไม่ได้ เพราะบัญชีนี้มี{error} ที่ต้องเก็บไว้ ให้ปิดใช้งานแทน") from None


def _keep_an_admin(change: Callable[[], User | None]) -> User | None:
    try:
        return change()
    except user_service.LastAdmin:
        raise HTTPException(409, "ต้องมีผู้ดูแลระบบที่ใช้งานได้อย่างน้อยหนึ่งคน") from None


def _found(user: User | None) -> User:
    if user is None:
        raise HTTPException(404, "ไม่พบผู้ใช้")
    return user
