from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

from app.schemas.common import InputModel
from app.schemas.course import PersonOut, StudentOut

AiPolicy = Literal["forbidden", "declare", "allowed"]
AiLevel = Literal["high", "some", "low"]
AiGroup = Literal["high", "some", "low", "unrated", "waiting", "traces"]
AiReview = Literal["new", "cleared", "talk"]


class AiReviewIn(InputModel):
    review: AiReview
    note: Annotated[str, StringConstraints(max_length=2000, strip_whitespace=True)] = ""


class StyleChange(BaseModel):
    """ลักษณะการเขียนที่ต่างจากทุกงานก่อนหน้าของนักศึกษาคนเดียวกันอย่างชัดเจน"""

    name: str
    value: float
    low: float
    high: float


class AiCheckOut(BaseModel):
    """ผลที่ผู้สอนเห็น percent เป็นค่าประมาณว่าคล้ายโค้ดที่ AI เขียน ไม่ใช่สัดส่วนที่ AI เขียน"""

    model_config = ConfigDict(from_attributes=True)

    submission_id: int
    status: str
    outcome: str | None
    percent: float | None
    level: AiLevel | None
    model_version: str
    reasons: list[dict[str, Any]]
    traces: list[dict[str, Any]]
    earlier: int  # จำนวนงานก่อนหน้าที่ใช้เทียบ
    changes: list[StyleChange]
    review: AiReview
    note: str
    reviewer: PersonOut | None
    reviewed_at: AwareDatetime | None
    finished_at: AwareDatetime | None


class AiCheckRow(BaseModel):
    submission_id: int
    student: StudentOut
    section_name: str | None
    assignment_id: int
    assignment_title: str
    course_code: str
    course_name: str
    policy: AiPolicy | None
    language: str
    status: str
    outcome: str | None
    percent: float | None
    level: AiLevel | None
    traces: int
    review: AiReview


class AiCounts(BaseModel):
    """นับจากการส่งครั้งล่าสุดของแต่ละคนในแต่ละงาน"""

    submitted: int
    high: int
    some: int
    low: int
    unrated: int  # ตรวจแล้วแต่ประเมินไม่ได้
    waiting: int
    traces: int  # พบข้อความที่อาจหลงเหลือจากการคุยกับ AI นับซ้อนกับช่องอื่นได้


class AiWork(AiCounts):
    assignment_id: int
    title: str
    course_id: int
    course_code: str
    course_name: str


class AiSummary(AiCounts):
    assignments: list[AiWork]


class AiStarted(BaseModel):
    queued: int
