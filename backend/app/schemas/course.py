from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
)

from app.schemas.common import MAX_ID, InputModel

Language = Literal["python", "c", "cpp", "java", "csharp"]


def _text(maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class CourseIn(InputModel):
    code: Annotated[str, _text(20)]
    name: Annotated[str, _text(255)]
    teacher_id: Annotated[int, Field(ge=1, le=MAX_ID)] | None = None  # เฉพาะ admin


class CourseOut(BaseModel):
    id: int
    code: str
    name: str
    is_closed: bool
    teacher: PersonOut
    can_edit: bool


class ClosedIn(InputModel):
    is_closed: bool


class SectionIn(InputModel):
    name: Annotated[str, _text(50)]
    term: Annotated[str, _text(20)]
    teacher_id: Annotated[int, Field(ge=1, le=MAX_ID)] | None = None  # เฉพาะ admin


class SectionOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_name: str
    name: str
    term: str
    teacher: PersonOut
    is_closed: bool
    course_closed: bool
    can_manage: bool
    # สองค่านี้มีเฉพาะผู้ดูแลกลุ่ม
    join_code: str | None
    student_count: int | None


class JoinIn(InputModel):
    join_code: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=16)
    ]


class StudentIn(InputModel):
    student: Annotated[str, _text(255)]  # อีเมลหรือรหัสนักศึกษา


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    student_code: str | None
    is_active: bool


class AssignmentIn(InputModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    description: str
    allowed_languages: Annotated[
        list[Language], Field(min_length=1), AfterValidator(lambda v: list(dict.fromkeys(v)))
    ] = ["python", "cpp", "java"]
    time_limit_ms: int = Field(default=1000, ge=100, le=10000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)
    deadline: AwareDatetime | None = None


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    title: str
    description: str
    allowed_languages: Annotated[
        list[str], BeforeValidator(lambda v: v.split(",") if isinstance(v, str) else v)
    ]
    time_limit_ms: int
    memory_limit_mb: int
    deadline: AwareDatetime | None


class TestCaseIn(InputModel):
    __test__ = False
    input_data: str
    expected_output: str
    is_hidden: bool = False


class TestCaseOut(BaseModel):
    __test__ = False
    model_config = ConfigDict(from_attributes=True)

    id: int
    assignment_id: int
    input_data: str | None
    expected_output: str | None
    is_hidden: bool
