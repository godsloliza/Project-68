import hashlib
import io
import stat
import struct
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select, text
from test_assignments import World, at

from app.core.config import settings
from app.models import AuditLog, ExecutionJob, Submission
from app.services import storage, uploads

CODE = b"print(sum(map(int, input().split())))\n"


@pytest.fixture
def world(login_as):
    return World(login_as)


def send(c, assignment, *files, language="python"):
    files = files or (("main.py", CODE),)
    return c.post(
        f"/api/assignments/{assignment}/submissions", data={"language": language},
        files=[("files", file) for file in files])


def make_zip(*entries, compression=zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


def on_disk() -> int:
    return len(list(settings.storage_dir.iterdir()))


# ---------- ส่งและดู ----------

def test_files_are_stored_under_random_names_and_queued(world, db):
    work = world.assignment()
    made = send(world.sa, work, ("งานของฉัน.py", CODE), ("อ่านก่อน.txt", b"hi"))
    assert made.status_code == 201, made.text
    body = made.json()
    assert (body["attempt"], body["status"], body["score"], body["is_late"]) == (
        1, "queued", None, False)
    detail = world.sa.get(f"/api/submissions/{body['id']}").json()
    assert {f["path"] for f in detail["files"]} == {"งานของฉัน.py", "อ่านก่อน.txt"}
    code = next(f for f in detail["files"] if f["path"].endswith(".py"))
    assert code["sha256"] == hashlib.sha256(CODE).hexdigest() and code["size"] == len(CODE)
    for path in settings.storage_dir.iterdir():
        assert len(path.name) == 32 and path.suffix == ""
    job = db.scalars(select(ExecutionJob)).one()
    assert (job.submission_id, job.status) == (body["id"], "queued")

    base = f"/api/submissions/{body['id']}"
    shown = world.sa.get(f"{base}/files/{code['id']}").json()
    assert shown == {"content": CODE.decode(), "truncated": False}
    one = world.sa.get(f"{base}/files/{code['id']}/download")
    assert one.content == CODE and one.headers["x-content-type-options"] == "nosniff"
    assert one.headers["content-disposition"].startswith("attachment")
    assert one.headers["content-type"] == "application/octet-stream"
    archive = world.sa.get(f"{base}/download")
    assert archive.headers["x-content-type-options"] == "nosniff"
    with zipfile.ZipFile(io.BytesIO(archive.content)) as unpacked:
        assert unpacked.read("งานของฉัน.py") == CODE


def test_who_can_open_a_submission(world, db):
    work = world.assignment()
    mine = send(world.sa, work).json()["id"]
    other = send(world.sb, work).json()["id"]
    file = world.sa.get(f"/api/submissions/{mine}").json()["files"][0]["id"]
    paths = [f"/api/submissions/{mine}{end}" for end in (
        "", "/download", f"/files/{file}", f"/files/{file}/download")]
    for c in (world.sb, world.other, world.outsider):
        for path in paths:
            assert c.get(path).status_code == 403, path
    for c in (world.sa, world.owner, world.admin):
        for path in paths:
            assert c.get(path).status_code == 200, path
    # ไฟล์ของการส่งอื่นเปิดผ่านการส่งของตัวเองไม่ได้
    theirs = world.sb.get(f"/api/submissions/{other}").json()["files"][0]["id"]
    assert world.sa.get(f"/api/submissions/{mine}/files/{theirs}").status_code == 404
    assert world.sa.get("/api/submissions/9999").status_code == 404

    def seen(c, **params):
        return [s["id"] for s in c.get("/api/submissions", params=params).json()["items"]]

    assert seen(world.sa) == seen(world.owner) == [mine]
    assert seen(world.sa, user_id=world.sb.user["id"]) == []
    assert seen(world.other) == [other] and seen(world.outsider) == []
    assert seen(world.admin) == [other, mine]
    downloads = db.scalar(select(func.count(AuditLog.id)).where(
        AuditLog.action == "submission_downloaded"))
    assert downloads == 4  # owner และ admin คนละสองครั้ง ไม่นับเจ้าของงาน


def test_roster_shows_who_has_not_submitted(world, login_as):
    work = world.assignment()
    World.student(login_as, "sc", world.a)
    send(world.sa, work)
    send(world.sa, work)
    path = f"/api/assignments/{work}/roster"
    rows = world.owner.get(path).json()
    assert [(r["student"]["full_name"], r["attempts"]) for r in rows["items"]] == [
        ("student", 2), ("student", 0)]
    assert world.owner.get(path, params={"submitted": False}).json()["total"] == 1
    assert world.owner.get(path, params={"submitted": True, "search": "sa@"}).json()["total"] == 1
    assert world.owner.get(path, params={"section_id": world.b["id"]}).json()["total"] == 0
    assert world.admin.get(path).json()["total"] == 3
    item = world.owner.get(f"/api/assignments/{work}").json()
    assert (item["submitted_count"], item["student_count"]) == (1, 2)


def test_only_enrolled_students_submit(world):
    work = world.assignment(sections=[world.b])
    assert send(world.sa, work).status_code == 404
    for staff in (world.owner, world.admin):
        assert send(staff, work).status_code == 403
    assert on_disk() == 0


# ---------- เวลาและจำนวนครั้ง ----------

def test_deadline_is_checked_on_the_server(world):
    late = {"opens_at": at(hours=-2), "due_at": at(hours=-1), "late_until": at(hours=1)}
    work = world.assignment(schedule=late, late_penalty_percent=20)
    sent = send(world.sa, work).json()
    assert (sent["is_late"], sent["late_penalty_percent"]) == (True, 20)
    ended = world.assignment(schedule={"opens_at": at(hours=-2), "due_at": at(hours=-1)})
    refused = send(world.sa, ended)
    assert refused.status_code == 409 and "ปิดรับแล้ว" in refused.json()["detail"]
    closed = world.assignment()
    world.owner.patch(f"/api/assignments/{closed}/status", json={"status": "closed"})
    assert send(world.sa, closed).status_code == 409


def test_deadline_passing_during_the_upload_is_noticed(world, db, monkeypatch):
    work = world.assignment()
    original = uploads.collect

    def slow(*args):
        db.execute(text("UPDATE assignment_schedules SET opens_at = now() - interval '2 hours', "
                        "due_at = now() - interval '1 second'"))
        db.commit()
        return original(*args)

    monkeypatch.setattr(uploads, "collect", slow)
    assert send(world.sa, work).status_code == 409
    assert on_disk() == 0


def test_attempt_numbers_survive_simultaneous_submits(world, db):
    work = world.assignment(max_attempts=5)
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: send(world.sa, work).status_code, range(8)))
    assert sorted(codes) == [201] * 5 + [409] * 3
    attempts = db.scalars(select(Submission.attempt).order_by(Submission.attempt)).all()
    assert attempts == [1, 2, 3, 4, 5] and on_disk() == 5
    items = world.sa.get("/api/submissions").json()["items"]
    assert [i["attempt"] for i in items if i["is_latest"]] == [5]


