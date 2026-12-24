from fastapi import APIRouter

from app.api.deps import CurrentUser, Db, Paging
from app.schemas.common import Id
from app.schemas.report import NotificationPage
from app.services import notifications as service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=NotificationPage)
def list_notifications(user: CurrentUser, db: Db, page: Paging):
    items, total, unread = service.list_for(db, user, page)
    return {"items": items, "total": total, "unread": unread, **page.model_dump()}


@router.post("/read", status_code=204)
def read_all(user: CurrentUser, db: Db) -> None:
    service.mark_read(db, user)


@router.post("/{notification_id}/read", status_code=204)
def read_one(notification_id: Id, user: CurrentUser, db: Db) -> None:
    service.mark_read(db, user, notification_id)
