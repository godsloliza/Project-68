from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.deps import CurrentUser, Db, Ip, Paging, Student
from app.schemas.assignment import (
    FileContentOut,
    Language,
    SubmissionDetailOut,
    SubmissionOut,
)
from app.schemas.common import MAX_ID, Id, Page
from app.services import rate_limit, reports, storage, system_settings, uploads
from app.services import submissions as service
from app.services.uploads import BadUpload

router = APIRouter(prefix="/api", tags=["submissions"])

SAFE_DOWNLOAD = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
State = Literal["submitted", "late", "passed", "failed", "waiting", "error", "outdated"]
OptionalId = Annotated[int | None, Query(ge=1, le=MAX_ID)]


def may_submit(assignment_id: Id, user: Student, db: Db) -> int:
    """ปฏิเสธก่อนรับไฟล์ ถ้ารู้อยู่แล้วว่าส่งไม่ได้"""
    rate_limit.attempt(
        rate_limit.submit_limits(user.id, system_settings.load(db).submit_limit))
    service.check_open(db, user, assignment_id)
    db.rollback()  # ไม่ถือ transaction ไว้ระหว่างรอไฟล์
    return assignment_id


async def limited_body(request: Request) -> AsyncGenerator[bytes]:
    """หยุดทันทีที่เกินขนาด ไม่เชื่อ Content-Length"""
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > uploads.MAX_UPLOAD_BYTES:
            limit = uploads.MAX_UPLOAD_BYTES // 1024 // 1024
            raise BadUpload(f"ไฟล์ที่ส่งใหญ่เกิน {limit} MB", 413)
        yield chunk


@asynccontextmanager
async def parse_upload(request: Request) -> AsyncGenerator[tuple[str, list[UploadFile]]]:
    if not request.headers.get("content-type", "").startswith("multipart/form-data"):
        raise BadUpload("รูปแบบคำขอไม่ถูกต้อง")
    parser = MultiPartParser(
        request.headers, limited_body(request), max_files=uploads.MAX_FILES, max_fields=1)
    try:
        form = await parser.parse()
    except (MultiPartException, KeyError, ValueError):
        raise BadUpload(f"อ่านไฟล์ที่ส่งไม่ได้ ส่งได้ไม่เกิน {uploads.MAX_FILES} ไฟล์") from None
    try:
        language = form.get("language")
        if language not in get_args(Language):
            raise BadUpload("กรุณาเลือกภาษา")
        files = [item for item in form.getlist("files") if isinstance(item, UploadFile)]
        yield language, files
    finally:
        await form.close()


async def read_upload(
    request: Request, assignment_id: Annotated[int, Depends(may_submit)]
) -> AsyncGenerator[tuple[int, str, list[UploadFile]]]:
    async with parse_upload(request) as (language, files):
        yield assignment_id, language, files


@router.post(
    "/assignments/{assignment_id}/submissions", response_model=SubmissionOut, status_code=201)
def submit(
    upload: Annotated[tuple[int, str, list[UploadFile]], Depends(read_upload)],
    user: Student, db: Db, ip: Ip,
):
    assignment_id, language, items = upload
    files = uploads.collect(language, [(item.filename or "", item.file) for item in items])
    return service.out(db, service.create(db, user, assignment_id, language, files, ip))


@router.get("/submissions", response_model=Page[SubmissionOut])
def list_submissions(
    user: CurrentUser, db: Db, page: Paging,
    assignment_id: OptionalId = None, user_id: OptionalId = None, state: State | None = None,
):
    """state นับเฉพาะครั้งล่าสุดของแต่ละคนในแต่ละงาน ยอดเท่ากับหน้าภาพรวม"""
    counted = state is not None and state not in service.CHECK_STATES
    items, total = service.list_submissions(
        db, user, page, assignment_id=assignment_id, user_id=user_id,
        check=None if counted else state,
        within=reports.submission_ids(user, state) if counted else None)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/submissions/{submission_id}", response_model=SubmissionDetailOut)
def get_submission(submission_id: Id, user: CurrentUser, db: Db):
    return service.detail(db, user, submission_id)


@router.get("/submissions/{submission_id}/download")
def download_all(submission_id: Id, user: CurrentUser, db: Db, ip: Ip):
    submission = service.get(db, user, submission_id)
    content = service.as_zip(submission)
    name = service.zip_name(submission)
    service.record_download(db, user, submission, ip)
    return Response(content, media_type="application/zip", headers=SAFE_DOWNLOAD | {
        "Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/submissions/{submission_id}/files/{file_id}", response_model=FileContentOut)
def view_file(submission_id: Id, file_id: Id, user: CurrentUser, db: Db):
    return service.read_file(service.get_file(service.get(db, user, submission_id), file_id))


@router.get("/submissions/{submission_id}/files/{file_id}/download")
def download_file(submission_id: Id, file_id: Id, user: CurrentUser, db: Db, ip: Ip):
    submission = service.get(db, user, submission_id)
    file = service.get_file(submission, file_id)
    path, name = storage.path(file.storage_name), file.path.rsplit("/", 1)[-1]
    service.record_download(db, user, submission, ip)
    return FileResponse(
        path, media_type="application/octet-stream", filename=name, headers=SAFE_DOWNLOAD)
