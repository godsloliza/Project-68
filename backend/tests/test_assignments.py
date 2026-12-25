from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD
from sqlalchemy import select

from app.models import AuditLog

ASSIGNMENT = {"title": "ผลบวก", "description": "บวกเลข", "allowed_languages": ["python", "c"]}
CASE = {"input_data": "1 2", "expected_output": "3"}
HIDDEN = {"input_data": "hidden-in", "expected_output": "hidden-out", "is_hidden": True}


def at(**delta) -> str:
    return (datetime.now(UTC) + timedelta(**delta)).isoformat()


class World:
    """วิชาเดียวสองกลุ่ม: owner สอน A, other สอน B และมีนักศึกษากลุ่มละคน"""

    def __init__(self, login_as):
        self.admin = login_as("admin")
        self.owner = login_as("teacher", "owner@example.com")
        self.other = login_as("teacher", "other@example.com")
        self.outsider = login_as("teacher", "outsider@example.com")
        course = self.owner.post("/api/courses", json={"code": "CS1", "name": "C"}).json()
        self.course = course["id"]
        path = f"/api/courses/{self.course}/sections"
        self.a = self.owner.post(path, json={"name": "A", "term": "1/2569"}).json()
        self.b = self.admin.post(path, json={
            "name": "B", "term": "1/2569", "teacher_id": self.other.user["id"]}).json()
        self.sa = self.student(login_as, "sa", self.a)
        self.sb = self.student(login_as, "sb", self.b)

    @staticmethod
    def student(login_as, name, section):
        c = login_as("student", f"{name}@example.com")
        c.post("/api/sections/join", json={"join_code": section["join_code"]})
        return c

    def assignment(self, *, publish=True, schedule=None, sections=None, **change) -> int:
        made = self.owner.post(
            f"/api/courses/{self.course}/assignments", json=ASSIGNMENT | change)
        assert made.status_code == 201, made.text
        path = f"/api/assignments/{made.json()['id']}"
        for case in (CASE, HIDDEN):
            assert self.owner.post(f"{path}/test-cases", json=case).status_code == 201
        for section in sections or [self.a, self.b]:
            put = self.admin.put(
                f"{path}/schedules/{section['id']}",
                json=schedule or {"opens_at": at(hours=-1), "due_at": at(hours=1)})
            assert put.status_code == 200, put.text
        if publish:
            done = self.owner.patch(f"{path}/status", json={"status": "published"})
            assert done.status_code == 200, done.text
        return made.json()["id"]


@pytest.fixture
def world(login_as):
    return World(login_as)


def test_drafts_and_unopened_work_look_missing_to_students(world):
    draft = world.assignment(publish=False)
    future = world.assignment(schedule={"opens_at": at(hours=1)})
    only_b = world.assignment(sections=[world.b])
    for hidden in (draft, future, only_b, 9999):
        for path in ("", "/test-cases"):
            url = f"/api/assignments/{hidden}{path}"
            assert world.sa.get(url).status_code == 404, url
    assert world.sa.get("/api/assignments").json()["total"] == 0
    assert world.sb.get("/api/assignments").json()["total"] == 1
    # ผู้สอนร่วมไม่เห็นฉบับร่างของผู้รับผิดชอบวิชา ส่วนอาจารย์นอกวิชาไม่เห็นอะไรเลย
    assert world.other.get(f"/api/assignments/{draft}").status_code == 404
    assert world.other.get("/api/assignments").json()["total"] == 2
    assert world.outsider.get(f"/api/assignments/{only_b}").status_code == 403
    assert world.outsider.get("/api/assignments").json()["total"] == 0


def test_hidden_test_cases_never_reach_students(world):
    work = world.assignment()
    url = f"/api/assignments/{work}/test-cases"
    for staff in (world.owner, world.other, world.admin):
        assert "hidden-in" in staff.get(url).text
    seen = world.sa.get(url)
    assert [case["is_hidden"] for case in seen.json()] == [False, True]
    assert seen.json()[0]["input_data"] == "1 2"
    everything = "".join(world.sa.get(path).text for path in (
        url, f"/api/assignments/{work}", "/api/assignments", "/api/dashboard",
        "/api/submissions"))
    assert "hidden-in" not in everything and "hidden-out" not in everything


