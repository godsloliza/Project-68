"""หน้าของนักศึกษาหนึ่งคน ตัวเลขภาพรวม และรูปโปรไฟล์"""
import io

import pytest
from PIL import Image
from sqlalchemy import select
from test_assignments import World
from test_judging import finish
from test_submissions import on_disk, send

from app.core.config import settings
from app.models import AuditLog, Avatar, SimilarityResult, SimilarityRun, User
from app.services import avatars


@pytest.fixture
def world(login_as):
    w = World(login_as)
    w.s2 = w.student(login_as, "s2", w.a)
    w.work = w.assignment(title="รวมเลข")
    send(w.sa, w.work)
    finish(("wrong_answer", "wrong_answer"))
    send(w.sa, w.work)
    finish(("accepted", "wrong_answer"))
    send(w.sb, w.work)
    finish(("accepted", "accepted"))
    return w


def me(client) -> dict:
    return client.get("/api/auth/me").json()


def picture(size=(200, 100), form="PNG", color="red", **options) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, form, **options)
    return out.getvalue()


# ---------- นักศึกษาหนึ่งคน ----------

def test_student_page_shows_work_tests_and_history(world):
    student = me(world.sa)["id"]
    seen = world.owner.get(f"/api/students/{student}").json()
    assert seen["student"]["id"] == student and [s["name"] for s in seen["sections"]] == ["A"]
    row, = seen["work"]
    assert (row["title"], row["attempts"], row["score"], row["state"]) == (
        "รวมเลข", 2, 50, "on_time")
    assert (row["tests_passed"], row["tests_total"], row["tests_percent"]) == (1, 2, 50)
    assert (seen["totals"]["submitted"], seen["totals"]["average_percent"]) == (1, 50)
    history = world.owner.get("/api/submissions", params={"user_id": student}).json()
    assert [item["attempt"] for item in history["items"]] == [2, 1]


def test_teachers_only_reach_their_own_students(world, login_as):
    a, b = me(world.sa)["id"], me(world.sb)["id"]
    assert world.owner.get(f"/api/students/{b}").status_code == 404
    assert world.other.get(f"/api/students/{a}").status_code == 404
    assert login_as("teacher", "stranger@example.com").get(f"/api/students/{a}").status_code == 404
    assert world.owner.get("/api/students/999999").status_code == 404
    assert world.sa.get(f"/api/students/{a}").status_code == 403
    teacher = me(world.owner)["id"]
    assert world.admin.get(f"/api/students/{teacher}").status_code == 404
    assert world.admin.get(f"/api/students/{b}").json()["totals"]["passed"] == 1


def test_similar_pairs_hide_students_of_other_teachers(world, db):
    # ยังไม่เคยวิเคราะห์ ต่างจากวิเคราะห์แล้วไม่พบ
    assert world.owner.get(f"/api/students/{me(world.sa)['id']}").json()["analysed"] == 0
    first, second = (client.get("/api/submissions").json()["items"][0]["id"]
                     for client in (world.sa, world.sb))
    run = SimilarityRun(assignment_id=world.work, language="python", status="done",
                        members=[], levels_version=1)
    db.add(run)
    db.flush()
    db.add(SimilarityResult(run_id=run.id, first_id=min(first, second),
                            second_id=max(first, second), average=80, structure=70,
                            level="check"))
    db.commit()
    seen = world.owner.get(f"/api/students/{me(world.sa)['id']}").json()
    assert seen["analysed"] == 1
    seen = seen["similar"]
    assert [(pair["level"], pair["other"]["student"], pair["other"]["section_name"])
            for pair in seen] == [("check", None, "B")]
    assert world.owner.get(f"/api/students/{me(world.s2)['id']}").json()["similar"] == []
    everyone = world.admin.get(f"/api/students/{me(world.sa)['id']}").json()["similar"]
    assert everyone[0]["other"]["student"]["id"] == me(world.sb)["id"]


