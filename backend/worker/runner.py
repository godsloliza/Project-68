"""หยิบงานจากคิว ตรวจพร้อมกันหลายงาน และต่อเวลาจองระหว่างตรวจ"""
import json
import logging
import os
import socket
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.core.redis import redis_client
from app.services.judging import QUEUE, WORKER_KEY
from worker import images, quality, store
from worker.judge import judge
from worker.sandbox import LABEL, Cancelled, SandboxError, docker

HEARTBEAT = 5.0
PRESENCE_SECONDS = 20
SWEEP = 60.0
# container ที่ใช้งานจริงอยู่ได้ไม่นานเท่านี้ ที่เกินคือของ worker ที่ปิดไปกลางคัน
CONTAINER_MAX_AGE = timedelta(minutes=5)

log = logging.getLogger("worker")


class Worker:
    def __init__(self, concurrency: int):
        self.name = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.concurrency = concurrency
        self.stopping = threading.Event()
        self.docker_ok = threading.Event()
        self.docker_ok.set()
        self.lock = threading.Lock()
        self.active: dict[int, tuple[store.Claimed, threading.Event]] = {}
        self.versions: dict[str, str] = {}

    def stop(self) -> None:
        self.stopping.set()

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                            datefmt="%H:%M:%S")
        with SessionLocal() as db:
            db.execute(select(1))
        redis_client.ping()
        self.versions = images.versions()
        remove_leftovers()
        self._announce()
        log.info("ตัวตรวจพร้อมแล้ว ตรวจพร้อมกัน %s งาน กด Ctrl+C เพื่อหยุด", self.concurrency)
        keeper = threading.Thread(target=self._keep, daemon=True)
        keeper.start()
        slots = [threading.Thread(target=self._slot, daemon=True)
                 for _ in range(self.concurrency)]
        slots.append(threading.Thread(target=self._analyse_loop, daemon=True))
        for slot in slots:
            slot.start()
        while not self.stopping.wait(0.5):  # ตื่นเป็นระยะเพื่อให้ Windows ส่ง Ctrl+C มาถึง
            pass
        log.info("กำลังหยุด งานที่ค้างจะกลับเข้าคิว")
        for slot in slots:
            slot.join(40)
        try:
            redis_client.delete(WORKER_KEY + self.name)
        except RedisError:
            pass
        log.info("หยุดแล้ว")

    # ---------- เบื้องหลัง ----------

    def _keep(self) -> None:
        swept = time.monotonic()
        while not self.stopping.wait(HEARTBEAT) or self.active:
            try:
                self._heartbeat()
                self._announce()
                if not self.docker_ok.is_set() and images.docker_ready():
                    log.info("Docker กลับมาแล้ว ตรวจต่อ")
                    self.docker_ok.set()
                if time.monotonic() - swept > SWEEP:
                    swept = time.monotonic()
                    remove_leftovers()
            except (SQLAlchemyError, RedisError, SandboxError) as error:
                log.warning("งานเบื้องหลังมีปัญหา: %s", type(error).__name__)
            if self.stopping.is_set():
                time.sleep(0.5)

    def _heartbeat(self) -> None:
        with self.lock:
            active = dict(self.active)
        if not active:
            return
        kept = store.renew({job_id: claimed.token for job_id, (claimed, _) in active.items()})
        for job_id, (_, lost) in active.items():
            if job_id not in kept:
                lost.set()

    def _announce(self) -> None:
        value = json.dumps({"versions": self.versions, "ready": self.docker_ok.is_set()})
        redis_client.set(WORKER_KEY + self.name, value, ex=PRESENCE_SECONDS)

    # ---------- ตรวจ ----------

    def _slot(self) -> None:
        while not self.stopping.is_set():
            if not self.docker_ok.wait(1):
                continue
            try:
                job = self._next_job()
                if job:
                    self._judge(job)
            except SQLAlchemyError as error:
                log.warning("ฐานข้อมูลมีปัญหา จะลองใหม่: %s", type(error).__name__)
                self.stopping.wait(3)
            except Exception:
                log.exception("เกิดข้อผิดพลาดที่ไม่คาดคิด")
                self.stopping.wait(3)

    def _next_job(self) -> store.Claimed | None:
        try:
            item = redis_client.blpop([QUEUE], timeout=1)
        except RedisError:
            item = None
            self.stopping.wait(1)
        if self.stopping.is_set():
            return None  # เลขที่หยิบออกมาไม่หาย เพราะงานยังเป็น queued ในฐานข้อมูล
        if item:
            return store.claim(int(item[1]))
        return store.claim()

    def _judge(self, job: store.Claimed) -> None:
        lost = threading.Event()
        with self.lock:
            self.active[job.id] = (job, lost)
        started = time.monotonic()
        try:
            result = judge(
                job.language, job.read_files(), job.cases, time_limit=job.time_limit,
                memory_mb=job.memory_mb, labels=(f"online-judge.worker={self.name}",),
                progress=lambda done: store.progress(job, done),
                cancelled=lambda: lost.is_set() or self.stopping.is_set(),
            )
            saved = store.finish(job, result)
            log.info("งาน %s: %s (%.1f วินาที)%s", job.id, result.verdict,
                     time.monotonic() - started, "" if saved else " ไม่บันทึก มีผลใหม่กว่า")
        except Cancelled:
            store.release(job, count=False)
        except SQLAlchemyError:
            raise  # ครบเวลาจองแล้วงานจะถูกหยิบใหม่เอง
        except Exception as error:
            if not images.docker_ready():
                self.docker_ok.clear()
                log.warning("Docker ไม่ตอบสนอง หยุดรับงานจนกว่าจะกลับมา")
                store.release(job, count=False)
            else:
                log.warning("งาน %s ขัดข้อง: %s: %s", job.id, type(error).__name__, error)
                store.release(job, count=True)
        finally:
            with self.lock:
                self.active.pop(job.id, None)

    # ---------- คุณภาพโค้ด ----------

    def _analyse_loop(self) -> None:
        """ทำทีละงาน และเฉพาะตอนที่มีช่องตรวจว่าง คะแนนจึงไม่ต้องรอ"""
        while not self.stopping.wait(1):
            try:
                while (self.docker_ok.is_set() and len(self.active) < self.concurrency
                       and not self.stopping.is_set() and (item := store.claim_analysis())):
                    self._analyse(item)
            except SQLAlchemyError as error:
                log.warning("ฐานข้อมูลมีปัญหา จะลองใหม่: %s", type(error).__name__)
            except Exception:
                log.exception("วิเคราะห์คุณภาพโค้ดไม่สำเร็จ")

    def _analyse(self, item: store.Analysis) -> None:
        tool = quality.TOOLS[item.language]
        try:
            version, issues = quality.analyse(
                item.language, item.read_files(), labels=(f"online-judge.worker={self.name}",),
                cancelled=self.stopping.is_set)
        except quality.AnalysisError as error:
            log.warning("คุณภาพโค้ด %s: %s ทำงานไม่สำเร็จ: %s", item.id, tool, error)
            store.finish_analysis(item, status="failed", tool=tool)
        except (Cancelled, SandboxError, OSError) as error:
            # ไม่ใช่ปัญหาของโค้ดชุดนี้ จำนวนครั้งที่ลองมีเพดาน
            log.warning("คุณภาพโค้ด %s จะลองใหม่: %s", item.id, type(error).__name__)
            store.finish_analysis(item, status="queued")
            self.stopping.wait(2)
        else:
            store.finish_analysis(
                item, status="done", tool=tool, version=version, issues=issues)


def remove_leftovers(max_age: timedelta = CONTAINER_MAX_AGE) -> int:
    """ลบเฉพาะ container ที่ติดป้ายของโปรเจกต์นี้และเก่าเกินกว่าจะยังใช้งานอยู่"""
    listed = docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={LABEL}")
    names = listed.stdout.decode().split()
    if listed.returncode or not names:
        return 0
    # container อาจหายไประหว่างสองคำสั่ง จึงไม่สนใจ exit code
    shown = docker("inspect", "--format", "{{.Id}} {{.Created}}", *names)
    old = []
    for line in shown.stdout.decode().splitlines():
        name, created = line.split()
        age = datetime.now(UTC) - datetime.fromisoformat(created)
        if age > max_age:
            old.append(name)
    if old:
        docker("rm", "--force", *old)
        log.info("ลบ container ที่ค้างอยู่ %s รายการ", len(old))
    return len(old)
