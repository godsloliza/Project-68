"""คิว คะแนน และสิทธิ์ ส่วนนี้ไม่ใช้ Docker: ทดสอบสร้างผลตรวจเองแล้วบันทึกผ่าน worker.store"""
from decimal import Decimal

import pytest
from sqlalchemy import select, text, update
from test_assignments import ASSIGNMENT, CASE, HIDDEN, World
from test_submissions import send

from app.core.redis import redis_client
from app.models import AuditLog, ExecutionJob, Submission, TestResult
from app.services import judging
from worker import store
from worker.judge import Case, CaseResult, Result, matches


@pytest.fixture
def world(login_as):
    return World(login_as)


def finish(verdicts=("accepted", "wrong_answer"), job=None) -> store.Claimed:
    job = job or store.claim()
    result = Result(next((v for v in verdicts if v != "accepted"), "accepted"), "warning", [
        CaseResult(case, verdict, 1234, 5678, "actual-" + case.input_data, "err-" + case.input_data)
        for case, verdict in zip(job.cases, verdicts, strict=True)])
    assert store.finish(job, result)
    return job


def detail(c, submission_id: int) -> dict:
    response = c.get(f"/api/submissions/{submission_id}")
    assert response.status_code == 200, response.text
    return response.json()


# ---------- คะแนน ----------

@pytest.mark.parametrize(("maximum", "late", "results", "expected"), [
    (100, 0, [(1, True), (1, True)], "100.00"),
    (100, 0, [(1, True), (2, False)], "33.33"),
    (100, 0, [(2, True), (1, False)], "66.67"),
    (100, 25, [(1, True), (1, False)], "37.50"),
    (1, 0, [(1, True), (7, False)], "0.13"),  # 0.125 ปัดขึ้น
    (100, 100, [(1, True)], "0.00"),
    (100, 0, [(0, True), (0, False)], "50.00"),
    (100, 0, [(0, False), (1, True)], "100.00"),
    (100, 0, [], "0.00"),
])
def test_score(maximum, late, results, expected):
    assert judging.score(maximum, late, results) == Decimal(expected)


@pytest.mark.parametrize(("mode", "tolerance", "expected", "output", "same"), [
    ("trim", None, "1 2\n3", b"1 2  \r\n3\n\n", True),
    ("trim", None, "1 2", b" 1 2", False),
    ("trim", None, "", b"\n", True),
    ("exact", None, "a\n", b"a\n", True),
    ("exact", None, "a", b"a\n", False),
    ("numeric", 0.01, "3.14 x", b"3.145\nx", True),
    ("numeric", 0.01, "3.14", b"3.16", False),
    ("numeric", 0.01, "1 2", b"1", False),
    ("numeric", 0.01, "1", b"nan", False),
    ("numeric", 0.01, "nan inf", b"nan inf", True),
    ("trim", None, "\u0e01", b"\xff\xfe", False),
])
def test_compare_modes(mode, tolerance, expected, output, same):
    assert matches(Case(1, 1, "", expected, False, 1, mode, tolerance), output) is same


# ---------- สิ่งที่แต่ละคนเห็น ----------

def test_student_sees_the_score_but_nothing_about_hidden_cases(world):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    assert detail(world.sa, sent)["check"]["status"] == "queued"
    finish()
    mine = detail(world.sa, sent)
    assert (mine["status"], mine["score"], mine["check"]["compile_output"]) == (
        "wrong_answer", 50.0, "warning")
    sample, hidden = mine["check"]["results"]
    assert (sample["input_data"], sample["expected_output"], sample["output"]) == (
        "1 2", "3", "actual-1 2")
    assert {k: v for k, v in hidden.items() if v is not None} == {
        "position": 2, "is_hidden": True, "weight": 1, "verdict": "wrong_answer"}
    everything = "".join(world.sa.get(path).text for path in (
        f"/api/submissions/{sent}", "/api/submissions", f"/api/assignments/{work}",
        f"/api/assignments/{work}/test-cases", "/api/dashboard", "/api/assignments"))
    assert "hidden-in" not in everything and "hidden-out" not in everything
    row = world.sa.get("/api/assignments").json()["items"][0]
    assert (row["score"], row["last_status"], row["last_submission_id"]) == (
        50.0, "wrong_answer", sent)

    seen = detail(world.owner, sent)["check"]["results"][1]
    assert (seen["input_data"], seen["output"], seen["time_ms"]) == (
        "hidden-in", "actual-hidden-in", 1234)
    roster = world.owner.get(f"/api/assignments/{work}/roster").json()["items"]
    assert [(r["score"], r["status"]) for r in roster if r["submission_id"]] == [
        (50.0, "wrong_answer")]