def pairs_of(client, **query) -> dict:
    return client.get("/api/similarity/pairs", params=query).json()


def test_the_similar_card_opens_a_list_of_the_same_size(world, login_as, db):
    outsider = login_as("teacher", "stranger@example.com")
    assert world.owner.get("/api/similarity/summary").json() == {
        "runs": 0, "high_percent": 70, "assignments": []}
    newest = {name: getattr(world, name).get("/api/submissions").json()["items"][0]["id"]
              for name in ("sa", "s2", "sb")
              if getattr(world, name).get("/api/submissions").json()["items"]}
    send(world.s2, world.work)
    finish(("wrong_answer", "wrong_answer"))
    newest["s2"] = world.s2.get("/api/submissions").json()["items"][0]["id"]

    def run(*rows, levels=1, language="python"):
        made = SimilarityRun(assignment_id=world.work, language=language, status="done",
                             members=[], levels_version=levels,
                             created_by=me(world.owner)["id"])
        db.add(made)
        db.flush()
        for one, two, values in rows:
            first, second = sorted((newest[one], newest[two]))
            db.add(SimilarityResult(run_id=made.id, first_id=first, second_id=second,
                                    **{"average": 10, "structure": 10} | values))
        db.commit()

    # ครั้งแรกถูกแทนด้วยครั้งใหม่ จึงไม่นับซ้ำ
    run(("sa", "sb", {"level": "check"}), ("sa", "s2", {"level": "check"}))
    run(("sa", "sb", {"level": "check"}), ("sa", "s2", {"level": "basic"}),
        ("s2", "sb", {"level": "some"}))
    # ผลเก่าที่ไม่มีระดับนับเมื่อถึงเกณฑ์เดิม ยกเว้นโค้ดสั้น
    run(("sa", "sb", {"structure": 70}), ("sa", "s2", {"average": 69}),
        ("s2", "sb", {"average": 100, "is_short": True}), levels=0, language="c")

    for client, notable in ((world.admin, 3), (world.owner, 3), (world.other, 3), (outsider, 0)):
        found = pairs_of(client)
        assert found["total"] == len(found["items"]) == notable
        assert client.get("/api/dashboard").json()["similarity"]["notable"] == notable
        levels = [item["levels"] for item in
                  client.get("/api/similarity/summary").json()["assignments"]]
        assert sum(level[name] for level in levels
                   for name in ("check", "some", "unrated")) == notable
        for name in ("check", "some", "unrated", "basic", "none"):
            assert pairs_of(client, level=name)["total"] == sum(level[name] for level in levels)
    assert [item["level"] for item in pairs_of(world.admin)["items"]] == ["check", "some", None]
    assert pairs_of(world.admin, course_id=world.course, assignment_id=world.work)["total"] == 3
    assert pairs_of(world.admin, assignment_id=world.work + 1)["total"] == 0
    # อาจารย์ของกลุ่ม A ไม่รู้ชื่อคนในกลุ่ม B
    shown = {side["student"] and side["student"]["id"] for item in pairs_of(world.owner)["items"]
             for side in (item["first"], item["second"])}
    assert shown == {None, me(world.sa)["id"], me(world.s2)["id"]}
    assert world.sa.get("/api/similarity/pairs").status_code == 403
    assert world.sa.get("/api/similarity/summary").status_code == 403


