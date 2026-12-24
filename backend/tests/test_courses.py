import pytest


@pytest.fixture
def course(login_as):
    """วิชาหนึ่งวิชาพร้อมกลุ่มเรียนหนึ่งกลุ่ม"""
    teacher = login_as("teacher")
    data = teacher.post("/api/courses", json={"code": "CS101", "name": "Programming"}).json()
    section = {"name": "1", "term": "1/2569"}
    data["section"] = teacher.post(f"/api/courses/{data['id']}/sections", json=section).json()
    data["join_code"] = data["section"]["join_code"]
    return teacher, data


def test_guessing_join_codes_is_limited(login_as):
    student = login_as("student")
    codes = [
        student.post("/api/sections/join", json={"join_code": f"GUESS{i}"}).status_code
        for i in range(11)
    ]
    assert codes == [404] * 10 + [429]


def test_every_list_is_paginated_with_a_maximum(login_as, course):
    teacher, data = course
    for i in range(2):
        teacher.post("/api/courses", json={"code": f"X{i}", "name": "n"})
    first = teacher.get("/api/courses", params={"limit": 2}).json()
    rest = teacher.get("/api/courses", params={"limit": 2, "offset": 2}).json()
    assert first["total"] == 3 and len(first["items"]) == 2 and len(rest["items"]) == 1
    assert rest["items"][0]["id"] == data["id"]

    admin = login_as("admin")
    for path in ("courses", "sections", "users", "audit-logs", "assignments", "submissions"):
        assert set(admin.get(f"/api/{path}").json()) == {"items", "total", "limit", "offset"}
        assert admin.get(f"/api/{path}", params={"limit": 101}).status_code == 422
        assert admin.get(f"/api/{path}", params={"offset": -1}).status_code == 422
