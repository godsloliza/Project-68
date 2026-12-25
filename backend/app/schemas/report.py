from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.assignment import RosterRow
from app.schemas.common import MAX_ID, InputModel, Page


class WorkTotals(BaseModel):
    """นับหนึ่งต่อผู้เรียนหนึ่งคนในหนึ่งงาน expected = submitted + missing + not_yet"""

    expected: int = 0
    submitted: int = 0
    late: int = 0  # ส่วนหนึ่งของ submitted
    missing: int = 0  # ปิดรับแล้วและไม่ได้ส่ง
    not_yet: int = 0  # ยังส่งได้
    passed: int = 0  # ผ่านทุก test case
    failed: int = 0
    waiting: int = 0  # รอตรวจหรือตรวจไม่สำเร็จ
    students: int = 0  # คน ไม่ใช่รายการ
    submitters: int = 0  # คนที่ส่งแล้วอย่างน้อยหนึ่งงาน
    average_percent: float | None = None  # ของการส่งครั้งล่าสุดที่มีคะแนน


class SimilarityTotals(BaseModel):
    runs: int
    pairs: int  # คู่ที่คล้ายตั้งแต่ high_percent
    high_percent: int
    identical: int
    unreviewed: int  # ในจำนวน pairs
    suspected: int
    notable: int  # ระดับควรตรวจสอบหรือพบบางส่วน ผลเก่าที่ไม่มีระดับใช้ high_percent


class DayCount(BaseModel):
    day: date
    submissions: int


class CaseRate(BaseModel):
    position: int
    is_hidden: bool
    weight: int
    passed: int
    total: int


class ComponentRate(BaseModel):
    """ค่าเฉลี่ยของเกณฑ์หนึ่งด้าน จากการส่งครั้งล่าสุดที่ให้คะแนนแบบแยกเกณฑ์"""

    key: Literal["tests", "compile", "structure", "quality"]
    weight: int
    percent: float
    count: int


class SectionChoice(BaseModel):
    id: int
    name: str
    term: str


class ReportOut(BaseModel):
    assignment_id: int
    assignment_title: str
    course_code: str
    course_name: str
    max_score: int
    status: str
    sections: list[SectionChoice]
    totals: WorkTotals
    average: float | None
    highest: float | None
    lowest: float | None
    distribution: list[int]  # ช่วงละ 10% ช่วงสุดท้ายรวม 100%
    cases: list[CaseRate]
    components: list[ComponentRate]  # ว่างเมื่องานไม่ได้ใช้เกณฑ์แยกด้าน
    similarity: SimilarityTotals


class ReportRow(RosterRow):
    state: Literal["on_time", "late", "missing", "not_yet"]
    # คะแนนที่ได้ต่อด้าน และคะแนนที่ถูกหัก เฉพาะงานที่ใช้เกณฑ์แยกด้าน
    components: dict[str, float] | None = None
    deducted: float | None = None


class MyResult(BaseModel):
    assignment_id: int
    course_code: str
    course_name: str
    title: str
    max_score: int
    due_at: datetime | None
    state: Literal["on_time", "late", "missing", "not_yet"]
    submission_id: int | None
    attempts: int
    submitted_at: datetime | None
    status: str | None
    score: float | None


class MyReport(BaseModel):
    totals: WorkTotals
    items: list[MyResult]


class ExportIn(InputModel):
    format: Literal["xlsx", "pdf"]
    assignment_id: int | None = Field(default=None, ge=1, le=MAX_ID)
    section_id: int | None = Field(default=None, ge=1, le=MAX_ID)


class ExportOut(BaseModel):
    id: int
    format: str
    status: str
    title: str
    section_name: str | None
    created_at: datetime
    expires_at: datetime | None
    size: int | None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    target_id: int
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None


class NotificationPage(Page[NotificationOut]):
    unread: int


class SystemSettings(InputModel):
    """ทุกค่ามีผลทันทีโดยไม่ต้องเปิดระบบใหม่"""

    submit_limit: int = Field(default=30, ge=5, le=300)  # ครั้งต่อคนใน 15 นาที
    reminder_hours: int = Field(default=24, ge=1, le=168)
    auto_similarity: bool = True
    export_days: int = Field(default=7, ge=1, le=60)
