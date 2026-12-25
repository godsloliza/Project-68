"""API สำหรับเทสต์ในเบราว์เซอร์: ฐานข้อมูล judge_e2e ใหม่ทุกครั้ง พร้อมบัญชีทดสอบ"""
import io
import os
import secrets
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]
SERVER = "postgresql+psycopg://judge:judge@127.0.0.1:55432/"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["DATABASE_URL"] = SERVER + "judge_e2e"
os.environ["REDIS_URL"] = "redis://127.0.0.1:56379/1"
os.environ["ALLOWED_ORIGINS"] = '["http://127.0.0.1:5174"]'
os.environ["COOKIE_SECURE"] = "false"
os.environ["SANDBOX_LABEL"] = "online-judge.test=e2e"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="judge-e2e-")

import guard
import similar_code
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text, update

from app.core import security
from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.main import app
from app.models import (
    AiCheck,
    Assignment,
    CodeAnalysis,
    Course,
    Section,
    SimilarityRun,
    Submission,
    User,
)
from app.services.users import get_role

guard.check(*(os.environ[name] for name in ("SECRET_KEY", "DATABASE_URL", "REDIS_URL")))
security.BCRYPT_ROUNDS = 4
PASSWORD = "e2e only password"  # ตรงกับ frontend/e2e/helpers.ts


# ชื่อสมมติทั้งหมด
STUDENTS = [
    ("mek", "ก้อนเมฆ ตัวอย่าง"), ("nam", "น้ำใส ตัวอย่าง"), ("din", "ดินสอ ตัวอย่าง"),
    ("fah", "ฟ้าใส ตัวอย่าง"), ("lom", "สายลม ตัวอย่าง"),
]
# วิชาสำหรับความคล้าย คนสุดท้ายอยู่อีกกลุ่มที่ผู้สอนคนอื่นดูแล
CLASSMATES = [
    ("one", "ใบเฟิร์น ตัวอย่าง"), ("two", "ภูผา ตัวอย่าง"), ("three", "ทะเล ตัวอย่าง"),
    ("four", "ตะวัน ตัวอย่าง"), ("five", "จันทร์เจ้า ตัวอย่าง"), ("six", "ดาวเหนือ ตัวอย่าง"),
]
ADD = """def main():
    # อ่านเลขสองจำนวน
    a, b = map(int, input().split())
    total = a + b
    print(total)


if __name__ == "__main__":
    main()
""".encode()
WRONG = b"""a, b = map(int, input().split())
print(abs(a) + abs(b))
"""
JAVA = b"""import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int count = 0;
        String word = in.next();
        if (word == "3") {
            System.out.println("three");
        }
        System.out.println(7);
    }
}
"""
PROBLEM = """อ่านจำนวนเต็มสองจำนวนจากบรรทัดเดียวกัน แล้วพิมพ์ผลบวก

ข้อมูลเข้า
จำนวนเต็ม a และ b คั่นด้วยช่องว่าง (-1000000 ถึง 1000000)

ผลลัพธ์
ผลบวกของ a และ b หนึ่งบรรทัด"""


