from datetime import datetime
from pydantic import BaseModel, Field


class CourseIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=255)


class CourseOut(BaseModel):
    id: int
    code: str
    name: str
    teacher_id: int
    model_config = {"from_attributes": True}


class ProblemIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str
    allowed_languages: str = "python,cpp,java"
    time_limit_ms: int = Field(default=1000, ge=100, le=10000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)
    deadline: datetime | None = None


class ProblemOut(ProblemIn):
    id: int
    course_id: int
    model_config = {"from_attributes": True}


class TestCaseIn(BaseModel):
    input_data: str
    expected_output: str
    is_hidden: bool = False


class TestCaseOut(BaseModel):
    id: int
    problem_id: int
    input_data: str | None
    expected_output: str | None
    is_hidden: bool