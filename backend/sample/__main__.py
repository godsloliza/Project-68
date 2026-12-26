"""python -m sample add | ai | remove   ข้อมูลตัวอย่างในฐานข้อมูลที่ backend/.env ชี้อยู่

add เพิ่มทั้งหมด ai เพิ่มเฉพาะคนที่ใช้ AI ต่อจากตัวอย่างเดิม remove ลบทั้งหมด
เรียกผ่าน add-sample-data.cmd, add-ai-samples.cmd และ remove-sample-data.cmd
ทุกคำสั่งสำรองข้อมูลก่อนเสมอ
"""
import argparse
import json
import re
import secrets
import sys
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.engine import make_url

import backup
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.core.security import hash_password
from app.models import User
from app.services import rate_limit
from app.services.judging import WORKER_KEY
from app.services.users import get_role
from sample import rows

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
COURSES = {"CS101": ("ตัวอย่าง 101", "ตัวอย่าง: การเขียนโปรแกรมเบื้องต้น"),
           "CS102": ("ตัวอย่าง 102", "ตัวอย่าง: โครงสร้างข้อมูลและอัลกอริทึม")}
AI_COURSE = ("ตัวอย่าง 103", "ตัวอย่าง: การตรวจการใช้ AI")
OPEN_DAYS = 60  # งานสองชิ้นที่ยังเปิดรับ จะเปิดอยู่นานเท่านี้


class Stop(Exception):
    """ข้อความแสดงให้ผู้ใช้"""


def target() -> str:
    url = make_url(settings.database_url.get_secret_value())
    return f"{url.database}@{url.host}:{url.port}"


def say(text_: str) -> None:
    print(text_, flush=True)


def confirm(options, question: str) -> None:
    say(f"ฐานข้อมูล {target()}  ไฟล์ {settings.storage_dir}")
    if options.target:
        if options.target != target():
            raise Stop("ฐานข้อมูลที่ระบุไม่ตรงกับที่ตั้งไว้ ไม่มีอะไรเปลี่ยน")
    elif input(f"{question} พิมพ์ y แล้วกด Enter เพื่อยืนยัน: ").strip().lower() != "y":
        raise Stop("ยกเลิกแล้ว ไม่มีอะไรเปลี่ยน")


def save(options) -> Path:
    """สำรองฐานข้อมูลเดียวกับที่กำลังจะแก้ ถ้าไม่แน่ใจว่าเป็นตัวเดียวกันจะไม่ทำต่อ"""
    url = make_url(settings.database_url.get_secret_value())
    stack = backup.Stack(False, options.compose)
    stack.database = url.database
    port = backup.run([*stack.compose, "port", "db", "5432"]).decode().strip().rpartition(":")[2]
    if url.host not in ("127.0.0.1", "localhost") or port != str(url.port):
        raise Stop("ใช้ได้เฉพาะฐานข้อมูลในเครื่องนี้")
    with engine.connect() as connection:
        identity = "SELECT system_identifier::text FROM pg_control_system()"
        if connection.scalar(text(identity)) != stack.sql(identity):
            raise Stop("ฐานข้อมูลที่จะสำรองไม่ใช่ตัวเดียวกับที่ตั้งไว้")
    return backup.save(stack, options.backups, settings.storage_dir, None)


def worker_is_on() -> bool:
    return any(True for _ in redis_client.scan_iter(f"{WORKER_KEY}*"))


# ---------- เพิ่ม ----------

