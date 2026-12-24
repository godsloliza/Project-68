from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, Paging, Student, Teacher
from app.models import Assignment, TestCase
from app.schemas.common import Page
from app.schemas.course import (
    AssignmentIn,
    AssignmentOut,
    CourseIn,
    CourseOut,
    JoinIn,
    TestCaseIn,
    TestCaseOut,
)
from app.services import courses as service
from app.services import rate_limit
from app.services.pagination import paginate

router = APIRouter(prefix="/api", tags=["courses"])


# ---------- รายวิชา ----------

@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(data: CourseIn, user: Teacher, db: Db):
    return service.course_out(user, service.create_course(db, user, data))


@router.get("/courses", response_model=Page[CourseOut])
def list_courses(user: CurrentUser, db: Db, page: Paging):
    items, total = paginate(db, service.visible_courses(user), page)
    return {
        "items": [service.course_out(user, course) for course in items],
        "total": total, **page.model_dump(),
    }


@router.post("/courses/join", response_model=CourseOut, status_code=201)
def join_course(data: JoinIn, user: Student, db: Db):
    limits = rate_limit.join_limits(user.id)
    rate_limit.attempt(limits)
    try:
        course = service.join_course(db, user, data.join_code)
    except service.NotFound:
        raise HTTPException(404, "ไม่พบรหัสเข้าร่วมวิชานี้") from None
    except service.AlreadyEnrolled:
        raise HTTPException(409, "คุณอยู่ในวิชานี้แล้ว") from None
    rate_limit.succeeded(limits)
    return service.course_out(user, course)


# ---------- งาน ----------

@router.post("/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(course_id: int, data: AssignmentIn, user: Teacher, db: Db):
    course = service.get_course(db, user, course_id, manage=True)
    return service.create_assignment(db, course, data)


@router.get("/courses/{course_id}/assignments", response_model=Page[AssignmentOut])
def list_assignments(course_id: int, user: CurrentUser, db: Db, page: Paging):
    course = service.get_course(db, user, course_id)
    stmt = select(Assignment).where(Assignment.course_id == course.id).order_by(Assignment.id)
    items, total = paginate(db, stmt, page)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, user: CurrentUser, db: Db):
    return service.get_assignment(db, user, assignment_id)[0]


# ---------- test case ----------

@router.post(
    "/assignments/{assignment_id}/test-cases", response_model=TestCaseOut, status_code=201
)
def create_test_case(assignment_id: int, data: TestCaseIn, user: Teacher, db: Db):
    assignment, _ = service.get_assignment(db, user, assignment_id, manage=True)
    return service.create_test_case(db, assignment, data)


@router.get("/assignments/{assignment_id}/test-cases", response_model=Page[TestCaseOut])
def list_test_cases(assignment_id: int, user: CurrentUser, db: Db, page: Paging):
    assignment, course = service.get_assignment(db, user, assignment_id)
    stmt = select(TestCase).where(TestCase.assignment_id == assignment.id).order_by(TestCase.id)
    items, total = paginate(db, stmt, page)
    reveal = service.can_manage(user, course)
    return {
        "items": [service.test_case_out(case, reveal=reveal) for case in items],
        "total": total, **page.model_dump(),
    }
