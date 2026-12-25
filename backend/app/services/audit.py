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
    USER_CREATED = "user_created"
    USER_DELETED = "user_deleted"
    USER_UPDATED = "user_updated"
    AVATAR_UPDATED = "avatar_updated"
    AVATAR_REMOVED = "avatar_removed"
    USERS_IMPORTED = "users_imported"
    ROLE_CHANGED = "role_changed"
    STATUS_CHANGED = "status_changed"
    COURSE_CREATED = "course_created"
    COURSE_UPDATED = "course_updated"
    COURSE_STATUS_CHANGED = "course_status_changed"
    SECTION_CREATED = "section_created"
    SECTION_UPDATED = "section_updated"
    SECTION_STATUS_CHANGED = "section_status_changed"
    JOIN_CODE_CHANGED = "join_code_changed"
    JOIN_CODE_DISABLED = "join_code_disabled"
    STUDENT_JOINED = "student_joined"
    STUDENT_ADDED = "student_added"
    STUDENT_REMOVED = "student_removed"
    ASSIGNMENT_CREATED = "assignment_created"
    ASSIGNMENT_UPDATED = "assignment_updated"
    ASSIGNMENT_DELETED = "assignment_deleted"
    ASSIGNMENT_STATUS_CHANGED = "assignment_status_changed"
    SCHEDULE_SET = "schedule_set"
    SCHEDULE_REMOVED = "schedule_removed"
    TEST_CASE_CREATED = "test_case_created"
    TEST_CASE_UPDATED = "test_case_updated"
    TEST_CASE_DELETED = "test_case_deleted"
    TEST_CASES_REORDERED = "test_cases_reordered"
    SUBMISSION_CREATED = "submission_created"
    SUBMISSION_DOWNLOADED = "submission_downloaded"
    SUBMISSION_RECHECKED = "submission_rechecked"
    ASSIGNMENT_RECHECKED = "assignment_rechecked"
    GRADE_UPDATED = "grade_updated"
    RUBRIC_UPDATED = "rubric_updated"
    REFERENCE_UPDATED = "reference_updated"
    TRIAL_STARTED = "trial_started"
    SIMILARITY_STARTED = "similarity_started"
    SIMILARITY_REVIEWED = "similarity_reviewed"
    BASE_CODE_UPDATED = "base_code_updated"
    AI_CHECK_STARTED = "ai_check_started"
    AI_CHECK_REVIEWED = "ai_check_reviewed"
    REPORT_EXPORTED = "report_exported"
    SETTING_CHANGED = "setting_changed"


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

    ห้ามใส่รหัสผ่าน token รหัสเข้าร่วม หรือข้อความที่ผู้ใช้พิมพ์ในหน้า login ลงใน detail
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
