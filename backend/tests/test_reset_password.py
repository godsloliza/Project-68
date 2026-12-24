import pytest
from conftest import PASSWORD
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

import reset_password
from app.core.redis import redis_client
from app.models import AuditLog

NEW = "a brand new password"
LOGIN = "/api/auth/login"


@pytest.fixture
def run(monkeypatch, capsys):
    def go(choice, *passwords):
        typed = iter(passwords)
        monkeypatch.setattr("builtins.input", lambda _: choice)
        monkeypatch.setattr(reset_password, "getpass", lambda _: next(typed))
        code = reset_password.main()
        return code, capsys.readouterr().out

    return go


def test_reset_ends_sessions_clears_the_limit_and_is_audited(login_as, client, db, run):
    admin = login_as("admin")
    login_as("student")
    old = {"email": "admin@example.com", "password": PASSWORD}
    for _ in range(6):
        client.post(LOGIN, json=old | {"password": "wrong"})
    client.post(LOGIN, json={"email": "student@example.com", "password": "wrong"})
    assert client.post(LOGIN, json=old).status_code == 429

    code, output = run("", NEW, NEW)
    assert code == 0 and "admin@example.com" in output
    assert "student@example.com" not in output and NEW not in output
    assert admin.get("/api/auth/me").status_code == 401
    assert len(redis_client.keys("limit:login-account:*")) == 1  # ของนักศึกษายังอยู่
    assert client.post(LOGIN, json=old).status_code == 401
    assert client.post(LOGIN, json=old | {"password": NEW}).status_code == 200
    log = db.scalars(select(AuditLog).where(AuditLog.action == "password_reset")).one()
    assert log.target_user_id == admin.user["id"] and log.detail == {"reason": "local_command"}
    assert client.get("/api/audit-logs?action=password_reset").json()["total"] == 1


def test_choosing_between_admins(login_as, client, run):
    login_as("admin")
    login_as("admin", "second@example.com")
    assert run("")[0] == 1  # มีหลายบัญชี Enter อย่างเดียวไม่พอ
    assert run("3")[0] == 1
    assert run("2", NEW, NEW)[0] == 0
    for email, password in (("admin@example.com", PASSWORD), ("second@example.com", NEW)):
        assert client.post(LOGIN, json={"email": email, "password": password}).status_code == 200


def test_bad_input_changes_nothing(login_as, run):
    admin = login_as("admin")
    assert "ยกเลิกแล้ว" in run("x")[1]
    code, output = run("", "short", "ก" * 25, NEW, "different")
    assert code == 1 and "ไม่ตรงกัน" in output and "72 ไบต์" in output
    assert admin.get("/api/auth/me").status_code == 200


def test_mismatch_can_be_retried(login_as, run):
    login_as("admin")
    assert run("", NEW, "different", NEW, NEW)[0] == 0


def test_no_admin_and_no_database(monkeypatch, run):
    assert "create_admin.py" in run("")[1]

    def offline():
        raise OperationalError("connect", {}, Exception("refused"))

    monkeypatch.setattr(reset_password, "SessionLocal", offline)
    code, output = run("")
    assert code == 1 and "เชื่อมต่อฐานข้อมูลไม่ได้" in output
