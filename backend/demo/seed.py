"""สร้างข้อมูลสาธิต: ส่งงานผ่าน API จริง แล้วให้ตัวตรวจจริงตรวจ วิเคราะห์คุณภาพและความคล้าย

ผลตรวจ คะแนนอัตโนมัติ เวลา หน่วยความจำ และความคล้ายมาจากการรันจริงทั้งหมด
สิ่งที่จำลองคือชื่อคน วันเวลาที่ส่ง และความเห็นของผู้สอน โค้ดมาจาก evaluation/programs
"""
import io
import json
import random
import secrets
import signal
import subprocess
import sys
import time
import zipfile
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import func, select, text

from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.core.security import hash_password
from app.main import app
from app.models import CodeAnalysis, SimilarityResult, SimilarityRun, Submission, User
from app.services import similarity
from app.services.users import get_role
from demo import data, place

sys.path.append(str(place.ROOT / "evaluation"))

import programs

STUDENTS = ["ก้อนเมฆ", "น้ำใส", "ดินสอ", "ฟ้าใส", "สายลม", "ใบเฟิร์น", "ภูผา", "ทะเล", "ตะวัน",
            "จันทร์เจ้า", "ดาวเหนือ", "สายรุ้ง", "หมอกขาว", "ลำธาร", "ต้นกล้า", "เกล็ดหิมะ",
            "หินผา", "ใบบัว", "เปลวเทียน", "ปุยฝ้าย", "กังหัน", "ร่มไม้", "คลื่นลม", "เม็ดทราย",
            "แสงดาว"]
COURSES = {"CS101": ("CS101", "การเขียนโปรแกรมเบื้องต้น"),
           "CS102": ("CS102", "โครงสร้างข้อมูลและอัลกอริทึม")}
SECOND_COURSE = 14  # คนแรก ๆ ที่เรียนวิชาที่สองด้วย

# (โจทย์ ภาษา ต้นแบบ): ข้อความเดิม ข้อความใหม่ ข้อผิดพลาดที่ผู้เริ่มเรียนทำจริง
MISTAKES = {
    "one-is-prime": ("primes", "python", "b", "    sieve[1] = False", "    pass"),
    "endless": ("primes", "c", "a", "; divisor++)", "; )"),
    "no-semicolon": ("primes", "java", "b", "prime.set(2, b + 1);", "prime.set(2, b + 1)"),
    "case-matters": ("palindrome", "python", "b", "word.lower()", "word"),
    "too-far": ("palindrome", "java", "a", "charAt(size - 1 - place)", "charAt(size - place)"),
    "over-80": ("grades", "python", "e", ">= 80", "> 80"),
    "one-too-many": ("grades", "python", "h", "round_number < number", "round_number <= number"),
    "no-return": ("grades", "python", "f", "def get_grade(score):", "def get_grade(score)"),
    "whole-median": ("sorting", "java", "a", "values[middle]) / 2.0", "values[middle]) / 2"),
    "null": ("inventory", "c", "b", "return first = n;", "first = n;\n    return NULL;"),
    "wrong-order": ("wordcount", "python", "b", "(-item[1], item[0])", "item[0]"),
    "row-column": ("matrix", "cpp", "a", "table[row][column]", "table[column][row]"),
    "no-check": ("bank", "python", "d",
                 "    if balances[here] < value:\n        return False\n", ""),
    "all-wrong": ("sorting", "python", "b", "print(*numbers)", "print(numbers)"),
}

