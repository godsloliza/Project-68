"""ระบบสาธิตต้องไปไม่ถึงระบบจริง และป้ายต้องขึ้นเฉพาะโหมดสาธิต"""
import json
import secrets
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import settings
from demo import data, place

GOOD = {
    "database_url": place.SERVER + place.DATABASE,
    "redis_url": place.REDIS,
    "storage": place.FILES,
    "secret_key": secrets.token_urlsafe(48),
}


def test_demo_place_is_accepted():
    place.check(**GOOD)


@pytest.mark.parametrize("change", [
    {"database_url": place.SERVER + "judge"},
    {"database_url": place.SERVER + "judge_demo_initial"},
    {"database_url": place.SERVER.replace("55433", "5432") + place.DATABASE},
    {"database_url": place.SERVER.replace("127.0.0.1", "example.com") + place.DATABASE},
    {"database_url": place.SERVER + place.DATABASE + "?port=5432"},
    {"redis_url": "redis://127.0.0.1:6379/0"},
    {"redis_url": place.REDIS + "?db=1"},
    {"storage": place.BACKEND / "storage"},
    {"storage": place.FILES / ".." / ".." / "storage"},
])
def test_guard_refuses_anything_else(change):
    with pytest.raises(place.NotDemo):
        place.check(**GOOD | change)


def test_guard_refuses_the_real_secret(monkeypatch):
    monkeypatch.setattr(place, "dotenv_values", lambda path: {"SECRET_KEY": GOOD["secret_key"]})
    with pytest.raises(place.NotDemo):
        place.check(**GOOD)


def test_every_writing_step_checks_the_settings_in_use(monkeypatch):
    """ชุดทดสอบใช้ฐานข้อมูลอื่น ทุกขั้นจึงต้องปฏิเสธก่อนแตะอะไร"""
    def touched(*_):
        raise AssertionError("ไปถึงการเขียนข้อมูล")

    for name in ("_replace", "_copy_files", "_state", "_write"):
        monkeypatch.setattr(data, name, touched)
    for step in (data.clear, data.keep_initial, data.reset, data.move_dates):
        with pytest.raises(place.NotDemo):
            step()


@pytest.mark.parametrize("target, source", [
    ("judge", None), ("judge_demo", "judge"), ("postgres", None), ("judge_demo; --", None)])
def test_only_demo_databases_can_be_replaced(monkeypatch, target, source):
    monkeypatch.setattr(data, "_server", lambda: pytest.fail("ไปถึงเซิร์ฟเวอร์"))
    with pytest.raises(place.NotDemo):
        data._replace(target, source)


def test_only_demo_folders_can_be_replaced(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    with pytest.raises(place.NotDemo):
        data._copy_files(place.FILES, tmp_path)
    assert (tmp_path / "keep.txt").exists()


def test_dates_do_not_move_within_a_day(monkeypatch, tmp_path):
    now = datetime.now(UTC)
    monkeypatch.setattr(place, "verify", lambda: None)
    monkeypatch.setattr(place, "STATE", tmp_path / "state.json")
    place.STATE.write_text(json.dumps({"seeded": now.isoformat(), "current": now.isoformat()}))
    monkeypatch.setattr(data, "create_engine", lambda *_: pytest.fail("ไม่ควรแก้ข้อมูล"))
    assert data.move_dates(now + timedelta(hours=23)) == 0


@pytest.mark.parametrize("demo", [False, True])
def test_health_tells_the_page_when_it_is_a_demo(client, monkeypatch, demo):
    if demo:
        monkeypatch.setattr(settings, "demo_mode", True)
    assert client.get("/api/health").json() == {"status": "ok", "demo": demo}