def add(options) -> None:
    from demo import ai_people, seed

    if options.manifest.exists():
        raise Stop("มีข้อมูลตัวอย่างอยู่แล้ว ใช้ remove-sample-data.cmd ก่อนถ้าจะเพิ่มใหม่")
    if worker_is_on():
        raise Stop("ปิดหน้าต่างตัวตรวจโค้ด (Worker) ด้วย Ctrl+C ก่อน รอ 20 วินาที แล้วลองใหม่")
    people = [("teacher", f"sample.teacher{number}@example.com", f"{name} ตัวอย่าง", None)
              for number, name in enumerate(("อาจารย์ใบไม้", "อาจารย์ต้นสน"), 1)]
    people += _students([*seed.STUDENTS, *ai_people.STUDENTS])
    emails = [email for _, email, *_ in people]
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email.in_(emails) | User.student_code.in_(
                [code for *_, code in people if code])).limit(1)):
            raise Stop("มีบัญชีที่ใช้อีเมลหรือรหัสนักศึกษาเดียวกับตัวอย่างอยู่แล้ว")
    confirm(options, "เพิ่มอาจารย์ 2 คน นักศึกษา 35 คน 3 วิชา 13 งาน และการส่ง 157 ครั้ง")
    folder = save(options)
    with engine.connect() as connection:
        about = rows.schema(connection)
        before = rows.fingerprint(connection, about)
    old_files = rows.file_prints(settings.storage_dir)

    passwords = {role: "sample-" + secrets.token_urlsafe(9) for role in ("teacher", "student")}
    with SessionLocal() as db:
        hashes = {role: hash_password(password) for role, password in passwords.items()}
        made = [User(email=email, full_name=name, role_ref=get_role(db, role),
                     password_hash=hashes[role], student_code=code)
                for role, email, name, code in people]
        db.add_all(made)
        db.flush()
        users = [user.id for user in made]
        # บันทึกก่อน commit ถ้าหยุดกลางทาง remove ยังรู้ว่าต้องลบบัญชีใด
        manifest = {"target": target(), "backup": str(folder), "complete": False, "ai": True,
                    "added_at": datetime.now(UTC).isoformat(),
                    "users": dict(zip(map(str, users), emails, strict=True))}
        _write(options.manifest, manifest)
        db.commit()
    options.accounts.write_text(
        "บัญชีตัวอย่างในระบบจริง ใช้ได้เฉพาะเครื่องนี้ ไม่มีบัญชีใดเป็นผู้ดูแลระบบ\n"
        f"เปิดที่ {settings.allowed_origins[0]}\n\n"
        f"อาจารย์   {emails[0]} และ {emails[1]}  รหัสผ่าน {passwords['teacher']}\n"
        f"นักศึกษา  {emails[2]} ถึง {emails[-1]}  รหัสผ่าน {passwords['student']}\n",
        encoding="utf-8")

    forget = _forget(users)
    web = settings.allowed_origins[0]
    signed_in = [seed.login(email, passwords[role], web) for role, email, *_ in people]
    teachers, everyone = signed_in[:2], signed_in[2:]
    students, others = everyone[:len(seed.STUDENTS)], everyone[len(seed.STUDENTS):]
    now = datetime.now(UTC)
    seed.pictures(signed_in)
    works = seed.courses(teachers, students, now, COURSES, forget)
    events = seed.plan(now)
    seed.submit(students, works, events, forget)
    seed.past(events, works, now, OPEN_DAYS)
    made_ai = ai_people.send(teachers[0], others, *AI_COURSE, forget)
    with seed.working():
        seed.judge(works)
        seed.compare(teachers, works, _automatic(events, seed.WORK))
        ai_people.finish(teachers[0], made_ai)
    seed.teach(teachers, events)
    seed.tidy(now, works)
    for person in signed_in:
        person.post("/api/auth/logout").raise_for_status()
    forget()
    _record(options, manifest, about, before, old_files, users)
    for line in ai_people.report(made_ai):
        say(f"    {line}")
    say(f"รหัสผ่านอยู่ใน {options.accounts}")
    say("เปิดตัวตรวจอีกครั้งด้วย start.cmd")


