"""ตารางสิทธิ์ของทุก endpoint: endpoint ใหม่ที่ยังไม่อยู่ในตารางทำให้ชุดทดสอบไม่ผ่าน"""
import re

import pytest
from fastapi.testclient import TestClient
from test_assignments import ASSIGNMENT, CASE, World, at
from test_judging import finish
from test_submissions import send

from app.core.config import settings
from app.core.guard import MAX_BODY_BYTES
from app.main import app
from app.models import (
    Avatar,
    Notification,
    ReferenceFile,
    ReportExport,
    SimilarityResult,
    SimilarityRun,
)

PUBLIC = {"GET /api/health", "POST /api/auth/login", "POST /api/auth/logout"}

ADMIN = "admin"
OWNER = "admin owner"  # ผู้รับผิดชอบวิชา สอนกลุ่ม A
STAFF = "admin owner other"  # other สอนกลุ่ม B ของวิชาเดียวกัน
TEACHERS = "admin owner other outsider"  # outsider ไม่ได้สอนวิชานี้
STUDENTS = "sa sb"  # sa อยู่กลุ่ม A และเป็นเจ้าของการส่ง ส่วน sb อยู่กลุ่ม B
CLASS = f"{STAFF} {STUDENTS}"
EVERYONE = f"{TEACHERS} {STUDENTS}"

USER = {"email": "x@example.com", "full_name": "x"}
SECTION = {"name": "A", "term": "1/2569"}
CODE = {"files": [("files", ("main.py", b"print(1)"))], "data": {"language": "python"}}
CSV = {"files": {"file": ("a.csv", b"email,full_name\n")}}

