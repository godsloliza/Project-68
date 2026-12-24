from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.schemas.common import PageParams


def paginate(db: Session, stmt: Select[Any], page: PageParams) -> tuple[list[Any], int]:
    """stmt ต้องมี ORDER BY ที่ไม่ซ้ำ เพื่อให้แต่ละหน้าไม่สลับลำดับกัน"""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.limit(page.limit).offset(page.offset)).unique().all()
    return list(items), total
