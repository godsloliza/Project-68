from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.schemas.ai_check import AiPolicy
from app.schemas.common import MAX_ID, InputModel
from app.schemas.course import StudentOut, text
from app.schemas.judging import AnalysisOut, CheckOut
from app.schemas.rubric import RubricSummary

Language = Literal["python", "c", "cpp", "java", "csharp"]
AssignmentStatus = Literal["draft", "published", "closed"]
CompareMode = Literal["trim", "exact", "numeric"]
# upcoming ยังไม่เปิด / open รับส่ง / late รับส่งช้า / ended ไม่รับแล้ว
Phase = Literal["upcoming", "open", "late", "ended"]

Languages = Annotated[
    list[str], BeforeValidator(lambda v: v.split(",") if isinstance(v, str) else v)
]
TestData = Annotated[str, StringConstraints(max_length=200_000)]


class AssignmentIn(InputModel):
    title: Annotated[str, text(255)]
    description: Annotated[str, StringConstraints(max_length=50_000)]
    allowed_languages: Annotated[
        list[Language], Field(min_length=1), AfterValidator(lambda v: list(dict.fromkeys(v)))
    ]
    max_score: int = Field(default=100, ge=1, le=1000)
    late_penalty_percent: int = Field(default=0, ge=0, le=100)
    max_attempts: int | None = Field(default=None, ge=1, le=1000)
    time_limit_ms: int = Field(default=1000, ge=100, le=10000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)
    ai_policy: AiPolicy | None = None


class StatusIn(InputModel):
    status: Literal["published", "closed"]


class ScheduleIn(InputModel):
    opens_at: AwareDatetime
    due_at: AwareDatetime | None = None
    late_until: AwareDatetime | None = None

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.due_at and self.due_at <= self.opens_at:
            raise ValueError("due_at must be after opens_at")
        if self.late_until and (self.due_at is None or self.late_until <= self.due_at):
            raise ValueError("late_until must be after due_at")
        return self


class ScheduleOut(BaseModel):
    section_id: int
    section_name: str
    term: str
    student_count: int
    submitted_count: int
    # ว่างทั้งหมดเมื่อยังไม่ได้กำหนดเวลาให้กลุ่มนี้
    opens_at: AwareDatetime | None
    due_at: AwareDatetime | None
    late_until: AwareDatetime | None
    phase: Phase | None


class AssignmentOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_name: str
    title: str
    description: str
    allowed_languages: Languages
    status: AssignmentStatus
    max_score: int
    late_penalty_percent: int
    max_attempts: int | None
    time_limit_ms: int
    memory_limit_mb: int
    ai_policy: AiPolicy | None = None
    can_edit: bool
    rubric: RubricSummary | None = None  # ว่างเมื่อให้คะแนนจาก test case อย่างเดียว
    # ของนักศึกษา: เวลาของกลุ่มตัวเอง และการส่งล่าสุด
    opens_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    late_until: AwareDatetime | None = None
    phase: Phase | None = None
    attempts: int = 0
    last_submitted_at: AwareDatetime | None = None
    last_submission_id: int | None = None
    last_status: str | None = None
    score: float | None = None
    # ของผู้สอน: รวมเฉพาะกลุ่มที่ดูแล
    student_count: int = 0
    submitted_count: int = 0
    unscheduled_sections: int = 0


class TestCaseIn(InputModel):
    __test__ = False
    input_data: TestData
    expected_output: TestData
    is_hidden: bool = False
    weight: int = Field(default=1, ge=0, le=100)
    compare_mode: CompareMode = "trim"
    tolerance: float | None = Field(default=None, gt=0, le=1e6, allow_inf_nan=False)

    @model_validator(mode="after")
    def tolerance_only_for_numbers(self) -> Self:
        if (self.compare_mode == "numeric") != (self.tolerance is not None):
            raise ValueError("tolerance is required for numeric mode only")
        return self


class TestCaseOrderIn(InputModel):
    __test__ = False
    ids: Annotated[list[Annotated[int, Field(ge=1, le=MAX_ID)]], Field(max_length=200)]


class TestCaseOut(BaseModel):
    __test__ = False
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    # ว่างเมื่อเป็น test case ที่ซ่อนและผู้ขอเป็นนักศึกษา
    input_data: str | None
    expected_output: str | None
    is_hidden: bool
    weight: int
    compare_mode: CompareMode
    tolerance: float | None


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    path: str
    size: int
    sha256: str


class FileContentOut(BaseModel):
    content: str
    truncated: bool


class SubmissionOut(BaseModel):
    id: int
    assignment_id: int
    assignment_title: str
    course_code: str
    max_score: int
    section_name: str | None
    student: StudentOut
    attempt: int
    is_latest: bool
    language: Language
    status: str  # queued จนกว่าจะตรวจเสร็จ แล้วเป็นผลตรวจ
    # ครั้งที่กำลังตรวจซ้ำยังแสดงคะแนนเดิม
    score: float | None
    auto_score: float | None
    is_overridden: bool
    outdated: bool
    is_late: bool
    late_penalty_percent: int
    submitted_at: AwareDatetime


class SubmissionDetailOut(SubmissionOut):
    files: list[FileOut]
    check: CheckOut | None
    analysis: AnalysisOut | None
    # ที่มาของคะแนนอัตโนมัติ เฉพาะงานที่ใช้เกณฑ์แยกด้าน
    breakdown: dict[str, Any] | None = None
    override_reason: str
    feedback: str


class RosterRow(BaseModel):
    student: StudentOut
    section_name: str
    attempts: int
    submission_id: int | None
    submitted_at: AwareDatetime | None
    is_late: bool | None
    status: str | None
    language: Language | None
    score: float | None