def test_a_case_hidden_later_is_hidden_in_old_results_too(world):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    finish()
    case = world.owner.get(f"/api/assignments/{work}/test-cases").json()[0]
    world.owner.put(f"/api/test-cases/{case['id']}", json=CASE | {"is_hidden": True})
    shown = detail(world.sa, sent)
    assert shown["check"]["results"][0]["input_data"] is None
    assert not shown["outdated"]  # ซ่อนอย่างเดียวไม่เปลี่ยนคะแนน


def test_late_penalty_and_latest_attempt(world, db):
    work = world.assignment(late_penalty_percent=20)
    first, second = (send(world.sa, work).json()["id"] for _ in range(2))
    db.execute(update(Submission).where(Submission.id == second)
               .values(is_late=True, late_penalty_percent=20))
    db.commit()
    finish(("accepted", "accepted"))
    finish(("accepted", "accepted"))
    assert detail(world.sa, first)["score"] == 100
    assert detail(world.sa, second)["score"] == 80
    assert world.sa.get(f"/api/assignments/{work}").json()["score"] == 80


# ---------- แก้คะแนนและตรวจซ้ำ ----------

def test_override_survives_a_recheck_and_can_be_removed(world, db):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    finish()
    path = f"/api/submissions/{sent}/grade"
    for body, status in (
        ({"score": 90}, 422), ({"score": 90, "reason": "  "}, 422), ({"score": -1}, 422),
        ({"score": 1.234, "reason": "x"}, 422), ({"score": 101, "reason": "x"}, 409),
    ):
        assert world.owner.put(path, json=body).status_code == status, body
    body = {"score": 88.5, "reason": "ตรรกะถูก", "feedback": "<b>ดี</b>"}
    changed = world.owner.put(path, json=body).json()
    assert (changed["score"], changed["auto_score"], changed["is_overridden"]) == (88.5, 50, True)
    mine = detail(world.sa, sent)
    assert (mine["score"], mine["override_reason"], mine["feedback"]) == (
        88.5, "ตรรกะถูก", "<b>ดี</b>")

    again = world.owner.post(f"/api/submissions/{sent}/recheck").json()
    assert (again["status"], again["score"], len(again["check"]["results"])) == ("queued", 88.5, 2)
    finish(("accepted", "accepted"))
    mine = detail(world.sa, sent)
    assert (mine["score"], mine["auto_score"], mine["status"]) == (88.5, 100, "accepted")
    assert world.owner.put(path, json={"score": None}).json()["score"] == 100
    logged = db.scalars(select(AuditLog).where(AuditLog.action == "grade_updated")
                        .order_by(AuditLog.id)).all()
    assert (logged[0].detail["score_from"], logged[0].detail["score_to"],
            logged[0].detail["reason"], logged[0].target_user_id) == (
        50, 88.5, "ตรรกะถูก", world.sa.user["id"])
    assert db.scalar(select(AuditLog).where(AuditLog.action == "submission_rechecked"))


def test_permissions(world):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    finish()
    grade = {"score": 1, "reason": "x"}
    for c in (world.sa, world.sb, world.other, world.outsider):
        assert c.put(f"/api/submissions/{sent}/grade", json=grade).status_code == 403
        assert c.post(f"/api/submissions/{sent}/recheck").status_code == 403
    for c in (world.sa, world.sb, world.outsider):
        assert c.get(f"/api/assignments/{work}/judging").status_code == 403
        assert c.post(f"/api/assignments/{work}/recheck").status_code == 403
    for c in (world.sa, world.other, world.outsider):
        assert try_solution(c, work).status_code == 403
        assert c.get(f"/api/assignments/{work}/trial").status_code == 403
    assert world.admin.put(f"/api/submissions/{sent}/grade", json=grade).status_code == 200


