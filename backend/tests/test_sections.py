from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select

from app.models import AuditLog, Enrollment

JOIN = "/api/sections/join"


@pytest.fixture
def two_teachers(login_as):
    """วิชาเดียวสองกลุ่ม: owner สอนกลุ่ม a ส่วน other สอนกลุ่ม b"""
    admin, owner = login_as("admin"), login_as("teacher", "owner@example.com")
    other = login_as("teacher", "other@example.com")
    course = owner.post("/api/courses", json={"code": "CS1", "name": "C"}).json()
    path = f"/api/courses/{course['id']}/sections"
    a = owner.post(path, json={"name": "A", "term": "1/2569"}).json()
    b = admin.post(
        path, json={"name": "B", "term": "1/2569", "teacher_id": other.user["id"]}).json()
    return admin, owner, other, course, a, b


def manage_requests(section_id, student_id=1):
    path = f"/api/sections/{section_id}"
    return [
        ("PATCH", path, {"name": "X", "term": "T"}),
        ("PATCH", f"{path}/status", {"is_closed": True}),
        ("POST", f"{path}/join-code", None),
        ("DELETE", f"{path}/join-code", None),
        ("GET", f"{path}/students", None),
        ("POST", f"{path}/students", {"student": "student@example.com"}),
        ("DELETE", f"{path}/students/{student_id}", None),
    ]


def test_teachers_manage_only_the_sections_they_teach(two_teachers):
    admin, owner, other, course, a, b = two_teachers
    for method, url, body in manage_requests(b["id"]):
        assert owner.request(method, url, json=body).status_code == 403, url
    for method, url, body in manage_requests(a["id"]):
        assert other.request(method, url, json=body).status_code == 403, url
    assert other.get(f"/api/sections/{a['id']}").status_code == 403

    path = f"/api/courses/{course['id']}"
    for c, names in ((admin, ["B", "A"]), (owner, ["A"]), (other, ["B"])):
        assert [s["name"] for s in c.get(f"{path}/sections").json()["items"]] == names
    assert other.get(path).json()["can_edit"] is False
    edit = {"code": "X", "name": "X"}
    assert other.patch(path, json=edit).status_code == 403
    assert other.patch(f"{path}/status", json={"is_closed": True}).status_code == 403
    new = {"name": "C", "term": "T"}
    assert other.post(f"{path}/sections", json=new).status_code == 403


def test_a_student_changing_ids_gets_nothing(two_teachers, login_as):
    _, _, _, course, a, b = two_teachers
    student = login_as("student")
    assert student.post(JOIN, json={"join_code": a["join_code"]}).status_code == 201
    for section in (a, b):
        for method, url, body in manage_requests(section["id"], student.user["id"]):
            assert student.request(method, url, json=body).status_code == 403, url
    assert student.get(f"/api/sections/{b['id']}").status_code == 403
    mine = student.get(f"/api/sections/{a['id']}").json()
    assert mine["join_code"] is None and mine["student_count"] is None
    listed = student.get(f"/api/courses/{course['id']}/sections")
    assert [s["id"] for s in listed.json()["items"]] == [a["id"]]
    assert a["join_code"] not in listed.text

    outsider = login_as("student", "outsider@example.com")
    for url in (f"/api/courses/{course['id']}", f"/api/courses/{course['id']}/sections",
                f"/api/sections/{a['id']}"):
        assert outsider.get(url).status_code == 403
    assert outsider.get("/api/sections").json()["total"] == 0
    assert student.post("/api/courses", json={"code": "X", "name": "X"}).status_code == 403


def test_only_an_admin_assigns_teachers(two_teachers, login_as):
    admin, owner, other, course, a, _ = two_teachers
    student = login_as("student")
    path, body = f"/api/sections/{a['id']}", {"name": "A", "term": "1/2569"}
    give = body | {"teacher_id": other.user["id"]}
    assert owner.patch(path, json=give).status_code == 403
    assert admin.patch(path, json=body | {"teacher_id": student.user["id"]}).status_code == 409
    assert admin.patch(path, json=give).json()["teacher"]["id"] == other.user["id"]
    assert owner.get(path).status_code == 403 and other.get(path).status_code == 200
    course_path = f"/api/courses/{course['id']}"
    edit = {"code": "CS1", "name": "C", "teacher_id": other.user["id"]}
    for method, path in (("PATCH", course_path), ("POST", "/api/courses")):
        assert owner.request(method, path, json=edit).status_code == 403
    created = admin.post("/api/courses", json=edit).json()
    assert created["teacher"]["id"] == other.user["id"]
    assert admin.patch(course_path, json=edit).json()["teacher"]["id"] == other.user["id"]


