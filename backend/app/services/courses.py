"""สิทธิ์ของวิชาและกลุ่มเรียน

- admin จัดการได้ทั้งหมด
- เจ้าของวิชาแก้ข้อมูลวิชา สร้างงาน และเพิ่มกลุ่มที่ตนสอน
- อาจารย์ประจำกลุ่มจัดการได้เฉพาะกลุ่มของตน แม้เจ้าของวิชาเป็นคนอื่น
- นักศึกษาเห็นเฉพาะวิชาและกลุ่มที่ตนเรียน
"""
import secrets
from typing import Any

from sqlalchemy import ColumnElement, Select, exists, func, or_, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Assignment, Course, Enrollment, Role, Section, TestCase, User
from app.schemas.common import PageParams
from app.schemas.course import (
    AssignmentIn,
    CourseIn,
    CourseOut,
    PersonOut,
    SectionIn,
    SectionOut,
    TestCaseIn,
    TestCaseOut,
)
from app.services import audit
from app.services.audit import Action
from app.services.pagination import paginate
from app.services.users import matches

# ตัดตัวที่อ่านสับสนออก (0 O 1 I) เหลือ 32 ตัว: 10 ตำแหน่ง = 50 บิต
JOIN_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class NotFound(Exception):
    pass


class Forbidden(Exception):
    pass


class Rejected(Exception):
    """คำขอขัดกับสถานะปัจจุบัน ข้อความแสดงให้ผู้ใช้ได้"""


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(10))


# ---------- สิทธิ์ ----------

def can_edit_course(user: User, course: Course) -> bool:
    return user.role == "admin" or (user.role == "teacher" and course.teacher_id == user.id)


def can_manage_section(user: User, section: Section) -> bool:
    return user.role == "admin" or (user.role == "teacher" and section.teacher_id == user.id)


def _sees_section(user: User) -> ColumnElement[bool]:
    if user.role == "admin":
        return true()
    if user.role == "teacher":
        return Section.teacher_id == user.id
    return exists().where(Enrollment.section_id == Section.id, Enrollment.user_id == user.id)


def _sees_course(user: User) -> ColumnElement[bool]:
    if user.role == "admin":
        return true()
    through_section = exists().where(Section.course_id == Course.id, _sees_section(user))
    if user.role == "teacher":
        return or_(Course.teacher_id == user.id, through_section)
    return through_section


def visible_courses(user: User) -> Select[Any]:
    return (
        select(Course).options(joinedload(Course.teacher))
        .where(_sees_course(user)).order_by(Course.id.desc())
    )


def visible_sections(user: User) -> Select[Any]:
    return select(Section).where(_sees_section(user))


def get_course(db: Session, user: User, course_id: int, *, manage: bool = False) -> Course:
    """คืนวิชาเมื่อผู้ใช้มีสิทธิ์เท่านั้น ทุก endpoint ของวิชาต้องผ่านฟังก์ชันนี้"""
    course = db.get(Course, course_id)
    if course is None:
        raise NotFound
    if can_edit_course(user, course):
        return course
    if manage or not db.scalar(
        select(exists().where(Course.id == course_id, _sees_course(user)))
    ):
        raise Forbidden
    return course


def get_section(db: Session, user: User, section_id: int, *, manage: bool = False) -> Section:
    """เช่นเดียวกับ get_course แต่สำหรับกลุ่มเรียน"""
    section = db.get(Section, section_id)
    if section is None:
        raise NotFound
    if can_manage_section(user, section):
        return section
    if manage or not db.scalar(
        select(exists().where(Section.id == section_id, _sees_section(user)))
    ):
        raise Forbidden
    return section


def get_assignment(
    db: Session, user: User, assignment_id: int, *, manage: bool = False
) -> tuple[Assignment, Course]:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFound
    return assignment, get_course(db, user, assignment.course_id, manage=manage)


# ---------- วิชา ----------

def course_out(user: User, course: Course) -> CourseOut:
    return CourseOut(
        id=course.id, code=course.code, name=course.name, is_closed=course.is_closed,
        teacher=PersonOut.model_validate(course.teacher), can_edit=can_edit_course(user, course),
    )


def list_courses(
    db: Session, user: User, page: PageParams, search: str
) -> tuple[list[Course], int]:
    stmt = visible_courses(user)
    if word := search.strip():
        stmt = stmt.where(or_(
            Course.code.icontains(word, autoescape=True),
            Course.name.icontains(word, autoescape=True),
        ))
    return paginate(db, stmt, page)


