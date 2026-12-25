from pydantic import BaseModel

from app.schemas.assignment import Language
from app.schemas.course import StudentOut
from app.schemas.report import MyResult, WorkTotals
from app.schemas.similarity import Level, MemberOut, Review


class StudentRow(BaseModel):
    """นักศึกษาหนึ่งคนในรายชื่อ นับจากการส่งครั้งล่าสุดของแต่ละงาน"""

    student: StudentOut
    expected: int  # งานที่เปิดให้แล้ว
    submitted: int
    passed: int
    average_percent: float | None


class StudentSection(BaseModel):
    id: int
    name: str
    term: str
    course_code: str
    course_name: str


class StudentWork(MyResult):
    section_name: str
    language: Language | None
    # ของการส่งครั้งล่าสุด ว่างเมื่อไม่ได้รันกับ test case เช่นคอมไพล์ไม่ผ่าน
    tests_passed: int | None
    tests_total: int | None
    tests_percent: float | None


class StudentPair(BaseModel):
    id: int
    assignment_id: int
    assignment_title: str
    language: Language
    other: MemberOut
    level: Level | None
    average: float | None
    structure: float | None
    is_identical: bool
    review: Review


class StudentDetailOut(BaseModel):
    student: StudentOut
    sections: list[StudentSection]
    totals: WorkTotals
    work: list[StudentWork]
    # งานของคนนี้ที่วิเคราะห์ความคล้ายแล้ว ศูนย์แปลว่ายังไม่รู้ ไม่ใช่ไม่พบ
    analysed: int
    similar: list[StudentPair]