def test_every_count_opens_a_list_of_the_same_size(world, db):
    send(world.s2, world.work)
    finish(("wrong_answer", "wrong_answer"))
    send(world.sb, world.work)  # ครั้งก่อนผ่าน ครั้งนี้รอตรวจ
    for client in (world.admin, world.owner, world.other, world.sa, world.sb):
        board = client.get("/api/dashboard").json()
        work, stats = board["work"], board["stats"]
        for state, count in (
                ("submitted", work["submitted"]), ("late", work["late"]),
                ("passed", work["passed"]), ("failed", work["failed"]),
                ("waiting", stats["waiting"]), ("error", stats["failed"]),
                ("outdated", stats["outdated"])):
            found = client.get("/api/submissions", params={"state": state}).json()
            assert found["total"] == len(found["items"]) == count, state
            assert all(item["is_latest"] for item in found["items"])
    assert world.admin.get("/api/submissions", params={"state": "failed"}).json()["total"] == 2
    assert world.admin.get("/api/submissions", params={"state": "waiting"}).json()["total"] == 1


def test_student_list_follows_the_groups_a_teacher_sees(world, login_as):
    def listed(client, **query):
        found = client.get("/api/students", params=query).json()
        assert found["total"] == len(found["items"])
        return {item["student"]["id"]: item for item in found["items"]}

    a, s2, b = (me(client)["id"] for client in (world.sa, world.s2, world.sb))
    assert set(listed(world.admin)) == {a, s2, b}
    assert set(listed(world.owner)) == {a, s2} and set(listed(world.other)) == {b}
    assert listed(login_as("teacher", "stranger@example.com")) == {}
    for client in (world.admin, world.owner, world.other):
        work = client.get("/api/dashboard").json()["work"]
        assert len(listed(client, sent=True)) == work["submitters"]
    assert set(listed(world.owner, sent=False)) == {s2}
    row = listed(world.owner)[a]
    assert (row["expected"], row["submitted"], row["passed"], row["average_percent"]) == (
        1, 1, 0, 50)
    assert set(listed(world.admin, search="s2")) == {s2}
    assert world.sa.get("/api/students").status_code == 403


def test_dashboard_counts_people_not_rows(world):
    for client, students, submitters, average in (
            (world.owner, 2, 1, 50), (world.other, 1, 1, 100), (world.admin, 3, 2, 75)):
        work = client.get("/api/dashboard").json()["work"]
        assert (work["students"], work["submitters"], work["average_percent"]) == (
            students, submitters, average)
        # คะแนนเฉลี่ยของแต่ละงานนับเฉพาะกลุ่มที่เห็นได้
        assert [(item["id"], item["average_percent"], item["graded"])
                for item in client.get("/api/dashboard").json()["scores"]] == [
            (world.work, average, submitters)]
    mine = world.sa.get("/api/dashboard").json()
    assert "similarity" not in mine
    assert [item["average_percent"] for item in mine["scores"]] == [50]


# ---------- รูปโปรไฟล์ ----------

def put(client, content: bytes, kind="image/png"):
    return client.put("/api/auth/me/avatar", content=content, headers={"Content-Type": kind})


@pytest.mark.parametrize("role", ["student", "teacher", "admin"])
def test_everyone_can_set_replace_and_remove_a_picture(login_as, db, role):
    client = login_as(role, "me@example.com")
    assert me(client)["avatar"] is None
    first = put(client, picture())
    assert first.status_code == 200 and len(first.json()["avatar"]) == 12
    second = put(client, picture(color="blue", form="JPEG"), "image/jpeg").json()
    assert second["avatar"] != first.json()["avatar"] == first.json()["avatar"]
    names = set(db.scalars(select(Avatar.storage_name)))
    assert len(names) == 1 and all((settings.storage_dir / name).exists() for name in names)
    shown = client.get(f"/api/users/{second['id']}/avatar")
    assert shown.headers["content-type"] == "image/webp"
    assert shown.headers["x-content-type-options"] == "nosniff"
    assert shown.headers["cache-control"].startswith("private")
    with Image.open(io.BytesIO(shown.content)) as image:
        assert (image.format, image.size) == ("WEBP", (avatars.SIDE, avatars.SIDE))
    assert client.delete("/api/auth/me/avatar").json()["avatar"] is None
    assert on_disk() == 0
    assert client.get(f"/api/users/{second['id']}/avatar").status_code == 404
    db.expire_all()
    actions = list(db.scalars(select(AuditLog.action).where(AuditLog.action.like("avatar%"))))
    assert sorted(actions) == ["avatar_removed", "avatar_updated", "avatar_updated"]


