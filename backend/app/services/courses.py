import secrets
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Assignment, Course, Enrollment, TestCase, User
from app.schemas.course import (
    AssignmentIn,
    CourseIn,
    CourseOut,
    TestCaseIn,
    TestCaseOut,
)

# ตัดตัวที่อ่านสับสนออก (0 O 1 I) เหลือ 32 ตัว: 10 ตำแหน่ง = 50 บิต
JOIN_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class NotFound(Exception):
    pass


class Forbidden(Exception):
    pass


class AlreadyEnrolled(Exception):
    pass


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(10))


def can_manage(user: User, course: Course) -> bool:
    return user.role == "admin" or (user.role == "teacher" and course.teacher_id == user.id)


def get_course(db: Session, user: User, course_id: int, *, manage: bool = False) -> Course:
    """คืนวิชาเมื่อผู้ใช้มีสิทธิ์เท่านั้น ทุก endpoint ของวิชาต้องผ่านฟังก์ชันนี้"""
    course = db.get(Course, course_id)
    if course is None:
        raise NotFound
    if can_manage(user, course):
        return course
    if manage or user.role != "student" or not _is_enrolled(db, user, course):
        raise Forbidden
    return course


def get_assignment(
    db: Session, user: User, assignment_id: int, *, manage: bool = False
) -> tuple[Assignment, Course]:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFound
    return assignment, get_course(db, user, assignment.course_id, manage=manage)


def _is_enrolled(db: Session, user: User, course: Course) -> bool:
    return db.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == course.id, Enrollment.user_id == user.id
        )
    ) is not None


def visible_courses(user: User) -> Select[Any]:
    stmt = select(Course).order_by(Course.id.desc())
    if user.role == "admin":
        return stmt
    if user.role == "teacher":
        return stmt.where(Course.teacher_id == user.id)
    return stmt.join(Enrollment, Enrollment.course_id == Course.id).where(
        Enrollment.user_id == user.id
    )


def course_out(user: User, course: Course) -> CourseOut:
    return CourseOut(
        id=course.id, code=course.code, name=course.name, teacher_id=course.teacher_id,
        join_code=course.join_code if can_manage(user, course) else None,
    )


def create_course(db: Session, user: User, data: CourseIn) -> Course:
    course = Course(**data.model_dump(), teacher_id=user.id, join_code=new_join_code())
    return _save(db, course)


def join_course(db: Session, user: User, join_code: str) -> Course:
    course = db.scalar(select(Course).where(Course.join_code == join_code))
    if course is None:
        raise NotFound
    db.add(Enrollment(course_id=course.id, user_id=user.id))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise AlreadyEnrolled from error
    return course


def create_assignment(db: Session, course: Course, data: AssignmentIn) -> Assignment:
    values = data.model_dump()
    values["allowed_languages"] = ",".join(data.allowed_languages)
    return _save(db, Assignment(course_id=course.id, **values))


def create_test_case(db: Session, assignment: Assignment, data: TestCaseIn) -> TestCase:
    return _save(db, TestCase(assignment_id=assignment.id, **data.model_dump()))


def test_case_out(case: TestCase, *, reveal: bool) -> TestCaseOut:
    """นักศึกษาเห็นว่ามี test case ที่ซ่อนอยู่ แต่ไม่ได้รับข้อมูลข้างใน"""
    out = TestCaseOut.model_validate(case)
    if case.is_hidden and not reveal:
        out.input_data = out.expected_output = None
    return out


def _save[T](db: Session, item: T) -> T:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
