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

from app.schemas.common import InputModel

Language = Literal["python", "c", "cpp", "java", "csharp"]


class CourseIn(InputModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class CourseOut(BaseModel):
    id: int
    code: str
    name: str
    teacher_id: int
    join_code: str | None  # มีค่าเฉพาะอาจารย์เจ้าของวิชาและ admin


class JoinIn(InputModel):
    join_code: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=16)
    ]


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
