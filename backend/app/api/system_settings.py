from fastapi import APIRouter

from app.api.deps import Admin, Db, Ip
from app.schemas.report import SystemSettings
from app.services import system_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SystemSettings)
def get_settings(_admin: Admin, db: Db):
    return system_settings.load(db)


@router.put("", response_model=SystemSettings)
def update_settings(data: SystemSettings, admin: Admin, db: Db, ip: Ip):
    return system_settings.save(db, admin, data, ip)
