"""สำรองและกู้คืนกับเซิร์ฟเวอร์ฐานข้อมูลชั่วคราวของชุดทดสอบ"""
import json
import secrets
import time

import pytest

import backup
from app.core.config import settings
from tests.part import DATABASE
from tests.test_assignments import World

COMPOSE = "docker-compose.test.yml"


@pytest.fixture
def folders(tmp_path):
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / ("a" * 32)).write_bytes("โค้ด".encode())
    return tmp_path, storage


def run(*arguments):
    return backup.main([str(a) for a in (*arguments, "--compose", COMPOSE)])


def saved(to, storage, *more):
    assert run("save", "--to", to, "--storage", storage, *more) == 0
    return sorted(to.glob("judge-*"))[-1]


def test_a_damaged_or_incomplete_backup_is_noticed(tmp_path, capsys):
    folder = tmp_path / "judge-20260101-000000"
    (folder / "storage").mkdir(parents=True)
    file = folder / "storage" / "x"
    file.write_bytes(b"1")
    assert run("check", folder) == 1  # ไม่มี manifest
    (folder / "manifest.json").write_text(
        json.dumps({"version": "0", "files": backup.contents(folder)}), encoding="utf-8")
    assert run("check", folder) == 0
    file.write_bytes(b"2")
    assert run("check", folder) == 1
    file.write_bytes(b"1")
    (folder / "extra").write_bytes(b"")
    assert run("check", folder) == 1
    file.unlink()
    assert run("check", folder) == 1
    assert "storage/x" in capsys.readouterr().out


def test_restore_never_overwrites(folders, monkeypatch, capsys):
    tmp_path, storage = folders
    folder = tmp_path / "judge-20260101-000000"
    (folder / "storage").mkdir(parents=True)
    (folder / "manifest.json").write_text('{"version": "0", "files": {}}', encoding="utf-8")
    changed = []

    def sql(self, statement, database="judge"):
        if not statement.startswith("select"):
            changed.append(statement)
        return "1" if "'judge'" in statement else ""

    monkeypatch.setattr(backup.Stack, "sql", sql)
    assert run("restore", folder, "--database", "judge") == 1
    assert run("restore", folder, "--database", "x; drop database judge") == 1
    assert run("restore", folder, "--database", "new", "--storage", storage) == 1
    assert "มีไฟล์อยู่แล้ว" in capsys.readouterr().out and changed == []


def test_old_sets_are_deleted_only_when_asked(folders, monkeypatch):
    tmp_path, storage = folders
    to = tmp_path / "backups"
    names = [f"judge-2020010{day}-000000" for day in (1, 2, 3)]
    for name in names:
        (to / name).mkdir(parents=True)
        (to / name / "manifest.json").write_text("{}")
    (to / "judge-by-hand").mkdir()
    monkeypatch.setattr(backup.Stack, "db", lambda self, *c, stdout, **o: stdout.write(b"dump"))
    monkeypatch.setattr(backup.Stack, "sql", lambda self, *a: "0008")
    saved(to, storage)
    assert all((to / name).is_dir() for name in names)
    with pytest.raises(SystemExit):
        run("save", "--to", to, "--storage", storage, "--keep", "0")
    time.sleep(1.1)  # ชื่อชุดละเอียดถึงวินาที
    monkeypatch.setattr(backup, "NAME", backup.re.compile(r"judge-2020\d{4}-\d{6}"))
    saved(to, storage, "--keep", "1")
    assert [name for name in names if (to / name).is_dir()] == names[-1:]
    assert (to / "judge-by-hand").is_dir()


def test_a_saved_set_can_be_restored(login_as, tmp_path, monkeypatch):
    """ข้อมูลจริงหนึ่งการส่ง: กู้แล้วต้องได้แถวและไฟล์เท่าเดิม และจับได้ถ้าไฟล์หาย"""
    world = World(login_as)
    monkeypatch.setattr(backup.Stack, "database", DATABASE)
    url = f"/api/assignments/{world.assignment()}/submissions"
    sent = world.sa.post(url, data={"language": "python"},
                         files=[("files", ("main.py", b"print(1)", "text/plain"))])
    assert sent.status_code == 201, sent.text
    stack = backup.Stack(False, COMPOSE)
    names = [f"restored_{secrets.token_hex(4)}" for _ in range(2)]
    rows = "select count(*), md5(string_agg(t::text, '' order by id)) from submission_files t"
    try:
        folder = saved(tmp_path / "full", settings.storage_dir)
        assert run("restore", folder, "--database", names[0], "--storage", tmp_path / "new") == 0
        assert stack.sql(rows, names[0]) == stack.sql(rows) and stack.sql(rows)[0] != "0"
        assert backup.contents(tmp_path / "new") == backup.contents(settings.storage_dir)
        (tmp_path / "empty").mkdir()
        lost = saved(tmp_path / "lost", tmp_path / "empty")
        assert run("restore", lost, "--database", names[1], "--storage", tmp_path / "gone") == 1
    finally:
        for name in names:
            stack.sql(f"drop database if exists {name}", "postgres")
