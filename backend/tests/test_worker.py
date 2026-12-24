"""worker จริงใน process แยก กับ Docker, PostgreSQL และ Redis จริง"""
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import BACKEND
from sqlalchemy import func, select, text, update
from test_assignments import World
from test_submissions import send

from app.core.redis import redis_client
from app.models import ExecutionJob, Grade, Submission, TestResult
from app.services.judging import QUEUE
from worker import images
from worker.sandbox import LABEL

if images.missing():
    pytest.skip("ยังไม่มี image ของ sandbox: python -m worker.images", allow_module_level=True)

ANSWER = b"print(3 if input() == '1 2' else 'hidden-out')"
SLOW = b"import time; time.sleep(0.9); print(3 if input() == '1 2' else 'hidden-out')"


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


def test_fifty_submissions_at_once(world, login_as, db, start):
    """จำลองทั้งห้องส่งพร้อมกัน พิมพ์เวลาและหน่วยความจำด้วย pytest -s"""
    work = world.assignment(sections=[world.a])
    students = [World.student(login_as, f"s{i}", world.a) for i in range(50)]
    start()
    peak = 0.0
    began = time.monotonic()
    with ThreadPoolExecutor(25) as pool:
        codes = list(pool.map(
            lambda c: send(c, work, ("a.py", ANSWER)).status_code, students))
    sent = time.monotonic() - began
    assert codes == [201] * 50
    while "queued" in statuses(db):
        assert time.monotonic() - began < 170
        peak = max(peak, memory_in_use())
    total = time.monotonic() - began
    print(f"\n50 submissions x 2 tests: sent in {sent:.1f}s, done in {total:.1f}s, "
          f"sandbox memory peak {peak:.0f} MB")
    assert statuses(db) == ["accepted"] * 50
    assert db.scalar(select(func.count()).select_from(TestResult)) == 100
    assert db.scalar(select(func.count()).where(Grade.auto_score == 100)) == 50
    assert set(db.scalars(select(ExecutionJob.tries))) == {1}


def memory_in_use() -> float:
    units = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "B": 0}
    done = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}"],
        capture_output=True, text=True)
    total = 0.0
    for line in done.stdout.splitlines():
        name, used = line.split(" / ")[0].split()
        if not name.startswith("oj-sandbox-"):
            continue
        unit = next(u for u in units if used.endswith(u))
        total += float(used.removesuffix(unit) or 0) * units[unit]
    return total
