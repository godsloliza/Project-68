"""worker จริงใน process แยก กับ Docker, PostgreSQL และ Redis จริง"""
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from conftest import BACKEND
from sqlalchemy import func, select, text, update
from test_assignments import World
from test_submissions import send

from app.core.redis import redis_client
from app.models import ExecutionJob, Grade, Submission, TestResult
from app.services.judging import QUEUE
from worker import images, runner
from worker.sandbox import LABEL

if images.missing():
    pytest.skip("ยังไม่มี image ของ sandbox: python -m worker.images", allow_module_level=True)

ANSWER = b"print(3 if input() == '1 2' else 'hidden-out')"
C = b"""#include <stdio.h>
int main(void) { int a, b; if (scanf("%d %d", &a, &b) == 2) puts("3"); else puts("hidden-out"); }"""
ANSWERS = {
    "python": ("a.py", ANSWER),
    "c": ("a.c", C),
    "cpp": ("a.cpp", C.replace(b"stdio.h", b"cstdio")),
    "java": ("Main.java", b"""import java.util.Scanner;
public class Main { public static void main(String[] args) {
  System.out.println(new Scanner(System.in).nextLine().equals("1 2") ? "3" : "hidden-out"); } }"""),
    "csharp": ("Program.cs",
               b'Console.WriteLine(Console.ReadLine() == "1 2" ? "3" : "hidden-out");'),
}
SLOW = b"import time; time.sleep(0.9); print(3 if input() == '1 2' else 'hidden-out')"

PROBE = "oj-test-memory"


@pytest.fixture
def world(login_as):
    return World(login_as)


