"""รายงาน ยอดในหน้าภาพรวม ไฟล์ Excel และ PDF"""
import io
from datetime import datetime

import pytest
from openpyxl import load_workbook
from sqlalchemy import select, text, update
from test_assignments import World, at
from test_judging import finish
from test_submissions import send

from app.core.config import settings
from app.models import Enrollment, ReportExport, Schedule, Submission, User
from worker import images, reports, store

OPEN = {"opens_at": at(hours=-3), "due_at": at(hours=1)}
ENDED = {"opens_at": at(hours=-3), "due_at": at(hours=-1)}
LATE = {"opens_at": at(hours=-3), "due_at": at(hours=-1), "late_until": at(hours=1)}

# นับเป็นคนหรือเป็นค่าเฉลี่ย จึงบวกข้ามงานไม่ได้
PEOPLE = ("students", "submitters", "average_percent")


@pytest.fixture
def world(login_as):
    """สามงาน: เปิดอยู่ รับช้า และปิดรับแล้ว กลุ่ม A มีสามคน กลุ่ม B มีหนึ่งคน"""
    w = World(login_as)
    w.s2, w.s3 = (w.student(login_as, name, w.a) for name in ("s2", "s3"))
    w.open = w.assignment(title="เปิดอยู่", schedule=OPEN)
    w.late = w.assignment(title="รับช้า", schedule=LATE, late_penalty_percent=20)
    w.ended = w.assignment(title="ปิดแล้ว", schedule=ENDED, sections=[w.a])
    w.assignment(title="ฉบับร่าง", publish=False)
    w.assignment(title="ยังไม่เปิด", schedule={"opens_at": at(hours=1)})
    send(w.sa, w.open)
    finish(("wrong_answer", "wrong_answer"))
    send(w.sa, w.open)  # นับครั้งล่าสุดเท่านั้น
    finish(("accepted", "accepted"))
    send(w.s2, w.open)
    finish(("accepted", "wrong_answer"))
    send(w.sa, w.late)
    finish(("accepted", "accepted"))
    send(w.sb, w.open)
    return w