def add_ai(options) -> None:
    """เพิ่มคนที่ใช้ AI ต่อจากข้อมูลตัวอย่างที่มีอยู่ ไม่แตะวิชา งาน และการส่งเดิม"""
    from demo import ai_people, seed

    if not options.manifest.exists():
        raise Stop("ยังไม่มีข้อมูลตัวอย่าง ใช้ add-sample-data.cmd ซึ่งรวมส่วนนี้แล้ว")
    manifest = json.loads(options.manifest.read_text(encoding="utf-8"))
    if manifest["target"] != target():
        raise Stop(f"บันทึกนี้เป็นของฐานข้อมูล {manifest['target']}")
    if manifest.get("ai"):
        raise Stop("เพิ่มตัวอย่างคนที่ใช้ AI ไว้แล้ว")
    teacher = manifest["users"] and next(iter(manifest["users"].values()))
    # รหัสผ่านเดียวกับบัญชีตัวอย่างเดิม อ่านจากไฟล์ในเครื่องและไม่แสดง
    listed = options.accounts.read_text(encoding="utf-8")
    passwords = [found[1] for found in re.finditer(r"รหัสผ่าน (\S+)", listed)]
    if len(passwords) != 2:
        raise Stop(f"อ่านรหัสผ่านใน {options.accounts} ไม่ได้")
    people = _students(ai_people.STUDENTS, len(seed.STUDENTS) + 1)
    emails = [email for _, email, *_ in people]
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email.in_(emails) | User.student_code.in_(
                [code for *_, code in people])).limit(1)):
            raise Stop("มีบัญชีที่ใช้อีเมลหรือรหัสนักศึกษาเดียวกับตัวอย่างอยู่แล้ว")
    web = settings.allowed_origins[0]
    try:
        first = seed.login(teacher, passwords[0], web)
    except AssertionError:
        raise Stop("เข้าสู่ระบบด้วยบัญชีอาจารย์ตัวอย่างไม่ได้ รหัสผ่านในไฟล์อาจไม่ตรง") from None
    confirm(options, "เพิ่มนักศึกษาตัวอย่าง 10 คน 1 วิชา 5 งาน และการส่ง 19 ครั้ง")
    folder = save(options)
    with engine.connect() as connection:
        about = rows.schema(connection)
        before = rows.fingerprint(connection, about)
    old_files = rows.file_prints(settings.storage_dir)
    with SessionLocal() as db:
        hashed = hash_password(passwords[1])
        made = [User(email=email, full_name=name, role_ref=get_role(db, role),
                     password_hash=hashed, student_code=code) for role, email, name, code in people]
        db.add_all(made)
        db.flush()
        new = [user.id for user in made]
        manifest |= {"ai": True, "complete": False, "ai_backup": str(folder)}
        manifest["users"] |= dict(zip(map(str, new), emails, strict=True))
        _write(options.manifest, manifest)
        db.commit()
    options.accounts.write_text(listed.replace(
        f"sample{len(seed.STUDENTS)}@example.com", emails[-1]), encoding="utf-8")
    users = [int(key) for key in manifest["users"]]
    forget = _forget(users)
    signed_in = [seed.login(email, passwords[1], web) for email in emails]
    seed.pictures(signed_in)
    with nullcontext() if worker_is_on() else seed.working():
        sent = ai_people.send(first, signed_in, *AI_COURSE, forget)
        ai_people.finish(first, sent)
    for person in (first, *signed_in):
        person.post("/api/auth/logout").raise_for_status()
    forget()
    _record(options, manifest, about, before, old_files, users)
    for line in ai_people.report(sent):
        say(f"    {line}")


def _students(names: list[str], first: int = 1) -> list[tuple]:
    return [("student", f"sample{number:02}@example.com", f"{name} ตัวอย่าง", f"9900{number:02}")
            for number, name in enumerate(names, first)]


def _forget(users: list[int]):
    """ล้างตัวนับเฉพาะของบัญชีตัวอย่าง ตัวนับของบัญชีจริงไม่เกี่ยว"""
    def forget() -> None:
        for user in users:
            redis_client.delete(rate_limit.join_limits(user)[0].key,
                                rate_limit.submit_limits(user, 1)[0].key)
    return forget


def _record(options, manifest: dict, about, before, old_files, users: list[int]) -> None:
    """จดทุกแถวและไฟล์ที่เป็นของตัวอย่าง แล้วเทียบว่าของเดิมไม่เปลี่ยน"""
    with engine.connect() as connection:
        after = rows.fingerprint(connection, about)
        ours = rows.owned(connection, about, users)
        if used := rows.outside(connection, about, ours):
            raise Stop(f"แถวตัวอย่างเชื่อมกับข้อมูลเดิม: {sorted(used)}")
        added_files = rows.files(connection, about, ours)
    manifest |= {"complete": True, "rows": {table: sorted(keys) for table, keys in ours.items()},
                 "files": added_files}
    _write(options.manifest, manifest)
    now_files = rows.file_prints(settings.storage_dir)
    wrong = rows.changed(before, after) + [
        name for name, digest in old_files.items() if now_files.get(name) != digest]
    extra = {table: len(keys.keys() - before[table].keys() - ours.get(table, set()))
             for table, keys in after.items()}
    say(f"ข้อมูลตัวอย่างทั้งหมด {sum(map(len, ours.values()))} แถว {len(added_files)} ไฟล์")
    for table, keys in sorted(ours.items()):
        say(f"    {table}: {len(keys)}")
    say(f"แถวและไฟล์เดิมที่เปลี่ยน: {len(wrong)} {wrong[:5] if wrong else ''}")
    if extra := {table: count for table, count in extra.items() if count}:
        say(f"แถวใหม่ที่ไม่ใช่ตัวอย่าง (มีคนใช้ระบบระหว่างนี้): {extra}")


