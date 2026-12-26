"""โอกาสที่ใช้ AI: สิทธิ์ ยอดเท่ากับรายการ การพิจารณา และกรณีที่ประเมินไม่ได้"""
import json

import pytest
from sqlalchemy import select
from test_assignments import ASSIGNMENT, World
from test_judging import finish
from test_submissions import send

from app.models import AiCheck, AuditLog, Grade, ReportExport, User
from worker import ai_check, reports, store

RESULT = {"outcome": "ok", "model_version": "t1", "percent": 91.5, "level": "high",
          "reasons": [], "traces": [], "features": {}}
# ตัวเลขสมมติ ใช้ตรวจการคำนวณเท่านั้น ไม่ใช่ตัวประเมินจริง
FAKE = {"version": "t1", "languages": {"python": {
    "least_tokens": 10, "bias": 0.0, "high": 90, "some": 60, "features": {
        "line_mean": {"mean": 20, "spread": 10, "weight": 2.0, "human": 18},
        "blank": {"mean": 0.1, "spread": 0.1, "weight": -1.0, "human": 0.1}}}}}


@pytest.fixture
def world(login_as):
    w = World(login_as)
    w.work = w.assignment()
    w.first = send(w.sa, w.work).json()["id"]
    finish()
    w.second = send(w.sb, w.work).json()["id"]
    finish()
    return w


def done(**change) -> int:
    item = store.claim_ai_check()
    assert store.finish_ai_check(item, status="done", **RESULT | change)
    return item.id


def test_every_checked_submission_is_estimated_once_in_the_background(world, db):
    assert world.owner.get("/api/ai-checks/summary").json()["waiting"] == 1
    assert done() and done() and store.claim_ai_check() is None
    # ตรวจซ้ำไม่ทำให้ประเมินใหม่ เพราะโค้ดไม่เปลี่ยน
    world.owner.post(f"/api/submissions/{world.first}/recheck")
    finish(("accepted", "accepted"))
    assert store.claim_ai_check() is None


def test_students_never_see_the_result(world):
    done(), done()
    for path in (f"/api/submissions/{world.first}/ai-check", "/api/ai-checks",
                 "/api/ai-checks/summary"):
        assert world.sa.get(path).status_code == 403
    for path in (f"/api/submissions/{world.first}", "/api/submissions", "/api/dashboard",
                 "/api/notifications"):
        seen = world.sa.get(path).text
        assert "91.5" not in seen and "ai_check" not in seen


def test_the_number_on_the_card_is_the_length_of_its_list(world):
    done(traces=[{"file": 1, "line": 1, "text": "x"}]), done(percent=12, level="low")
    for client, total in ((world.admin, 2), (world.owner, 1), (world.other, 1),
                          (world.outsider, 0)):
        counts = client.get("/api/ai-checks/summary").json()
        assert counts["submitted"] == total
        for level in ("high", "some", "low", "unrated", "waiting", "traces", "untraced"):
            listed = client.get("/api/ai-checks", params={"level": level}).json()
            assert counts[level] == listed["total"] == len(listed["items"]), level
    seen = world.owner.get("/api/ai-checks").json()["items"]
    assert [row["submission_id"] for row in seen] == [world.first]
    assert world.other.get(f"/api/submissions/{world.first}/ai-check").status_code == 403


def test_only_the_latest_submission_counts(world):
    done(), done()
    send(world.sa, world.work)
    counts = world.owner.get("/api/ai-checks/summary").json()
    assert (counts["submitted"], counts["high"]) == (1, 0)


def test_code_that_cannot_be_rated_has_no_number(world):
    done(outcome="short", percent=None, level=None), done()
    seen = world.owner.get(f"/api/submissions/{world.first}/ai-check").json()
    assert (seen["outcome"], seen["percent"], seen["level"]) == ("short", None, None)
    assert world.owner.get("/api/ai-checks/summary").json()["unrated"] == 1


