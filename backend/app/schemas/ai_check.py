from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

from app.schemas.common import InputModel
from app.schemas.course import PersonOut, StudentOut

AiPolicy = Literal["forbidden", "declare", "allowed"]
AiLevel = Literal["high", "some", "low"]
AiGroup = Literal["high", "some", "low", "unrated", "waiting", "traces", "untraced"]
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


class Style(BaseModel):
    """ผลการเทียบสไตล์กับงานก่อนหน้า และเหตุผลเมื่อยังเทียบไม่ได้

    unread อ่านโค้ดนี้ไม่ได้หรือสั้นเกินไป, few งานก่อนหน้าไม่พอ, waiting กำลังตรวจงานก่อนหน้า,
    unchecked งานก่อนหน้ายังไม่ได้ตรวจ, unusable งานก่อนหน้าสั้นเกินไป, same, changed
    """

    state: Literal["unread", "few", "waiting", "unchecked", "unusable", "same", "changed"]
    sent: int  # งานก่อนหน้าภาษาเดียวกันที่ส่งไว้
    usable: int  # ในจำนวนนั้นใช้เทียบได้ เมื่อเทียบแล้วคือจำนวนที่ใช้จริง
    unchecked: int
    changes: list[StyleChange] = []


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
    style: Style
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
    style: Style
    review: AiReview


class AiCounts(BaseModel):
    """นับจากการส่งครั้งล่าสุดของแต่ละคนในแต่ละงาน"""

    submitted: int
    high: int
    some: int
    low: int
    unrated: int  # ตรวจแล้วแต่ประเมินไม่ได้
    waiting: int
    # นับซ้อนกับช่องอื่นได้ พบและไม่พบข้อความที่อาจหลงเหลือจากการคุยกับ AI
    traces: int
    untraced: int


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
