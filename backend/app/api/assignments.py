from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, Db, Ip, Paging, Teacher
from app.schemas.assignment import (
    AssignmentIn,
    AssignmentOut,
    RosterRow,
    ScheduleIn,
    ScheduleOut,
    StatusIn,
    TestCaseIn,
    TestCaseOrderIn,
    TestCaseOut,
)
from app.schemas.common import MAX_ID, Id, Page, Search
from app.services import assignments as service
from app.services import submissions as submission_service
from app.services.courses import get_course, get_section

router = APIRouter(prefix="/api", tags=["assignments"])

OptionalId = Annotated[int | None, Query(ge=1, le=MAX_ID)]


@router.get("/assignments", response_model=Page[AssignmentOut])
def list_assignments(
    user: CurrentUser, db: Db, page: Paging, search: Search = "", course_id: OptionalId = None,
    state: Literal["todo", "submitted", "missed", "draft", "published", "closed"] | None = None,
    sort: Literal["due", "title"] | None = None,
):
    items, total = service.list_assignments(
        db, user, page, search=search, course_id=course_id, state=state, sort=sort)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/assignments/counts")
def assignment_counts(
    user: CurrentUser, db: Db, search: Search = "", course_id: OptionalId = None,
) -> dict[str, int]:
    return service.count_by_state(db, user, search=search, course_id=course_id)


@router.post("/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(course_id: Id, data: AssignmentIn, user: Teacher, db: Db, ip: Ip):
    course = get_course(db, user, course_id, manage=True)
    created = service.create_assignment(db, user, course, data, ip)
    return service.out(db, user, created.id)


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: Id, user: CurrentUser, db: Db):
    return service.out(db, user, assignment_id)


@router.put("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(assignment_id: Id, data: AssignmentIn, user: Teacher, db: Db, ip: Ip):
    assignment = service.get_assignment(db, user, assignment_id, manage=True)
    service.update_assignment(db, user, assignment, data, ip)
    return service.out(db, user, assignment_id)


@router.patch("/assignments/{assignment_id}/status", response_model=AssignmentOut)
def set_status(assignment_id: Id, data: StatusIn, user: Teacher, db: Db, ip: Ip):
    assignment = service.get_assignment(db, user, assignment_id, manage=True)
    service.set_status(db, user, assignment, data.status, ip)
    return service.out(db, user, assignment_id)


@router.delete("/assignments/{assignment_id}", status_code=204)
def delete_assignment(assignment_id: Id, user: Teacher, db: Db, ip: Ip) -> None:
    assignment = service.get_assignment(db, user, assignment_id, manage=True)
    service.delete_assignment(db, user, assignment, ip)


# ---------- กำหนดเวลา ----------

@router.get("/assignments/{assignment_id}/schedules", response_model=list[ScheduleOut])
def list_schedules(assignment_id: Id, user: Teacher, db: Db):
    return service.list_schedules(db, user, service.get_assignment(db, user, assignment_id))


@router.put(
    "/assignments/{assignment_id}/schedules/{section_id}", response_model=list[ScheduleOut])
def set_schedule(
    assignment_id: Id, section_id: Id, data: ScheduleIn, user: Teacher, db: Db, ip: Ip
):
    assignment = service.get_assignment(db, user, assignment_id)
    section = get_section(db, user, section_id, manage=True)
    service.set_schedule(db, user, assignment, section, data, ip)
    return service.list_schedules(db, user, assignment)


@router.delete(
    "/assignments/{assignment_id}/schedules/{section_id}", response_model=list[ScheduleOut])
def remove_schedule(assignment_id: Id, section_id: Id, user: Teacher, db: Db, ip: Ip):
    assignment = service.get_assignment(db, user, assignment_id)
    section = get_section(db, user, section_id, manage=True)
    service.remove_schedule(db, user, assignment, section, ip)
    return service.list_schedules(db, user, assignment)


# ---------- test case ----------

@router.get("/assignments/{assignment_id}/test-cases", response_model=list[TestCaseOut])
def list_test_cases(assignment_id: Id, user: CurrentUser, db: Db):
    assignment = service.get_assignment(db, user, assignment_id)
    return service.list_test_cases(db, user, assignment)


@router.post(
    "/assignments/{assignment_id}/test-cases", response_model=TestCaseOut, status_code=201)
def create_test_case(assignment_id: Id, data: TestCaseIn, user: Teacher, db: Db, ip: Ip):
    assignment = service.get_assignment(db, user, assignment_id, manage=True)
    return service.create_test_case(db, user, assignment, data, ip)


@router.put("/assignments/{assignment_id}/test-cases/order", response_model=list[TestCaseOut])
def reorder_test_cases(
    assignment_id: Id, data: TestCaseOrderIn, user: Teacher, db: Db, ip: Ip
):
    assignment = service.get_assignment(db, user, assignment_id, manage=True)
    service.reorder_test_cases(db, user, assignment, data.ids, ip)
    return service.list_test_cases(db, user, assignment)


@router.put("/test-cases/{case_id}", response_model=TestCaseOut)
def update_test_case(case_id: Id, data: TestCaseIn, user: Teacher, db: Db, ip: Ip):
    item, assignment = service.get_test_case(db, user, case_id)
    return service.update_test_case(db, user, item, assignment, data, ip)


@router.delete("/test-cases/{case_id}", status_code=204)
def delete_test_case(case_id: Id, user: Teacher, db: Db, ip: Ip) -> None:
    item, assignment = service.get_test_case(db, user, case_id)
    service.delete_test_case(db, user, item, assignment, ip)


# ---------- ใครส่งแล้วบ้าง ----------

@router.get("/assignments/{assignment_id}/roster", response_model=Page[RosterRow])
def roster(
    assignment_id: Id, user: Teacher, db: Db, page: Paging, search: Search = "",
    section_id: OptionalId = None, submitted: bool | None = None,
):
    assignment = service.get_assignment(db, user, assignment_id)
    items, total = submission_service.roster(
        db, user, assignment, page, section_id=section_id, submitted=submitted, search=search)
    return {"items": items, "total": total, **page.model_dump()}
