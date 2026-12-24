from fastapi import APIRouter

from app.api.deps import Admin, Db, Paging
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page
from app.services import audit

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])


# มีเฉพาะการอ่าน API ไม่มีทางแก้หรือลบบันทึก
@router.get("", response_model=Page[AuditLogOut])
def list_audit_logs(_admin: Admin, db: Db, page: Paging, action: audit.Action | None = None):
    items, total = audit.list_logs(db, page, action)
    return {"items": items, "total": total, **page.model_dump()}