def test_only_course_owners_change_assignments(world):
    work = world.assignment()
    path = f"/api/assignments/{work}"
    case = world.owner.get(f"{path}/test-cases").json()[0]["id"]
    requests = [
        ("POST", f"/api/courses/{world.course}/assignments", ASSIGNMENT),
        ("PUT", path, ASSIGNMENT),
        ("PATCH", f"{path}/status", {"status": "closed"}),
        ("POST", f"{path}/test-cases", CASE),
        ("PUT", f"{path}/test-cases/order", {"ids": [case]}),
        ("PUT", f"/api/test-cases/{case}", CASE),
        ("DELETE", f"/api/test-cases/{case}", None),
    ]
    for c in (world.other, world.outsider, world.sa):
        for method, url, body in requests:
            assert c.request(method, url, json=body).status_code == 403, (method, url)
    for c in (world.outsider, world.sa):
        for url in (f"{path}/schedules", f"{path}/roster"):
            assert c.get(url).status_code == 403


def test_teachers_schedule_only_their_own_sections(world):
    work = world.assignment()
    path = f"/api/assignments/{work}/schedules"
    body = {"opens_at": at(hours=-1), "due_at": at(hours=2)}
    assert world.other.put(f"{path}/{world.b['id']}", json=body).status_code == 200
    assert world.other.put(f"{path}/{world.a['id']}", json=body).status_code == 403
    assert world.owner.put(f"{path}/{world.b['id']}", json=body).status_code == 403
    assert world.sa.put(f"{path}/{world.a['id']}", json=body).status_code == 403
    assert [s["section_name"] for s in world.owner.get(path).json()] == ["A"]
    assert [s["section_name"] for s in world.admin.get(path).json()] == ["A", "B"]
    # กลุ่มของวิชาอื่นใช้กับงานนี้ไม่ได้
    course = world.outsider.post("/api/courses", json={"code": "X", "name": "X"}).json()["id"]
    foreign = world.outsider.post(
        f"/api/courses/{course}/sections", json={"name": "X", "term": "T"}).json()["id"]
    assert world.admin.put(f"{path}/{foreign}", json=body).status_code == 404


@pytest.mark.parametrize(("body", "status"), [
    ({"opens_at": "2027-01-01T00:00:00"}, 422),  # ไม่มีเขตเวลา
    ({"opens_at": "2027-01-01T00:00:00+07:00"}, 200),
    ({"opens_at": "2027-01-02T00:00:00Z", "due_at": "2027-01-01T00:00:00Z"}, 422),
    ({"opens_at": "2027-01-01T00:00:00Z", "late_until": "2027-01-02T00:00:00Z"}, 422),
    ({"opens_at": "2027-01-01T00:00:00Z", "due_at": "2027-01-02T00:00:00Z",
      "late_until": "2027-01-02T00:00:00Z"}, 422),
])
def test_schedule_validation(world, body, status):
    work = world.assignment(publish=False)
    response = world.owner.put(f"/api/assignments/{work}/schedules/{world.a['id']}", json=body)
    assert response.status_code == status
    if status == 200:
        assert response.json()[0]["opens_at"] == "2026-12-31T17:00:00Z"


@pytest.mark.parametrize(("change", "status"), [
    ({"allowed_languages": ["python", "c", "cpp", "java", "csharp"]}, 201),
    ({"allowed_languages": ["pascal"]}, 422),
    ({"allowed_languages": []}, 422),
    ({"title": "  "}, 422),
    ({"max_score": 0}, 422),
    ({"late_penalty_percent": 101}, 422),
    ({"max_attempts": 0}, 422),
])
def test_assignment_validation(world, change, status):
    path = f"/api/courses/{world.course}/assignments"
    assert world.owner.post(path, json=ASSIGNMENT | change).status_code == status


def test_publishing_needs_a_test_case_and_a_schedule(world):
    made = world.owner.post(f"/api/courses/{world.course}/assignments", json=ASSIGNMENT).json()
    path = f"/api/assignments/{made['id']}"

    def publish():
        return world.owner.patch(f"{path}/status", json={"status": "published"})

    assert "ชุดทดสอบ" in publish().json()["detail"]
    case = world.owner.post(f"{path}/test-cases", json=CASE).json()
    assert "กำหนดเวลา" in publish().json()["detail"]
    assert world.owner.patch(f"{path}/status", json={"status": "closed"}).status_code == 409
    world.owner.put(f"{path}/schedules/{world.a['id']}", json={"opens_at": at(hours=-1)})
    assert publish().json()["status"] == "published"
    assert world.owner.delete(f"/api/test-cases/{case['id']}").status_code == 409
    assert world.owner.patch(f"{path}/status", json={"status": "draft"}).status_code == 422
    assert world.owner.patch(f"{path}/status", json={"status": "closed"}).status_code == 200
    assert world.sa.get(path).json()["phase"] == "ended"
    world.owner.patch(f"/api/courses/{world.course}/status", json={"is_closed": True})
    new = world.owner.post(f"/api/courses/{world.course}/assignments", json=ASSIGNMENT)
    assert new.status_code == 409