def _automatic(events: list[dict], work: list[tuple]) -> int:
    """จำนวนรอบที่ตัวตรวจจะเริ่มเอง: งานที่ปิดรับแล้ว ภาษาที่มีคนใช้ในการส่งล่าสุดตั้งแต่สองคน"""
    latest = {(event["work"], event["student"]): event["language"] for event in events}
    groups: dict[tuple[int, str], int] = {}
    for (number, _), language in latest.items():
        if work[number][3] < 0:
            groups[number, language] = groups.get((number, language), 0) + 1
    return sum(count > 1 for count in groups.values())


def _write(path: Path, manifest: dict) -> None:
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------- ลบ ----------

def remove(options) -> None:
    if not options.manifest.exists():
        raise Stop("ไม่พบบันทึกว่าเคยเพิ่มข้อมูลตัวอย่าง ไม่มีอะไรให้ลบ")
    manifest = json.loads(options.manifest.read_text(encoding="utf-8"))
    if manifest["target"] != target():
        raise Stop(f"บันทึกนี้เป็นของฐานข้อมูล {manifest['target']}")
    with engine.connect() as connection:
        _, ours, kept, _ = _inspect(connection, manifest)
    recorded = {table: set(keys) for table, keys in manifest.get("rows", {}).items()}
    later = sum(len(keys - recorded.get(table, set())) for table, keys in ours.items())
    say(f"จะลบ {sum(map(len, ours.values()))} แถวของข้อมูลตัวอย่าง")
    if later and manifest["complete"]:
        say(f"    ในจำนวนนี้ {later} แถวเกิดหลังเพิ่มข้อมูล จากการใช้บัญชีตัวอย่างเอง")
    if kept:
        say(f"    เก็บบัญชีตัวอย่าง {len(kept)} บัญชีไว้แบบปิดใช้งาน เพราะบันทึกการใช้งานของบัญชีจริงอ้างถึง")
    confirm(options, "ลบข้อมูลตัวอย่าง")
    save(options)
    with engine.begin() as connection:
        about = rows.schema(connection)
        tables = ", ".join(f'"{table}"' for table in about.keys)
        connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        connection.execute(text(f"LOCK TABLE {tables} IN SHARE ROW EXCLUSIVE MODE"))
        about, ours, kept, names = _inspect(connection, manifest)  # ตรวจซ้ำหลังล็อก
        before = rows.fingerprint(connection, about)
        for table in _children_first(about, ours):
            connection.execute(text(
                f'DELETE FROM "{table}" t WHERE {about.key(table)} = ANY(:keys)'),
                {"keys": list(ours[table])})
        if kept:
            connection.execute(text("UPDATE users SET is_active = false WHERE id = ANY(:ids)"),
                               {"ids": [int(key) for key in kept]})
        after = rows.fingerprint(connection, about)
        for table, keys in before.items():
            gone = keys.keys() - after[table].keys()
            if gone != ours.get(table, set()):
                raise Stop(f"จำนวนที่ลบใน {table} ไม่ตรงกับที่ควรลบ ยกเลิกทั้งหมด")
            rest = {key: value for key, value in keys.items() if key not in gone
                    and not (table == "users" and key in kept)}
            if rows.changed({table: rest}, after):
                raise Stop(f"แถวอื่นใน {table} เปลี่ยน ยกเลิกทั้งหมด")
    for name in names:
        (settings.storage_dir / name).unlink(missing_ok=True)
    options.manifest.rename(options.manifest.with_name(
        f"{options.manifest.stem}-removed-{datetime.now():%Y%m%d-%H%M%S}.json"))
    options.accounts.unlink(missing_ok=True)
    say(f"ลบแล้ว {sum(map(len, ours.values()))} แถว {len(names)} ไฟล์ ข้อมูลอื่นไม่เปลี่ยน")