# วันเปิด วันปิด และวันสุดท้ายที่รับช้า นับจากวันนี้   การส่ง: นักศึกษา ภาษา โปรแกรม
WORK = [
    ("primes", "CS101", -42, -34, None, """
        0 python one-is-prime|0 python b|1 python a|2 python a+renamed|3 python c|4 python d
        5 c endless|5 c a|6 c b|7 c c|8 c a+loops|9 cpp a|10 cpp b|11 cpp a+reordered+comments
        12 java no-semicolon|12 java b|13 java a|14 java c|15 java a+renamed|16 csharp a
        17 csharp b|18 csharp d|19 csharp a+inserted|21 c d|22 python a+split|23 cpp d"""),
    ("palindrome", "CS101", -33, -24, -21, """
        0 python case-matters|0 python case-matters|0 python b|1 python a|2 python c|3 python d
        4 python a+reordered+renamed|5 c a|6 c b|7 c a+inserted|8 c d|9 cpp a|10 cpp c
        11 cpp d|12 java too-far|12 java a|13 java b|14 java c|15 java a+split|16 csharp a
        17 csharp c|18 csharp d|20 python a+loops LATE|21 cpp b LATE|24 c c"""),
    ("grades", "CS101", -20, -8, None, """
        0 python b|1 python a|2 python a|3 python c ZIP|4 python d|5 python e
        6 python over-80|7 python f|8 python no-return|9 python g|10 python h
        11 python one-too-many|11 python one-too-many|12 python a+renamed
        13 python a+reordered+comments|14 python a+loops|15 python e+renamed+comments
        16 python a+split|17 python g+loops+comments|18 python a+inserted
        19 python a+reordered+split+loops+inserted+renamed+comments
        20 java b|21 java a|22 java c|23 java a+renamed"""),
    ("sorting", "CS101", -5, 6, None, """
        0 python a|1 python b|2 python all-wrong|3 python c|4 python a+renamed+comments
        6 c a|7 c b|8 java whole-median|8 java a|10 csharp a|12 cpp a|13 cpp d"""),
    ("matrix", "CS102", -38, -28, None, """
        0 cpp row-column|0 cpp a|1 cpp b|2 cpp c|3 cpp a+loops|4 cpp d|5 python a|6 python c
        7 python a+renamed|8 java a|9 java d|10 java a+inserted|11 csharp a|12 csharp d"""),
    ("inventory", "CS102", -26, -15, -12, """
        0 c null|0 c b|1 c a|2 c c|3 c a+renamed+comments|4 python a|5 python c|6 python d
        7 python a+split|8 java a|9 java c|10 java a+reordered|11 csharp a|12 csharp c
        13 csharp a+loops LATE"""),
    ("wordcount", "CS102", -13, -2, None, """
        0 python wrong-order|0 python b|1 python a|2 python c|3 python a+reordered+renamed
        4 java a|5 java c|6 java d|7 java a+loops|8 csharp a|9 csharp c|10 csharp d
        11 cpp a|12 cpp a+split"""),
    ("bank", "CS102", -3, 9, None, """
        0 python no-check|1 python a|2 python c|3 python a+renamed|5 java a|6 java c|8 csharp a"""),
]


# งานที่ยังเปิดรับสองชิ้นให้คะแนนแบบแยกเกณฑ์ เฉลยอ้างอิงคือสองวิธีแรกของแต่ละภาษา
RUBRICS = {
    "sorting": {"weights": {"tests": 60, "compile": 10, "structure": 20, "quality": 10},
                "failed_cap": 30, "elements": []},
    "bank": {"weights": {"tests": 70, "compile": 10, "structure": 20, "quality": 0},
             "failed_cap": 30, "elements": [{"kind": "loop"}, {"kind": "condition", "deduct": 5}]},
}


def source(problem: str, language: str, recipe: str) -> str:
    if recipe in MISTAKES:
        where, spoken, letter, old, new = MISTAKES[recipe]
        assert (where, spoken) == (problem, language), recipe
        code = programs.clean(programs.read(problem, language, letter))
        assert old in code, recipe
        return code.replace(old, new, 1)
    letter, *changes = recipe.split("+")
    code = programs.read(problem, language, letter)
    for change in changes:
        code = getattr(programs, change)(code, language)
    return programs.clean(code)


def files(language: str, code: str, as_zip: bool) -> list[tuple[str, tuple[str, bytes]]]:
    name = programs.FILE_NAMES[language]
    if not as_zip:
        return [("files", (name, code.encode()))]
    package = io.BytesIO()
    head, tail = code.split("room = Room()", 1)
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("work/room.py", head.rstrip() + "\n")
        archive.writestr("work/main.py", "from room import Room\n\nroom = Room()" + tail)
    return [("files", ("work.zip", package.getvalue()))]


def ok(response):
    assert response.is_success, response.text
    return response.json()


def login(email: str, password: str, web: str = place.WEB) -> TestClient:
    client = TestClient(app, base_url=web)
    client.headers["Origin"] = web
    ok(client.post("/api/auth/login", json={"email": email, "password": password}))
    return client


