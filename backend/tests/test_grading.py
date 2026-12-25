"""คะแนนแบบแยกเกณฑ์: สูตร สิทธิ์ และการบันทึก ส่วนนี้ไม่ใช้ Docker"""
from decimal import Decimal

import pytest
from sqlalchemy import select
from test_assignments import World
from test_judging import detail, finish
from test_submissions import CODE, on_disk, send

from app.models import AuditLog, Grade, ReferenceFile, RubricPreview
from app.schemas.rubric import Rubric
from app.services import grading, rubrics
from app.services.grading import Facts
from worker import store
from worker.assess import Assessment
from worker.judge import CaseResult, Result
from worker.structure import Structure

LOOP = {"kind": "loop", "name": "", "deduct": 0, "hidden": False}
SECRET = {"kind": "function", "name": "secret_name", "deduct": 10, "hidden": True}
RUBRIC = {"weights": {"tests": 60, "compile": 10, "structure": 20, "quality": 10},
          "failed_cap": 30, "elements": []}


@pytest.fixture
def world(login_as):
    return World(login_as)


def points(facts: Facts, late=0, maximum=100, **change) -> tuple[float, dict]:
    score, breakdown = grading.evaluate(RUBRIC | change, 1, maximum, late, facts)
    assert Decimal(str(breakdown["total"])) == score
    return float(score), breakdown


# ---------- สูตร ----------

FULL = [(1, True), (3, True)]
SOME = [(1, True), (1, False)]


@pytest.mark.parametrize(("facts", "expected"), [
    (Facts(True, FULL, 50, 100, [], issues=0), 100),
    # วิธีต่างจากเฉลยโดยสิ้นเชิง แต่ผ่านทุกชุด
    (Facts(True, FULL, 50, 0, [], issues=0), 100),
    (Facts(True, FULL, 50, 0, [], issues=3), 97),
    # ผ่านครึ่งหนึ่ง 30 + คอมไพล์ 10 + ตรงเฉลย 40% 8 + คุณภาพ 10
    (Facts(True, SOME, 50, 40, [], issues=0), 58),
    # ผลงานจริงน้อยกว่าครึ่ง คอมไพล์ได้ตามส่วน: 24 + 8 + 0 + 8
    (Facts(True, [(2, True), (3, False)], 50, 10, [], issues=0), 40),
    # คอมไพล์ไม่ผ่าน ได้เฉพาะโครงสร้าง
    (Facts(False, (), 50, 70, []), 14),
    (Facts(False, (), 50, 19.9, []), 0),
    # ไฟล์เปล่า หรือ Hello World
    (Facts(True, [(1, False)], 0, 0, [], issues=0), 0),
    (Facts(True, [(1, False)], 9, 5, [], issues=0), 0),
    (Facts(True, [], 0, 0, [], issues=0), 0),
])
def test_points(facts, expected):
    assert points(facts)[0] == expected


def test_a_part_that_cannot_be_checked_is_shared_out():
    # ไม่มีเฉลยและไม่มีข้อกำหนด: 60 10 และ 10 กลายเป็น 75 12.5 และ 12.5
    score, breakdown = points(Facts(True, SOME, 50, None, [], issues=0))
    assert score == 62.5
    assert [item["max"] for item in breakdown["components"]] == [75, 12.5, 0, 12.5]
    assert breakdown["components"][2]["percent"] is None
    assert points(Facts(True, SOME, issues=None))[0] == pytest.approx(57.14, abs=0.01)
    assert points(Facts(True, FULL, issues=None))[0] == 100


@pytest.mark.parametrize("maximum", [1, 3, 7, 10, 33, 100, 999])
def test_full_marks_are_exact(maximum):
    for weights in ((34, 33, 33, 0), (70, 10, 20, 0), (1, 0, 99, 0), (50, 17, 16, 17)):
        change = {"weights": dict(zip(grading.COMPONENTS, weights, strict=True))}
        for issues in (0, None):
            assert points(Facts(True, FULL, issues=issues), 0, maximum, **change)[0] == maximum


