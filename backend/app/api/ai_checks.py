from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Db, Ip, Paging, Teacher
from app.schemas.ai_check import (
    AiCheckOut,
    AiCheckRow,
    AiGroup,
    AiReviewIn,
    AiStarted,
    AiSummary,
)
from app.schemas.common import MAX_ID, Id, Page
from app.services import ai_checks as service
from app.services.assignments import get_assignment

OptionalId = Annotated[int | None, Query(ge=1, le=MAX_ID)]

router = APIRouter(prefix="/api", tags=["ai checks"])


@router.get("/ai-checks/summary", response_model=AiSummary)
def summary(user: Teacher, db: Db, assignment_id: OptionalId = None):
    return service.summary(db, user, assignment_id)


@router.get("/ai-checks", response_model=Page[AiCheckRow])
def list_checks(
    user: Teacher, db: Db, page: Paging, level: AiGroup | None = None,
    course_id: OptionalId = None, assignment_id: OptionalId = None, user_id: OptionalId = None,
):
    items, total = service.listing(
        db, user, page, group=level, course_id=course_id, assignment_id=assignment_id,
        user_id=user_id)
    return {"items": items, "total": total, **page.model_dump()}


@router.post("/ai-checks", response_model=AiStarted, status_code=201)
def start_unchecked(user: Teacher, db: Db, ip: Ip):
    return {"queued": service.request_unchecked(db, user, ip)}


@router.post("/assignments/{assignment_id}/ai-checks", response_model=AiStarted, status_code=201)
def start_all(assignment_id: Id, user: Teacher, db: Db, ip: Ip):
    assignment = get_assignment(db, user, assignment_id)
    return {"queued": service.request_all(db, user, assignment, ip)}


@router.get("/submissions/{submission_id}/ai-check", response_model=AiCheckOut | None)
def get_check(submission_id: Id, user: Teacher, db: Db):
    return service.get(db, user, submission_id)


@router.post("/submissions/{submission_id}/ai-check", response_model=AiCheckOut, status_code=201)
def start(submission_id: Id, user: Teacher, db: Db):
    return service.request(db, user, submission_id)


@router.put("/submissions/{submission_id}/ai-check/review", response_model=AiCheckOut)
def review(submission_id: Id, data: AiReviewIn, user: Teacher, db: Db, ip: Ip):
    return service.set_review(db, user, submission_id, data, ip)
