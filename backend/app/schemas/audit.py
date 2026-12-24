from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    action: str
    actor: AuditUserOut | None
    target_user: AuditUserOut | None
    ip_address: str | None
    detail: dict[str, Any]
