import pytest
from conftest import ORIGIN, PASSWORD
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select

import create_admin
from app.core.redis import redis_client
from app.main import app
from app.models import AuditLog, User
from app.schemas.user import RegisterIn
from app.services.rate_limit import login_limits
from app.services.users import EmailTaken, create_user

REGISTER = {"email": "new@example.com", "password": PASSWORD, "full_name": "New"}


def login(client, email="student@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def copy_session(client) -> TestClient:
    other = TestClient(app, headers=ORIGIN)
    other.cookies.update(client.cookies)
    return other


def test_strangers_cannot_create_accounts(client):
    """ถ้าสมัครเองได้ คนนอกจองอีเมลของอาจารย์ไว้ก่อนได้"""
    assert client.post("/api/auth/register", json=REGISTER).status_code == 404


def test_duplicate_email_in_any_case_is_refused(db):
    create_user(db, RegisterIn(**REGISTER), "student")
    with pytest.raises(EmailTaken):
        create_user(db, RegisterIn(**REGISTER | {"email": "NEW@example.com"}), "student")


@pytest.mark.parametrize("change", [
    {"password": "short"}, {"password": "x" * 73}, {"password": "ก" * 25},
    {"email": "not-an-email"}, {"full_name": "   "}, {"full_name": "a\x00b"},
])
def test_account_validation(change):
    with pytest.raises(ValidationError):
        RegisterIn(**REGISTER | change)


def test_validation_errors_do_not_repeat_the_input(client):
    seen = client.post("/api/auth/login", json={"email": "a", "password": "secret" * 200})
    assert seen.status_code == 422 and "secretsecret" not in seen.text


def test_login_cookie_is_protected(login_as, client):
    login_as("student")
    cookie = login(client).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie


@pytest.mark.parametrize("password", ["wrong password", "x" * 73, "ก" * 200, "a\x00b", ""])
def test_wrong_password_never_causes_a_server_error(login_as, client, password):
    login_as("student")
    expected = 422 if "\x00" in password else 401
    assert login(client, password=password).status_code == expected


def test_long_password_with_a_correct_prefix_is_refused(client, db):
    create_user(db, RegisterIn(**REGISTER | {"password": "p" * 72}), "student")
    assert login(client, REGISTER["email"], "p" * 73).status_code == 401
    assert login(client, REGISTER["email"], "p" * 72).status_code == 200


def test_requests_without_a_session_are_refused(client):
    for path in ("/api/auth/me", "/api/courses", "/api/dashboard", "/api/users", "/api/audit-logs"):
        assert client.get(path).status_code == 401
    client.cookies.set("oj_session", "forged.token.value")
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example"])
def test_changes_from_other_sites_are_refused(login_as, origin):
    student = login_as("student")
    if origin:
        student.headers["Origin"] = origin
    else:
        del student.headers["Origin"]
    assert student.patch("/api/auth/me", json={"full_name": "x"}).status_code == 403
    assert student.post("/api/auth/logout").status_code == 403
    assert student.get("/api/auth/me").json()["full_name"] == "student"


def test_logout_ends_a_copied_session_too(login_as):
    student = login_as("student")
    copied = copy_session(student)
    assert student.post("/api/auth/logout").status_code == 204
    assert "oj_session" not in student.cookies
    assert copied.get("/api/auth/me").status_code == 401


def test_logout_leaves_other_devices_signed_in(login_as, client):
    student = login_as("student")
    login(client)
    student.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 200


def test_edit_own_profile(login_as):
    student = login_as("student")
    assert student.patch("/api/auth/me", json={"full_name": " ใหม่ "}).json()["full_name"] == "ใหม่"
    for field in ({"role": "admin"}, {"email": "x@example.com"}):
        assert student.patch("/api/auth/me", json={"full_name": "x"} | field).status_code == 422


def test_password_change_ends_every_other_session(login_as, client):
    student = login_as("student")
    old = copy_session(student)
    new = "another good password"
    body = {"current_password": PASSWORD, "new_password": new}
    assert student.post("/api/auth/password", json=body).status_code == 204
    assert student.get("/api/auth/me").status_code == 200
    assert old.get("/api/auth/me").status_code == 401
    assert login(client).status_code == 401
    assert login(client, password=new).status_code == 200


def test_password_change_needs_the_current_password_and_is_limited(login_as):
    student = login_as("student")
    body = {"current_password": "wrong", "new_password": "another good password"}
    codes = [student.post("/api/auth/password", json=body).status_code for _ in range(6)]
    assert codes == [400] * 5 + [429]


def test_login_is_limited_after_five_failures(login_as, client, db):
    login_as("student")
    assert [login(client, password="wrong").status_code for _ in range(5)] == [401] * 5
    blocked = login(client)  # รหัสถูกก็ต้องรอ
    assert blocked.status_code == 429 and 0 < int(blocked.headers["retry-after"]) <= 900
    login(client)
    actions = list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))
    assert actions == ["login_success"] + ["login_failed"] * 5 + ["login_blocked"]


def test_successful_login_resets_the_counter(login_as, client):
    login_as("student")
    for _ in range(3):
        for _ in range(4):
            assert login(client, password="wrong").status_code == 401
        assert login(client).status_code == 200


def test_every_limit_expires_and_holds_no_email(login_as, client):
    login_as("student")
    login(client, password="wrong")
    keys = redis_client.keys("limit:*")
    assert len(keys) == len(login_limits("student@example.com", "ip"))
    assert all(0 < redis_client.ttl(key) <= 900 for key in keys)
    assert not any("example.com" in key for key in keys)


def test_create_admin_uses_the_registration_rules(monkeypatch, db, capsys):
    def run(email, password):
        answers = iter([email, "Admin"])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        monkeypatch.setattr(create_admin, "getpass", lambda _: password)
        return create_admin.main()

    assert run("not-an-email", PASSWORD) == 1
    assert run("boss@example.com", "short") == 1
    assert run("boss@example.com", "x" * 73) == 1
    assert "x" * 73 not in capsys.readouterr().out
    assert db.scalar(select(User)) is None
    assert run("Boss@Example.com", PASSWORD) == 0
    assert db.scalars(select(User)).one().role == "admin"
    assert run("boss@example.com", PASSWORD) == 1
