import pytest

ASSIGNMENT = {"title": "Sum", "description": "Add numbers", "allowed_languages": ["python", "c"]}
HIDDEN = {"input_data": "hidden-in", "expected_output": "hidden-out", "is_hidden": True}


@pytest.fixture
def course(login_as):
    teacher = login_as("teacher")
    data = teacher.post("/api/courses", json={"code": "CS101", "name": "Programming"}).json()
    return teacher, data


def test_join_code_is_only_shown_to_those_who_manage_the_course(login_as, course):
    teacher, data = course
    code = data["join_code"]
    assert len(code) == 10
    student = login_as("student")
    joined = student.post("/api/courses/join", json={"join_code": f" {code.lower()} "})
    assert joined.status_code == 201 and joined.json()["join_code"] is None
    assert student.get("/api/courses").json()["items"][0]["join_code"] is None
    assert student.get("/api/dashboard").json()["courses"][0]["join_code"] is None
    assert login_as("admin").get("/api/courses").json()["items"][0]["join_code"] == code
    assert teacher.get("/api/courses").json()["items"][0]["join_code"] == code
    assert student.post("/api/courses/join", json={"join_code": code}).status_code == 409


def test_course_id_does_not_let_a_student_in(login_as, course):
    _, data = course
    student = login_as("student")
    assert student.post(f"/api/courses/{data['id']}/enroll").status_code == 404
    assert student.post("/api/courses/join", json={"join_code": str(data["id"])}).status_code == 404
    assert student.get(f"/api/courses/{data['id']}/assignments").status_code == 403


def test_guessing_join_codes_is_limited(login_as):
    student = login_as("student")
    codes = [
        student.post("/api/courses/join", json={"join_code": f"GUESS{i}"}).status_code
        for i in range(11)
    ]
    assert codes == [404] * 10 + [429]


def test_hidden_test_cases_and_access_per_course(login_as, course):
    teacher, data = course
    path = f"/api/courses/{data['id']}/assignments"
    assignment = teacher.post(path, json=ASSIGNMENT).json()
    cases = f"/api/assignments/{assignment['id']}/test-cases"
    teacher.post(cases, json={"input_data": "1", "expected_output": "1"})
    teacher.post(cases, json=HIDDEN)
    assert teacher.get(cases).json()["items"][1]["input_data"] == "hidden-in"

    student = login_as("student")
    assert student.get(cases).status_code == 403
    student.post("/api/courses/join", json={"join_code": data["join_code"]})
    seen = student.get(cases)
    assert "hidden-in" not in seen.text and "hidden-out" not in seen.text
    assert seen.json()["items"][0]["input_data"] == "1"
    assert seen.json()["items"][1]["is_hidden"] is True

    outsider = login_as("teacher", "other@example.com")
    for url in (path, f"/api/assignments/{assignment['id']}", cases):
        assert outsider.get(url).status_code == 403
    for c in (outsider, student):
        assert c.post(path, json=ASSIGNMENT).status_code == 403
        assert c.post(cases, json=HIDDEN).status_code == 403
    assert outsider.get("/api/courses").json()["total"] == 0
    assert teacher.get("/api/assignments/999").status_code == 404


def test_former_teacher_loses_access_to_hidden_test_cases(login_as, course):
    teacher, data = course
    assignment = teacher.post(f"/api/courses/{data['id']}/assignments", json=ASSIGNMENT).json()
    admin = login_as("admin")
    admin.patch(f"/api/users/{teacher.user['id']}/role", json={"role": "student"})
    login = {"email": "teacher@example.com", "password": "correct horse battery"}
    assert teacher.post("/api/auth/login", json=login).status_code == 200
    assert teacher.get(f"/api/assignments/{assignment['id']}/test-cases").status_code == 403


@pytest.mark.parametrize(("change", "status"), [
    ({"allowed_languages": ["python", "c", "cpp", "java", "csharp"]}, 201),
    ({"allowed_languages": ["pascal"]}, 422),
    ({"allowed_languages": []}, 422),
    ({"allowed_languages": "python"}, 422),
    ({"deadline": "2027-01-01T00:00:00"}, 422),
    ({"deadline": "2027-01-01T00:00:00+07:00"}, 201),
])
def test_assignment_validation(course, change, status):
    teacher, data = course
    response = teacher.post(f"/api/courses/{data['id']}/assignments", json=ASSIGNMENT | change)
    assert response.status_code == status
    if status == 201 and "deadline" in change:
        assert response.json()["deadline"] == "2026-12-31T17:00:00Z"


def test_every_list_is_paginated_with_a_maximum(login_as, course):
    teacher, data = course
    for i in range(2):
        teacher.post("/api/courses", json={"code": f"X{i}", "name": "n"})
    first = teacher.get("/api/courses", params={"limit": 2}).json()
    rest = teacher.get("/api/courses", params={"limit": 2, "offset": 2}).json()
    assert first["total"] == 3 and len(first["items"]) == 2 and len(rest["items"]) == 1
    assert rest["items"][0]["id"] == data["id"]

    assignment = teacher.post(f"/api/courses/{data['id']}/assignments", json=ASSIGNMENT).json()
    admin = login_as("admin")
    for path in (
        "/api/courses", "/api/users", "/api/audit-logs",
        f"/api/courses/{data['id']}/assignments",
        f"/api/assignments/{assignment['id']}/test-cases",
    ):
        assert set(admin.get(path).json()) == {"items", "total", "limit", "offset"}
        assert admin.get(path, params={"limit": 101}).status_code == 422
        assert admin.get(path, params={"offset": -1}).status_code == 422


def test_dashboard_counts_real_rows_for_each_role(login_as, course):
    teacher, data = course
    path = f"/api/courses/{data['id']}/assignments"
    teacher.post(path, json=ASSIGNMENT)
    teacher.post(path, json=ASSIGNMENT | {"deadline": "2020-01-01T00:00:00Z"})
    login_as("teacher", "other@example.com").post("/api/courses", json={"code": "Z", "name": "z"})
    student, admin = login_as("student"), login_as("admin")
    empty = {"courses": 0, "assignments": 0, "open_assignments": 0}
    assert student.get("/api/dashboard").json() == {"stats": empty, "courses": []}
    student.post("/api/courses/join", json={"join_code": data["join_code"]})
    assert student.get("/api/dashboard").json()["stats"] == {
        "courses": 1, "assignments": 2, "open_assignments": 1}
    assert teacher.get("/api/dashboard").json()["stats"] == {
        "courses": 1, "assignments": 2, "students": 1}
    assert admin.get("/api/dashboard").json()["stats"] == {
        "courses": 2, "assignments": 2, "student_accounts": 1, "teacher_accounts": 2,
        "admin_accounts": 1, "disabled_accounts": 0}