def test_submitting_is_rate_limited(world):
    work = world.assignment()
    codes = [send(world.sa, work, ("x.exe", b"x")).status_code for _ in range(31)]
    assert codes == [400] * 30 + [429]


def test_a_failed_save_leaves_no_files(world, monkeypatch, db):
    work = world.assignment()
    save = storage.save
    calls = []

    def failing(content):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk full")
        return save(content)

    monkeypatch.setattr(storage, "save", failing)
    with pytest.raises(OSError):
        send(world.sa, work, ("a.py", CODE), ("b.txt", CODE))
    assert on_disk() == 0 and db.scalar(select(func.count(Submission.id))) == 0


# ---------- ไฟล์อันตราย ----------

def symlink() -> bytes:
    info = zipfile.ZipInfo("link.py")
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    return make_zip((info, "/etc/passwd"))


def encrypted() -> bytes:
    data = bytearray(make_zip(("a.py", CODE)))
    data[6] |= 1  # local header
    data[data.index(b"PK\x01\x02") + 8] |= 1
    return bytes(data)


def lying_size() -> bytes:
    """header บอกว่า 10 ไบต์ แต่แตกออกมาได้มากกว่านั้น"""
    data = bytearray(make_zip(("a.py", b"#" * 1_000_000)))
    struct.pack_into("<I", data, data.index(b"PK\x01\x02") + 24, 10)
    return bytes(data)


