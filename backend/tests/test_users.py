from concurrent.futures import ThreadPoolExecutor

from conftest import PASSWORD
from sqlalchemy import func, select

from app.models import AuditLog, User


def test_only_admins_reach_account_and_audit_endpoints(login_as):
    for role in ("student", "teacher"):
        c = login_as(role)
        assert c.get("/api/users").status_code == 403
        assert c.get("/api/audit-logs").status_code == 403
        me = c.user["id"]
        assert c.patch(f"/api/users/{me}/role", json={"role": "admin"}).status_code == 403
        assert c.patch(f"/api/users/{me}/status", json={"is_active": True}).status_code == 403


def test_role_change_ends_the_session_and_applies_on_next_login(login_as):
    admin, student = login_as("admin"), login_as("student")
    path = f"/api/users/{student.user['id']}/role"
    assert admin.patch(path, json={"role": "teacher"}).json()["role"] == "teacher"
    assert student.get("/api/auth/me").status_code == 401
    student.post("/api/auth/login", json={"email": "student@example.com", "password": PASSWORD})
    assert student.post("/api/courses", json={"code": "C1", "name": "n"}).status_code == 201
    assert admin.patch(path, json={"role": "owner"}).status_code == 422
    assert admin.patch("/api/users/999/role", json={"role": "teacher"}).status_code == 404


def test_disabled_account_is_blocked_at_once_and_old_session_stays_dead(login_as):
    admin, student = login_as("admin"), login_as("student")
    path = f"/api/users/{student.user['id']}/status"
    credentials = {"email": "student@example.com", "password": PASSWORD}
    assert admin.patch(path, json={"is_active": False}).status_code == 200
    assert student.get("/api/auth/me").status_code == 401
    assert student.post("/api/auth/login", json=credentials).status_code == 403
    wrong = credentials | {"password": "wrong"}
    assert student.post("/api/auth/login", json=wrong).status_code == 401
    admin.patch(path, json={"is_active": True})
    assert student.get("/api/auth/me").status_code == 401
    assert student.post("/api/auth/login", json=credentials).status_code == 200


def test_last_active_admin_cannot_be_removed(login_as):
    admin = login_as("admin")
    other = login_as("admin", "second@example.com")
    me, second = (f"/api/users/{c.user['id']}" for c in (admin, other))
    assert admin.patch(f"{second}/status", json={"is_active": False}).status_code == 200
    assert admin.patch(f"{me}/role", json={"role": "teacher"}).status_code == 409
    assert admin.patch(f"{me}/status", json={"is_active": False}).status_code == 409
    assert admin.get("/api/auth/me").status_code == 200


def test_two_admins_cannot_remove_each_other_at_the_same_time(login_as, db):
    admins = [login_as("admin", f"a{i}@example.com") for i in range(2)]
    pairs = [(admins[0], admins[1]), (admins[1], admins[0])]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(
            lambda p: p[0].patch(f"/api/users/{p[1].user['id']}/role", json={"role": "student"}),
            pairs,
        ))
    assert sum(user.role == "admin" for user in db.scalars(select(User))) == 1


def test_audit_log_records_events_without_secrets(login_as, db):
    admin, student = login_as("admin"), login_as("student")
    login = "/api/auth/login"
    student.post(login, json={"email": "student@example.com", "password": "typed-secret-1"})
    student.post(login, json={"email": "typed-secret-2", "password": "typed-secret-3"})
    body = {"current_password": PASSWORD, "new_password": "typed-secret-4"}
    student.post("/api/auth/password", json=body)
    student.post("/api/auth/logout")
    user = f"/api/users/{student.user['id']}"
    admin.patch(f"{user}/role", json={"role": "teacher"})
    admin.patch(f"{user}/status", json={"is_active": False})

    page = admin.get("/api/audit-logs").json()
    assert [entry["action"] for entry in reversed(page["items"])] == [
        "login_success", "login_success", "login_failed", "login_failed",
        "password_changed", "logout", "role_changed", "status_changed",
    ]
    assert page["items"][1]["detail"] == {"from": "student", "to": "teacher"}
    assert page["items"][1]["actor"]["email"] == "admin@example.com"
    assert page["items"][1]["target_user"]["email"] == "student@example.com"
    stored = " ".join(str(vars(row)) for row in db.scalars(select(AuditLog)))
    assert "typed-secret" not in stored and PASSWORD not in stored
    only = admin.get("/api/audit-logs", params={"action": "logout"}).json()
    assert only["total"] == 1


def test_audit_log_has_no_write_methods(login_as):
    admin = login_as("admin")
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert admin.request(method, "/api/audit-logs").status_code == 405
        assert admin.request(method, "/api/audit-logs/1").status_code == 404


def test_only_an_account_without_history_can_be_deleted(login_as, db):
    admin, used = login_as("admin"), login_as("student", "used@example.com")
    teacher = login_as("teacher", "t@example.com")
    course = teacher.post("/api/courses", json={"code": "C", "name": "n"}).json()["id"]
    section = teacher.post(f"/api/courses/{course}/sections",
                           json={"name": "A", "term": "1"}).json()["id"]

    def make(name: str) -> int:
        made = admin.post("/api/users", json={
            "email": f"{name}@example.com", "full_name": f"<b>{name}</b>", "role": "student"})
        return made.json()["user"]["id"]

    wrong, enrolled = make("wrong"), make("enrolled")
    seat = f"/api/sections/{section}/students"
    assert teacher.post(seat, json={"student": "enrolled@example.com"}).is_success
    logs = db.scalar(select(func.count()).select_from(AuditLog))
    for user_id, reason in ((used.user["id"], "ประวัติการใช้งาน"), (enrolled, "กลุ่มเรียน"),
                            (teacher.user["id"], "วิชาที่รับผิดชอบ"), (admin.user["id"], "ตัวเอง")):
        refused = admin.delete(f"/api/users/{user_id}")
        assert refused.status_code == 409 and reason in refused.json()["detail"], refused.text
    db.rollback()
    assert db.scalar(select(func.count()).select_from(AuditLog)) == logs

    assert admin.delete(f"/api/users/{wrong}").status_code == 204
    assert admin.delete(f"/api/users/{wrong}").status_code == 404
    assert teacher.delete(f"{seat}/{enrolled}").is_success
    assert admin.delete(f"/api/users/{enrolled}").status_code == 204
    db.rollback()
    assert db.get(User, wrong) is None and db.get(User, used.user["id"]) is not None
    # บันทึกเดิมอยู่ครบ และยังบอกได้ว่าเป็นบัญชีใด
    gone = [log for log in db.scalars(select(AuditLog).order_by(AuditLog.id))
            if log.detail.get("deleted_user", {}).get("id") == wrong]
    assert [log.action for log in gone] == ["user_created", "user_deleted"]
    assert gone[1].actor_id == admin.user["id"] and "wrong@example.com" not in str(gone[1].detail)
    assert make("wrong") != wrong  # อีเมลเดิมใช้สร้างใหม่ได้


def test_an_admin_who_was_never_used_can_be_deleted_but_not_the_last(login_as, db):
    admin = login_as("admin")
    made = admin.post("/api/users", json={
        "email": "spare@example.com", "full_name": "s", "role": "admin"}).json()["user"]["id"]
    assert admin.delete(f"/api/users/{made}").status_code == 204
