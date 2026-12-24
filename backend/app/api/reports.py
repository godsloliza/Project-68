from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, Db, Ip, Paging, Student, Teacher
from app.api.submissions import SAFE_DOWNLOAD
from app.schemas.common import MAX_ID, Id, Page
from app.schemas.report import ExportIn, ExportOut, MyReport, ReportOut, ReportRow
from app.services import exports, reports, storage

router = APIRouter(prefix="/api/reports", tags=["reports"])

SectionId = Annotated[int | None, Query(ge=1, le=MAX_ID)]
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.get("/assignments/{assignment_id}", response_model=ReportOut)
def assignment_report(assignment_id: Id, user: Teacher, db: Db, section_id: SectionId = None):
    return reports.report(db, user, assignment_id, section_id)


@router.get("/assignments/{assignment_id}/rows", response_model=Page[ReportRow])
def assignment_rows(
    assignment_id: Id, user: Teacher, db: Db, page: Paging, section_id: SectionId = None,
    state: Literal["submitted", "late", "missing", "not_yet"] | None = None,
):
    items, total = reports.rows(db, user, assignment_id, section_id, state=state, page=page)
    return {"items": items, "total": total, **page.model_dump()}


@router.get("/mine", response_model=MyReport)
def my_report(user: Student, db: Db):
    return reports.mine(db, user)


# ---------- ไฟล์ ----------

@router.get("/exports", response_model=list[ExportOut])
def list_exports(user: CurrentUser, db: Db):
    return exports.list_mine(db, user)


@router.post("/exports", response_model=ExportOut, status_code=202)
def create_export(data: ExportIn, user: CurrentUser, db: Db, ip: Ip):
    return exports.create(db, user, data, ip)


@router.get("/exports/{export_id}/download")
def download_export(export_id: Id, user: CurrentUser, db: Db):
    stored, name = exports.get_file(db, user, export_id)
    return FileResponse(
        storage.path(stored), media_type=MEDIA_TYPES[name.rsplit(".", 1)[-1]], filename=name,
        headers=SAFE_DOWNLOAD)