def test_deductions_have_reasons_and_never_go_below_zero():
    rubric = {"elements": [LOOP | {"deduct": 15}, LOOP | {"kind": "condition"},
                           {"kind": "no_call", "name": "sorted", "deduct": 90, "hidden": False}]}
    good = Facts(True, FULL, 50, 100, [False, False, True], issues=0)
    score, breakdown = points(good, 20, **rubric)
    # หักแม้ผ่านทุกชุด เพราะผู้สอนกำหนดไว้ แล้วหักส่งช้าจากที่เหลือ
    assert score == 68
    assert [(item["kind"], item["points"]) for item in breakdown["deductions"]] == [
        ("element", 15), ("late", 17)]
    assert [item["found"] for item in breakdown["elements"]] == [False, False, True]
    good.elements = [False, False, False]
    assert points(good, 20, **rubric)[0] == 0
    # อ่านโครงสร้างไม่ได้ ไม่หัก
    good.elements = None
    assert points(good, **rubric)[0] == 100


def test_broken_code_has_a_ceiling():
    weights = {"tests": 20, "compile": 0, "structure": 80, "quality": 0}
    score, breakdown = points(Facts(False, (), 50, 100, []), weights=weights)
    assert (score, breakdown["before"]) == (30, 80)
    assert breakdown["deductions"] == [{"kind": "cap", "percent": 30, "points": 50}]


def test_broken_code_is_not_deducted_for_what_cannot_be_read():
    banned = {"kind": "no_call", "name": "sorted", "deduct": 4, "hidden": False}
    score, breakdown = points(Facts(False, (), 50, 100, [False, False]),
                              elements=[LOOP | {"deduct": 15}, banned])
    assert (score, breakdown["before"]) == (6, 10)
    assert [item["element"] for item in breakdown["deductions"]] == [1]


def test_same_input_gives_the_same_result():
    facts = Facts(True, SOME, 50, 33.33, [True], issues=1)
    assert points(facts, 7, elements=[LOOP]) == points(facts, 7, elements=[LOOP])


# ---------- ตั้งเกณฑ์ ----------

@pytest.mark.parametrize("change", [
    {"weights": {"tests": 60}},
    {"weights": {"tests": 0, "compile": 50, "structure": 0, "quality": 50}},
    {"weights": {"tests": 110, "compile": -10, "structure": 0, "quality": 0}},
    {"failed_cap": 101},
    {"elements": [{"kind": "function"}]},
    {"elements": [{"kind": "loop", "name": "x"}]},
    {"elements": [{"kind": "call", "name": "a b"}]},
    {"elements": [{"kind": "no_call", "name": "sorted"}]},
    {"elements": [LOOP, LOOP]},
    {"elements": [{"kind": "guess"}]},
])
def test_bad_rubrics_are_refused(world, change):
    path = f"/api/assignments/{world.assignment()}/rubric"
    assert world.owner.put(path, json={"rubric": RUBRIC | change}).status_code == 422
    assert world.owner.get(path).json()["rubric"] is None


def test_only_the_course_owner_changes_the_rubric(world):
    work = world.assignment()
    path = f"/api/assignments/{work}"
    file = [("files", ("a.py", CODE))]
    added = world.owner.post(f"{path}/references", data={"language": "python"}, files=file)
    assert added.status_code == 201, added.text
    file_id = added.json()["references"][0]["files"][0]["id"]
    assert added.json()["missing_references"] == ["c"]
    for c in (world.other, world.outsider, world.sa):
        for method, url, body in (
            ("PUT", "/rubric", {"rubric": RUBRIC}), ("POST", "/rubric/examples", RUBRIC),
            ("POST", "/rubric/preview", RUBRIC), ("GET", "/rubric/preview", None),
            ("DELETE", "/references/python/1", None),
        ):
            assert c.request(method, path + url, json=body).status_code == 403, url
        assert c.post(f"{path}/references", data={"language": "python"},
                      files=file).status_code == 403
    for c, status in ((world.other, 200), (world.admin, 200), (world.outsider, 403),
                      (world.sa, 403)):
        assert c.get(f"{path}/rubric").status_code == status
        assert c.get(f"{path}/references/{file_id}").status_code == status
    other_work = world.assignment()
    assert world.owner.get(
        f"/api/assignments/{other_work}/references/{file_id}").status_code == 404


