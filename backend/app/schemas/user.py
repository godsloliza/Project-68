from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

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


class RoleIn(InputModel):
    role: RoleName


class StatusIn(InputModel):
    is_active: bool


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: RoleName
    is_active: bool
    created_at: datetime
