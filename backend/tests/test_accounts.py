"""การจัดการบัญชีโดย admin และการนำเข้าจาก CSV"""
import csv
import io

import pytest
from conftest import ORIGIN, PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models import AuditLog, Enrollment, User
from app.services import csv_files

LOGIN = "/api/auth/login"
NEW = {"email": "new@example.com", "full_name": "ใหม่", "role": "student", "student_code": "65-1"}
HEADER = "email,full_name,student_code\n"


def sign_in(email, password):
    c = TestClient(app, headers=ORIGIN)
    return c, c.post(LOGIN, json={"email": email, "password": password})


# ---------- บัญชี ----------

def test_new_account_must_replace_its_temporary_password(login_as, db):
    admin = login_as("admin")
    created = admin.post("/api/users", json=NEW)
    assert created.status_code == 201 and created.headers["cache-control"] == "no-store"
    temporary = created.json()["temporary_password"]
    user, response = sign_in(NEW["email"], temporary)
    assert response.json()["must_change_password"] is True
    for path in ("dashboard", "courses", "sections"):
        assert user.get(f"/api/{path}").status_code == 403
    assert user.post("/api/sections/join", json={"join_code": "X"}).status_code == 403
    assert user.get("/api/auth/me").status_code == 200

    change = {"current_password": temporary, "new_password": temporary}
    assert user.post("/api/auth/password", json=change).status_code == 400
    change["new_password"] = PASSWORD
    assert user.post("/api/auth/password", json=change).status_code < 300
    assert user.get("/api/dashboard").status_code == 200
    assert user.get("/api/auth/me").json()["must_change_password"] is False
    assert sign_in(NEW["email"], temporary)[1].status_code == 401

    stored = db.scalars(select(User).where(User.email == NEW["email"])).one()
    logs = " ".join(str(vars(log)) for log in db.scalars(select(AuditLog)))
    assert temporary not in stored.password_hash and temporary not in logs
    assert temporary not in admin.get("/api/users").text


def test_admin_reset_gives_a_new_temporary_password(login_as):
    admin, student = login_as("admin"), login_as("student")
    path = "/api/users/{}/temporary-password"
    temporary = admin.post(path.format(student.user["id"])).json()["temporary_password"]
    assert student.get("/api/auth/me").status_code == 401
    assert sign_in("student@example.com", PASSWORD)[1].status_code == 401
    assert sign_in("student@example.com", temporary)[1].json()["must_change_password"] is True
    assert admin.post(path.format(admin.user["id"])).status_code == 409
    assert admin.post(path.format(999)).status_code == 404


def test_search_filters_and_pages(login_as):
    admin = login_as("admin")
    login_as("teacher")
    for i in range(3):
        admin.post("/api/users", json=NEW | {
            "email": f"s{i}@example.com", "full_name": f"สมชาย {i}", "student_code": f"6500{i}"})

    def emails(**params):
        page = admin.get("/api/users", params=params).json()
        return page["total"], [user["email"] for user in page["items"]]

    assert emails(search="สมชาย", limit=2) == (3, ["s0@example.com", "s1@example.com"])
    assert emails(search="65001") == (1, ["s1@example.com"])
    assert emails(search="S2@EXAMPLE") == (1, ["s2@example.com"])
    assert emails(search="%")[0] == emails(search="_")[0] == 0
    assert emails(role="teacher") == (1, ["teacher@example.com"])
    s0 = admin.get("/api/users", params={"search": "s0@"}).json()["items"][0]
    admin.patch(f"/api/users/{s0['id']}/status", json={"is_active": False})
    assert emails(status="disabled") == (1, ["s0@example.com"])
    assert emails(status="active", role="student")[0] == 2
    assert admin.get("/api/users", params={"role": "owner"}).status_code == 422
    assert admin.get("/api/users", params={"search": "\x00"}).status_code == 422


def test_email_and_student_code_stay_unique(login_as, db):
    admin = login_as("admin")
    first = admin.post("/api/users", json=NEW).json()["user"]
    assert admin.post("/api/users", json=NEW | {"student_code": None}).status_code == 409
    clash = admin.post("/api/users", json=NEW | {"email": "b@example.com"})
    assert clash.status_code == 409 and "รหัสนักศึกษา" in clash.json()["detail"]
    for i in range(2):  # ไม่มีรหัสนักศึกษาซ้ำกันได้หลายคน
        blank = NEW | {"email": f"t{i}@example.com", "role": "teacher", "student_code": " "}
        assert admin.post("/api/users", json=blank).json()["user"]["student_code"] is None
    path = f"/api/users/{first['id']}"
    edit = {"email": "t0@example.com", "full_name": "x", "student_code": "65-1"}
    assert admin.patch(path, json=edit).status_code == 409
    assert admin.patch(path, json=edit | {"email": "new@example.com"}).json()["full_name"] == "x"
    log = db.scalars(select(AuditLog).where(AuditLog.action == "user_updated")).one()
    assert log.detail == {"fields": ["full_name"]}


def test_other_roles_reach_no_account_endpoint(login_as):
    for role in ("student", "teacher"):
        c = login_as(role)
        for method, path in (
            ("POST", ""), ("PATCH", "/1"), ("POST", "/1/temporary-password"),
            ("GET", "/import/template"), ("POST", "/import/preview"), ("POST", "/import"),
        ):
            assert c.request(method, f"/api/users{path}", json={}).status_code == 403, path