# ผู้ที่ต้องเข้าได้ และเนื้อคำขอที่ถูกต้อง เพื่อให้แน่ใจว่าถูกปฏิเสธเพราะสิทธิ์
TABLE: dict[str, tuple[str, dict]] = {
    "GET /api/auth/me": (EVERYONE, {}),
    "PATCH /api/auth/me": (EVERYONE, {}),
    "POST /api/auth/password": (EVERYONE, {}),
    "PUT /api/auth/me/avatar": (EVERYONE, {"content": b"x"}),
    "DELETE /api/auth/me/avatar": (EVERYONE, {}),
    "GET /api/users/{user_id}/avatar": ("admin owner sa", {}),
    "DELETE /api/users/{user_id}/avatar": (ADMIN, {}),
    "GET /api/students": (TEACHERS, {}),
    "GET /api/students/{student_id}": (OWNER, {}),
    "GET /api/users": (ADMIN, {}),
    "POST /api/users": (ADMIN, {"json": USER | {"role": "admin"}}),
    "GET /api/users/import/template": (ADMIN, {}),
    "POST /api/users/import/preview": (ADMIN, CSV),
    "POST /api/users/import": (ADMIN, CSV),
    "PATCH /api/users/{user_id}": (ADMIN, {"json": USER}),
    "PATCH /api/users/{user_id}/role": (ADMIN, {"json": {"role": "admin"}}),
    "PATCH /api/users/{user_id}/status": (ADMIN, {"json": {"is_active": False}}),
    "POST /api/users/{user_id}/temporary-password": (ADMIN, {}),
    "DELETE /api/users/{user_id}": (ADMIN, {}),
    "POST /api/courses": (TEACHERS, {"json": {"code": "X", "name": "X"}}),
    "GET /api/courses": (EVERYONE, {}),
    "GET /api/courses/{course_id}": (CLASS, {}),
    "PATCH /api/courses/{course_id}": (OWNER, {"json": {"code": "X", "name": "X"}}),
    "PATCH /api/courses/{course_id}/status": (OWNER, {"json": {"is_closed": True}}),
    "GET /api/courses/{course_id}/sections": (CLASS, {}),
    "POST /api/courses/{course_id}/sections": (OWNER, {"json": SECTION | {"name": "Z"}}),
    "POST /api/courses/{course_id}/assignments": (OWNER, {"json": ASSIGNMENT}),
    "GET /api/sections": (EVERYONE, {}),
    "POST /api/sections/join": (STUDENTS, {"json": {"join_code": "ABCDEFGHJK"}}),
    "GET /api/sections/{section_id}": ("admin owner sa", {}),
    "PATCH /api/sections/{section_id}": (OWNER, {"json": SECTION}),
    "PATCH /api/sections/{section_id}/status": (OWNER, {"json": {"is_closed": True}}),
    "POST /api/sections/{section_id}/join-code": (OWNER, {}),
    "DELETE /api/sections/{section_id}/join-code": (OWNER, {}),
    "GET /api/sections/{section_id}/students": (OWNER, {}),
    "POST /api/sections/{section_id}/students": (OWNER, {"json": {"student": "sb@example.com"}}),
    "DELETE /api/sections/{section_id}/students/{student_id}": (OWNER, {}),
    "GET /api/assignments": (EVERYONE, {}),
    "GET /api/assignments/counts": (EVERYONE, {}),
    "GET /api/assignments/{assignment_id}": (CLASS, {}),
    "PUT /api/assignments/{assignment_id}": (OWNER, {"json": ASSIGNMENT}),
    "PATCH /api/assignments/{assignment_id}/status": (OWNER, {"json": {"status": "closed"}}),
    "DELETE /api/assignments/{assignment_id}": (OWNER, {}),
    "GET /api/assignments/{assignment_id}/schedules": (STAFF, {}),
    "PUT /api/assignments/{assignment_id}/schedules/{section_id}": (
        OWNER, {"json": {"opens_at": at(hours=-1)}}),
    "DELETE /api/assignments/{assignment_id}/schedules/{section_id}": (OWNER, {}),
    "GET /api/assignments/{assignment_id}/test-cases": (CLASS, {}),
    "POST /api/assignments/{assignment_id}/test-cases": (OWNER, {"json": CASE}),
    "PUT /api/assignments/{assignment_id}/test-cases/order": (OWNER, {"json": {"ids": [1, 2]}}),
    "PUT /api/test-cases/{case_id}": (OWNER, {"json": CASE}),
    "DELETE /api/test-cases/{case_id}": (OWNER, {}),
    "GET /api/assignments/{assignment_id}/roster": (STAFF, {}),
    "POST /api/assignments/{assignment_id}/submissions": (STUDENTS, CODE),
    "GET /api/submissions": (EVERYONE, {}),
    "GET /api/submissions/{submission_id}": ("admin owner sa", {}),
    "GET /api/submissions/{submission_id}/download": ("admin owner sa", {}),
    "GET /api/submissions/{submission_id}/files/{file_id}": ("admin owner sa", {}),
    "GET /api/submissions/{submission_id}/files/{file_id}/download": ("admin owner sa", {}),
    "GET /api/judge": (EVERYONE, {}),
    "POST /api/submissions/{submission_id}/recheck": (OWNER, {}),
    "PUT /api/submissions/{submission_id}/grade": (OWNER, {"json": {"score": 1, "reason": "x"}}),
    "GET /api/assignments/{assignment_id}/judging": (STAFF, {}),
    "POST /api/assignments/{assignment_id}/recheck": (STAFF, {}),
    "POST /api/assignments/{assignment_id}/trial": (OWNER, CODE),
    "GET /api/assignments/{assignment_id}/trial": (OWNER, {}),
    "GET /api/assignments/{assignment_id}/rubric": (STAFF, {}),
    "PUT /api/assignments/{assignment_id}/rubric": (OWNER, {"json": {"rubric": None}}),
    "POST /api/assignments/{assignment_id}/rubric/examples": (
        OWNER, {"json": {}}),
    "POST /api/assignments/{assignment_id}/rubric/preview": (OWNER, {"json": {}}),
    "GET /api/assignments/{assignment_id}/rubric/preview": (OWNER, {}),
    "POST /api/assignments/{assignment_id}/references": (OWNER, CODE),
    "GET /api/assignments/{assignment_id}/references/{reference_id}": (STAFF, {}),
    "DELETE /api/assignments/{assignment_id}/references/{language}/{solution}": (OWNER, {}),
    "GET /api/assignments/{assignment_id}/similarity": (STAFF, {}),
    "POST /api/assignments/{assignment_id}/similarity": (STAFF, {"json": {"language": "python"}}),
    "POST /api/assignments/{assignment_id}/base-code": (OWNER, CODE),
    "DELETE /api/assignments/{assignment_id}/base-code/{language}": (OWNER, {}),
    "GET /api/ai-checks": (TEACHERS, {}),
    "GET /api/ai-checks/summary": (TEACHERS, {}),
    "POST /api/ai-checks": (TEACHERS, {}),
    "POST /api/assignments/{assignment_id}/ai-checks": (STAFF, {}),
    "GET /api/submissions/{submission_id}/ai-check": (OWNER, {}),
    "POST /api/submissions/{submission_id}/ai-check": (OWNER, {}),
    "PUT /api/submissions/{submission_id}/ai-check/review": (
        OWNER, {"json": {"review": "cleared"}}),
    "GET /api/similarity/summary": (TEACHERS, {}),
    "GET /api/similarity/pairs": (TEACHERS, {}),
    "GET /api/similarity/runs/{run_id}": (STAFF, {}),
    "GET /api/similarity/runs/{run_id}/pairs": (STAFF, {}),
    "GET /api/similarity/pairs/{pair_id}": (OWNER, {}),
    "PUT /api/similarity/pairs/{pair_id}/review": (OWNER, {"json": {"review": "cleared"}}),
    "GET /api/dashboard": (EVERYONE, {}),
    "GET /api/audit-logs": (ADMIN, {}),
    "GET /api/reports/assignments/{assignment_id}": (STAFF, {}),
    "GET /api/reports/assignments/{assignment_id}/rows": (STAFF, {}),
    "GET /api/reports/mine": (STUDENTS, {}),
    "GET /api/reports/exports": (EVERYONE, {}),
    "POST /api/reports/exports": (STAFF, {}),  # เนื้อคำขอมีเลขงาน ใส่ในการทดสอบ
    "GET /api/reports/exports/{export_id}/download": ("owner", {}),
    "GET /api/notifications": (EVERYONE, {}),
    "POST /api/notifications/read": (EVERYONE, {}),
    "POST /api/notifications/{notification_id}/read": ("sa", {}),
    "GET /api/settings": (ADMIN, {}),
    "PUT /api/settings": (ADMIN, {"json": {"submit_limit": 5}}),
}


