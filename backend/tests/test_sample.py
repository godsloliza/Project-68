"""ลบข้อมูลตัวอย่างต้องไม่แตะข้อมูลจริง และต้องไม่ลบถ้าบัญชีจริงใช้อยู่"""
import json

import pytest
from sqlalchemy import text

import backup
from app.core.config import settings
from app.core.database import engine
from app.core.redis import redis_client
from sample import __main__ as sample
from sample import rows
from tests.test_assignments import CASE, World, at
from tests.test_people import picture

CODE = {"files": ("main.py", b"print(1)\n")}

PICTURE = picture()


class Sample:
    """วิชาตัวอย่างหนึ่งวิชา อาจารย์และนักศึกษาตัวอย่างอย่างละคน ส่งงานหนึ่งครั้ง"""

    def __init__(self, login_as, tmp_path):
        self.teacher = login_as("teacher", "sample.teacher1@example.com")
        self.student = login_as("student", "sample01@example.com")
        course = self.teacher.post("/api/courses", json={"code": "ตัวอย่าง", "name": "C"}).json()
        self.section = self.teacher.post(f"/api/courses/{course['id']}/sections", json={
            "name": "1", "term": "1/2569"}).json()
        self.join(self.student)
        self.work = self.teacher.post(f"/api/courses/{course['id']}/assignments", json={
            "title": "T", "description": "D", "allowed_languages": ["python"]}).json()["id"]
        path = f"/api/assignments/{self.work}"
        assert self.teacher.post(f"{path}/test-cases", json=CASE).status_code == 201
        assert self.teacher.put(f"{path}/schedules/{self.section['id']}", json={
            "opens_at": at(hours=-1), "due_at": at(hours=1)}).status_code == 200
        assert self.teacher.patch(f"{path}/status", json={"status": "published"}).is_success
        # ตารางและไฟล์ของส่วนที่เพิ่มภายหลัง ต้องถูกลบไปด้วยกัน
        assert self.teacher.post(f"{path}/references", data={"language": "python"},
                                 files=CODE).is_success
        assert self.teacher.put(f"{path}/rubric", json={"rubric": {}}).is_success
        for person in (self.teacher, self.student):
            assert person.put("/api/auth/me/avatar", content=PICTURE,
                              headers={"Content-Type": "image/png"}).is_success
        self.sent = self.send(self.student)
        with engine.begin() as connection:
            finish(connection)
        self.manifest = tmp_path / "sample-data.json"
        self.accounts = tmp_path / "accounts.txt"
        self.accounts.write_text("x")
        self.backups = tmp_path / "backups"
        self.manifest.write_text(json.dumps({
            "target": sample.target(), "complete": True, "rows": {}, "users": {
                str(person.user["id"]): person.user["email"]
                for person in (self.teacher, self.student)}}))

    def join(self, person):
        assert person.post("/api/sections/join", json={
            "join_code": self.section["join_code"]}).is_success

    def send(self, person) -> int:
        sent = person.post(f"/api/assignments/{self.work}/submissions",
                           data={"language": "python"}, files=CODE)
        assert sent.is_success, sent.text
        return sent.json()["id"]

    def run(self, action="remove", target=None) -> int:
        return sample.main([
            action, "--target", target or sample.target(), "--manifest", str(self.manifest),
            "--accounts", str(self.accounts), "--backups", str(self.backups),
            "--compose", "docker-compose.test.yml"])


def finish(connection):
    connection.execute(text("UPDATE submissions SET status = 'accepted'"))
    connection.execute(text("UPDATE execution_jobs SET status = 'done'"))
    connection.execute(text("UPDATE code_analysis SET status = 'done'"))
    connection.execute(text("INSERT INTO ai_checks (submission_id, status) "
                            "SELECT id, 'done' FROM submissions ON CONFLICT DO NOTHING"))


def snapshot():
    with engine.connect() as connection:
        return (rows.fingerprint(connection, rows.schema(connection)),
                rows.file_prints(settings.storage_dir))


@pytest.fixture
def quick(monkeypatch):
    """ไม่ต้องสำรองจริงทุกข้อ มีข้อหนึ่งที่ใช้การสำรองจริง"""
    monkeypatch.setattr(sample, "save", lambda options: options.backups)


@pytest.fixture
def real(login_as):
    world = World(login_as)
    work = world.assignment()
    assert world.sa.post(f"/api/assignments/{work}/submissions",
                         data={"language": "python"}, files=CODE).is_success
    with engine.begin() as connection:
        finish(connection)
    return world


def test_removal_restores_exactly_what_was_there(real, login_as, tmp_path):
    before = snapshot()
    items = Sample(login_as, tmp_path)
    assert snapshot() != before
    assert items.run() == 0
    assert snapshot() == before
    assert not items.manifest.exists() and not items.accounts.exists()
    saved, = items.backups.glob("judge-*")
    backup.check(saved)
    assert items.run() == 1  # ลบซ้ำไม่ได้


def test_later_use_by_sample_accounts_is_removed_too(real, login_as, tmp_path, quick):
    before = snapshot()
    items = Sample(login_as, tmp_path)
    items.send(items.student)
    with engine.begin() as connection:
        finish(connection)
    assert items.run() == 0
    assert snapshot() == before


