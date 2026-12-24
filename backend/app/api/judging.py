from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from starlette.datastructures import UploadFile

from app.api.deps import CurrentUser, Db, Ip, Teacher
from app.api.submissions import parse_upload
from app.schemas.assignment import SubmissionDetailOut
from app.schemas.common import Id
from app.schemas.judging import GradeIn, JudgeOut, JudgingOut, RecheckOut, TrialOut
from app.services import judging as service
from app.services import rate_limit, submissions, system_settings, uploads
from app.services.assignments import get_assignment
from app.services.courses import visible_section_ids

router = APIRouter(prefix="/api", tags=["judging"])


@router.get("/judge", response_model=JudgeOut)
def judge_status(_user: CurrentUser):
    return service.judge_status()


@router.post("/submissions/{submission_id}/recheck", response_model=SubmissionDetailOut)
def recheck(submission_id: Id, user: Teacher, db: Db, ip: Ip):
    service.recheck(db, user, submissions.get(db, user, submission_id), ip)
    return submissions.detail(db, user, submission_id)


@router.put("/submissions/{submission_id}/grade", response_model=SubmissionDetailOut)
def update_grade(submission_id: Id, data: GradeIn, user: Teacher, db: Db, ip: Ip):
    service.update_grade(db, user, submissions.get(db, user, submission_id), data, ip)
    return submissions.detail(db, user, submission_id)


@router.get("/assignments/{assignment_id}/judging", response_model=JudgingOut)
def judging_summary(assignment_id: Id, user: Teacher, db: Db):
    assignment = get_assignment(db, user, assignment_id)
    return service.summary(db, assignment, visible_section_ids(user))


@router.post("/assignments/{assignment_id}/recheck", response_model=RecheckOut)
def recheck_all(assignment_id: Id, user: Teacher, db: Db, ip: Ip):
    assignment = get_assignment(db, user, assignment_id)
    return {"count": service.recheck_all(db, user, assignment, visible_section_ids(user), ip)}


# ---------- ทดลองรันด้วยเฉลย ----------

def may_try(assignment_id: Id, user: Teacher, db: Db) -> int:
    rate_limit.attempt(
        rate_limit.submit_limits(user.id, system_settings.load(db).submit_limit))
    get_assignment(db, user, assignment_id, manage=True)
    db.rollback()
    return assignment_id


async def read_trial(
    request: Request, assignment_id: Annotated[int, Depends(may_try)]
) -> AsyncGenerator[tuple[int, str, list[UploadFile]]]:
    async with parse_upload(request) as (language, files):
        yield assignment_id, language, files


@router.post("/assignments/{assignment_id}/trial", response_model=TrialOut, status_code=201)
def start_trial(
    upload: Annotated[tuple[int, str, list[UploadFile]], Depends(read_trial)],
    user: Teacher, db: Db, ip: Ip,
):
    assignment_id, language, items = upload
    files = uploads.collect(language, [(item.filename or "", item.file) for item in items])
    assignment = get_assignment(db, user, assignment_id, manage=True)
    service.create_trial(db, user, assignment, language, files, ip)
    return service.latest_trial(db, user, assignment)


@router.get("/assignments/{assignment_id}/trial", response_model=TrialOut | None)
def get_trial(assignment_id: Id, user: Teacher, db: Db):
    assignment = get_assignment(db, user, assignment_id, manage=True)
    return service.latest_trial(db, user, assignment)
