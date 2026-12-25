from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import MAX_ID, InputModel


def text(maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    avatar: str | None = None  # เลขรุ่นของรูป


class CourseIn(InputModel):
    code: Annotated[str, text(20)]
    name: Annotated[str, text(255)]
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
    name: Annotated[str, text(50)]
    term: Annotated[str, text(20)]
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
    student: Annotated[str, text(255)]  # อีเมลหรือรหัสนักศึกษา


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    avatar: str | None = None
    student_code: str | None
    is_active: bool
