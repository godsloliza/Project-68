"""นำเข้านักศึกษาจาก CSV: ตรวจทุกแถวก่อน แล้วบันทึกทั้งหมดหรือไม่บันทึกเลย"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, temporary_password
from app.models import Enrollment, Section, User
from app.schemas.user import ImportPreview, ImportRow, UserEdit
from app.services import audit, csv_files
from app.services.users import get_role, taken_error

MAX_BYTES = 256 * 1024
MAX_ROWS = 300
REQUIRED = {"email", "full_name"}
OPTIONAL = {"student_code"}
COLUMNS = ("email", "full_name", "student_code")
FIELD_ERRORS = {
    "email": "อีเมลไม่ถูกต้อง",
    "full_name": "ต้องมีชื่อ และยาวไม่เกิน 255 ตัวอักษร",
    "student_code": "รหัสนักศึกษาใช้ได้เฉพาะ A-Z 0-9 และ - ไม่เกิน 20 ตัว",
}


class InvalidRows(Exception):
    def __init__(self, preview: ImportPreview):
        self.preview = preview


@dataclass
class _Row:
    line: int
    raw: dict[str, str]
    data: UserEdit | None
    errors: list[str]


def template() -> bytes:
    return csv_files.write(COLUMNS, [])


def preview(db: Session, content: bytes) -> ImportPreview:
    return _to_preview(_check(db, content))


def run(db: Session, admin: User, content: bytes, section: Section | None, ip: str) -> bytes:
    """คืน CSV ที่มีรหัสผ่านชั่วคราว ซึ่งเป็นสำเนาเดียวที่มีอยู่"""
    rows = _check(db, content)
    if any(row.errors for row in rows):
        raise InvalidRows(_to_preview(rows))
    people = [row.data for row in rows if row.data]
    passwords = [temporary_password() for _ in people]
    with ThreadPoolExecutor(4) as pool:  # bcrypt ช้าโดยตั้งใจ และทำพร้อมกันได้
        hashes = list(pool.map(hash_password, passwords))

    student = get_role(db, "student")
    users = [
        User(**person.model_dump(), password_hash=hashed, must_change_password=True,
             role_ref=student)
        for person, hashed in zip(people, hashes, strict=True)
    ]
    db.add_all(users)
    try:
        db.flush()
    except IntegrityError as error:  # มีคนสร้างบัญชีเดียวกันระหว่างนี้
        db.rollback()
        raise taken_error(error) from error
    detail: dict[str, object] = {"count": len(users)}
    if section:
        db.add_all(Enrollment(section_id=section.id, user_id=user.id) for user in users)
        detail |= {"course": section.course.code, "section": section.name}
    audit.record(db, audit.Action.USERS_IMPORTED, ip=ip, actor_id=admin.id, detail=detail)
    db.commit()
    return csv_files.write(
        (*COLUMNS, "temporary_password"),
        [
            (person.email, person.full_name, person.student_code, password)
            for person, password in zip(people, passwords, strict=True)
        ],
    )


def _check(db: Session, content: bytes) -> list[_Row]:
    rows = [_parse(line, raw) for line, raw in csv_files.read(
        content, REQUIRED, OPTIONAL, MAX_ROWS)]
    valid = [row for row in rows if row.data]
    _find_repeats(valid)
    emails = {row.data.email for row in valid if row.data}
    codes = {row.data.student_code for row in valid if row.data and row.data.student_code}
    used_emails = set(db.scalars(select(User.email).where(func.lower(User.email).in_(emails))))
    used_codes = set(db.scalars(select(User.student_code).where(User.student_code.in_(codes))))
    for row in valid:
        assert row.data
        if row.data.email in used_emails:
            row.errors.append("อีเมลนี้มีบัญชีอยู่แล้ว")
        if row.data.student_code in used_codes:
            row.errors.append("รหัสนักศึกษานี้มีผู้ใช้แล้ว")
    return rows


def _parse(line: int, raw: dict[str, str]) -> _Row:
    try:
        return _Row(line, raw, UserEdit.model_validate(raw), [])
    except ValidationError as error:
        fields = dict.fromkeys(str(problem["loc"][0]) for problem in error.errors())
        return _Row(line, raw, None, [FIELD_ERRORS[field] for field in fields])


def _find_repeats(rows: list[_Row]) -> None:
    for field, label in (("email", "อีเมล"), ("student_code", "รหัสนักศึกษา")):
        first: dict[str, int] = {}
        for row in rows:
            value = getattr(row.data, field)
            if value and first.setdefault(value, row.line) != row.line:
                row.errors.append(f"{label}ซ้ำกับบรรทัด {first[value]}")


def _to_preview(rows: list[_Row]) -> ImportPreview:
    invalid = sum(bool(row.errors) for row in rows)
    return ImportPreview(
        rows=[
            ImportRow(
                line=row.line, email=row.raw.get("email", ""),
                full_name=row.raw.get("full_name", ""),
                student_code=row.raw.get("student_code") or None, errors=row.errors,
            )
            for row in rows
        ],
        valid=len(rows) - invalid, invalid=invalid,
    )