def create_course(db: Session, user: User, data: CourseIn, ip: str) -> Course:
    teacher_id = user.id
    if data.teacher_id is not None and data.teacher_id != user.id:
        teacher_id = _new_teacher(db, user, data.teacher_id)
    course = Course(code=data.code, name=data.name, teacher_id=teacher_id)
    db.add(course)
    audit.record(
        db, Action.COURSE_CREATED, ip=ip, actor_id=user.id, detail={"course": data.code}
    )
    db.commit()
    return course


def update_course(db: Session, user: User, course: Course, data: CourseIn, ip: str) -> Course:
    course.code, course.name = data.code, data.name
    if data.teacher_id is not None and data.teacher_id != course.teacher_id:
        course.teacher_id = _new_teacher(db, user, data.teacher_id)
    audit.record(
        db, Action.COURSE_UPDATED, ip=ip, actor_id=user.id, detail={"course": course.code}
    )
    db.commit()
    return course


def set_course_closed(db: Session, user: User, course: Course, closed: bool, ip: str) -> Course:
    if course.is_closed != closed:
        course.is_closed = closed
        audit.record(
            db, Action.COURSE_STATUS_CHANGED, ip=ip, actor_id=user.id,
            detail={"course": course.code, "is_closed": closed},
        )
        db.commit()
    return course


def _new_teacher(db: Session, user: User, teacher_id: int) -> int:
    if user.role != "admin":
        raise Forbidden
    teacher = db.get(User, teacher_id)
    if teacher is None or not teacher.is_active or teacher.role == "student":
        raise Rejected("ผู้สอนต้องเป็นอาจารย์หรือผู้ดูแลระบบที่เปิดใช้งานอยู่")
    return teacher.id


# ---------- กลุ่มเรียน ----------

def list_sections(
    db: Session, user: User, page: PageParams, course: Course | None = None
) -> tuple[list[SectionOut], int]:
    stmt = (
        visible_sections(user)
        .options(joinedload(Section.course), joinedload(Section.teacher))
        .order_by(Section.id.desc())
    )
    if course:
        stmt = stmt.where(Section.course_id == course.id)
    sections, total = paginate(db, stmt, page)
    counts = dict(
        db.execute(
            select(Enrollment.section_id, func.count())
            .where(Enrollment.section_id.in_([section.id for section in sections]))
            .group_by(Enrollment.section_id)
        ).all()
    )
    return [section_out(user, s, counts.get(s.id, 0)) for s in sections], total


def one_section_out(db: Session, user: User, section: Section) -> SectionOut:
    count = db.scalar(select(func.count()).where(Enrollment.section_id == section.id)) or 0
    return section_out(user, section, count)


def section_out(user: User, section: Section, student_count: int) -> SectionOut:
    manages = can_manage_section(user, section)
    return SectionOut(
        id=section.id, course_id=section.course_id, course_code=section.course.code,
        course_name=section.course.name, name=section.name, term=section.term,
        teacher=PersonOut.model_validate(section.teacher), is_closed=section.is_closed,
        course_closed=section.course.is_closed, can_manage=manages,
        join_code=section.join_code if manages else None,
        student_count=student_count if manages else None,
    )


def create_section(db: Session, user: User, course: Course, data: SectionIn, ip: str) -> Section:
    teacher_id = user.id
    if data.teacher_id is not None and data.teacher_id != user.id:
        teacher_id = _new_teacher(db, user, data.teacher_id)
    section = Section(
        course_id=course.id, teacher_id=teacher_id, name=data.name, term=data.term,
        join_code=new_join_code(),
    )
    db.add(section)
    _record(db, Action.SECTION_CREATED, user, course, data.name, ip)
    _commit_section(db)
    return section


def update_section(db: Session, user: User, section: Section, data: SectionIn, ip: str) -> Section:
    section.name, section.term = data.name, data.term
    if data.teacher_id is not None and data.teacher_id != section.teacher_id:
        section.teacher_id = _new_teacher(db, user, data.teacher_id)
    _record(db, Action.SECTION_UPDATED, user, section.course, section.name, ip)
    _commit_section(db)
    return section


def set_section_closed(
    db: Session, user: User, section: Section, closed: bool, ip: str
) -> Section:
    if section.is_closed != closed:
        section.is_closed = closed
        _record(
            db, Action.SECTION_STATUS_CHANGED, user, section.course, section.name, ip,
            is_closed=closed,
        )
        db.commit()
    return section


def set_join_code(db: Session, user: User, section: Section, enabled: bool, ip: str) -> Section:
    """เปิดหรือสุ่มรหัสใหม่ รหัสเดิมใช้ไม่ได้ทันที"""
    section.join_code = new_join_code() if enabled else None
    action = Action.JOIN_CODE_CHANGED if enabled else Action.JOIN_CODE_DISABLED
    _record(db, action, user, section.course, section.name, ip)
    db.commit()
    return section


