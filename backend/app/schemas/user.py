from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

from app.core.security import MAX_PASSWORD_BYTES
from app.schemas.common import InputModel

RoleName = Literal["student", "teacher", "admin"]


def _fits_bcrypt(value: str) -> str:
    if len(value.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError(f"password must be at most {MAX_PASSWORD_BYTES} bytes")
    return value


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]
Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


StudentCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9-]*$", max_length=20),
]


def _blank_is_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


OptionalStudentCode = Annotated[StudentCode | None, BeforeValidator(_blank_is_none)]


class RegisterIn(InputModel):
    email: Email
    password: NewPassword
    full_name: FullName


class LoginIn(InputModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=1024)


class ProfileIn(InputModel):
    full_name: FullName


class PasswordIn(InputModel):
    current_password: str = Field(max_length=1024)
    new_password: NewPassword


class UserEdit(InputModel):
    email: Email
    full_name: FullName
    student_code: OptionalStudentCode = None


class UserCreate(UserEdit):
    role: RoleName


class RoleIn(InputModel):
    role: RoleName


class StatusIn(InputModel):
    is_active: bool


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    avatar: str | None  # เลขรุ่นของรูป ว่างเมื่อไม่มีรูป
    student_code: str | None
    role: RoleName
    is_active: bool
    must_change_password: bool
    created_at: datetime


class TemporaryPasswordOut(BaseModel):
    """รหัสผ่านชั่วคราวส่งกลับครั้งเดียว ระบบเก็บเฉพาะ hash"""

    user: UserOut
    temporary_password: str


class ImportRow(BaseModel):
    line: int
    email: str
    full_name: str
    student_code: str | None
    errors: list[str]


class ImportPreview(BaseModel):
    rows: list[ImportRow]
    valid: int
    invalid: int