def test_review_is_kept_audited_and_never_touches_the_score(world, db):
    done(), done()
    before = db.scalars(select(Grade.auto_score).order_by(Grade.submission_id)).all()
    path = f"/api/submissions/{world.first}/ai-check"
    saved = world.owner.put(f"{path}/review", json={"review": "talk", "note": "นัดคุย"})
    assert saved.status_code == 200 and saved.json()["review"] == "talk"
    assert world.owner.post(path).status_code == 201
    assert world.owner.post(path).status_code == 409  # กำลังรออยู่
    done(percent=10, level="low")
    seen = world.owner.get(path).json()
    assert (seen["review"], seen["note"], seen["percent"]) == ("talk", "นัดคุย", 10)
    log = db.scalars(select(AuditLog).where(AuditLog.action == "ai_check_reviewed")).one()
    assert log.detail["review_to"] == "talk" and "นัดคุย" not in json.dumps(
        log.detail, ensure_ascii=False)
    db.expire_all()
    assert db.scalars(select(Grade.auto_score).order_by(Grade.submission_id)).all() == before
    assert world.sa.get("/api/notifications").text.count("AI") == 0


def test_findings_come_first_in_the_list(world):
    done(percent=None, level=None, traces=[])
    done(percent=None, level=None, traces=[{"file": 1, "line": 1, "text": "x"}])
    items = world.admin.get("/api/ai-checks").json()["items"]
    assert [item["traces"] for item in items] == [1, 0]


def test_existing_submissions_are_estimated_on_request(world, db):
    db.query(AiCheck).delete()
    db.commit()
    assert world.owner.get(f"/api/submissions/{world.first}/ai-check").json() is None
    path = f"/api/assignments/{world.work}/ai-checks"
    assert world.owner.post(path).json() == {"queued": 1}  # เฉพาะกลุ่มที่สอน
    assert world.admin.post(path).json() == {"queued": 1}
    assert world.admin.post(path).json() == {"queued": 0}


def test_policy_is_shown_to_students_and_does_not_outdate_scores(world):
    path = f"/api/assignments/{world.work}"
    assert world.sa.get(path).json()["ai_policy"] is None
    assert world.owner.put(path, json=ASSIGNMENT | {"ai_policy": "declare"}).status_code == 200
    assert world.sa.get(path).json()["ai_policy"] == "declare"
    assert world.owner.get(f"/api/submissions/{world.first}").json()["outdated"] is False
    assert world.owner.put(path, json=ASSIGNMENT | {"ai_policy": "x"}).status_code == 422


def test_a_worker_that_stops_does_not_lose_or_repeat_forever(world, db):
    for _ in range(store.ANALYSIS_TRIES):
        item = store.claim_ai_check()
        store.finish_ai_check(item, status="queued")
    assert store.claim_ai_check().id != item.id
    db.expire_all()
    assert db.get(AiCheck, item.id).status == "failed"
    assert not store.finish_ai_check(item, status="done", **RESULT)  # หมดสิทธิ์เขียนแล้ว


def test_overview_and_report_use_the_same_results(world, db):
    done(), done(outcome="language", percent=None, level=None, features={"tab_indent": 0.0})
    for client, high in ((world.admin, 1), (world.owner, 1), (world.other, 0)):
        assert client.get("/api/dashboard").json()["ai"]["high"] == high
    assert "ai" not in world.sa.get("/api/dashboard").json()

    def table(email):
        user = db.scalar(select(User).where(User.email == email))
        item = ReportExport(user=user, assignment_id=world.work, section_id=None, format="xlsx")
        return next(t for t in reports.gather(db, item).tables if t.title == "การใช้ AI")

    mine = table("owner@example.com")
    assert mine.rows[0][2:5] == ["Python", "คล้ายมาก 92%", "ไม่พบ"]
    # ไม่มีตัวประเมินก็ไม่มีคอลัมน์ค่าประมาณ และบอกว่าขาดอะไร
    theirs = table("other@example.com")
    assert "ค่าประมาณ" not in [column.name for column in theirs.columns]
    assert theirs.rows[0][2:5] == [
        "Python", "ไม่พบ", "ยังเทียบไม่ได้: งานก่อนหน้าภาษา Python ยังไม่มี ต้องมี 3 งาน"]


