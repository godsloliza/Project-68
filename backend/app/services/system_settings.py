"""ค่าของระบบที่ผู้ดูแลระบบเปลี่ยนได้ อ่านจากฐานข้อมูลทุกครั้งที่ใช้ จึงมีผลทันที"""
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import SystemSetting, User
from app.schemas.report import SystemSettings
from app.services import audit
from app.services.audit import Action


def load(db: Session) -> SystemSettings:
    saved = {row.key: row.value for row in db.execute(
        select(SystemSetting.key, SystemSetting.value))}
    return SystemSettings(**{
        key: value for key, value in saved.items() if key in SystemSettings.model_fields})


def save(db: Session, user: User, data: SystemSettings, ip: str) -> SystemSettings:
    before, after = load(db).model_dump(), data.model_dump()
    changed = {key: value for key, value in after.items() if before[key] != value}
    for key, value in changed.items():
        db.execute(
            insert(SystemSetting).values(key=key, value=value, updated_by=user.id)
            .on_conflict_do_update(index_elements=[SystemSetting.key], set_={
                "value": value, "updated_by": user.id, "updated_at": func.now()}))
        audit.record(db, Action.SETTING_CHANGED, ip=ip, actor_id=user.id, detail={
            "setting": key, "value_from": before[key], "value_to": value})
    db.commit()
    return data