def _inspect(connection, manifest: dict):
    """คืนแถวที่ลบได้ หรือหยุดพร้อมเหตุผลถ้าบัญชีจริงใช้สิ่งใดอยู่"""
    about = rows.schema(connection)
    found = dict(connection.execute(text(
        "SELECT id::text, email FROM users WHERE id::text = ANY(:ids)"),
        {"ids": list(manifest["users"])}).all())
    if any(manifest["users"][key] != email for key, email in found.items()):
        raise Stop("อีเมลของบัญชีตัวอย่างถูกแก้ จึงไม่แน่ใจว่ายังเป็นตัวอย่าง ไม่ลบอะไร")
    ours = rows.owned(connection, about, [int(key) for key in found])
    # บันทึกที่บัญชีจริงเป็นผู้ทำต้องอยู่ต่อ บัญชีตัวอย่างที่บันทึกนั้นอ้างถึงจึงต้องอยู่ด้วย
    real = dict(connection.execute(text(
        "SELECT id::text, target_user_id::text FROM audit_logs WHERE id::text = ANY(:keys) "
        "AND actor_id IS NOT NULL AND NOT actor_id::text = ANY(:users)"),
        {"keys": list(ours.get("audit_logs", ())), "users": list(found)}).all())
    kept = set(real.values())
    if real:
        ours["audit_logs"] -= real.keys()
    if used := rows.outside(connection, about, ours):
        places = ", ".join(f"{table}.{column} {len(keys)} แถว"
                           for (table, column), keys in sorted(used.items()))
        raise Stop("บัญชีหรือข้อมูลจริงใช้ข้อมูลตัวอย่างอยู่ จึงไม่ลบอะไรเลย\n"
                   f"    พบที่ {places}\n"
                   "    เช่น มีบัญชีจริงอยู่ในกลุ่มตัวอย่าง ส่งงานตัวอย่าง หรือแก้คะแนนตัวอย่าง")
    for table, keys in ours.items():
        if keys and "status" in about.columns[table] and connection.scalar(text(
                f'SELECT count(*) FROM "{table}" t WHERE status IN (\'queued\', \'running\') '
                f"AND {about.key(table)} = ANY(:keys)"), {"keys": list(keys)}):
            raise Stop("ยังมีงานตัวอย่างที่รอตรวจ เปิดระบบด้วย start.cmd รอให้เสร็จแล้วลองใหม่")
    names = rows.files(connection, about, ours)
    ours["users"] -= kept
    ours["user_roles"] = ours.get("user_roles", set()) - kept
    return about, {table: keys for table, keys in ours.items() if keys}, kept, names


def _children_first(about: rows.Schema, ours: rows.Rows) -> list[str]:
    order, waiting = [], set(ours)
    while waiting:
        free = sorted(table for table in waiting if not any(
            link.parent == table and link.child in waiting and link.child != table
            for link in about.links))
        if not free:
            raise Stop("ตารางอ้างถึงกันเป็นวง ลบไม่ได้")
        order += free
        waiting -= set(free)
    return order


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("add", "ai", "remove"))
    parser.add_argument("--target", help="ยืนยันฐานข้อมูลแทนการพิมพ์ y เช่น judge@127.0.0.1:5432")
    parser.add_argument("--compose", help=argparse.SUPPRESS)  # ใช้ซ้อมบนสำเนา
    parser.add_argument("--manifest", type=Path, default=ROOT / "sample-data.json",
                        help=argparse.SUPPRESS)
    parser.add_argument("--accounts", type=Path, default=ROOT / "sample-accounts.txt",
                        help=argparse.SUPPRESS)
    parser.add_argument("--backups", type=Path, default=ROOT.parent / "online-judge-backups",
                        help=argparse.SUPPRESS)
    options = parser.parse_args(arguments)
    try:
        {"add": add, "ai": add_ai, "remove": remove}[options.action](options)
    except (Stop, backup.Failed) as error:
        say(f"หยุด: {error}")
        return 1
    except Exception:
        if options.action != "remove" and options.manifest.exists():
            say("เพิ่มไม่สำเร็จ ลบส่วนที่เพิ่มไปแล้วได้ด้วย remove-sample-data.cmd")
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