def test_a_change_of_style_is_shown_against_enough_earlier_work_only(world, db):
    done(features=None), done(features=None)
    works = [world.assignment() for _ in range(4)]
    habits = {"tab_indent": 0.0, "operator_space": 0.1, "name_snake": 0.5}
    numbers = []
    for at, work in enumerate(works):
        numbers.append(send(world.sa, work).json()["id"])
        finish()
        done(features=habits if at < 3 else habits | {"operator_space": 0.95, "name_snake": 0.9})
    third, last = (world.owner.get(f"/api/submissions/{number}/ai-check").json()
                   for number in numbers[2:])
    # งานแรกของ world สั้นเกินไปจึงนับว่าส่งแล้วแต่ใช้เทียบไม่ได้
    assert (third["style"]["state"], third["style"]["sent"], third["style"]["usable"]) == (
        "unusable", 3, 2)
    # ต่างไม่ถึงเกณฑ์ไม่ขึ้น
    assert (last["style"]["state"], last["style"]["usable"]) == ("changed", 3)
    assert last["style"]["changes"] == [
        {"name": "operator_space", "value": 0.95, "low": 0.1, "high": 0.1}]
    listed = world.owner.get("/api/ai-checks", params={"assignment_id": works[3]}).json()
    assert listed["items"][0]["style"] == last["style"]


def test_earlier_work_is_checked_too_so_that_style_can_be_compared(world, db):
    works = [world.assignment() for _ in range(4)]
    numbers = []
    for work in works:
        numbers.append(send(world.sa, work).json()["id"])
        finish()
    # เหมือนงานที่ส่งก่อนมีระบบนี้ มีผลเฉพาะงานล่าสุด
    db.query(AiCheck).delete()
    db.add(AiCheck(submission_id=numbers[3], status="done", outcome="language",
                   features={"tab_indent": 0.0}))
    db.commit()
    path = f"/api/submissions/{numbers[3]}/ai-check"

    def style():
        return world.owner.get(path).json()["style"]

    assert (style()["state"], style()["sent"], style()["unchecked"]) == ("unchecked", 4, 4)
    # ยอดที่ตอบคือคนในงานนี้ งานก่อนหน้าเข้าคิวตามไปด้วย
    assert world.owner.post(f"/api/assignments/{works[3]}/ai-checks").json() == {"queued": 1}
    assert db.query(AiCheck).filter_by(status="queued").count() == 5
    for _ in range(4):
        done(outcome="language", percent=None, level=None, features={"tab_indent": 0.0})
    assert style()["state"] == "same"

    # งานที่ส่งใหม่ก็พางานก่อนหน้าที่ยังไม่มีผลไปตรวจ
    db.query(AiCheck).delete()
    db.commit()
    send(world.sa, world.assignment())
    finish()
    assert db.query(AiCheck).count() == 6


def test_everything_not_checked_is_started_at_once(world, db):
    db.query(AiCheck).delete()
    db.commit()
    assert world.sa.post("/api/ai-checks").status_code == 403
    assert world.outsider.post("/api/ai-checks").json() == {"queued": 0}
    assert world.owner.post("/api/ai-checks").json() == {"queued": 1}  # เฉพาะกลุ่มที่สอน
    assert world.admin.post("/api/ai-checks").json() == {"queued": 1}
    done(), done()
    assert world.admin.post("/api/ai-checks").json() == {"queued": 0}  # ที่มีผลแล้วไม่ตรวจซ้ำ
    logs = db.scalars(select(AuditLog).where(AuditLog.action == "ai_check_started")).all()
    assert [log.detail for log in logs] == [{"count": 1}, {"count": 1}]