@pytest.fixture
def start(tmp_path):
    """เปิด worker และรอจนประกาศตัว"""
    running = []

    def go() -> subprocess.Popen:
        log = open(tmp_path / f"worker{len(running)}.log", "wb")
        process = subprocess.Popen(
            [sys.executable, "-m", "worker"], cwd=BACKEND, stdout=log, stderr=log,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        running.append(process)
        before = len(list(redis_client.scan_iter("judge:worker:*")))
        wait(lambda: len(list(redis_client.scan_iter("judge:worker:*"))) > before, 40)
        return process

    yield go
    for process in running:
        process.kill()
        process.wait()


def wait(check, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "รอนานเกินไป"
        time.sleep(0.1)


def statuses(db) -> list[str]:
    db.rollback()
    return list(db.scalars(select(Submission.status).order_by(Submission.id)))


def containers() -> list[str]:
    done = subprocess.run(["docker", "ps", "-aq", "--filter", f"label={LABEL}"],
                          capture_output=True, text=True)
    return done.stdout.split()


def test_existing_jobs_lost_queue_and_duplicates(world, db, start):
    work = world.assignment()
    ids = [send(world.sa, work, ("a.py", ANSWER)).json()["id"] for _ in range(3)]
    redis_client.flushdb()  # คิวหายก่อน worker เปิด
    start()
    status = world.sa.get("/api/judge").json()
    assert status["online"] and "Python 3" in status["languages"][0]["version"]
    wait(lambda: statuses(db) == ["accepted"] * 3, 40)
    assert world.sa.get(f"/api/submissions/{ids[0]}").json()["score"] == 100

    job = db.scalar(select(ExecutionJob).order_by(ExecutionJob.id))
    finished = job.finished_at
    redis_client.rpush(QUEUE, *[job.id] * 5, 999999)  # เลขซ้ำและเลขที่ไม่มีอยู่
    wait(lambda: redis_client.llen(QUEUE) == 0, 20)
    time.sleep(1)
    db.rollback()
    db.refresh(job)
    assert job.finished_at == finished
    assert db.scalar(select(func.count()).select_from(TestResult)) == 6


def test_a_killed_worker_loses_no_job(world, db, start):
    work = world.assignment()
    send(world.sa, work, ("a.py", SLOW))
    first = start()
    wait(lambda: db.rollback() or db.scalar(select(ExecutionJob.status)) == "running", 30)
    first.kill()
    first.wait()
    db.execute(update(ExecutionJob).values(  # ไม่ต้องรอเวลาจองจริง 30 วินาที
        lease_until=text("least(lease_until, now() + interval '2 seconds')")))
    db.commit()
    start()
    wait(lambda: statuses(db) == ["accepted"], 30)
    db.rollback()
    assert db.scalar(select(ExecutionJob.tries)) == 2
    wait(lambda: not containers(), 25)  # container ของ worker ที่ตายปิดตัวเอง


def test_scores_by_rubric(world, login_as, db, start):
    """ผ่านด้วยวิธีอื่น เขียนไม่จบ Hello World และไฟล์ที่ไม่มีเนื้อหา ในภาษาเดียวกัน"""
    work = world.assignment(sections=[world.a])
    path = f"/api/assignments/{work}"
    reference = b"""def total(text):
    result = 0
    for part in text.split():
        result += int(part)
    return result

line = input()
if line == '1 2':
    print(total(line))
else:
    print('hidden-out')
"""
    world.owner.post(f"{path}/references", data={"language": "python"},
                     files=[("files", ("ref.py", reference))])
    rubric = {"weights": {"tests": 60, "compile": 10, "structure": 20, "quality": 10},
              "failed_cap": 30, "elements": [
                  {"kind": "function", "name": "total", "deduct": 5, "hidden": False}]}
    assert world.owner.put(f"{path}/rubric", json={"rubric": rubric}).status_code == 200
    texts = {"other_way": ANSWER, "broken": reference.replace(b"else:", b"else"),
             "hello": b"print('hello')", "comment": b"# for part in text: total(part)\n1\n",
             "complete": reference}
    sent = {}
    for name, text_ in texts.items():
        student = World.student(login_as, name.replace("_", ""), world.a)
        sent[name] = student, send(student, work, ("a.py", text_)).json()["id"]
    start()
    wait(lambda: "queued" not in statuses(db), 60)
    seen = {name: c.get(f"/api/submissions/{number}").json() for name, (c, number) in sent.items()}
    assert {name: item["score"] for name, item in seen.items()} | {"broken": 0} == {
        "other_way": 95, "complete": 100, "hello": 0, "comment": 0, "broken": 0}
    broken = seen["broken"]
    assert broken["status"] == "compile_error" and 12 < broken["score"] <= 20
    assert [part["percent"] for part in broken["breakdown"]["components"]][:2] == [0, 0]
    assert seen["complete"]["analysis"]["status"] == "done"
    # ตัวอย่างผลจากการส่งจริง ตรงกับคะแนนที่ให้ และไม่แตะคะแนนเดิม
    world.owner.post(f"{path}/rubric/preview", json=rubric)
    wait(lambda: world.owner.get(f"{path}/rubric/preview").json()["status"] == "done", 30)
    rows = world.owner.get(f"{path}/rubric/preview").json()["rows"]
    assert len(rows) == 5 and all(row["before"] == row["after"] for row in rows if row[
        "submission_id"] != sent["broken"][1])
    report = world.owner.get(f"/api/reports/assignments/{work}").json()
    assert [item["key"] for item in report["components"]] == [
        "tests", "compile", "structure", "quality"]


def test_fifty_submissions_at_once(world, login_as, db, start):
    """จำลองทั้งห้องส่งพร้อมกัน พิมพ์เวลาและหน่วยความจำด้วย pytest -s"""
    work = world.assignment(sections=[world.a], allowed_languages=list(ANSWERS), time_limit_ms=3000)
    students = [World.student(login_as, f"s{i}", world.a) for i in range(50)]
    start()
    with lowest_memory() as free:
        began = time.monotonic()
        with ThreadPoolExecutor(25) as pool:
            codes = list(pool.map(
                lambda c, language: send(c, work, ANSWERS[language], language=language).status_code,
                students, list(ANSWERS) * 10))
        sent = time.monotonic() - began
        assert codes == [201] * 50
        wait(lambda: "queued" not in statuses(db), 170)
    total = time.monotonic() - began
    print(f"\n50 submissions x 2 tests: sent in {sent:.1f}s, done in {total:.1f}s, "
          f"Docker memory peak +{free[0] - free[1]:.0f} MB")
    assert statuses(db) == ["accepted"] * 50
    assert db.scalar(select(func.count()).select_from(TestResult)) == 100
    assert db.scalar(select(func.count()).where(Grade.auto_score == 100)) == 50
    assert set(db.scalars(select(ExecutionJob.tries))) == {1}
    assert students[0].get("/api/dashboard").json()["stats"]["average_percent"] == 100
    for language, compiling, running in db.execute(text(
        "SELECT s.language, round(avg(extract(epoch FROM j.finished_at - s.submitted_at))), "
        "round(avg(r.time_ms)) FROM submissions s JOIN execution_jobs j ON j.submission_id = s.id "
        "JOIN test_results r ON r.job_id = j.id GROUP BY 1 ORDER BY 1")):
        print(f"  {language}: program {running} ms, finished after {compiling} s on average")
    advice = "SELECT status, count(*) FROM code_analysis GROUP BY 1"
    wait(lambda: (db.rollback() or db.execute(text(advice)).all()) == [("done", 50)], 240)
    print(f"all advice done after {time.monotonic() - began:.1f}s")


@contextmanager
def lowest_memory():
    """หน่วยความจำว่างของเครื่องจำลอง Docker เป็น MB [ตอนเริ่ม, ต่ำสุด]

    docker stats ช้ากว่าอายุของ container จึงอ่านถี่ ๆ จาก container เดียวที่เปิดค้างไว้
    """
    code = ("import time\nwhile True:\n"
            " print(next(l.split()[1] for l in open('/proc/meminfo') if 'MemAvail' in l),"
            " flush=True)\n time.sleep(0.05)")
    probe = subprocess.Popen(
        ["docker", "run", "--rm", "--init", "--name", PROBE, "--network", "none",
         "--entrypoint", "python3", images.image("python"), "-c", code],
        stdout=subprocess.PIPE, text=True)
    free = [int(probe.stdout.readline()) / 1024] * 2

    def read() -> None:
        for line in probe.stdout:
            free[1] = min(free[1], int(line) / 1024)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        yield free
    finally:
        subprocess.run(["docker", "rm", "--force", PROBE], capture_output=True)
        probe.wait(20)
        reader.join(5)


def test_cleanup_survives_a_container_that_has_just_gone(monkeypatch):
    """docker inspect พิมพ์บรรทัดว่างแทน container ที่หายไประหว่างสองคำสั่ง"""
    calls = []

    def docker(*args):
        calls.append(args[0])
        out = {"ps": b"gone\nold\n", "inspect": b"\nold 2020-01-01T00:00:00Z\n"}
        return subprocess.CompletedProcess(args, 0, out.get(args[0], b""), b"")

    monkeypatch.setattr(runner, "docker", docker)
    assert runner.remove_leftovers() == 1
    assert calls == ["ps", "inspect", "rm"]