def accounts() -> dict[str, str]:
    """รหัสผ่านสุ่มใหม่ทุกครั้งที่สร้างข้อมูล และอยู่ในไฟล์ที่ git ไม่เก็บเท่านั้น"""
    letters = "abcdefghjkmnpqrstuvwxyz23456789"
    passwords = {role: "demo-" + "".join(secrets.choice(letters) for _ in range(8))
                 for role in ("admin", "teacher", "student")}
    hashes = {role: hash_password(password) for role, password in passwords.items()}
    from demo import ai_people

    people = [("admin", "admin@example.com", "ผู้ดูแล ตัวอย่าง", None),
              ("teacher", "teacher1@example.com", "อาจารย์ใบไม้ ตัวอย่าง", None),
              ("teacher", "teacher2@example.com", "อาจารย์ต้นสน ตัวอย่าง", None),
              *(("student", f"student{number:02}@example.com", f"{name} ตัวอย่าง", f"9900{number:02}")
                for number, name in enumerate([*STUDENTS, *ai_people.STUDENTS], 1))]
    with SessionLocal() as db:
        for role, email, name, code in people:
            db.add(User(email=email, full_name=name, role_ref=get_role(db, role),
                        password_hash=hashes[role], student_code=code))
        db.commit()
    place.ACCOUNTS.write_text(
        "บัญชีของระบบสาธิต ใช้ได้เฉพาะเครื่องนี้ ชื่อและอีเมลทั้งหมดเป็นตัวอย่าง\n"
        f"เปิดที่ {place.WEB}\n\n"
        f"ผู้ดูแลระบบ  admin@example.com  รหัสผ่าน {passwords['admin']}\n"
        f"อาจารย์      teacher1@example.com และ teacher2@example.com  "
        f"รหัสผ่าน {passwords['teacher']}\n"
        f"นักศึกษา     student01@example.com ถึง {people[-1][1]}  "
        f"รหัสผ่าน {passwords['student']}\n", encoding="utf-8")
    return passwords


def plan(now: datetime) -> list[dict]:
    """เวลาส่งจำลอง สุ่มแบบกำหนดตัวตั้งต้นไว้ จึงได้การกระจายเดิมทุกครั้ง"""
    chance = random.Random(68)
    events = []
    for number, (problem, _, opens, due, late, lines) in enumerate(WORK):
        last: dict[int, datetime] = {}
        for item in " ".join(lines.replace("\n", "|").split()).split("|"):
            words = item.split()
            if not words:
                continue
            student, language, recipe, *marks = words
            start, end = now + timedelta(days=opens), min(
                now + timedelta(days=due), now - timedelta(hours=2))
            if "LATE" in marks:
                start, end = end, now + timedelta(days=late)
            # ส่วนใหญ่ส่งใกล้กำหนด และส่งซ้ำหลังครั้งก่อนไม่นาน
            when = start + (end - start) * (0.05 + 0.9 * chance.random() ** 0.6)
            if before := last.get(int(student)):
                when = min(before + timedelta(minutes=chance.randint(9, 300)), end)
            elif sum(line.split()[0] == student for line in
                     lines.replace("\n", "|").split("|") if line.split()) > 1:
                when = min(when, end - timedelta(hours=11))
            last[int(student)] = when
            events.append({"work": number, "problem": problem, "student": int(student),
                           "language": language, "recipe": recipe, "late": "LATE" in marks,
                           "zip": "ZIP" in marks, "when": when})
    return sorted(events, key=lambda event: event["when"])


def run() -> None:
    from demo import ai_people

    data.clear()
    redis_client.flushdb()
    data.upgrade()
    now = datetime.now(UTC)
    passwords = accounts()
    teachers = [login(f"teacher{number}@example.com", passwords["teacher"]) for number in (1, 2)]
    students = [login(f"student{number:02}@example.com", passwords["student"])
                for number in range(1, len(STUDENTS) + len(ai_people.STUDENTS) + 1)]
    students, others = students[:len(STUDENTS)], students[len(STUDENTS):]
    pictures([*teachers, *students, *others])
    works = courses(teachers, students, now, COURSES, _forget_limits)
    events = plan(now)
    submit(students, works, events, _forget_limits)
    past(events, works, now)
    made = ai_people.send(teachers[0], others, *ai_people.COURSE, _forget_limits)
    with working():
        judge(works)
        with SessionLocal() as db:
            similarity.start_due(db)
        compare(teachers, works)
        ai_people.finish(teachers[0], made)
    teach(teachers, events)
    tidy(now, works)
    _tidy_log(now)
    redis_client.flushdb()
    engine.dispose()
    data.keep_initial()
    print("    สร้างข้อมูลสาธิตเสร็จแล้ว")


