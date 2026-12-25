"""หน้าของนักศึกษาหนึ่งคน และรูปโปรไฟล์ของทุกสิทธิ์"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from app.api.deps import Admin, CurrentUser, Db, Ip, Paging, Teacher
from app.models import User
from app.schemas.common import Id, Page, Search
from app.schemas.student import StudentDetailOut, StudentRow
from app.schemas.user import UserOut
from app.services import avatars, rate_limit, students
from app.services.uploads import BadUpload

router = APIRouter(prefix="/api", tags=["people"])


@router.get("/students", response_model=Page[StudentRow])
def list_students(
    user: Teacher, db: Db, page: Paging, search: Search = "", sent: bool | None = None,
):
    items, total = students.listing(db, user, page, search=search, sent=sent)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/students/{student_id}", response_model=StudentDetailOut)
def student(student_id: Id, user: Teacher, db: Db):
    return students.detail(db, user, student_id)


async def image_body(request: Request, user: CurrentUser) -> bytes:
    """หยุดทันทีที่เกินขนาด"""
    rate_limit.attempt(rate_limit.avatar_limits(user.id))
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > avatars.MAX_BYTES:
            raise BadUpload(f"รูปใหญ่เกิน {avatars.MAX_BYTES // 1024 // 1024} MB", 413)
    return bytes(content)


@router.put("/auth/me/avatar", response_model=UserOut)
def set_avatar(content: Annotated[bytes, Depends(image_body)], user: CurrentUser, db: Db, ip: Ip):
    avatars.save(db, user, content, ip)
    return user


@router.delete("/auth/me/avatar", response_model=UserOut)
def remove_own_avatar(user: CurrentUser, db: Db, ip: Ip):
    avatars.remove(db, user, user, ip)
    return user


@router.delete("/users/{user_id}/avatar", response_model=UserOut)
def remove_avatar(user_id: Id, admin: Admin, db: Db, ip: Ip):
    """ผู้ดูแลระบบนำรูปที่ไม่เหมาะสมออกได้ แต่ตั้งรูปแทนคนอื่นไม่ได้"""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "ไม่พบผู้ใช้")
    avatars.remove(db, admin, user, ip)
    return user


@router.get("/users/{user_id}/avatar")
def avatar(user_id: Id, user: CurrentUser, db: Db) -> FileResponse:
    path, sha256 = avatars.find(db, user, user_id)
    if not path.is_file():
        raise HTTPException(404, "ไม่พบข้อมูล")
    # หน้าเว็บใส่เลขรุ่นในที่อยู่ รูปใหม่จึงไม่ค้างของเก่า
    return FileResponse(path, media_type="image/webp", headers={
        "Cache-Control": "private, max-age=3600", "ETag": f'"{sha256[:32]}"'})