# ---------- การคำนวณ ----------

def measured(**change) -> dict:
    return {"tokens": 100, "broken": 0.0, "traces": [],
            "features": {"line_mean": 40.0, "blank": 0.1}} | change


def test_score_explains_itself_and_refuses_when_unsure():
    found = ai_check.score("python", measured(), FAKE)
    assert found.percent == 98.2 and found.level == "high"
    assert found.reasons[0] == {"name": "line_mean", "value": 40.0, "usual": 18, "toward": "ai"}
    for language, change, outcome in (
            ("java", {}, "language"), ("python", {"tokens": 9}, "short"),
            ("java", {"tokens": 49}, "short"),
            ("python", {"tokens": 0}, "short"), ("python", {"broken": 0.3}, "unparsable")):
        refused = ai_check.score(language, measured(**change), FAKE)
        assert (refused.outcome, refused.percent, refused.level) == (outcome, None, None)


CODE = {
    "python": ("main.py", b"# Here's the solution code\nprint(1 + 2)\n"),
    "c": ("main.c", b"/* Here's the solution code */\nint main(void) { return 0; }\n"),
    "cpp": ("main.cpp", b"// Here's the solution code\nint main() { return 0; }\n"),
    "java": ("Main.java", b"// Here's the solution code\nclass Main { }\n"),
    "csharp": ("Main.cs", b"// Here's the solution code\nclass P { static void Main() { } }\n"),
}


@pytest.mark.parametrize("language", CODE)
def test_every_language_is_read_in_the_sandbox(language):
    name, content = CODE[language]
    found = ai_check.analyse(language, {name: content}, {})
    assert found.traces[0]["line"] == 1
    given = ai_check.analyse(language, {name: content}, {name: content})
    assert given.outcome == "short" and given.traces == []  # โค้ดตั้งต้นไม่ใช่ของนักศึกษา
    assert ai_check.analyse(language, {name: b""}, {}).outcome == "short"


LEFT_BEHIND = """# Of course! Here's the complete program
# Here is a simple Python program that adds two numbers:
# Let me know if you have any questions!
# Hope this helps!
# แน่นอนค่ะ ต่อไปนี้คือโปรแกรมที่คุณต้องการ
# นี่คือตัวอย่างโปรแกรมภาษา C
# หวังว่าจะเป็นประโยชน์นะครับ
# created with Claude
# ใช้ Gemini ช่วยเขียน
# ChatGPTช่วยเขียนส่วนนี้
# โค้ดนี้สร้างโดย AI
\"\"\"This program was generated by Gemini\"\"\""""
ORDINARY = """# here is the loop that adds every number
# make sure, that the list is not empty
# Of course, the total can be negative
# seat of the pilot and the copilot
# the AI player moves after the human
# ให้ AI เดินหมากหลังคน
# Gemini is the third zodiac sign
# นี่คือโค้ดของผมเอง แก้จากการบ้านครั้งก่อน
# แน่นอนว่าค่าต้องเป็นจำนวนเต็ม
# ต่อไปนี้เป็นส่วนรับข้อมูล
# ได้ค่าแล้วพิมพ์ออกมา
# หวังว่ารอบนี้จะผ่านทุกชุด
print("Here is the solution")"""


def test_chat_phrases_are_found_and_ordinary_comments_are_not():
    """แยกตรวจทีละบรรทัด เพราะแต่ละไฟล์แสดงได้ไม่เกิน 5 บรรทัด"""
    def found(lines: str) -> list[str]:
        items = lines.splitlines()
        return [text for start in range(0, len(items), 5)
                for text in (trace["text"] for trace in ai_check.analyse(
                    "python", {"main.py": "\n".join(items[start:start + 5]).encode()}, {}).traces)]
    assert found(LEFT_BEHIND) == LEFT_BEHIND.splitlines()
    assert found(ORDINARY) == []
