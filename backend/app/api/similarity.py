from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from starlette.datastructures import UploadFile

from app.api.deps import Db, Ip, Paging, Teacher
from app.api.judging import may_try
from app.api.submissions import parse_upload
from app.schemas.assignment import Language
from app.schemas.common import MAX_ID, Id, Page
from app.schemas.similarity import (
    FoundLevel,
    FoundPair,
    FoundSummary,
    Group,
    PairDetailOut,
    PairOut,
    Review,
    ReviewIn,
    RunDetailOut,
    SimilarityIn,
    SimilarityOut,
)
from app.services import similarity as service
from app.services import uploads
from app.services.assignments import get_assignment

OptionalId = Annotated[int | None, Query(ge=1, le=MAX_ID)]

router = APIRouter(prefix="/api", tags=["similarity"])


@router.get("/assignments/{assignment_id}/similarity", response_model=SimilarityOut)
def overview(assignment_id: Id, user: Teacher, db: Db):
    return service.overview(db, user, get_assignment(db, user, assignment_id))


@router.post(
    "/assignments/{assignment_id}/similarity", response_model=SimilarityOut, status_code=201)
def start(assignment_id: Id, data: SimilarityIn, user: Teacher, db: Db, ip: Ip):
    assignment = get_assignment(db, user, assignment_id)
    service.start(db, user, assignment, data.language, ip)
    return service.overview(db, user, assignment)


# ---------- โค้ดตั้งต้น ----------

async def read_base(
    request: Request, assignment_id: Annotated[int, Depends(may_try)]
) -> AsyncGenerator[tuple[int, str, list[UploadFile]]]:
    async with parse_upload(request) as (language, files):
        yield assignment_id, language, files


@router.post("/assignments/{assignment_id}/base-code", response_model=SimilarityOut)
def set_base_code(
    upload: Annotated[tuple[int, str, list[UploadFile]], Depends(read_base)],
    user: Teacher, db: Db, ip: Ip,
):
    assignment_id, language, items = upload
    files = uploads.collect(
        language, [(item.filename or "", item.file) for item in items], complete=False)
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.set_base_code(db, user, assignment, language, files, ip)
    return service.overview(db, user, assignment)


@router.delete(
    "/assignments/{assignment_id}/base-code/{language}", response_model=SimilarityOut)
def remove_base_code(assignment_id: Id, language: Language, user: Teacher, db: Db, ip: Ip):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.set_base_code(db, user, assignment, language, [], ip)
    return service.overview(db, user, assignment)


# ---------- ผล ----------

@router.get("/similarity/runs/{run_id}", response_model=RunDetailOut)
def get_run(run_id: Id, user: Teacher, db: Db):
    return service.run_detail(db, user, run_id)


@router.get("/similarity/runs/{run_id}/pairs", response_model=Page[PairOut])
def list_pairs(
    run_id: Id, user: Teacher, db: Db, page: Paging, group: Group = "similar",
    minimum: Annotated[int, Query(ge=0, le=100)] = 0,
    section: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    review: Review | None = None,
    sort: Annotated[str, Query(pattern="^(average|maximum|structure|level)$")] = "average",
):
    items, total = service.list_pairs(
        db, user, run_id, page, group=group, minimum=minimum, section=section, review=review,
        sort=sort)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/similarity/summary", response_model=FoundSummary)
def found_summary(user: Teacher, db: Db):
    return service.found_summary(db, user)


@router.get("/similarity/pairs", response_model=Page[FoundPair])
def found_pairs(
    user: Teacher, db: Db, page: Paging, course_id: OptionalId = None,
    assignment_id: OptionalId = None, level: FoundLevel | None = None,
):
    items, total = service.found_pairs(
        db, user, page, course_id=course_id, assignment_id=assignment_id, level=level)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/similarity/pairs/{pair_id}", response_model=PairDetailOut)
def get_pair(pair_id: Id, user: Teacher, db: Db):
    return service.pair_detail(db, user, pair_id)


@router.put("/similarity/pairs/{pair_id}/review", response_model=PairDetailOut)
def set_review(pair_id: Id, data: ReviewIn, user: Teacher, db: Db, ip: Ip):
    service.set_review(db, user, pair_id, data, ip)
    return service.pair_detail(db, user, pair_id)
