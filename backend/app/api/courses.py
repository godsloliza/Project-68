from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, Ip, Paging, Teacher
from app.models import Assignment, TestCase
from app.schemas.common import Id, Page, Search
from app.schemas.course import (
    AssignmentIn,
    AssignmentOut,
    ClosedIn,
    CourseIn,
    CourseOut,
    SectionIn,
    SectionOut,
    TestCaseIn,
    TestCaseOut,
)
from app.services import courses as service
from app.services.pagination import paginate

router = APIRouter(prefix="/api", tags=["courses"])


# ---------- รายวิชา ----------

@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(data: CourseIn, user: Teacher, db: Db, ip: Ip):
    return service.course_out(user, service.create_course(db, user, data, ip))


@router.get("/courses", response_model=Page[CourseOut])
def list_courses(user: CurrentUser, db: Db, page: Paging, search: Search = ""):
    items, total = service.list_courses(db, user, page, search)
    return {
        "items": [service.course_out(user, course) for course in items],
        "total": total, **page.model_dump(),
    }


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: Id, user: CurrentUser, db: Db):
    return service.course_out(user, service.get_course(db, user, course_id))


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: Id, data: CourseIn, user: Teacher, db: Db, ip: Ip):
    course = service.get_course(db, user, course_id, manage=True)
    return service.course_out(user, service.update_course(db, user, course, data, ip))


@router.patch("/courses/{course_id}/status", response_model=CourseOut)
def set_course_status(course_id: Id, data: ClosedIn, user: Teacher, db: Db, ip: Ip):
    course = service.get_course(db, user, course_id, manage=True)
    return service.course_out(user, service.set_course_closed(db, user, course, data.is_closed, ip))


@router.get("/courses/{course_id}/sections", response_model=Page[SectionOut])
def list_sections(course_id: Id, user: CurrentUser, db: Db, page: Paging):
    course = service.get_course(db, user, course_id)
    items, total = service.list_sections(db, user, page, course)
    return {"items": items, "total": total, **page.model_dump()}


@router.post("/courses/{course_id}/sections", response_model=SectionOut, status_code=201)
def create_section(course_id: Id, data: SectionIn, user: Teacher, db: Db, ip: Ip):
    course = service.get_course(db, user, course_id, manage=True)
    section = service.create_section(db, user, course, data, ip)
    return service.one_section_out(db, user, section)


# ---------- งาน ----------

@router.post("/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(course_id: Id, data: AssignmentIn, user: Teacher, db: Db):
    course = service.get_course(db, user, course_id, manage=True)
    return service.create_assignment(db, course, data)


@router.get("/courses/{course_id}/assignments", response_model=Page[AssignmentOut])
def list_assignments(course_id: Id, user: CurrentUser, db: Db, page: Paging):
    course = service.get_course(db, user, course_id)
    stmt = select(Assignment).where(Assignment.course_id == course.id).order_by(Assignment.id)
    items, total = paginate(db, stmt, page)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: Id, user: CurrentUser, db: Db):
    return service.get_assignment(db, user, assignment_id)[0]


# ---------- test case ----------

@router.post(
    "/assignments/{assignment_id}/test-cases", response_model=TestCaseOut, status_code=201
)
def create_test_case(assignment_id: Id, data: TestCaseIn, user: Teacher, db: Db):
    assignment, _ = service.get_assignment(db, user, assignment_id, manage=True)
    return service.create_test_case(db, assignment, data)


@router.get("/assignments/{assignment_id}/test-cases", response_model=Page[TestCaseOut])
def list_test_cases(assignment_id: Id, user: CurrentUser, db: Db, page: Paging):
    assignment, course = service.get_assignment(db, user, assignment_id)
    stmt = select(TestCase).where(TestCase.assignment_id == assignment.id).order_by(TestCase.id)
    items, total = paginate(db, stmt, page)
    reveal = service.can_edit_course(user, course)
    return {
        "items": [service.test_case_out(case, reveal=reveal) for case in items],
        "total": total, **page.model_dump(),
    }