def endpoints() -> set[str]:
    return {f"{method.upper()} {path}" for path, item in app.openapi()["paths"].items()
            for method in item}


def test_every_endpoint_is_in_the_table():
    assert endpoints() == PUBLIC | set(TABLE)


@pytest.fixture
def ids(login_as, db):
    w = World(login_as)
    s2 = w.student(login_as, "s2", w.a)
    work = w.assignment()
    mine = send(w.sa, work).json()
    finish(("accepted", "accepted"))
    second = send(s2, work).json()
    run = SimilarityRun(assignment_id=work, language="python", status="done", tool_version="t",
                        finished_at=at())
    export = ReportExport(user_id=w.owner.user["id"], assignment_id=work, format="xlsx",
                          section_ids=[w.a["id"]], status="done", storage_name="a" * 32, size=2,
                          expires_at=at(days=1))
    (settings.storage_dir / ("a" * 32)).write_bytes(b"PK")
    db.add_all([run, export])
    for name in ("c" * 32, "b" * 32):
        (settings.storage_dir / name).write_bytes(b"x")
    reference = ReferenceFile(assignment_id=work, language="python", solution=1, path="a.py",
                              storage_name="c" * 32, size=1, sha256="0" * 64)
    db.add_all([reference, Avatar(user_id=w.sa.user["id"], storage_name="b" * 32, size=1,
                                  sha256="0" * 64)])
    db.flush()
    pair = SimilarityResult(run_id=run.id, first_id=mine["id"], second_id=second["id"],
                            average=90, maximum=90)
    db.add(pair)
    db.commit()
    notice = db.query(Notification).filter_by(user_id=w.sa.user["id"]).first()
    w.ids = {
        "user_id": w.sa.user["id"], "student_id": w.sa.user["id"], "course_id": w.course,
        "section_id": w.a["id"], "assignment_id": work, "submission_id": mine["id"],
        "file_id": w.sa.get(f"/api/submissions/{mine['id']}").json()["files"][0]["id"],
        "run_id": run.id, "pair_id": pair.id,
        "export_id": export.id, "notification_id": notice.id, "language": "python",
        "reference_id": reference.id, "solution": 1,
        "case_id": w.owner.get(f"/api/assignments/{work}/test-cases").json()[0]["id"],
    }
    return w