def submit(students, works: list[int], events: list[dict], forget) -> None:
    for number, event in enumerate(events):
        if number % 10 == 0:
            forget()
        event["id"] = ok(students[event["student"]].post(
            f"/api/assignments/{works[event['work']]}/submissions",
            data={"language": event["language"]},
            files=files(event["language"], source(
                event["problem"], event["language"], event["recipe"]), event["zip"])))["id"]
    print(f"    ส่งงาน {len(events)} ครั้งแล้ว กำลังตรวจ")


@contextmanager
def working():
    """เปิดตัวตรวจจริงระหว่างนี้ แล้วปิดตามปกติ"""
    worker = subprocess.Popen(
        [sys.executable, "-m", "worker"], cwd=place.BACKEND, stdout=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    try:
        yield
    finally:
        worker.send_signal(getattr(signal, "CTRL_BREAK_EVENT", signal.SIGTERM))
        worker.wait(60)


def pictures(people) -> None:
    """รูปโปรไฟล์เป็นลายที่วาดขึ้น ไม่ใช่รูปคน สองในสามคนมีรูป ที่เหลือใช้ตัวอักษรย่อ"""
    chance = random.Random(68)
    colours = ["#17594a", "#d9902a", "#1b5178", "#8d3b5c", "#4f7a28", "#6b4fa0"]
    for number, person in enumerate(people):
        colour, cells = chance.choice(colours), [chance.random() < 0.5 for _ in range(15)]
        if number % 3 == 2:
            continue
        picture = Image.new("RGB", (280, 280), "#eef3f0")
        draw = ImageDraw.Draw(picture)
        for place_, filled in enumerate(cells):
            row, column = divmod(place_, 3)
            for x in {column, 4 - column} if filled else ():
                draw.rectangle((40 * x + 40, 40 * row + 40, 40 * x + 79, 40 * row + 79), colour)
        made = io.BytesIO()
        picture.save(made, "PNG")
        ok(person.put("/api/auth/me/avatar", content=made.getvalue(),
                      headers={"Content-Type": "image/png"}))


def _forget_limits() -> None:
    """ผู้ใช้จำลองทุกคนอยู่ที่ IP เดียวกันและส่งติดกัน ตัวจำกัดจำนวนครั้งจึงใช้กับการสร้างข้อมูลไม่ได้"""
    if keys := list(redis_client.scan_iter("limit:*")):
        redis_client.delete(*keys)


def courses(teachers, students, now: datetime, titles: dict[str, tuple[str, str]],
            forget) -> list[int]:
    expected = json.loads((place.ROOT / "evaluation" / "expected.json").read_text("utf-8"))
    sections: dict[str, list[int]] = {}
    made = {}
    for teacher, code, groups in (
        (teachers[0], "CS101", (students[:13], students[13:])),
        (teachers[1], "CS102", (students[:SECOND_COURSE],)),
    ):
        shown, name = titles[code]
        made[code] = ok(teacher.post("/api/courses", json={"code": shown, "name": name}))["id"]
        for number, group in enumerate(groups, 1):
            section = ok(teacher.post(f"/api/courses/{made[code]}/sections", json={
                "name": str(number), "term": "1/2569"}))
            sections.setdefault(code, []).append(section["id"])
            for student in group:
                ok(student.post("/api/sections/join", json={"join_code": section["join_code"]}))
            forget()
    works = []
    for problem, code, *_ in WORK:
        teacher = teachers[code == "CS102"]
        details = programs.PROBLEMS[problem]
        work = ok(teacher.post(f"/api/courses/{made[code]}/assignments", json={
            "title": details["title"], "description": details["statement"],
            "allowed_languages": list(programs.EXTENSIONS), "time_limit_ms": 2000,
            "late_penalty_percent": 20 if problem in ("palindrome", "inventory") else 0}))["id"]
        for number, (given, answer) in enumerate(zip(
                details["cases"], expected[problem], strict=True)):
            ok(teacher.post(f"/api/assignments/{work}/test-cases", json={
                "input_data": given, "expected_output": answer, "is_hidden": number > 1,
                "weight": 2 if number > 1 else 1}))
        if rubric := RUBRICS.get(problem):
            for language, name, letter in ((language, name, letter)
                                           for language, name in programs.FILE_NAMES.items()
                                           for letter in "ab"):
                answer = programs.clean(programs.read(problem, language, letter))
                ok(teacher.post(f"/api/assignments/{work}/references",
                                data={"language": language},
                                files=[("files", (name, answer.encode()))]))
            ok(teacher.put(f"/api/assignments/{work}/rubric", json={"rubric": rubric}))
        for section in sections[code]:
            # เปิดกว้างไว้ก่อนเพื่อให้ส่งผ่าน API ได้ แล้วค่อยตั้งวันจริงใน past
            ok(teacher.put(f"/api/assignments/{work}/schedules/{section}", json={
                "opens_at": (now - timedelta(days=1)).isoformat(),
                "due_at": (now + timedelta(days=1)).isoformat(), "late_until": None}))
        ok(teacher.patch(f"/api/assignments/{work}/status", json={"status": "published"}))
        works.append(work)
    return works


def past(events: list[dict], works: list[int], now: datetime, open_days: int = 0) -> None:
    """ตั้งวันจริงของงาน และวันเวลาส่งจำลอง ก่อนตรวจ เพื่อให้การหักคะแนนส่งช้าคิดตามปกติ"""
    with SessionLocal() as db:
        for work, (_, _, opens, due, late, _) in zip(works, WORK, strict=True):
            due = max(due, open_days) if due > 0 else due
            db.execute(text(
                "UPDATE assignment_schedules SET opens_at = :opens, due_at = :due, "
                "late_until = :late WHERE assignment_id = :work"), {
                    "work": work, "opens": now + timedelta(days=opens),
                    "due": now + timedelta(days=due),
                    "late": now + timedelta(days=late) if late else None})
        for event in events:
            submission = db.get(Submission, event["id"])
            submission.submitted_at = event["when"]
            submission.is_late = event["late"]
            submission.late_penalty_percent = 20 if event["late"] else 0
        db.commit()


def _until(done, seconds: int, what: str) -> None:
    deadline = time.monotonic() + seconds
    while not done():
        if time.monotonic() > deadline:
            raise RuntimeError(f"{what}ไม่เสร็จภายใน {seconds} วินาที")
        time.sleep(1)


def judge(works: list[int]) -> None:
    shown = ""
    ours = Submission.assignment_id.in_(works)

    def done() -> bool:
        nonlocal shown
        with SessionLocal() as db:
            total = db.scalar(select(func.count(Submission.id)).where(ours))
            waiting = db.scalar(select(func.count(Submission.id)).where(
                ours, Submission.status == "queued"))
            advice = db.scalar(select(func.count(Submission.id)).where(
                ours, ~Submission.analysis.has(CodeAnalysis.status.in_(("done", "failed"))),
                Submission.status != "compile_error"))
        now = f"    ตรวจแล้ว {total - waiting} จาก {total} วิเคราะห์คุณภาพแล้ว {total - advice}"
        if now != shown:
            print(f"\r{now}", end="", flush=True)
            shown = now
        return not waiting and not advice

    _until(done, 1200, "การตรวจ")
    print()


def compare(teachers, works: list[int], automatic: int = 0) -> None:
    """งานที่ปิดรับแล้ววิเคราะห์เองตามปกติ งานที่ยังเปิดอยู่ผู้สอนสั่งเอง"""
    ok(teachers[0].post(f"/api/assignments/{works[3]}/similarity", json={"language": "python"}))
    ok(teachers[1].post(f"/api/assignments/{works[7]}/similarity", json={"language": "python"}))

    def done() -> bool:
        with SessionLocal() as db:
            ours = SimilarityRun.assignment_id.in_(works)
            started = db.scalar(select(func.count(SimilarityRun.id)).where(
                ours, SimilarityRun.created_by.is_(None)))
            return started >= automatic and not db.scalar(
                select(func.count(SimilarityRun.id)).where(
                    ours, SimilarityRun.status.in_(("queued", "running"))))

    _until(done, 600, "การวิเคราะห์ความคล้าย")


def teach(teachers, events: list[dict]) -> None:
    """ตัวอย่างการทำงานของผู้สอน: แก้คะแนนหนึ่งครั้ง และบันทึกผลพิจารณาสองคู่"""
    chosen = {(event["problem"], event["recipe"]): event["id"]
              for event in events if event["language"] == "python"}
    ok(teachers[0].put(f"/api/submissions/{chosen['grades', 'over-80']}/grade", json={
        "score": 90, "reason": "วิธีคิดถูกต้อง ผิดเฉพาะเครื่องหมายที่ขอบเกณฑ์",
        "feedback": "โจทย์เขียนว่า 80 ขึ้นไป ลองทดสอบด้วยค่าที่ตรงกับขอบพอดี"}))

    def review(one: str, two: str, result: str, note: str) -> None:
        pair = (chosen["grades", one], chosen["grades", two])
        with SessionLocal() as db:
            found = db.scalars(select(SimilarityResult.id).where(
                SimilarityResult.first_id.in_(pair), SimilarityResult.second_id.in_(pair))).one()
        ok(teachers[0].put(f"/api/similarity/pairs/{found}/review",
                           json={"review": result, "note": note}))

    review("a", "a+renamed", "suspected", "ต่างกันเฉพาะชื่อตัวแปร นัดคุยกับทั้งสองคน")
    review("e", "g", "cleared", "คล้ายเฉพาะส่วนรับข้อมูลซึ่งสอนในห้อง")


def _tidy_log(now: datetime) -> None:
    """ให้บันทึกการใช้งานสอดคล้องกับวันส่งจำลอง ใช้เฉพาะระบบสาธิต"""
    with SessionLocal() as db:
        db.execute(text("UPDATE users SET created_at = :start"),
                   {"start": now - timedelta(days=45)})
        for statement in (
            "UPDATE audit_logs SET created_at = created_at - interval '44 days' WHERE action NOT "
            "IN ('submission_created', 'grade_updated', 'similarity_started', "
            "'similarity_reviewed')",
            "UPDATE audit_logs a SET created_at = s.submitted_at FROM submissions s "
            "JOIN assignments w ON w.id = s.assignment_id WHERE a.action = 'submission_created' "
            "AND a.actor_id = s.user_id AND a.detail->>'assignment' = w.title "
            "AND (a.detail->>'attempt')::int = s.attempt",
        ):
            db.execute(text(statement))
        db.commit()


def tidy(now: datetime, works: list[int]) -> None:
    """ให้การแจ้งเตือนและเวลาตรวจของงานเหล่านี้ สอดคล้องกับวันส่งจำลอง"""
    with SessionLocal() as db:
        for statement in (
            "UPDATE execution_jobs j SET finished_at = s.submitted_at "
            "+ interval '12 seconds', created_at = s.submitted_at "
            "FROM submissions s WHERE s.id = j.submission_id AND s.assignment_id = ANY(:works)",
            "UPDATE code_analysis c SET finished_at = s.submitted_at + interval '20 seconds', "
            "created_at = s.submitted_at FROM submissions s WHERE s.id = c.submission_id "
            "AND s.assignment_id = ANY(:works)",
            "UPDATE notifications n SET created_at = s.submitted_at + interval '12 seconds' "
            "FROM submissions s WHERE n.kind = 'result' AND n.target_id = s.id "
            "AND s.assignment_id = ANY(:works)",
            # รอบที่ระบบเริ่มเองเมื่อปิดรับ
            "UPDATE similarity_runs r SET created_at = e.at + interval '1 minute', started_at = "
            "e.at + interval '1 minute', finished_at = e.at + interval '2 minutes' FROM (SELECT "
            "assignment_id, max(coalesce(late_until, due_at)) AS at FROM assignment_schedules "
            "GROUP BY 1) e WHERE e.assignment_id = r.assignment_id AND r.created_by IS NULL "
            "AND r.assignment_id = ANY(:works)",
            "UPDATE notifications n SET created_at = r.finished_at FROM similarity_runs r "
            "WHERE n.kind = 'similarity' AND n.target_id = r.id AND r.assignment_id = ANY(:works)",
            "UPDATE notifications n SET read_at = n.created_at WHERE n.created_at < :recent AND ("
            "(n.kind = 'result' AND EXISTS (SELECT 1 FROM submissions s WHERE s.id = n.target_id "
            "AND s.assignment_id = ANY(:works))) OR (n.kind = 'similarity' AND EXISTS (SELECT 1 "
            "FROM similarity_runs r WHERE r.id = n.target_id "
            "AND r.assignment_id = ANY(:works))))",
        ):
            values = {"works": works, "recent": now - timedelta(days=4)}
            db.execute(text(statement), {
                name: value for name, value in values.items() if f":{name}" in statement})
        db.commit()