def test_reference_files(world, db):
    work = world.assignment()
    path = f"/api/assignments/{work}"

    def add(name="a.py", language="python"):
        return world.owner.post(f"{path}/references", data={"language": language},
                                files=[("files", (name, CODE))])

    assert add("a.java", "java").status_code == 409
    assert add("a.exe").status_code == 400
    for number in range(1, 6):
        assert add().json()["references"][-1]["solution"] == number
    assert add().status_code == 409
    assert on_disk() == 5
    assert world.owner.delete(f"{path}/references/python/2").status_code == 200
    assert world.owner.delete(f"{path}/references/python/2").status_code == 404
    assert on_disk() == 4 and len(db.scalars(select(ReferenceFile)).all()) == 4
    # ยังไม่ใช้เกณฑ์แยกด้าน ผลเดิมจึงไม่เก่า
    assert world.owner.get(f"{path}/judging").json()["outdated"] == 0
    draft = world.assignment(publish=False)
    world.owner.post(f"/api/assignments/{draft}/references", data={"language": "python"},
                     files=[("files", ("a.py", CODE))])
    world.owner.post(f"/api/assignments/{draft}/rubric/preview", json=RUBRIC)
    assert world.owner.delete(f"/api/assignments/{draft}").status_code == 204
    assert on_disk() == 4


# ---------- ให้คะแนนจริง ----------

def grade(facts_change: dict, verdicts=("accepted", "wrong_answer")) -> store.Claimed:
    job = store.claim()
    results = [CaseResult(case, verdict) for case, verdict in zip(job.cases, verdicts, strict=True)]
    verdict = next((v for v in verdicts if v != "accepted"), "accepted")
    facts = Facts(True, [(c.case.weight, c.verdict == "accepted") for c in results],
                  **facts_change)
    assert store.finish(job, Result(verdict, "", results), Assessment(facts, (
        "Ruff", "1.0", [{"path": "main.py", "line": 1, "rule": "R1", "message": "m"}])))
    return job


def test_old_assignments_keep_their_scores(world, db):
    work = world.assignment()
    sent = send(world.sa, work).json()["id"]
    finish()
    before = detail(world.sa, sent)
    assert (before["score"], before["breakdown"]) == (50, None)
    path = f"/api/assignments/{work}"
    saved = world.owner.put(f"{path}/rubric", json={"rubric": RUBRIC}).json()
    assert saved["version"] == 1
    now = detail(world.sa, sent)
    assert (now["score"], now["breakdown"], now["outdated"]) == (50, None, True)
    # บันทึกซ้ำโดยไม่เปลี่ยน ไม่นับเป็นรุ่นใหม่
    assert world.owner.put(f"{path}/rubric", json={"rubric": RUBRIC}).json()["version"] == 1

    world.owner.put(f"/api/submissions/{sent}/grade", json={"score": 77, "reason": "x"})
    assert world.owner.post(f"{path}/recheck").json() == {"count": 1}
    job = grade({"size": 40, "reference": 50, "elements": [], "issues": 1})
    assert (job.rubric, job.rubric_version, job.known_issues) == (RUBRIC, 1, None)
    now = detail(world.sa, sent)
    assert (now["score"], now["auto_score"], now["outdated"]) == (77, 59, False)
    assert now["breakdown"]["rubric_version"] == 1
    assert now["analysis"]["status"] == "done" and len(now["analysis"]["issues"]) == 1

    # ตรวจซ้ำใช้ผลคุณภาพเดิม และกลับไปใช้คะแนนแบบเดิมได้
    world.owner.put(f"{path}/rubric", json={"rubric": None})
    world.owner.post(f"{path}/recheck")
    finish()
    grade_row = db.get(Grade, sent)
    assert (grade_row.auto_score, grade_row.breakdown, grade_row.override_score) == (50, None, 77)
    logged = db.scalars(select(AuditLog).where(AuditLog.action == "rubric_updated")).all()
    assert [row.detail["version"] for row in logged] == [1, 2]


