from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import AuditLog
from app.schemas.common import PageParams
from app.services.pagination import paginate


class Action(StrEnum):
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILED = "login_failed"
    LOGIN_BLOCKED = "login_blocked"
    LOGOUT = "logout"
    PASSWORD_CHANGED = "password_changed"
    PASSWORD_CHANGE_FAILED = "password_change_failed"
    PASSWORD_RESET = "password_reset"
    ROLE_CHANGED = "role_changed"
    STATUS_CHANGED = "status_changed"


def record(
    db: Session,
    action: Action,
    *,
    ip: str | None,
    actor_id: int | None = None,
    target_user_id: int | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """เพิ่มบันทึกใน transaction ปัจจุบัน ผู้เรียกเป็นคน commit

    ห้ามใส่รหัสผ่าน token หรือข้อความที่ผู้ใช้พิมพ์ในหน้า login ลงใน detail
    """
    db.add(AuditLog(
        action=action, actor_id=actor_id, target_user_id=target_user_id,
        ip_address=ip, detail=detail or {},
    ))


def list_logs(
    db: Session, page: PageParams, action: Action | None
) -> tuple[list[AuditLog], int]:
    stmt = (
        select(AuditLog)
        .options(joinedload(AuditLog.actor), joinedload(AuditLog.target_user))
        .order_by(AuditLog.id.desc())
    )
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return paginate(db, stmt, page)