@pytest.mark.parametrize("use", ["join", "submit", "grade", "report"])
def test_nothing_is_removed_when_a_real_account_uses_it(
        real, login_as, tmp_path, quick, capsys, use):
    items = Sample(login_as, tmp_path)
    if use in ("join", "submit"):
        items.join(real.sa)
    if use == "submit":
        items.send(real.sa)
        with engine.begin() as connection:
            finish(connection)
    if use == "grade":
        assert real.admin.put(f"/api/submissions/{items.sent}/grade", json={
            "score": 1, "reason": "ตรวจเอง", "feedback": ""}).is_success
    if use == "report":
        made = real.admin.post("/api/reports/exports", json={
            "format": "pdf", "assignment_id": items.work})
        assert made.is_success, made.text
    before = snapshot()
    assert items.run() == 1
    assert "บัญชีหรือข้อมูลจริงใช้ข้อมูลตัวอย่างอยู่" in capsys.readouterr().out
    assert snapshot() == before and items.manifest.exists()


def test_audit_entries_of_real_accounts_stay(real, login_as, tmp_path, quick):
    items = Sample(login_as, tmp_path)
    person = items.student.user["id"]
    changed = real.admin.patch(f"/api/users/{person}", json={
        "email": items.student.user["email"], "full_name": "ชื่อใหม่"})
    assert changed.is_success, changed.text
    with engine.connect() as connection:
        mine = text(
            "SELECT id, md5(a::text) FROM audit_logs a WHERE actor_id = ANY(:ids) ORDER BY 1")
        ids = {"ids": [one.user["id"] for one in (real.admin, real.owner, real.sa)]}
        before = connection.execute(mine, ids).all()
        assert connection.scalar(text(
            "SELECT count(*) FROM audit_logs WHERE target_user_id = :id AND actor_id = :admin"),
            {"id": person, "admin": real.admin.user["id"]})
    assert items.run() == 0
    with engine.connect() as connection:
        assert connection.execute(mine, ids).all() == before
        left = connection.execute(text("SELECT id, is_active FROM users WHERE id = ANY(:ids)"), {
            "ids": [person, items.teacher.user["id"]]}).all()
    assert [tuple(row) for row in left] == [(person, False)]


def test_waiting_work_and_changed_accounts_stop_the_removal(
        real, login_as, tmp_path, quick, capsys):
    items = Sample(login_as, tmp_path)
    items.send(items.student)
    before = snapshot()
    assert items.run() == 1
    assert "รอตรวจ" in capsys.readouterr().out
    assert snapshot() == before
    with engine.begin() as connection:
        finish(connection)
        connection.execute(text("UPDATE users SET email = 'someone@example.com' WHERE id = :id"),
                           {"id": items.student.user["id"]})
    before = snapshot()
    assert items.run() == 1
    assert snapshot() == before


def test_the_target_must_be_named_exactly(real, login_as, tmp_path, monkeypatch):
    items = Sample(login_as, tmp_path)
    before = snapshot()
    assert items.run(target="judge@127.0.0.1:5432") == 1
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert sample.main(["remove", "--manifest", str(items.manifest)]) == 1
    manifest = json.loads(items.manifest.read_text())
    items.manifest.write_text(json.dumps(manifest | {"target": "judge@127.0.0.1:1"}))
    assert items.run() == 1
    assert snapshot() == before and not items.backups.exists()


def test_adding_is_refused_before_anything_changes(real, login_as, tmp_path, capsys):
    items = Sample(login_as, tmp_path)
    before = snapshot()
    assert items.run("add") == 1
    assert "มีข้อมูลตัวอย่างอยู่แล้ว" in capsys.readouterr().out
    items.manifest.unlink()
    assert items.run("add") == 1
    assert "อีเมลหรือรหัสนักศึกษาเดียวกับตัวอย่าง" in capsys.readouterr().out
    redis_client.set("judge:worker:x", "1", ex=60)
    assert items.run("add") == 1
    assert "ปิดหน้าต่างตัวตรวจ" in capsys.readouterr().out
    assert snapshot() == before and not items.backups.exists()


def test_the_other_database_is_never_backed_up_by_mistake(monkeypatch, tmp_path):
    monkeypatch.setattr(backup.Stack, "sql", lambda *_: "0")
    options = type("Options", (), {"compose": "docker-compose.test.yml", "backups": tmp_path})
    with pytest.raises(sample.Stop):
        sample.save(options)


def test_ai_samples_are_refused_before_anything_changes(real, login_as, tmp_path, quick, capsys):
    items = Sample(login_as, tmp_path)
    before = snapshot()
    assert items.run("ai") == 1
    assert "อ่านรหัสผ่านใน" in capsys.readouterr().out
    items.accounts.write_text("รหัสผ่าน secret-one\nรหัสผ่าน secret-two\n", encoding="utf-8")
    assert items.run("ai") == 1
    shown = capsys.readouterr().out
    assert "เข้าสู่ระบบด้วยบัญชีอาจารย์ตัวอย่างไม่ได้" in shown and "secret" not in shown
    manifest = json.loads(items.manifest.read_text())
    items.manifest.write_text(json.dumps(manifest | {"ai": True}))
    assert items.run("ai") == 1
    assert "ไว้แล้ว" in capsys.readouterr().out
    items.manifest.unlink()
    assert items.run("ai") == 1
    after = snapshot()
    after[0]["audit_logs"] = before[0]["audit_logs"]  # การเข้าสู่ระบบที่ไม่สำเร็จถูกบันทึกตามปกติ
    assert after == before


def test_ai_samples_belong_to_the_languages_and_works_they_name():
    from demo import ai_people

    assert len({student for student, *_ in ai_people.SENT}) == len(ai_people.STUDENTS)
    assert all(work in ai_people.WORKS for _, work, *_ in ai_people.SENT)
    assert not set(ai_people.STUDENTS) & set(ai_people.seed.STUDENTS)