def test_section_names_are_unique_within_a_course_and_term(two_teachers):
    _, owner, _, course, a, _ = two_teachers
    path = f"/api/courses/{course['id']}/sections"
    assert owner.post(path, json={"name": "A", "term": "1/2569"}).status_code == 409
    second = owner.post(path, json={"name": "A", "term": "2/2569"})
    assert second.status_code == 201
    clash = owner.patch(f"/api/sections/{second.json()['id']}", json={
        "name": "A", "term": "1/2569"})
    assert clash.status_code == 409


def test_join_code_can_be_replaced_and_turned_off(two_teachers, login_as):
    _, owner, _, _, a, _ = two_teachers
    student = login_as("student")
    path = f"/api/sections/{a['id']}/join-code"
    new = owner.post(path).json()["join_code"]
    assert new != a["join_code"]
    assert student.post(JOIN, json={"join_code": a["join_code"]}).status_code == 404
    assert owner.delete(path).json()["join_code"] is None
    assert student.post(JOIN, json={"join_code": new}).status_code == 404
    again = owner.post(path).json()["join_code"]
    assert student.post(JOIN, json={"join_code": f" {again.lower()} "}).status_code == 201


def test_nothing_closed_accepts_students(two_teachers, login_as):
    _, owner, _, course, a, _ = two_teachers
    student = login_as("student")
    add = f"/api/sections/{a['id']}/students"
    for path in (f"/api/courses/{course['id']}/status", f"/api/sections/{a['id']}/status"):
        assert owner.patch(path, json={"is_closed": True}).json()["is_closed"] is True
        assert student.post(JOIN, json={"join_code": a["join_code"]}).status_code == 409
        assert owner.post(add, json={"student": "student@example.com"}).status_code == 409
        owner.patch(path, json={"is_closed": False})
    assert student.post(JOIN, json={"join_code": a["join_code"]}).status_code == 201


def test_adding_and_removing_students(two_teachers, login_as):
    admin, owner, _, course, a, b = two_teachers
    student = login_as("student")
    edit = {"email": "student@example.com", "full_name": "สมชาย ใจดี", "student_code": "650001"}
    admin.patch(f"/api/users/{student.user['id']}", json=edit)
    path = f"/api/sections/{a['id']}/students"
    assert owner.post(path, json={"student": "650001"}).json()["full_name"] == "สมชาย ใจดี"
    assert owner.post(path, json={"student": " Student@Example.com "}).status_code == 409
    # อยู่วิชาเดียวกันสองกลุ่มไม่ได้
    assert student.post(JOIN, json={"join_code": b["join_code"]}).status_code == 409
    assert owner.get(path, params={"search": "ใจดี"}).json()["total"] == 1
    assert owner.get(path, params={"search": "%"}).json()["total"] == 0
    for unknown in ("nobody@example.com", "owner@example.com"):
        assert owner.post(path, json={"student": unknown}).status_code == 409
    one = f"{path}/{student.user['id']}"
    assert owner.delete(one).status_code == 204
    assert owner.delete(one).status_code == 404
    assert student.get(f"/api/courses/{course['id']}").status_code == 403


def test_joining_two_sections_at_once_enrols_only_once(two_teachers, login_as, db):
    _, _, _, _, a, b = two_teachers
    student = login_as("student")
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(
            lambda s: student.post(JOIN, json={"join_code": s["join_code"]}).status_code, (a, b)))
    assert sorted(codes) == [201, 409]
    assert db.scalar(select(func.count(Enrollment.id))) == 1


def test_ids_too_large_for_the_database_are_rejected(login_as):
    admin = login_as("admin")
    for path in ("courses", "sections", "assignments"):
        assert admin.get(f"/api/{path}/{2**31}").status_code == 422
    assert admin.patch(f"/api/users/{2**31}/status", json={"is_active": True}).status_code == 422


def test_audit_names_the_section_but_never_the_join_code(two_teachers, login_as, db):
    _, owner, _, course, a, _ = two_teachers
    student = login_as("student")
    student.post(JOIN, json={"join_code": a["join_code"]})
    owner.delete(f"/api/sections/{a['id']}/students/{student.user['id']}")
    code = owner.post(f"/api/sections/{a['id']}/join-code").json()["join_code"]
    owner.patch(f"/api/courses/{course['id']}/status", json={"is_closed": True})
    logs = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    actions = [log.action for log in logs if not log.action.startswith("login")]
    assert actions == [
        "course_created", "section_created", "section_created", "student_joined",
        "student_removed", "join_code_changed", "course_status_changed"]
    removed = next(log for log in logs if log.action == "student_removed")
    assert removed.target_user_id == student.user["id"]
    assert removed.detail == {"course": "CS1", "section": "A"}
    text = " ".join(str(log.detail) for log in logs)
    assert code not in text and a["join_code"] not in text
