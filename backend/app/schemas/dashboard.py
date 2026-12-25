from pydantic import BaseModel, Field

from app.schemas.ai_check import AiCounts
from app.schemas.course import SectionOut
from app.schemas.report import DayCount, SimilarityTotals, WorkTotals


class ScoredAssignment(BaseModel):
    id: int
    title: str
    average_percent: float
    graded: int


class DashboardOut(BaseModel):
    stats: dict[str, int]
    sections: list[SectionOut]
    work: WorkTotals
    trend: list[DayCount]
    scores: list[ScoredAssignment]  # งานล่าสุดที่มีคะแนนแล้ว เก่าไปใหม่
    # คำตอบของนักศึกษาไม่มีสองช่องนี้เลย
    similarity: SimilarityTotals | None = Field(exclude_if=lambda value: value is None)
    ai: AiCounts | None = Field(exclude_if=lambda value: value is None)