def test_changing_the_tests_marks_results_as_outdated(world):
    work = world.assignment()
    ids = [send(c, work).json()["id"] for c in (world.sa, world.sa, world.sb)]
    for _ in ids:
        finish()
    path = f"/api/assignments/{work}"
    state = {"latest": 1, "waiting": 0, "failed": 0, "outdated": 0}
    assert world.owner.get(f"{path}/judging").json() == state
    case = world.owner.get(f"{path}/test-cases").json()[0]
    world.owner.put(f"/api/test-cases/{case['id']}", json=CASE)  # ไม่ได้เปลี่ยนอะไร
    world.owner.put(path, json=ASSIGNMENT | {"title": "ชื่อใหม่"})
    assert world.owner.get(f"{path}/judging").json()["outdated"] == 0
    for change in (
        lambda: world.owner.put(f"/api/test-cases/{case['id']}", json=CASE | {"weight": 3}),
        lambda: world.owner.put(path, json=ASSIGNMENT | {"time_limit_ms": 2000}),
        lambda: world.owner.post(f"{path}/test-cases", json=HIDDEN),
    ):
        assert change().status_code in (200, 201)
        assert world.owner.get(f"{path}/judging").json()["outdated"] == 1
        assert detail(world.sa, ids[1])["outdated"]
        # หน้าภาพรวมนับเฉพาะกลุ่มที่แต่ละคนเห็น
        for client, count in ((world.owner, 1), (world.sa, 1), (world.admin, 2)):
            assert client.get("/api/dashboard").json()["stats"]["outdated"] == count
        # แต่ละผู้สอนสั่งตรวจซ้ำได้เฉพาะกลุ่มของตน และเฉพาะการส่งครั้งล่าสุด
        assert world.owner.post(f"{path}/recheck").json() == {"count": 1}
        assert detail(world.sa, ids[0])["status"] == "wrong_answer"
        job = store.claim()
        finish(["accepted"] * len(job.cases), job)
        assert store.claim() is None
        assert world.owner.get(f"{path}/judging").json()["outdated"] == 0
    assert world.admin.get(f"{path}/judging").json()["outdated"] == 1  # กลุ่ม B ยังไม่ได้ตรวจซ้ำ


# ---------- การจองงาน ----------

def expire(db):
    db.execute(update(ExecutionJob).values(lease_until=text("now() - interval '1 second'")))
    db.commit()


def test_a_job_is_claimed_once(world):
    sent = send(world.sa, world.assignment()).json()["id"]
    assert redis_client.lrange(judging.QUEUE, 0, -1)
    first = store.claim()
    assert store.claim(first.id) is None and store.claim() is None
    finish(job=first)
    assert store.claim(first.id) is None
    assert detail(world.sa, sent)["status"] == "wrong_answer"


def test_an_expired_worker_cannot_overwrite_the_new_result(world, db):
    sent = send(world.sa, world.assignment()).json()["id"]
    stale = store.claim()
    expire(db)
    fresh = store.claim()
    assert fresh.id == stale.id and fresh.token != stale.token
    assert store.renew({stale.id: stale.token}) == set()
    assert store.renew({fresh.id: fresh.token}) == {fresh.id}
    finish(("accepted", "accepted"), fresh)
    assert not store.finish(stale, Result("compile_error"))
    store.release(stale, count=True)
    store.progress(stale, 1)
    assert (detail(world.sa, sent)["status"], detail(world.sa, sent)["score"]) == ("accepted", 100)


def test_a_recheck_beats_the_worker_that_was_already_running(world):
    sent = send(world.sa, world.assignment()).json()["id"]
    running = store.claim()
    assert world.owner.post(f"/api/submissions/{sent}/recheck").status_code == 200
    assert not store.finish(running, Result("compile_error"))
    finish(("accepted", "accepted"))
    assert detail(world.sa, sent)["score"] == 100


def test_system_failures_are_retried_then_reported_without_a_zero(world, db):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    for _ in range(store.MAX_TRIES):
        db.execute(update(ExecutionJob).values(available_at=text("now()")))
        db.commit()
        job = store.claim()
        store.release(job, count=False)  # worker หยุดเอง ไม่นับเป็นความล้มเหลว
        store.release(store.claim(), count=True)
    shown = detail(world.sa, sent)
    assert (shown["status"], shown["score"], shown["check"]["status"]) == (
        "system_error", None, "failed")
    assert store.claim() is None
    assert world.owner.get(f"/api/assignments/{work}/judging").json()["failed"] == 1
    world.owner.post(f"/api/submissions/{sent}/recheck")
    finish(("accepted", "accepted"))
    assert detail(world.sa, sent)["score"] == 100


def test_a_job_that_keeps_killing_its_worker_is_given_up(world, db):
    sent = send(world.sa, world.assignment()).json()["id"]
    for _ in range(store.MAX_TRIES):
        assert store.claim()
        expire(db)
    assert store.claim() is None
    assert detail(world.sa, sent)["status"] == "system_error"


def test_every_language_is_judged(world, db):
    names = ["python", "c", "cpp", "java", "csharp"]
    work = world.assignment(allowed_languages=names)
    sent = send(world.sa, work, ("Main.java", b"class Main {}"), language="java").json()["id"]
    # งานที่ค้างจากเวอร์ชันก่อนไม่เคยอยู่ใน Redis ก็ต้องถูกหยิบ
    redis_client.delete(judging.QUEUE)
    job = store.claim()
    assert job.language == "java"
    finish(job=job)
    assert detail(world.sa, sent)["score"] == 50
    listed = world.sa.get("/api/judge").json()["languages"]
    assert [item["language"] for item in listed] == names and all(item["rule"] for item in listed)