def _commit_section(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Rejected("วิชานี้มีกลุ่มชื่อเดียวกันในภาคเรียนนี้แล้ว") from error


def _record(
    db: Session, action: Action, user: User, course: Course, section: str, ip: str,
    target_user_id: int | None = None, **detail: Any,
) -> None:
    audit.record(
        db, action, ip=ip, actor_id=user.id, target_user_id=target_user_id,
        detail={"course": course.code, "section": section, **detail},
    )


# ---------- นักศึกษาในกลุ่ม ----------

def list_students(
    db: Session, section: Section, page: PageParams, search: str
) -> tuple[list[User], int]:
    stmt = (
        select(User).join(Enrollment, Enrollment.user_id == User.id)
        .where(Enrollment.section_id == section.id, matches(search))
        .order_by(User.student_code.nulls_last(), User.id)
    )
    return paginate(db, stmt, page)


def join_section(db: Session, user: User, join_code: str, ip: str) -> Section:
    section = db.scalar(select(Section).where(Section.join_code == join_code))
    if section is None:
        raise NotFound
    _enroll(db, section, user)
    _record(db, Action.STUDENT_JOINED, user, section.course, section.name, ip)
    db.commit()
    return section


def add_student(db: Session, user: User, section: Section, student: str, ip: str) -> User:
    found = db.scalar(
        select(User).join(User.role_ref).where(
            or_(User.email == student.lower(), User.student_code == student),
            Role.name == "student", User.is_active,
        )
    )
    if found is None:
        raise Rejected("ไม่พบนักศึกษาที่เปิดใช้งานอยู่ด้วยอีเมลหรือรหัสนี้")
    _enroll(db, section, found)
    _record(db, Action.STUDENT_ADDED, user, section.course, section.name, ip, found.id)
    db.commit()
    return found


def remove_student(db: Session, user: User, section: Section, student_id: int, ip: str) -> None:
    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.section_id == section.id, Enrollment.user_id == student_id
        )
    )
    if enrollment is None:
        raise NotFound
    db.delete(enrollment)
    _record(db, Action.STUDENT_REMOVED, user, section.course, section.name, ip, student_id)
    db.commit()


def lock_open_section(db: Session, section_id: int) -> Section:
    """ล็อกวิชาก่อนเพิ่มนักศึกษา เพื่อไม่ให้ปิดวิชาหรือเข้าสองกลุ่มพร้อมกันได้"""
    section = db.get(Section, section_id)
    if section is None:
        raise NotFound
    db.execute(select(Course.id).where(Course.id == section.course_id).with_for_update())
    db.refresh(section, with_for_update=True)
    db.refresh(section.course)
    if section.is_closed or section.course.is_closed:
        raise Rejected("วิชาหรือกลุ่มนี้ปิดแล้ว จึงเพิ่มนักศึกษาไม่ได้")
    return section


def _enroll(db: Session, section: Section, student: User) -> None:
    code = section.join_code
    lock_open_section(db, section.id)
    if section.join_code != code:  # รหัสถูกเปลี่ยนหรือปิดระหว่างรอ
        raise NotFound
    existing = db.scalar(
        select(Section.name).join(Enrollment, Enrollment.section_id == Section.id)
        .where(Section.course_id == section.course_id, Enrollment.user_id == student.id)
    )
    if existing:
        raise Rejected(f"นักศึกษาอยู่ในวิชานี้แล้ว ({existing})")
    db.add(Enrollment(section_id=section.id, user_id=student.id))


# ---------- งาน ----------

def create_assignment(db: Session, course: Course, data: AssignmentIn) -> Assignment:
    values = data.model_dump()
    values["allowed_languages"] = ",".join(data.allowed_languages)
    return _save(db, Assignment(course_id=course.id, **values))


def create_test_case(db: Session, assignment: Assignment, data: TestCaseIn) -> TestCase:
    return _save(db, TestCase(assignment_id=assignment.id, **data.model_dump()))


def test_case_out(case: TestCase, *, reveal: bool) -> TestCaseOut:
    """ผู้ที่แก้วิชาไม่ได้เห็นว่ามี test case ที่ซ่อนอยู่ แต่ไม่ได้รับข้อมูลข้างใน"""
    out = TestCaseOut.model_validate(case)
    if case.is_hidden and not reveal:
        out.input_data = out.expected_output = None
    return out


def _save[T](db: Session, item: T) -> T:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
