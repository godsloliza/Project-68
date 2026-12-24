from fastapi import APIRouter

from app.api.deps import CurrentUser, Db
from app.schemas.dashboard import DashboardOut
from app.services import dashboard

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(user: CurrentUser, db: Db):
    return dashboard.build(db, user)
