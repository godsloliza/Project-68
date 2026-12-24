"""ข้อมูลสำหรับทดสอบโหลด รันใน container api ของชุดทดสอบเท่านั้น ห้ามใช้กับข้อมูลจริง

อ่านรหัสผ่านจาก LOAD_PASSWORD และจำนวนวินาทีถึงกำหนดส่งจาก LOAD_DUE
"""
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import Assignment, Course, Enrollment, Schedule, Section, TestCase, User
from app.services.users import get_role

STUDENTS = 100
now = datetime.now(UTC)
hashed = hash_password(os.environ["LOAD_PASSWORD"])

with SessionLocal() as db:
    if db.scalar(select(func.count()).select_from(User)):
        raise SystemExit("ฐานข้อมูลนี้มีผู้ใช้แล้ว")

    def user(name: str, role: str) -> User:
        made = User(email=f"{name}@example.com", password_hash=hashed, full_name=name,
                    role_ref=get_role(db, role))
        db.add(made)
        return made

    user("admin", "admin")
    teacher = user("teacher", "teacher")
    students = [user(f"s{number:03}", "student") for number in range(STUDENTS)]
    db.flush()
    course = Course(code="LOAD1", name="ทดสอบโหลด", teacher_id=teacher.id)
    db.add(course)
    db.flush()
    section = Section(course_id=course.id, name="1", term="1/2569", teacher_id=teacher.id)
    work = Assignment(
        course_id=course.id, title="ผลบวก", description="บวกเลขสองจำนวน", status="published",
        allowed_languages="python,c,cpp,java,csharp")
    db.add_all([section, work])
    db.flush()
    db.add(Schedule(assignment_id=work.id, section_id=section.id, opens_at=now,
                    due_at=now + timedelta(seconds=int(os.environ["LOAD_DUE"]))))
    db.add_all(Enrollment(section_id=section.id, user_id=item.id) for item in students)
    db.add_all(TestCase(assignment_id=work.id, position=number, input_data=f"{number} 2",
                        expected_output=str(number + 2)) for number in (1, 2))
    db.commit()
    print(work.id, section.id)