# ---------- CSV ----------

def preview(c, content):
    return c.post("/api/users/import/preview", content=content)


def import_csv(c, content, **params):
    return c.post("/api/users/import", content=content, params=params)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_import_into_a_section(login_as, db, encoding):
    admin = login_as("admin")
    course = admin.post("/api/courses", json={"code": "CS1", "name": "C"}).json()
    section = admin.post(
        f"/api/courses/{course['id']}/sections", json={"name": "A", "term": "T"}).json()
    content = (HEADER + "A@example.com,สมชาย ใจดี,650001\r\n\r\n"
               'b@example.com,"ใจ, ดี",\r\n').encode(encoding)
    checked = preview(admin, content).json()
    assert (checked["valid"], checked["invalid"]) == (2, 0)
    assert db.scalar(select(func.count(User.id))) == 1  # ตรวจอย่างเดียวไม่บันทึก

    result = import_csv(admin, content, section_id=section["id"])
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    assert result.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(result.content.decode("utf-8-sig"))))
    assert [row["full_name"] for row in rows] == ["สมชาย ใจดี", "ใจ, ดี"]
    assert rows[0]["temporary_password"] != rows[1]["temporary_password"]
    signed_in = sign_in("a@example.com", rows[0]["temporary_password"])[1].json()
    assert signed_in["must_change_password"] is True and signed_in["role"] == "student"
    assert db.scalar(select(func.count(Enrollment.id))) == 2
    log = db.scalars(select(AuditLog).where(AuditLog.action == "users_imported")).one()
    assert log.detail == {"count": 2, "course": "CS1", "section": "A"}


def test_one_bad_row_saves_nothing_and_every_problem_is_listed(login_as, db):
    admin = login_as("admin")
    login_as("student")
    content = HEADER + "\n".join([
        "ok@example.com,Ok,1",
        "student@example.com,Taken,2",
        "OK@example.com,Again,1",
        "not-an-email,,bad code",
    ])
    rows = preview(admin, content.encode()).json()["rows"]
    assert [(row["line"], len(row["errors"])) for row in rows] == [(2, 0), (3, 1), (4, 2), (5, 3)]
    assert "มีบัญชีอยู่แล้ว" in rows[1]["errors"][0] and "บรรทัด 2" in rows[2]["errors"][0]
    assert import_csv(admin, content.encode()).status_code == 409
    assert db.scalar(select(func.count(User.id))) == 2


@pytest.mark.parametrize(("content", "message"), [
    (b"", "ไม่มีรายชื่อ"),
    (HEADER.encode(), "ไม่มีรายชื่อ"),
    ((HEADER + "a@example.com,สมชาย,1").encode("cp874"), "UTF-8"),
    (b"email,student_code\na@example.com,1", "full_name"),
    (b"email,full_name,role\na@example.com,A,admin", "หัวตาราง"),
    (b"email,full_name,email\na@example.com,A,b@example.com", "หัวตาราง"),
    (HEADER.encode() + b"a@example.com,A,1,extra", "บรรทัด 2"),
    (HEADER.encode() + b'a@example.com,"open', "คำพูด"),
    (b"PK\x03\x04\x00\x00", "CSV"),
    (HEADER.encode() + b"".join(b"u%d@example.com,A,\n" % i for i in range(301)), "300"),
])
def test_unusable_files_are_explained(login_as, content, message):
    response = preview(login_as("admin"), content)
    assert response.status_code == 400 and message in response.json()["detail"]


def test_file_size_limit_and_excel_separators(login_as):
    admin = login_as("admin")
    assert preview(admin, b"x" * (256 * 1024 + 1)).status_code == 413
    for separator in (";", "\t"):
        content = f"Email{separator}Full_Name\na@example.com{separator}สมชาย".encode()
        assert preview(admin, content).json()["valid"] == 1


def test_import_into_a_closed_or_unknown_section_saves_nothing(login_as, db):
    admin = login_as("admin")
    course = admin.post("/api/courses", json={"code": "CS1", "name": "C"}).json()
    section = admin.post(
        f"/api/courses/{course['id']}/sections", json={"name": "A", "term": "T"}).json()
    admin.patch(f"/api/courses/{course['id']}/status", json={"is_closed": True})
    content = (HEADER + "a@example.com,A,").encode()
    assert import_csv(admin, content, section_id=section["id"]).status_code == 409
    assert import_csv(admin, content, section_id=999).status_code == 404
    assert db.scalar(select(func.count(User.id))) == 1


def test_csv_output_cannot_run_as_a_formula(login_as):
    admin = login_as("admin")
    content = (HEADER + 'a@example.com,"=HYPERLINK(""http://x"")",\n').encode()
    output = import_csv(admin, content).content.decode("utf-8-sig")
    assert next(csv.DictReader(io.StringIO(output)))["full_name"].startswith("'=")
    for value in ("=1", "+1", "-1", "@x", "\t=1", "\r=1", "  =1"):
        assert csv_files.safe_cell(value) == "'" + value
    assert csv_files.safe_cell("สมชาย") == "สมชาย" and csv_files.safe_cell(None) == ""
    template = admin.get("/api/users/import/template")
    assert template.content.decode("utf-8-sig").strip() == HEADER.strip()
