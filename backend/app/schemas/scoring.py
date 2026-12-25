from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel

from app.schemas.assignment import FileOut, Language
from app.schemas.course import StudentOut
from app.schemas.rubric import Rubric


class ReferenceOut(BaseModel):
    language: Language
    solution: int
    files: list[FileOut]


class RubricOut(BaseModel):
    rubric: Rubric | None
    version: int
    can_edit: bool
    references: list[ReferenceOut]
    # ภาษาที่รับแต่ยังไม่มีเฉลยอ้างอิง
    missing_references: list[Language]


class ExampleOut(BaseModel):
    name: Literal["perfect", "half", "broken", "empty", "late"]
    score: float
    breakdown: dict[str, Any]


class PreviewRow(BaseModel):
    submission_id: int
    student: StudentOut
    attempt: int
    before: float | None
    after: float
    is_overridden: bool
    breakdown: dict[str, Any]


class PreviewOut(BaseModel):
    status: Literal["queued", "running", "done", "failed"]
    rubric: Rubric
    created_at: AwareDatetime
    rows: list[PreviewRow]