def test_students_do_not_see_hidden_requirements(world):
    work = world.assignment()
    path = f"/api/assignments/{work}"
    rubric = RUBRIC | {"elements": [LOOP, SECRET]}
    assert world.owner.put(f"{path}/rubric", json={"rubric": rubric}).status_code == 200
    world.owner.post(f"{path}/references", data={"language": "python"},
                     files=[("files", ("reference_file.py", CODE))])
    sent = send(world.sa, work).json()["id"]
    grade({"size": 40, "reference": 50, "elements": [True, False], "issues": 0})
    mine = detail(world.sa, sent)
    assert mine["breakdown"]["elements"][1] == {
        "kind": None, "name": "", "deduct": 10, "hidden": True, "found": False}
    shown = world.sa.get(path).json()["rubric"]
    assert (len(shown["elements"]), shown["hidden_elements"]) == (1, 1)
    everything = "".join(world.sa.get(url).text for url in (
        path, f"/api/submissions/{sent}", "/api/assignments", "/api/submissions",
        "/api/dashboard", "/api/reports/mine", f"{path}/test-cases"))
    assert "secret_name" not in everything and "reference_file" not in everything
    assert "secret_name" in world.owner.get(f"/api/submissions/{sent}").text


def test_changing_references_or_starter_code_marks_results_as_old(world):
    work = world.assignment()
    path = f"/api/assignments/{work}"
    world.owner.put(f"{path}/rubric", json={"rubric": RUBRIC})
    send(world.sa, work)
    for number, url in enumerate(("references", "base-code")):
        grade({"size": 40, "reference": 50, "elements": []})
        assert world.owner.get(f"{path}/judging").json()["outdated"] == 0
        assert world.owner.post(f"{path}/{url}", data={"language": "python"}, files=[
            ("files", ("a.py", CODE))]).status_code in (200, 201), number
        assert world.owner.get(f"{path}/judging").json()["outdated"] == 1
        world.owner.post(f"{path}/recheck")
    job = store.claim()
    base, references = job.read_given()
    assert base == {"a.py": CODE} and references == [{"a.py": CODE}]


# ---------- ตัวอย่างผล ----------

def test_examples_use_the_real_formula(world):
    work = world.assignment(late_penalty_percent=20, max_score=50)
    got = world.owner.post(f"/api/assignments/{work}/rubric/examples", json=RUBRIC | {
        "elements": [LOOP, SECRET]}).json()
    scores = {item["name"]: item["score"] for item in got}
    assert (scores["perfect"], scores["late"], scores["empty"]) == (50, 40, 0)
    assert 0 < scores["broken"] < scores["half"] < 50


def test_preview_changes_nothing(world, db):
    work = world.assignment()
    path = f"/api/assignments/{work}/rubric"
    ids = [send(c, work).json()["id"] for c in (world.sa, world.sb)]
    waiting = send(world.sa, work).json()["id"]
    finish()
    finish()
    assert world.owner.get(f"{path}/preview").json() is None
    started = world.owner.post(f"{path}/preview", json=RUBRIC)
    assert (started.status_code, started.json()["status"]) == (202, "queued")
    stale = store.claim_preview()
    # ขอใหม่ระหว่างที่ของเดิมกำลังคิด ผลเดิมบันทึกไม่ได้
    world.owner.post(f"{path}/preview", json=RUBRIC)
    assert not store.finish_preview(stale, {})
    finish()
    claimed = store.claim_preview()
    assert sorted(claimed.submissions) == sorted([ids[1], waiting])
    assert store.finish_preview(claimed, {waiting: Structure(40, 50.0, [], [])})
    assert store.claim_preview() is None
    shown = world.owner.get(f"{path}/preview").json()
    # เจ้าของวิชาเห็นเฉพาะคนในกลุ่มที่สอน
    assert [row["submission_id"] for row in shown["rows"]] == [waiting]
    row = shown["rows"][0]
    assert (row["before"], row["is_overridden"]) == (50, False)
    # 30 + 10 + 10 จาก 90 คะแนนที่ตรวจได้ เพราะยังไม่มีผลคุณภาพ
    assert row["after"] == pytest.approx(55.56, abs=0.01)
    assert detail(world.sa, waiting)["score"] == 50
    assert db.scalar(select(Grade).where(Grade.breakdown.is_not(None))) is None
    assert len(db.scalars(select(RubricPreview)).all()) == 1


def test_latest_ids(world, db):
    work = world.assignment()
    made = [send(c, work).json()["id"] for c in (world.sa, world.sa, world.sb)]
    assert set(db.scalars(rubrics.latest_ids(work))) == set(made[1:])


def test_defaults_are_valid():
    assert Rubric().model_dump()["weights"] == {
        "tests": 70, "compile": 10, "structure": 20, "quality": 0}