def get(c, path, **params):
    response = c.get(f"/api/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_report_numbers(world):
    seen = get(world.admin, f"reports/assignments/{world.open}")
    people = {key: seen["totals"].pop(key) for key in PEOPLE}
    assert people == {"students": 4, "submitters": 3, "average_percent": 75}
    assert seen["totals"] == {
        "expected": 4, "submitted": 3, "late": 0, "missing": 0, "not_yet": 1, "passed": 1,
        "failed": 1, "waiting": 1}
    assert (seen["average"], seen["highest"], seen["lowest"]) == (75, 100, 50)
    assert seen["distribution"] == [0, 0, 0, 0, 0, 1, 0, 0, 0, 1]
    assert [(case["passed"], case["total"]) for case in seen["cases"]] == [(2, 2), (1, 2)]
    late = get(world.owner, f"reports/assignments/{world.late}")
    assert late["totals"]["late"] == late["totals"]["submitted"] == 1
    assert late["average"] == 80
    ended = get(world.owner, f"reports/assignments/{world.ended}")["totals"]
    assert (ended["missing"], ended["not_yet"]) == (3, 0)
    # คะแนนที่ผู้สอนแก้มีผลต่อรายงาน
    rows = get(world.owner, f"reports/assignments/{world.open}/rows", state="submitted")["items"]
    failed = next(row for row in rows if row["status"] == "wrong_answer")
    world.owner.put(f"/api/submissions/{failed['submission_id']}/grade",
                    json={"score": 60, "reason": "r"})
    assert get(world.owner, f"reports/assignments/{world.open}")["average"] == 80


def test_everyone_sees_only_their_part(world):
    path = f"reports/assignments/{world.open}"
    assert get(world.owner, path)["totals"]["expected"] == 3
    assert get(world.other, path)["totals"]["expected"] == 1
    assert [row["section_name"] for row in get(world.other, f"{path}/rows")["items"]] == ["B"]
    assert get(world.admin, path, section_id=world.b["id"])["totals"]["expected"] == 1
    for client, section, status in (
            (world.outsider, None, 403), (world.sa, None, 403), (world.other, world.a["id"], 403)):
        params = {"section_id": section} if section else {}
        for end in ("", "/rows"):
            assert client.get(f"/api/{path}{end}", params=params).status_code == status
        assert client.post("/api/reports/exports", json={
            "format": "xlsx", "assignment_id": world.open} | params).status_code == status
    assert world.admin.get("/api/reports/assignments/999").status_code == 404
    assert world.owner.get("/api/reports/mine").status_code == 403


def test_dashboard_totals_equal_the_reports(world, db):
    db.execute(update(Schedule).where(Schedule.assignment_id == world.late,
                                      Schedule.section_id == world.b["id"])
               .values(late_until=None))
    db.commit()
    for client in (world.admin, world.owner, world.other):
        board = get(client, "dashboard")
        works = [item["id"] for item in get(client, "assignments")["items"]
                 if item["status"] != "draft" and item["title"] != "ยังไม่เปิด"]
        found = [get(client, f"reports/assignments/{work}")["totals"] for work in works]
        assert {key: value for key, value in board["work"].items() if key not in PEOPLE} == {
            key: sum(item[key] for item in found) for key in board["work"] if key not in PEOPLE}
        # แต่ละยอดต้องตรงกับจำนวนแถวด้วย
        for work, total in zip(works, found, strict=True):
            for state in ("submitted", "late", "missing", "not_yet"):
                rows = get(client, f"reports/assignments/{work}/rows", state=state)
                assert rows["total"] == total[state] == len(rows["items"])
        assert board["similarity"]["runs"] == 0
    for client in (world.sa, world.s3):
        board, own = get(client, "dashboard"), get(client, "reports/mine")
        assert board["work"] == own["totals"]
        assert board["work"]["expected"] == board["stats"]["assignments"] == len(own["items"])
        assert board["work"]["submitted"] == board["stats"]["submitted"]
        assert "similarity" not in board
    days = get(world.admin, "dashboard")["trend"]
    assert len(days) == 14 and days[-1]["submissions"] == 5
    assert get(world.sa, "dashboard")["trend"][-1]["submissions"] == 3


# ---------- ไฟล์ ----------

def export(c, **data) -> int:
    made = c.post("/api/reports/exports", json=data)
    assert made.status_code == 202, made.text
    return made.json()["id"]


def build() -> bytes:
    item, content = store.claim_export()
    data = reports.render(content, item.format)
    assert store.finish_export(item, data)
    return data


def test_excel_has_real_values_and_no_formulas(world, db):
    db.execute(update(User).where(User.id == world.sa.user["id"]).values(
        full_name='=HYPERLINK("http://x","y")', student_code="0650001"))
    db.execute(update(User).where(User.id == world.s2.user["id"]).values(full_name="+1\x0b+2"))
    db.commit()
    number = export(world.owner, format="xlsx", assignment_id=world.open)
    data = build()
    got = world.owner.get(f"/api/reports/exports/{number}/download")
    assert got.content == data
    assert f'filename="CS1-assignment-{world.open}-{number}.xlsx"' in got.headers[
        "content-disposition"]
    book = load_workbook(io.BytesIO(data))
    assert book.sheetnames == [
        "คะแนนรายคน", "สรุป", "ผลของแต่ละ test case", "การกระจายของคะแนน", "ความคล้าย"]
    sheet = book.worksheets[0]
    assert sheet.freeze_panes == "A2" and sheet.max_row == 4
    assert sheet.column_dimensions["B"].width == 30
    first = next(row for row in sheet.iter_rows(min_row=2) if row[0].value == "0650001")
    assert first[1].data_type == "s" and first[1].value.startswith("=HYPERLINK")
    assert first[1].quotePrefix
    assert isinstance(first[5].value, datetime) and first[8].value == 100
    for sheet in book:
        for row in sheet.iter_rows():
            assert all(cell.data_type != "f" for cell in row)


def test_student_file_has_only_their_own_results(world):
    assert world.sa.post("/api/reports/exports", json={
        "format": "xlsx", "assignment_id": world.open}).status_code == 403
    number = export(world.sa, format="xlsx")
    book = load_workbook(io.BytesIO(build()))
    text_ = "\n".join(str(cell.value) for sheet in book for row in sheet for cell in row)
    assert "เปิดอยู่" in text_ and "ปิดแล้ว" in text_ and "ฉบับร่าง" not in text_
    assert "คล้าย" not in text_ and "s2" not in text_
    for client in (world.s2, world.owner, world.admin):
        assert client.get(f"/api/reports/exports/{number}/download").status_code == 404
        assert get(client, "reports/exports") == []
    assert get(world.sa, "reports/exports")[0]["status"] == "done"


def test_download_checks_the_current_permission_and_age(world, db):
    number = export(world.other, format="xlsx", assignment_id=world.open)
    path = f"/api/reports/exports/{number}/download"
    assert world.other.get(path).status_code == 404  # ยังไม่เสร็จ
    build()
    assert world.other.get(path).status_code == 200
    world.admin.patch(f"/api/sections/{world.b['id']}", json={
        "name": "B", "term": "1/2569", "teacher_id": world.owner.user["id"]})
    assert world.other.get(path).status_code == 403
    mine = export(world.owner, format="xlsx", assignment_id=world.open)
    build()
    db.execute(update(ReportExport).where(ReportExport.id == mine)
               .values(expires_at=text("now() - interval '1 minute'")))
    db.commit()
    assert world.owner.get(f"/api/reports/exports/{mine}/download").status_code == 404
    name = db.scalar(select(ReportExport.storage_name).where(ReportExport.id == mine))
    before = {file.name for file in settings.storage_dir.iterdir()}
    assert store.expire_exports() == 1
    assert before - {file.name for file in settings.storage_dir.iterdir()} == {name}
    assert get(world.owner, "reports/exports")[0]["status"] == "expired"


def test_permission_lost_before_the_file_is_made(world, db):
    export(world.other, format="xlsx", assignment_id=world.open)
    db.execute(update(User).where(User.id == world.other.user["id"]).values(is_active=False))
    db.commit()
    assert store.claim_export() is None
    assert db.scalar(select(ReportExport.status)) == "failed"


def test_requests_have_limits(world):
    assert world.owner.post("/api/reports/exports", json={"format": "xlsx"}).status_code == 409
    assert world.owner.post("/api/reports/exports", json={
        "format": "exe", "assignment_id": world.open}).status_code == 422
    for _ in range(5):
        export(world.owner, format="pdf", assignment_id=world.open)
    assert world.owner.post("/api/reports/exports", json={
        "format": "pdf", "assignment_id": world.open}).status_code == 409


@pytest.mark.skipif(bool(images.missing()), reason="ยังไม่มี image ของ sandbox")
def test_pdf_shows_names_as_text(world, db):
    db.execute(update(User).where(User.id == world.sa.user["id"]).values(
        full_name='<img src="file:///etc/passwd"><script>x</script> ที่นี่'))
    db.commit()
    export(world.owner, format="pdf", assignment_id=world.open)
    data = build()
    assert data.startswith(b"%PDF-") and b"/Image" not in data
    # แม้มีแท็กหลุดเข้าไป ตัวแปลงก็อ่านได้เฉพาะฟอนต์
    sneaky = reports.Content("t", [], [], [])
    real = reports.to_html
    try:
        reports.to_html = lambda _content: (
            '<img src="file:///etc/passwd"><img src="http://example.com/x.png">'
            '<link rel=stylesheet href="file:///etc/hostname"><p>ok')
        assert reports.to_pdf(sneaky, (), lambda: False).startswith(b"%PDF-")
    finally:
        reports.to_html = real


def test_days_follow_thai_time(world, db):
    first, last = (get(world.admin, "dashboard")["trend"][index]["day"] for index in (0, -1))
    for number, moment in enumerate((
            f"{last}T00:00:00+07", f"{first}T00:00:00+07", f"{first}T23:59:59+07",
            f"{first}T00:00:00+07:01"), 1):
        db.execute(text("UPDATE submissions SET submitted_at = :at WHERE id = :id"),
                   {"at": moment, "id": number})
    db.commit()
    days = [day["submissions"] for day in get(world.admin, "dashboard")["trend"]]
    assert (days[0], days[-1], sum(days)) == (2, 2, 4)


def test_someone_who_left_is_not_counted(world, db):
    db.query(Enrollment).filter(Enrollment.user_id == world.sa.user["id"]).delete()
    db.commit()
    totals = get(world.owner, f"reports/assignments/{world.open}")["totals"]
    assert (totals["expected"], totals["submitted"]) == (2, 1)
    assert db.query(Submission).count() == 5


def test_pdf_keeps_language_names_whole_and_draws_percentages_out_of_100():
    from worker.reports import Column, Table, _table_html

    names = _table_html(Table("ก", [Column("ภาษา", 10, whole=True)], [["Python"]]))
    assert '<td style="white-space:nowrap">Python</td>' in names
    percents = Table("ก", [Column("ผ่าน (%)", 12, True)], [[80.0], [40.0]], bar=0, full=100)
    assert "width:80.0%" in _table_html(percents)
    counts = Table("ก", [Column("จำนวนคน", 12, True)], [[8], [4]], bar=0)
    assert "width:100.0%" in _table_html(counts)