# ---------- คุณภาพโค้ด ----------

ISSUE = {"path": "main.py", "line": 1, "rule": "F401", "message": "unused"}


def test_advice_follows_the_score_and_never_changes_it(world, db):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    assert store.claim_analysis() is None  # ยังไม่ตรวจ
    finish()
    before = detail(world.sa, sent)
    assert before["score"] == 50 and before["analysis"] == {
        "status": "queued", "tool": "", "version": "", "issues": []}
    item = store.claim_analysis()
    assert item.read_files() and store.claim_analysis() is None
    assert detail(world.sa, sent)["analysis"]["status"] == "running"
    assert store.finish_analysis(item, status="done", tool="Ruff", version="1.2", issues=[ISSUE])
    assert not store.finish_analysis(item, status="failed", tool="Ruff")  # token ใช้ได้ครั้งเดียว
    for client in (world.sa, world.owner):
        after = detail(client, sent)
        assert after["analysis"] == {
            "status": "done", "tool": "Ruff", "version": "1.2", "issues": [ISSUE]}
        assert (after["score"], after["status"]) == (before["score"], before["status"])
    assert world.sb.get(f"/api/submissions/{sent}").status_code == 403
    world.owner.post(f"/api/submissions/{sent}/recheck")
    finish()
    assert store.claim_analysis() is None  # โค้ดเดิม ไม่ต้องวิเคราะห์ซ้ำ


def test_code_that_does_not_compile_gets_no_advice(world):
    sent = send(world.sa, world.assignment()).json()["id"]
    job = store.claim()
    assert store.finish(job, Result("compile_error", "error"))
    assert store.claim_analysis() is None and detail(world.sa, sent)["analysis"] is None


def test_failed_advice_is_retried_then_given_up(world, db):
    sent = send(world.sa, world.assignment()).json()["id"]
    finish()
    for _ in range(store.ANALYSIS_TRIES):
        assert store.claim_analysis()
        db.execute(text("UPDATE code_analysis SET lease_until = now() - interval '1 second'"))
        db.commit()
    assert store.claim_analysis() is None
    result = detail(world.sa, sent)
    assert result["analysis"]["status"] == "failed" and result["score"] == 50
    world.owner.post(f"/api/submissions/{sent}/recheck")
    finish()
    assert store.claim_analysis()  # ตรวจซ้ำแล้วลองวิเคราะห์ใหม่


def test_a_test_case_deleted_while_judging(world, db):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    job = store.claim()
    assert world.owner.delete(f"/api/test-cases/{job.cases[0].id}").status_code == 204
    finish(job=job)
    assert detail(world.sa, sent)["outdated"]
    assert [r.test_case_id for r in db.scalars(select(TestResult).order_by(TestResult.position))
            ] == [None, job.cases[1].id]


# ---------- ทดลองรันด้วยเฉลย ----------

def try_solution(c, work, code=b"print(3)", language="python"):
    return c.post(f"/api/assignments/{work}/trial", data={"language": language},
                  files=[("files", ("main.py", code))])


def test_trial_is_not_a_submission(world, db):
    work = world.assignment(publish=False)
    assert world.owner.get(f"/api/assignments/{work}/trial").json() is None
    assert try_solution(world.owner, work).status_code == 201
    old = store.claim()
    assert try_solution(world.owner, work).status_code == 201
    assert not store.finish(old, Result("accepted"))  # ถูกแทนด้วยการทดลองครั้งใหม่
    finish()
    trial = world.owner.get(f"/api/assignments/{work}/trial").json()
    assert trial["check"]["verdict"] == "wrong_answer"
    assert trial["check"]["results"][1]["input_data"] == "hidden-in"
    assert db.scalars(select(Submission)).all() == []
    assert world.owner.get(f"/api/assignments/{work}").json()["submitted_count"] == 0
    assert try_solution(world.owner, work, language="cpp").status_code in (400, 409)


def test_python_needs_a_clear_entry_file(world):
    work = world.assignment()
    two = (("a.py", b"x = 1"), ("b.py", b"import a"))
    refused = send(world.sa, work, *two)
    assert refused.status_code == 400 and "main.py" in refused.json()["detail"]
    assert send(world.sa, work, *two, ("main.py", b"import a")).status_code == 201
