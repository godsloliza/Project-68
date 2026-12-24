from pydantic import BaseModel, Field

from app.schemas.course import SectionOut
from app.schemas.report import DayCount, SimilarityTotals, WorkTotals


class DashboardOut(BaseModel):
    stats: dict[str, int]
    sections: list[SectionOut]
    work: WorkTotals
    trend: list[DayCount]
    # คำตอบของนักศึกษาไม่มีช่องนี้เลย
    similarity: SimilarityTotals | None = Field(exclude_if=lambda value: value is None)