def ask(client, endpoint: str, ids: dict, **options):
    method, path = endpoint.split(" ")
    url = re.sub(r"{(\w+)}", lambda found: str(ids[found[1]]), path)
    body = dict(TABLE[endpoint][1]) if endpoint in TABLE else {}
    if endpoint == "POST /api/reports/exports":
        body = {"json": {"format": "xlsx", "assignment_id": ids["assignment_id"]}}
    return client.request(method, url, **body, **options)


def test_who_may_do_what(ids):
    wrong = []
    for endpoint, (allowed, _) in TABLE.items():
        for name in EVERYONE.split():
            may = name in allowed.split()
            if may and not endpoint.startswith("GET "):
                continue  # การทำสำเร็จมีชุดทดสอบของแต่ละเรื่อง ที่นี่ต้องไม่เปลี่ยนข้อมูล
            status = ask(getattr(ids, name), endpoint, ids.ids).status_code
            if (status not in (200, 404) if may else status not in (403, 404)) or (
                    may and status == 404 and not endpoint.endswith("/trial")):
                wrong.append(f"{endpoint} {name}: {status}")
    assert not wrong, "\n".join(wrong)


def test_students_see_only_their_own_section_and_no_join_code(ids):
    for path in (f"/api/courses/{ids.course}/sections", "/api/sections", "/api/dashboard"):
        seen = ids.sa.get(path)
        assert ids.a["join_code"] not in seen.text and ids.b["join_code"] not in seen.text
        assert "sb@example.com" not in seen.text
    assert [item["name"] for item in ids.sa.get(
        f"/api/courses/{ids.course}/sections").json()["items"]] == ["A"]


def test_nothing_without_a_session_or_from_another_site(ids):
    with TestClient(app, headers={"Origin": "http://testserver"}) as visitor:
        for endpoint in TABLE:
            assert ask(visitor, endpoint, ids.ids).status_code == 401, endpoint
    for endpoint in endpoints():
        if not endpoint.startswith("GET "):
            for origin in ("https://evil.example", "null", ""):
                seen = ask(ids.admin, endpoint, ids.ids, headers={"Origin": origin})
                assert seen.status_code == 403, endpoint


def test_ids_that_do_not_exist_or_do_not_fit(ids):
    """เลขที่ไม่มีหรือใหญ่เกินต้องไม่ทำให้ระบบล้ม"""
    for number in (0, 999_999, 2**31, 2**63, -1):
        missing = dict.fromkeys(ids.ids, number) | {"language": "python"}
        for endpoint in TABLE:
            if "{" in endpoint and "{user_id}" not in endpoint:
                status = ask(ids.admin, endpoint, missing).status_code
                assert status in (403, 404, 409, 422), f"{endpoint} {number}: {status}"


def test_every_answer_carries_the_security_headers(ids, client):
    for seen in (client.get("/api/health"), client.get("/api/users"), client.get("/api/nope"),
                 client.post("/api/auth/login", headers={"Origin": "https://evil.example"}),
                 ids.sa.get(f"/api/submissions/{ids.ids['submission_id']}/download")):
        assert seen.headers["x-content-type-options"] == "nosniff"
        assert seen.headers["x-frame-options"] == "DENY"
        assert "default-src 'none'" in seen.headers["content-security-policy"]
        assert "no-store" in seen.headers["cache-control"]


def test_huge_requests_are_refused(client):
    url, big = "/api/auth/login", b"x" * (MAX_BODY_BYTES + 1)
    json = {"Content-Type": "application/json"}
    assert client.post(url, content=big, headers=json).status_code == 413
    chunks = (big[start:start + 65536] for start in range(0, len(big), 65536))
    assert client.post(url, content=chunks, headers=json).status_code in (400, 413)


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/api/openapi.json"])
def test_api_documentation_is_not_public(client, path):
    assert client.get(path).status_code == 404