@pytest.mark.parametrize(("content", "message"), [
    (make_zip(("../evil.py", CODE)), "ชื่อไฟล์"),
    (make_zip(("a/../../evil.py", CODE)), "ชื่อไฟล์"),
    (make_zip(("/etc/evil.py", CODE)), "ชื่อไฟล์"),
    (make_zip(("C:/evil.py", CODE)), "ชื่อไฟล์"),
    (make_zip(("a.py", CODE), ("A.py", CODE)), "ซ้ำ"),
    (make_zip(("a.py", CODE), ("in.zip", make_zip(("b.py", CODE)))), "ซ้อน"),
    (make_zip(("a.py", CODE), ("in.txt", make_zip(("b.py", CODE)))), "ซ้อน"),
    (make_zip(("a.py", CODE), ("run.exe", b"MZ")), "ไม่ตรงกับภาษา"),
    (make_zip(*((f"f{i}.py", CODE) for i in range(101))), "100"),
    (make_zip(("a.py", CODE), compression=zipfile.ZIP_LZMA), "วิธีบีบอัด"),
    (make_zip(("a.py", b" " * (21 * 1024 * 1024))), "20 MB"),
    (make_zip(*((f"f{i}.py", b" " * 1024 * 1024) for i in range(21))), "20 MB"),
    (make_zip(), "ไม่พบโค้ด"),
    (symlink(), "ลิงก์"),
    (encrypted(), "รหัสผ่าน"),
    (lying_size(), "เสียหาย"),
    (make_zip(("a.py", CODE))[:-30], "เสียหาย"),
    (b"not a zip", "เสียหาย"),
])
def test_dangerous_archives_are_refused(world, content, message):
    work = world.assignment()
    response = send(world.sa, work, ("work.zip", content))
    assert response.status_code in (400, 413) and message in response.json()["detail"]
    assert on_disk() == 0


def test_backslash_paths_are_refused(world):
    data = make_zip(("a/evil.py", CODE)).replace(b"a/evil.py", b"a\\evil.py")
    response = send(world.sa, world.assignment(), ("work.zip", data))
    assert response.status_code == 400 and "ชื่อไฟล์" in response.json()["detail"]


def test_a_normal_archive_keeps_its_folders(world):
    data = make_zip(("src/", ""), ("src/main.py", CODE), ("__MACOSX/._x", b"\x00"),
                    ("src/.DS_Store", b"\x00"), ("README.md", "อ่าน"))
    made = send(world.sa, world.assignment(), ("งาน.zip", data))
    files = world.sa.get(f"/api/submissions/{made.json()['id']}").json()["files"]
    assert [f["path"] for f in files] == ["README.md", "src/main.py"]


@pytest.mark.parametrize(("files", "language", "message"), [
    ([("main.c", b"int main(){}")], "python", "ไม่ตรงกับภาษา"),
    ([("main.py", CODE)], "c", "ไม่ตรงกับภาษา"),
    ([("main.java", b"class A{}")], "java", "ไม่รับภาษา"),
    ([("main.py", CODE)], "pascal", "เลือกภาษา"),
    ([("main.py", b"  \n")], "python", "ไม่พบโค้ด"),
    ([("a.h", b"int x;")], "c", "ไม่พบโค้ด"),
    ([("main.py", b"\xa1\xa2")], "python", "UTF-8"),
    ([("main.py", b"a\x00b")], "python", "UTF-8"),
    ([("a.zip", make_zip(("a.py", CODE))), ("b.py", CODE)], "python", "ZIP"),
    ([(f"f{i}.py", CODE) for i in range(101)], "python", "100"),
])
def test_unsuitable_files_are_explained(world, files, language, message):
    response = send(world.sa, world.assignment(), *files, language=language)
    assert response.status_code in (400, 409) and message in response.json()["detail"]
    assert on_disk() == 0


