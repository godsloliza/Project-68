from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.common import InputModel

Verdict = Literal[
    "accepted", "wrong_answer", "compile_error", "runtime_error", "time_limit", "memory_limit",
    "output_limit", "system_error",
]
JobStatus = Literal["queued", "compiling", "running", "done", "failed"]
Note = Annotated[str, StringConstraints(max_length=5000, strip_whitespace=True)]


class TestResultOut(BaseModel):
    __test__ = False
    position: int
    is_hidden: bool
    weight: int
    verdict: Verdict
    # ว่างทั้งหมดเมื่อเป็นชุดที่ซ่อนและผู้ขอเป็นนักศึกษา
    time_ms: int | None = None
    memory_kb: int | None = None
    input_data: str | None = None
    expected_output: str | None = None
    output: str | None = None
    error_output: str | None = None


class CheckOut(BaseModel):
    status: JobStatus
    done_tests: int
    total_tests: int
    # ผลครั้งล่าสุดที่ตรวจเสร็จ ยังอยู่ระหว่างที่กำลังตรวจซ้ำ
    verdict: Verdict | None
    compile_output: str
    finished_at: AwareDatetime | None
    outdated: bool
    results: list[TestResultOut]


class Issue(BaseModel):
    path: str
    line: int
    rule: str
    message: str


class AnalysisOut(BaseModel):
    """คำแนะนำคุณภาพโค้ด ไม่มีผลต่อคะแนน"""

    model_config = ConfigDict(from_attributes=True)
    status: Literal["queued", "running", "done", "failed"]
    tool: str
    version: str
    issues: list[Issue]


class TrialOut(BaseModel):
    id: int
    language: str
    created_at: AwareDatetime
    check: CheckOut


class GradeIn(InputModel):
    score: Decimal | None = Field(default=None, ge=0, max_digits=7, decimal_places=2)
    reason: Note = ""
    feedback: Note = ""

    @model_validator(mode="after")
    def override_needs_a_reason(self) -> Self:
        if self.score is not None and not self.reason:
            raise ValueError("reason is required")
        return self


class JudgingOut(BaseModel):
    """การส่งครั้งล่าสุดของนักศึกษาแต่ละคน"""

    latest: int
    waiting: int
    failed: int
    outdated: int


class RecheckOut(BaseModel):
    count: int


class JudgeLanguage(BaseModel):
    language: str
    version: str | None
    rule: str


class JudgeOut(BaseModel):
    online: bool
    languages: list[JudgeLanguage]
