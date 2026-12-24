"""การแจ้งเตือนและค่าของระบบ"""
import pytest
from sqlalchemy import func, select
from test_assignments import World, at
from test_judging import finish
from test_submissions import send

from app.models import AuditLog, Notification, SimilarityRun
from worker import store
from worker.similarity import Outcome


@pytest.fixture
def world(login_as):
    return World(login_as)


def seen(c) -> list[tuple[str, int]]:
    page = c.get("/api/notifications").json()
    assert page["unread"] == sum(item["read_at"] is None for item in page["items"])
    return [(item["kind"], item["target_id"]) for item in page["items"]]


def test_new_work_and_deadlines(world):
    far = world.assignment(title="ไกล", schedule={"opens_at": at(hours=-1), "due_at": at(days=9)})
    near = world.assignment(title="ใกล้", schedule={"opens_at": at(days=-9), "due_at": at(hours=2)})
    world.assignment(publish=False)
    world.assignment(schedule={"opens_at": at(hours=1)})
    world.assignment(schedule={"opens_at": at(hours=-2), "due_at": at(hours=-1)})
    assert sorted(seen(world.sa)) == [("assignment", far), ("assignment", near), ("deadline", near)]
    assert len(seen(world.sa)) == 3  # เปิดดูซ้ำไม่เพิ่ม
    send(world.sb, near)
    assert seen(world.sb) == [("assignment", far)]
    assert seen(world.owner) == []
    world.admin.put("/api/settings", json={"reminder_hours": 1})
    fresh = world.assignment(
        title="ใหม่", schedule={"opens_at": at(hours=-1), "due_at": at(hours=2)})
    assert ("deadline", fresh) not in seen(world.sa)


def test_results_and_scores(world):
    work = world.assignment()
    seen(world.sa)
    world.sa.post("/api/notifications/read")
    sent = send(world.sa, work).json()["id"]
    finish()
    assert seen(world.sa)[0] == ("result", sent)
    world.sa.post("/api/notifications/read")
    # ตรวจซ้ำแล้วผลเหมือนเดิม ไม่แจ้ง ถ้าคะแนนเปลี่ยนรายการเดิมกลับมาเป็นยังไม่อ่าน
    for verdicts, unread in (("accepted", "wrong_answer"), 0), (("accepted", "accepted"), 1):
        assert world.owner.post(f"/api/submissions/{sent}/recheck").status_code == 200
        finish(verdicts)
        page = world.sa.get("/api/notifications").json()
        assert page["unread"] == unread
    kinds = [kind for kind, _ in seen(world.sa)]
    assert kinds.count("result") == 1
    grade = {"score": 5, "reason": "r", "feedback": "f"}
    for data, count in (({}, 0), (grade, 1), (grade, 1)):
        assert world.owner.put(f"/api/submissions/{sent}/grade", json=data).status_code == 200
        assert [kind for kind, _ in seen(world.sa)].count("grade") == count
    assert sorted(seen(world.sb)) == [("assignment", work), ("deadline", work)]


def test_only_the_owner_can_read_them(world, db):
    work = world.assignment()
    send(world.sa, work)
    finish()
    number = world.sa.get("/api/notifications").json()["items"][0]["id"]
    assert world.sb.post(f"/api/notifications/{number}/read").status_code == 404
    assert world.sa.post(f"/api/notifications/{number}/read").status_code == 204
    assert world.sa.get("/api/notifications").json()["unread"] == 0
    world.sb.get("/api/notifications")
    world.sa.post("/api/notifications/read")
    assert world.sb.get("/api/notifications").json()["unread"] == 2
    text = world.sa.get("/api/notifications").text
    assert "hidden" not in text and "http" not in text
    assert db.scalar(select(func.count(Notification.id))) == 3


def test_similarity_goes_to_teachers_only(world, db):
    work = world.assignment()
    for created_by in (None, world.other.user["id"]):
        db.add(SimilarityRun(assignment_id=work, language="python", created_by=created_by))
        db.commit()
        assert store.finish_comparison(store.claim_comparison(), Outcome("6.3.0", {}, [], []), 9)
    assert [kind for kind, _ in seen(world.owner)] == ["similarity"]
    assert [kind for kind, _ in seen(world.other)] == ["similarity"] * 2
    assert seen(world.admin) == []
    assert "similarity" not in [kind for kind, _ in seen(world.sa)]


# ---------- ค่าของระบบ ----------

def test_settings_take_effect(world, client, db):
    path = "/api/settings"
    assert world.owner.get(path).status_code == world.sa.put(path, json={}).status_code == 403
    values = world.admin.get(path).json()
    assert values == {"allow_registration": True, "submit_limit": 30, "reminder_hours": 24,
                      "auto_similarity": True, "export_days": 7}
    for bad in ({"submit_limit": 0}, {"export_days": 61}, {"reminder_hours": "x"}, {"other": 1}):
        assert world.admin.put(path, json=values | bad).status_code == 422
    assert client.get("/api/auth/options").json() == {"allow_registration": True}
    changed = values | {
        "allow_registration": False, "submit_limit": 5, "auto_similarity": False}
    assert world.admin.put(path, json=changed).json() == changed
    logs = db.scalars(select(AuditLog).where(AuditLog.action == "setting_changed")).all()
    assert sorted(log.detail["setting"] for log in logs) == [
        "allow_registration", "auto_similarity", "submit_limit"]
    assert client.get("/api/auth/options").json() == {"allow_registration": False}
    new = {"email": "new@example.com", "password": "long enough password", "full_name": "n"}
    assert client.post("/api/auth/register", json=new).status_code == 403
    work = world.assignment()
    codes = [send(world.sa, work).status_code for _ in range(6)]
    assert codes == [201] * 5 + [429]
    send(world.sb, work)
    world.owner.patch(f"/api/assignments/{work}/status", json={"status": "closed"})
    assert store.start_due_comparisons() == 0
    world.admin.put(path, json=changed | {"auto_similarity": True})
    assert store.start_due_comparisons() == 1