def test_test_cases_can_be_edited_and_reordered(world):
    work = world.assignment()
    path = f"/api/assignments/{work}/test-cases"
    first, second = (case["id"] for case in world.owner.get(path).json())
    order = world.owner.put(f"{path}/order", json={"ids": [second, first]})
    assert [case["id"] for case in order.json()] == [second, first]
    assert world.owner.put(f"{path}/order", json={"ids": [second]}).status_code == 409
    assert world.owner.put(f"{path}/order", json={"ids": [first, first]}).status_code == 409
    numeric = CASE | {"compare_mode": "numeric", "tolerance": 0.001, "weight": 3}
    saved = world.owner.put(f"/api/test-cases/{first}", json=numeric).json()
    assert (saved["compare_mode"], saved["tolerance"], saved["weight"]) == ("numeric", 0.001, 3)
    for bad in ({"compare_mode": "numeric"}, {"tolerance": 1}, {"weight": -1},
                {"compare_mode": "regex"}):
        assert world.owner.put(f"/api/test-cases/{first}", json=CASE | bad).status_code == 422
    assert world.owner.delete(f"/api/test-cases/{first}").status_code == 204
    assert len(world.owner.get(path).json()) == 1


def test_lists_filter_by_state_and_put_the_nearest_deadline_first(world):
    late = {"opens_at": at(hours=-3), "due_at": at(hours=-2)}
    ended = world.assignment(title="หมดเวลา", schedule=late)
    later = world.assignment(title="ทีหลัง", schedule={
        "opens_at": at(hours=-1), "due_at": at(hours=9)})
    soon = world.assignment(title="ใกล้ส่ง")
    no_limit = world.assignment(title="100%", schedule={"opens_at": at(hours=-1)})

    def ids(c, **params):
        return [a["id"] for a in c.get("/api/assignments", params=params).json()["items"]]

    assert ids(world.sa) == [soon, later, no_limit, ended]
    assert ids(world.sa, state="todo") == [soon, later, no_limit]
    assert ids(world.sa, state="missed") == [ended]
    assert ids(world.sa, state="submitted") == ids(world.sa, state="draft") == []
    assert ids(world.sa, search="%") == [no_limit]
    draft = world.assignment(publish=False)
    assert ids(world.owner, state="draft") == [draft] and ids(world.other, state="draft") == []

    # ยอดบนแท็บเท่ากับจำนวนในรายการของแต่ละสิทธิ์ และนับตามคำค้นกับวิชาที่เลือก
    for who, states in ((world.sa, ("todo", "submitted", "missed")),
                        (world.owner, ("published", "draft", "closed")),
                        (world.other, ("published", "draft", "closed"))):
        counts = who.get("/api/assignments/counts").json()
        assert counts == {"all": len(ids(who)), **{key: len(ids(who, state=key)) for key in states}}
    none = world.owner.get("/api/assignments/counts", params={"search": "ไม่มีชื่อนี้"}).json()
    assert set(none.values()) == {0}
    assert ids(world.owner, course_id=9999) == []
    stats = world.sa.get("/api/dashboard").json()["stats"]
    idle = {"waiting": 0, "failed": 0, "outdated": 0}
    assert stats == idle | {"courses": 1, "assignments": 4, "todo": 3, "missed": 1, "submitted": 0}
    stats = world.owner.get("/api/dashboard").json()["stats"]
    assert stats == idle | {"courses": 1, "assignments": 5, "students": 1, "drafts": 1}
    stats = world.admin.get("/api/dashboard").json()["stats"]
    assert stats == idle | {
        "courses": 1, "assignments": 5, "student_accounts": 2, "teacher_accounts": 3,
        "admin_accounts": 1, "disabled_accounts": 0}


def test_former_teacher_loses_access_to_hidden_test_cases(world):
    work = world.assignment()
    world.admin.patch(f"/api/users/{world.owner.user['id']}/role", json={"role": "student"})
    world.owner.post(
        "/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    assert world.owner.get(f"/api/assignments/{work}/test-cases").status_code == 404


def test_audit_names_the_assignment_but_not_the_test_data(world, db):
    work = world.assignment()
    world.owner.put(f"/api/assignments/{work}", json=ASSIGNMENT | {"max_score": 50})
    logs = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    actions = [log.action for log in logs if log.action.startswith(("assign", "test", "sched"))]
    assert actions == [
        "assignment_created", "test_case_created", "test_case_created", "schedule_set",
        "schedule_set", "assignment_status_changed", "assignment_updated"]
    assert logs[-1].detail == {"course": "CS1", "assignment": "ผลบวก", "fields": ["max_score"]}
    assert "hidden-in" not in " ".join(str(log.detail) for log in logs)