def prepare() -> None:
    server = create_engine(SERVER + "judge_test", isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS judge_e2e WITH (FORCE)"))
        connection.execute(text("CREATE DATABASE judge_e2e"))
    server.dispose()
    redis_client.flushdb()
    with engine.begin() as connection:
        config = Config(BACKEND / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def seed() -> None:
    with SessionLocal() as db:
        def add(role: str, email: str, password: str = PASSWORD, **values) -> User:
            user = User(
                email=email, full_name=email.split("@")[0], role_ref=get_role(db, role),
                password_hash=security.hash_password(password), **values,
            )
            db.add(user)
            db.flush()
            return user

        add("admin", "admin@example.com")
        add("teacher", "teacher@example.com")
        add("student", "student@example.com", student_code="650001")
        add("student", "first@example.com", "e2e-temporary", must_change_password=True)
        other = add("teacher", "other@example.com")
        course = Course(code="SEED1", name="วิชาตัวอย่าง", teacher_id=other.id)
        db.add(course)
        db.flush()
        for name, code in (("นำเข้า", None), ("เข้าร่วม", "E2EJOINCDE")):
            db.add(Section(
                course_id=course.id, teacher_id=other.id, name=name, term="1/2569",
                join_code=code,
            ))
            db.flush()
        add("teacher", "demo@example.com").full_name = "อาจารย์ใบไม้ ตัวอย่าง"
        for number, (name, full_name) in enumerate(STUDENTS, 1):
            student = add("student", f"{name}@example.com", student_code=f"99000{number}")
            student.full_name = full_name
        add("teacher", "sim@example.com").full_name = "อาจารย์ต้นสน ตัวอย่าง"
        for number, (name, full_name) in enumerate(CLASSMATES, 1):
            student = add("student", f"{name}@example.com", student_code=f"99100{number}")
            student.full_name = full_name
        add("teacher", "kru@example.com").full_name = "อาจารย์ต้นกล้า ตัวอย่าง"
        for number, name in enumerate(("pim", "pon", "pat"), 1):
            student = add("student", f"{name}@example.com", student_code=f"99200{number}")
            student.full_name = f"{('พิมพ์', 'ปอน', 'ภัทร')[number - 1]} ตัวอย่าง"
        db.commit()


def judge_everything() -> None:
    """ใช้ worker จริงกับ Docker จริง worker เปิดต่อไปให้เทสต์ในเบราว์เซอร์"""
    subprocess.Popen([sys.executable, "-m", "worker"], cwd=BACKEND)
    waiting = select(func.count(Submission.id)).where(
        Submission.status == "queued")
    advice = select(func.count(Submission.id)).where(
        ~Submission.analysis.has(CodeAnalysis.status == "done"),
        Submission.status != "compile_error")
    deadline = time.monotonic() + 90
    while True:
        with SessionLocal() as db:
            if not db.scalar(waiting) and not db.scalar(advice):
                return
        assert time.monotonic() < deadline, "worker ไม่ได้ตรวจงานตัวอย่าง"
        time.sleep(0.3)


def ok(response):
    assert response.is_success, response.text
    return response.json()


def login(name: str) -> TestClient:
    c = TestClient(app, base_url="http://127.0.0.1:5174")
    c.headers["Origin"] = "http://127.0.0.1:5174"
    ok(c.post("/api/auth/login", json={"email": f"{name}@example.com", "password": PASSWORD}))
    return c


def at(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def send(student: TestClient, work: int, *files, language: str = "python") -> None:
    ok(student.post(
        f"/api/assignments/{work}/submissions", data={"language": language},
        files=[("files", file) for file in files or (("main.py", ADD),)]))


def demo() -> None:
    """วิชาที่มีงานทุกสถานะ สร้างผ่าน API จริงเพื่อให้ข้อมูลและบันทึกการใช้งานสอดคล้องกัน"""
    teacher = login("demo")
    course = ok(teacher.post(
        "/api/courses", json={"code": "DEMO101", "name": "การเขียนโปรแกรมเบื้องต้น"}))["id"]
    sections = [ok(teacher.post(f"/api/courses/{course}/sections", json={
        "name": name, "term": "1/2569"})) for name in ("01", "02")]
    students = [login(name) for name, _ in STUDENTS]
    for student in students:
        ok(student.post("/api/sections/join", json={"join_code": sections[0]["join_code"]}))

    def assignment(title: str, opens: float | None, due: float | None = None,
                   late: float | None = None, publish: bool = True, shared: int = 2,
                   **values) -> int:
        work = ok(teacher.post(f"/api/courses/{course}/assignments", json={
            "title": title, "description": PROBLEM, "allowed_languages": ["python", "c"],
        } | values))["id"]
        for case in ({"input_data": "3 4", "expected_output": "7"},
                     {"input_data": "-5 5", "expected_output": "0", "is_hidden": True,
                      "weight": 3}):
            ok(teacher.post(f"/api/assignments/{work}/test-cases", json=case))
        for section in sections[:shared] if opens is not None else []:
            ok(teacher.put(f"/api/assignments/{work}/schedules/{section['id']}", json={
                "opens_at": at(opens), "due_at": at(due) if due else None,
                "late_until": at(late) if late else None}))
        if publish:
            ok(teacher.patch(f"/api/assignments/{work}/status", json={"status": "published"}))
        return work

    package = io.BytesIO()
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("src/main.py", ADD)
        archive.writestr("README.md", "# วิธีรัน\npython src/main.py\n")
    assignment("แบบฝึกหัด 1 แสดงข้อความ", -300, -100)
    late = assignment("แบบฝึกหัด 2 รับข้อมูล", -200, -2, 20, late_penalty_percent=20)
    add = assignment("แบบฝึกหัด 3 ผลบวก", -48, 5.5)
    java = assignment("แบบฝึกหัด 4 เงื่อนไข", -24, 75, shared=1,
                      allowed_languages=["python", "java", "csharp"])
    assignment("แบบฝึกหัด 5 วนซ้ำ", -1, 200, max_attempts=3)
    assignment("แบบทดสอบย่อย ฟังก์ชัน", None, publish=False)
    send(students[0], late)
    send(students[1], add)
    send(students[2], add, ("main.py", ADD), ("notes.txt", b"note"))
    send(students[1], add, ("work.zip", package.getvalue()))
    send(students[4], add, ("main.py", WRONG))
    send(students[4], late, ("main.py", b"def main(:\n    pass\n"))
    send(students[1], java, ("Main.java", JAVA), language="java")
    judge_everything()
    ok(teacher.put("/api/submissions/5/grade", json={
        "score": 60, "reason": "วิธีคิดถูกต้อง ผิดเฉพาะกรณีติดลบ",
        "feedback": "ลองทดสอบด้วยจำนวนลบก่อนส่งครั้งหน้า"}))
    # แก้เกณฑ์หลังตรวจ เพื่อให้มีผลที่ไม่ล่าสุด
    ok(teacher.post(f"/api/assignments/{late}/test-cases", json={
        "input_data": "0 0", "expected_output": "0"}))


def similar() -> None:
    """งานที่ 7 ซึ่งมีทั้งคู่ที่คล้าย คู่ข้ามกลุ่ม โค้ดสั้น และไฟล์ที่อ่านได้ไม่ครบ"""
    redis_client.flushdb()
    teacher = login("sim")
    course = ok(teacher.post(
        "/api/courses", json={"code": "SIM101", "name": "โครงสร้างโปรแกรม"}))["id"]
    sections = [ok(teacher.post(f"/api/courses/{course}/sections", json={
        "name": name, "term": "1/2569"})) for name in ("A", "B")]
    work = ok(teacher.post(f"/api/courses/{course}/assignments", json={
        "title": "สถิติของคะแนนสอบ", "description": "อ่านคะแนน แล้วสรุปค่าเฉลี่ยและจำนวนในแต่ละช่วง",
        "allowed_languages": ["python", "c"]}))["id"]
    ok(teacher.post(f"/api/assignments/{work}/test-cases", json={
        "input_data": "3 4", "expected_output": "7"}))
    for section in sections:
        ok(teacher.put(f"/api/assignments/{work}/schedules/{section['id']}", json={
            "opens_at": at(-30), "due_at": at(30), "late_until": None}))
    ok(teacher.patch(f"/api/assignments/{work}/status", json={"status": "published"}))
    original = similar_code.original("python")
    partial = similar_code.independent("python")[1] + (
        "\nmatch len('x'):\n    case 1:\n        print(1)\ntype A = int\n")
    programs = [original, similar_code.renamed("python"), similar_code.independent("python")[0],
                partial, similar_code.SHORT["python"][0], original]
    for number, ((name, _), program) in enumerate(zip(CLASSMATES, programs, strict=True)):
        student = login(name)
        section = sections[1 if number == 5 else 0]
        ok(student.post("/api/sections/join", json={"join_code": section["join_code"]}))
        files = [("main.py", program.encode())]
        if number == 1:  # หลายไฟล์
            files.append(("extra.py", similar_code.independent("python")[1].encode()))
        send(student, work, *files)
    with SessionLocal() as db:
        other = db.scalar(select(User).where(User.email == "other@example.com"))
        db.get(Section, sections[1]["id"]).teacher_id = other.id
        db.commit()
    ok(teacher.post(f"/api/assignments/{work}/similarity", json={"language": "python"}))
    deadline = time.monotonic() + 60
    while True:
        with SessionLocal() as db:
            if db.scalar(select(SimilarityRun.status)) == "done":
                break
        assert time.monotonic() < deadline, "worker ไม่ได้วิเคราะห์ความคล้าย"
        time.sleep(0.3)
    redis_client.flushdb()


CORRECT = b"""def add(a, b):
    return a + b

numbers = input().split()
total = 0
for part in numbers:
    total = add(total, int(part))
print(total)
"""
BROKEN = CORRECT.replace(b"in numbers:", b"in numbers")
UNFINISHED = b"""def add(a, b):
    return a + b

def helper(x):
    return x * 2 + 1

first = int(input().split()[0])
print(add(first, 4))
"""


def graded() -> None:
    """งานที่ 8 ให้คะแนนแบบแยกเกณฑ์ การส่งที่ 14 ถึง 16: ครบ คอมไพล์ไม่ผ่าน และยังไม่ครบ"""
    teacher = login("kru")
    course = ok(teacher.post(
        "/api/courses", json={"code": "GRADE1", "name": "ฟังก์ชันและลูป"}))["id"]
    section = ok(teacher.post(f"/api/courses/{course}/sections", json={
        "name": "01", "term": "1/2569"}))
    work = ok(teacher.post(f"/api/courses/{course}/assignments", json={
        "title": "ผลบวกด้วยฟังก์ชัน", "description": PROBLEM, "late_penalty_percent": 10,
        "allowed_languages": ["python"]}))["id"]
    path = f"/api/assignments/{work}"
    for case in ({"input_data": "3 4", "expected_output": "7"},
                 {"input_data": "-5 5 1", "expected_output": "1", "is_hidden": True}):
        ok(teacher.post(f"{path}/test-cases", json=case))
    ok(teacher.put(f"{path}/schedules/{section['id']}", json={
        "opens_at": at(-30), "due_at": at(-1), "late_until": at(30)}))
    ok(teacher.post(f"{path}/references", data={"language": "python"},
                    files=[("files", ("solution.py", CORRECT))]))
    ok(teacher.put(f"{path}/rubric", json={"rubric": {
        "weights": {"tests": 60, "compile": 10, "structure": 20, "quality": 10},
        "failed_cap": 30, "elements": [
            {"kind": "function", "name": "add", "deduct": 0},
            {"kind": "loop", "deduct": 5}, {"kind": "no_call", "name": "sum", "deduct": 10,
                                            "hidden": True}]}}))
    ok(teacher.patch(f"{path}/status", json={"status": "published"}))
    for name, program in zip(("pim", "pon", "pat"), (CORRECT, BROKEN, UNFINISHED), strict=True):
        student = login(name)
        ok(student.post("/api/sections/join", json={"join_code": section["join_code"]}))
        send(student, work, ("main.py", program))
    redis_client.flushdb()


def estimated() -> None:
    """ผลสมมติของโอกาสที่ใช้ AI ใช้ในเทสต์เท่านั้น ไม่ได้มาจากตัวประเมิน

    ตั้งค่าในฐานข้อมูลโดยตรง ล้าง token ด้วย worker ที่กำลังอ่านอยู่จึงเขียนทับไม่ได้
    """
    reasons = [{"name": "operator_space", "value": 0.98, "usual": 0.71, "toward": "ai"},
               {"name": "name_length", "value": 4.2, "usual": 5.1, "toward": "human"}]
    trace = [{"file": 1, "line": 1, "text": "# Here's the solution code"}]
    done = {"status": "done", "token": None, "lease_until": None, "model_version": "test-only",
            "finished_at": func.now()}
    deadline = time.monotonic() + 90
    while True:  # แถวผลเกิดหลังตรวจเสร็จ ต้องครบทุกการส่งก่อนจึงแทนค่าได้
        with SessionLocal() as db:
            finished = select(func.count()).select_from(AiCheck).where(AiCheck.status == "done")
            if db.scalar(finished) == db.scalar(select(func.count()).select_from(Submission)):
                break
        assert time.monotonic() < deadline, "worker ไม่ได้ประเมินครบทุกการส่ง"
        time.sleep(0.3)
    with SessionLocal() as db:
        db.execute(update(AiCheck).values(outcome="language", **done))
        for key, percent, level, traces in (
                (8, 93, "high", trace), (9, 71, "some", []), (10, 12, "low", []),
                (13, 95, "high", []), (14, 91, "high", [])):
            db.execute(update(AiCheck).where(AiCheck.submission_id == key).values(
                outcome="ok", percent=percent, level=level, reasons=reasons, traces=traces))
        db.execute(update(AiCheck).where(AiCheck.submission_id == 12).values(outcome="short"))
        db.execute(update(Assignment).where(Assignment.id == 7).values(ai_policy="forbidden"))
        db.execute(update(Assignment).where(Assignment.id == 8).values(ai_policy="allowed"))
        db.commit()


if __name__ == "__main__":
    prepare()
    seed()
    demo()
    similar()
    graded()
    estimated()
    uvicorn.run(app, host="127.0.0.1", port=8100, log_level="warning")
