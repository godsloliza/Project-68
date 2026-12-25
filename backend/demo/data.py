"""สำเนาเริ่มต้น การคืนค่า และการเลื่อนวันที่ให้งานที่เปิดรับยังเปิดอยู่"""
import json
import shutil
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, text

from demo import place


def _server():
    return create_engine(place.SERVER + "postgres", isolation_level="AUTOCOMMIT")


def _replace(target: str, source: str | None = None) -> None:
    if target not in (place.DATABASE, place.INITIAL) or source not in (
            None, place.DATABASE, place.INITIAL):
        raise place.NotDemo("สร้างหรือลบได้เฉพาะฐานข้อมูลของระบบสาธิต")
    server = _server()
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {target} WITH (FORCE)"))
        connection.execute(text(
            f"CREATE DATABASE {target}" + (f" TEMPLATE {source}" if source else "")))
    server.dispose()


def _copy_files(source, target) -> None:
    for folder in (source, target):
        if folder.resolve().parent != place.FOLDER.resolve():
            raise place.NotDemo("จัดการได้เฉพาะโฟลเดอร์ของระบบสาธิต")
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(source, target)


def ready() -> bool:
    return place.STATE.exists()


def clear() -> None:
    """เริ่มจากว่าง ใช้ก่อนสร้างข้อมูลครั้งแรกหรือเมื่อครั้งก่อนทำไม่จบ"""
    place.verify()
    place.STATE.unlink(missing_ok=True)
    _replace(place.DATABASE)
    shutil.rmtree(place.FILES, ignore_errors=True)
    place.FILES.mkdir(parents=True)


def keep_initial() -> None:
    place.verify()
    _replace(place.INITIAL, place.DATABASE)
    _copy_files(place.FILES, place.INITIAL_FILES)
    now = datetime.now(UTC).isoformat()
    _write({"seeded": now, "current": now})


def reset() -> None:
    from app.core.redis import redis_client

    place.verify()
    state = _state()
    _replace(place.DATABASE, place.INITIAL)
    _copy_files(place.INITIAL_FILES, place.FILES)
    redis_client.flushdb()
    _write(state | {"current": state["seeded"]})
    move_dates()


def move_dates(now: datetime | None = None) -> int:
    """เลื่อนทุกวันที่ไปข้างหน้าเป็นจำนวนวันเต็ม ระยะห่างระหว่างกันจึงเท่าเดิม"""
    place.verify()
    state = _state()
    current = datetime.fromisoformat(state["current"])
    days = ((now or datetime.now(UTC)) - current).days
    if days < 1:
        return 0
    engine = create_engine(place.SERVER + place.DATABASE)
    with engine.begin() as connection:
        columns: dict[str, list[str]] = {}
        for table, column in connection.execute(text(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND data_type = 'timestamp with time zone'")):
            columns.setdefault(table, []).append(column)
        for table, names in columns.items():
            changes = ", ".join(f'"{name}" = "{name}" + :shift' for name in names)
            connection.execute(text(f'UPDATE "{table}" SET {changes}'),
                               {"shift": timedelta(days=days)})
    engine.dispose()
    _write(state | {"current": (current + timedelta(days=days)).isoformat()})
    return days


def _state() -> dict[str, str]:
    return json.loads(place.STATE.read_text(encoding="utf-8"))


def _write(state: dict[str, str]) -> None:
    place.STATE.write_text(json.dumps(state), encoding="utf-8")
