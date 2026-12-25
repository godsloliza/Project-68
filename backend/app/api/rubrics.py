from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request
from starlette.datastructures import UploadFile

from app.api.deps import Db, Ip, Teacher
from app.api.judging import may_try
from app.api.submissions import parse_upload
from app.schemas.assignment import FileContentOut, Language
from app.schemas.common import Id
from app.schemas.rubric import Rubric, RubricIn
from app.schemas.scoring import ExampleOut, PreviewOut, RubricOut
from app.services import rubrics as service
from app.services import uploads
from app.services.assignments import get_assignment

router = APIRouter(prefix="/api/assignments/{assignment_id}", tags=["rubrics"])


@router.get("/rubric", response_model=RubricOut)
def get_rubric(assignment_id: Id, user: Teacher, db: Db):
    return service.out(db, user, get_assignment(db, user, assignment_id))


@router.put("/rubric", response_model=RubricOut)
def set_rubric(assignment_id: Id, data: RubricIn, user: Teacher, db: Db, ip: Ip):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.set_rubric(db, user, assignment, data.rubric, ip)
    return service.out(db, user, assignment)


@router.post("/rubric/examples", response_model=list[ExampleOut])
def examples(assignment_id: Id, data: Rubric, user: Teacher, db: Db):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    return service.examples(data, assignment.max_score, assignment.late_penalty_percent)


@router.post("/rubric/preview", response_model=PreviewOut, status_code=202)
def start_preview(assignment_id: Id, data: Rubric, user: Teacher, db: Db):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.start_preview(db, user, assignment, data)
    return service.preview(db, user, assignment)


@router.get("/rubric/preview", response_model=PreviewOut | None)
def get_preview(assignment_id: Id, user: Teacher, db: Db):
    return service.preview(db, user, get_assignment(db, user, assignment_id, manage=True))


# ---------- เฉลยอ้างอิง ----------

async def read_reference(
    request: Request, assignment_id: Annotated[int, Depends(may_try)]
) -> AsyncGenerator[tuple[int, str, list[UploadFile]]]:
    async with parse_upload(request) as (language, files):
        yield assignment_id, language, files


@router.post("/references", response_model=RubricOut, status_code=201)
def add_reference(
    upload: Annotated[tuple[int, str, list[UploadFile]], Depends(read_reference)],
    user: Teacher, db: Db, ip: Ip,
):
    assignment_id, language, items = upload
    files = uploads.collect(language, [(item.filename or "", item.file) for item in items])
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.add_reference(db, user, assignment, language, files, ip)
    return service.out(db, user, assignment)


@router.get("/references/{reference_id}", response_model=FileContentOut)
def reference_content(assignment_id: Id, reference_id: Id, user: Teacher, db: Db):
    return service.reference_content(db, get_assignment(db, user, assignment_id), reference_id)


@router.delete("/references/{language}/{solution}", response_model=RubricOut)
def remove_reference(
    assignment_id: Id, language: Language, solution: Annotated[int, Path(ge=1, le=10_000)],
    user: Teacher, db: Db, ip: Ip,
):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.remove_reference(db, user, assignment, language, solution, ip)
    return service.out(db, user, assignment)
