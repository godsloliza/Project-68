from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser, Db, Ip, Paging, Student, Teacher
from app.schemas.common import Id, Page, Search
from app.schemas.course import (
    ClosedIn,
    JoinIn,
    SectionIn,
    SectionOut,
    StudentIn,
    StudentOut,
)
from app.services import courses as service
from app.services import rate_limit

router = APIRouter(prefix="/api/sections", tags=["sections"])


@router.get("", response_model=Page[SectionOut])
def list_sections(user: CurrentUser, db: Db, page: Paging):
    items, total = service.list_sections(db, user, page)
    return {"items": items, "total": total, **page.model_dump()}


@router.post("/join", response_model=SectionOut, status_code=201)
def join_section(data: JoinIn, user: Student, db: Db, ip: Ip):
    limits = rate_limit.join_limits(user.id)
    rate_limit.attempt(limits)
    try:
        section = service.join_section(db, user, data.join_code, ip)
    except service.NotFound:
        raise HTTPException(404, "ไม่พบรหัสเข้าร่วมนี้ กรุณาตรวจสอบกับอาจารย์") from None
    rate_limit.succeeded(limits)
    return service.one_section_out(db, user, section)


@router.get("/{section_id}", response_model=SectionOut)
def get_section(section_id: Id, user: CurrentUser, db: Db):
    return service.one_section_out(db, user, service.get_section(db, user, section_id))


@router.patch("/{section_id}", response_model=SectionOut)
def update_section(section_id: Id, data: SectionIn, user: Teacher, db: Db, ip: Ip):
    section = service.get_section(db, user, section_id, manage=True)
    return service.one_section_out(
        db, user, service.update_section(db, user, section, data, ip))


@router.patch("/{section_id}/status", response_model=SectionOut)
def set_section_status(section_id: Id, data: ClosedIn, user: Teacher, db: Db, ip: Ip):
    section = service.get_section(db, user, section_id, manage=True)
    return service.one_section_out(
        db, user, service.set_section_closed(db, user, section, data.is_closed, ip))


@router.post("/{section_id}/join-code", response_model=SectionOut)
def regenerate_join_code(section_id: Id, user: Teacher, db: Db, ip: Ip):
    section = service.get_section(db, user, section_id, manage=True)
    return service.one_section_out(db, user, service.set_join_code(db, user, section, True, ip))


@router.delete("/{section_id}/join-code", response_model=SectionOut)
def disable_join_code(section_id: Id, user: Teacher, db: Db, ip: Ip):
    section = service.get_section(db, user, section_id, manage=True)
    return service.one_section_out(db, user, service.set_join_code(db, user, section, False, ip))


# ---------- นักศึกษาในกลุ่ม ----------

@router.get("/{section_id}/students", response_model=Page[StudentOut])
def list_students(section_id: Id, user: Teacher, db: Db, page: Paging, search: Search = ""):
    section = service.get_section(db, user, section_id, manage=True)
    items, total = service.list_students(db, section, page, search)
    return {"items": items, "total": total, **page.model_dump()}


@router.post("/{section_id}/students", response_model=StudentOut, status_code=201)
def add_student(section_id: Id, data: StudentIn, user: Teacher, db: Db, ip: Ip):
    section = service.get_section(db, user, section_id, manage=True)
    return service.add_student(db, user, section, data.student, ip)


@router.delete("/{section_id}/students/{student_id}", status_code=204)
def remove_student(section_id: Id, student_id: Id, user: Teacher, db: Db, ip: Ip) -> None:
    section = service.get_section(db, user, section_id, manage=True)
    service.remove_student(db, user, section, student_id, ip)