def test_the_upload_limit_is_enforced_while_reading(world):
    url = f"/api/assignments/{world.assignment()}/submissions"
    sent = []

    def endless():
        yield (b'--x\r\nContent-Disposition: form-data; name="files"; '
               b'filename="a.py"\r\n\r\n')
        for _ in range(30):
            sent.append(1)
            yield b"#" * 1024 * 1024

    response = world.sa.post(url, content=endless(), headers={
        "Content-Type": "multipart/form-data; boundary=x"})
    assert response.status_code == 413
    for headers, body in (
        ({"Content-Type": "application/json"}, b"{}"),
        ({"Content-Type": "multipart/form-data"}, b"x"),
        ({"Content-Type": "multipart/form-data; boundary=x"}, b"garbage"),
    ):
        assert world.sa.post(url, content=body, headers=headers).status_code == 400


def test_storage_names_cannot_be_paths():
    for name in ("../x", "a" * 31, "A" * 32, ""):
        with pytest.raises(ValueError):
            storage.path(name)


# ---------- ลบงาน ----------

def test_only_an_assignment_nobody_sent_can_be_deleted(world, db):
    before = on_disk()
    sent, unused = world.assignment(), world.assignment()
    send(world.sa, sent)
    kept = on_disk()
    files = {"data": {"language": "python"}, "files": [("files", ("main.py", CODE))]}
    path = f"/api/assignments/{unused}"
    assert world.owner.post(f"{path}/base-code", **files).status_code == 200
    assert world.owner.post(f"{path}/trial", **files).status_code == 201
    exported = world.owner.post(
        "/api/reports/exports", json={"format": "xlsx", "assignment_id": unused})
    assert exported.status_code == 202, exported.text
    assert on_disk() == kept + 2

    refused = world.owner.delete(f"/api/assignments/{sent}")
    assert refused.status_code == 409 and "ปิดงานแทน" in refused.json()["detail"]
    for client in (world.other, world.outsider, world.sa):
        assert client.delete(path).status_code in (403, 404)
    assert world.owner.delete(path).status_code == 409  # ยังทดลองรันและสร้างไฟล์อยู่
    db.execute(text("UPDATE execution_jobs SET status = 'done'"))
    db.execute(text("UPDATE report_exports SET status = 'done', storage_name = :name"),
               {"name": storage.save(b"PK")})
    db.commit()
    assert world.owner.delete(path).status_code == 204
    assert world.owner.delete(path).status_code == 404
    assert world.sa.get(path).status_code == 404
    assert on_disk() == kept == before + 1  # ไฟล์ของงานที่ลบหายไป ไฟล์ที่ส่งแล้วยังอยู่
    for table in ("assignment_schedules", "test_cases", "base_files", "trial_runs",
                  "report_exports"):
        assert db.scalar(text(f"SELECT count(*) FROM {table} WHERE assignment_id = :id"),
                         {"id": unused}) == 0, table
    log = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    assert (log.action, log.actor_id) == ("assignment_deleted", world.owner.user["id"])
    assert log.detail == {"course": "CS1", "assignment": "ผลบวก"}
    assert world.sa.get("/api/submissions").json()["total"] == 1


def test_sending_and_deleting_at_the_same_time_never_loses_a_submission(world, db):
    for _ in range(6):
        work = world.assignment()
        with ThreadPoolExecutor(2) as pool:
            sending = pool.submit(send, world.sa, work)
            deleting = pool.submit(world.owner.delete, f"/api/assignments/{work}")
        result = sending.result().status_code, deleting.result().status_code
        assert result in ((201, 409), (404, 204)), result
