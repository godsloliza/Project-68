from pydantic import BaseModel

from app.schemas.course import SectionOut
from app.schemas.report import DayCount, SimilarityTotals, WorkTotals


class DashboardOut(BaseModel):
    stats: dict[str, int]
    sections: list[SectionOut]
    work: WorkTotals
    trend: list[DayCount]
    similarity: SimilarityTotals | None  # นักศึกษาไม่ได้รับ