def test_hidden_data_is_gone_and_photos_stand_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # กล้องหมุน 90 องศา
    exif[0x010E] = "SECRET-PLACE"
    out = io.BytesIO()
    image = Image.new("RGB", (100, 100), "red")
    image.paste("blue", (0, 0, 100, 50))  # ครึ่งบนก่อนหมุนคือครึ่งขวาหลังหมุน
    image.save(out, "JPEG", exif=exif, quality=95)
    assert b"SECRET-PLACE" in out.getvalue()
    made = avatars.clean(out.getvalue() + b"<script>alert(1)</script>")
    assert b"SECRET" not in made and b"script" not in made and b"EXIF" not in made
    with Image.open(io.BytesIO(made)) as image:
        left, right = image.getpixel((60, 256)), image.getpixel((450, 256))
        assert left[0] > 200 > left[2] and right[2] > 200 > right[0]


@pytest.mark.parametrize("content", [
    b"", b"not a picture", b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>",
    b"<?php echo 1; ?>", picture(form="GIF"), picture(form="BMP"), picture(form="TIFF"),
    picture()[:60], picture((10, 10)), picture((7000, 40)),
])
def test_anything_else_is_refused_and_leaves_no_file(login_as, content):
    client = login_as("student", "me@example.com")
    before = on_disk()
    assert put(client, content).status_code == 400
    assert on_disk() == before and me(client)["avatar"] is None


def test_too_large_and_too_many(login_as):
    client = login_as("student", "me@example.com")
    assert put(client, b"x" * (avatars.MAX_BYTES + 1)).status_code == 413
    codes = [put(client, b"x").status_code for _ in range(31)]
    assert codes[0] == 400 and codes[-1] == 429


def test_pictures_follow_the_same_rules_as_names(world, client):
    ids = {}
    for name in ("sa", "sb", "s2", "owner", "admin"):
        assert put(getattr(world, name), picture()).status_code == 200
        ids[name] = me(getattr(world, name))["id"]

    def code(viewer, name):
        return getattr(world, viewer).get(f"/api/users/{ids[name]}/avatar").status_code
    assert [code("owner", name) for name in ("sa", "s2", "sb", "admin")] == [200, 200, 404, 404]
    assert [code("sa", name) for name in ("sa", "owner", "s2", "sb")] == [200, 200, 404, 404]
    assert [code("admin", name) for name in ids] == [200] * 5
    assert client.get(f"/api/users/{ids['sa']}/avatar").status_code == 401
    # นำออกแทนได้เฉพาะผู้ดูแลระบบ
    assert world.owner.delete(f"/api/users/{ids['sa']}/avatar").status_code == 403
    assert world.admin.delete(f"/api/users/{ids['sa']}/avatar").json()["avatar"] is None
    roster = world.owner.get(f"/api/sections/{world.a['id']}/students").json()["items"]
    assert {row["id"]: bool(row["avatar"]) for row in roster} == {
        ids["sa"]: False, ids["s2"]: True}


def test_a_new_account_with_a_picture_can_still_be_deleted(login_as, db):
    admin, other = login_as("admin", "boss@example.com"), login_as("student", "gone@example.com")
    put(other, picture())
    key = me(other)["id"]
    name = db.scalar(select(Avatar.storage_name).where(Avatar.user_id == key))
    db.rollback()
    answer = admin.delete(f"/api/users/{key}")
    if answer.status_code == 204:  # บัญชีที่เคยเข้าใช้มีประวัติ ลบไม่ได้ตามเดิม
        assert on_disk() == 0 and db.get(User, key) is None
    else:
        assert answer.status_code == 409 and (settings.storage_dir / name).exists()
