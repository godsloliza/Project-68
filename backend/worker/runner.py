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
from worker import ai_check, images, quality, reports, similarity, store, structure
from worker.assess import Assessment, assess, needs_structure
from worker.judge import Result, judge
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
        self.comparing: tuple[store.Comparison, threading.Event] | None = None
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
        slots.append(threading.Thread(target=self._compare_loop, daemon=True))
        slots.append(threading.Thread(target=self._export_loop, daemon=True))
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
        while not self.stopping.wait(HEARTBEAT) or self.active or self.comparing:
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
            comparing = self.comparing
        if comparing and not store.renew_comparison(comparing[0]):
            comparing[1].set()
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
            files = job.read_files()
            result = judge(
                job.language, files, job.cases, time_limit=job.time_limit,
                memory_mb=job.memory_mb, labels=(f"online-judge.worker={self.name}",),
                progress=lambda done: store.progress(job, done),
                cancelled=lambda: lost.is_set() or self.stopping.is_set(),
            )
            assessment = self._assess(job, files, result, lost) if job.rubric else None
            saved = store.finish(job, result, assessment)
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

    def _assess(
        self, job: store.Claimed, files: dict[str, bytes], result: Result, lost: threading.Event
    ) -> Assessment:
        base, references = job.read_given()
        return assess(
            job.rubric, job.language, files, compiled=result.verdict != "compile_error",
            results=[(item.case.weight, item.verdict == "accepted") for item in result.cases],
            base=base, references=references, known_issues=job.known_issues,
            labels=(f"online-judge.worker={self.name}",),
            cancelled=lambda: lost.is_set() or self.stopping.is_set())

    # ---------- ตัวอย่างผลของเกณฑ์ ----------

    def _preview(self, item: store.PreviewJob) -> None:
        found: dict[int, structure.Structure] = {}
        try:
            if needs_structure(item.rubric):
                for language, given in item.given.items():
                    base, references = store.read_all(*given)
                    programs = {key: store.read_all(files, [])[0]
                                for key, (name, _, files, _) in item.submissions.items()
                                if name == language}
                    found |= structure.check(
                        language, programs, base, references, item.rubric["elements"],
                        labels=(f"online-judge.worker={self.name}",),
                        cancelled=self.stopping.is_set)
            store.finish_preview(item, found)
        except Cancelled:
            store.requeue_preview(item, count=False)
        except (SandboxError, OSError) as error:
            log.warning("ตัวอย่างผลของเกณฑ์ %s จะลองใหม่: %s", item.id, type(error).__name__)
            store.requeue_preview(item, count=True)
            self.stopping.wait(2)

    # ---------- คุณภาพโค้ด ----------

    def _analyse_loop(self) -> None:
        """ทำทีละงาน และเฉพาะตอนที่มีช่องตรวจว่าง คะแนนจึงไม่ต้องรอ"""
        while not self.stopping.wait(1):
            try:
                while (self.docker_ok.is_set() and len(self.active) < self.concurrency
                       and not self.stopping.is_set()):
                    if preview := store.claim_preview():  # ผู้สอนรอดูอยู่ จึงมาก่อน
                        self._preview(preview)
                    elif item := store.claim_analysis():
                        self._analyse(item)
                    elif check := store.claim_ai_check():
                        self._check_ai(check)
                    else:
                        break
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

    def _check_ai(self, item: store.AiJob) -> None:
        try:
            found = ai_check.analyse(
                item.language, *item.read(), labels=(f"online-judge.worker={self.name}",),
                cancelled=self.stopping.is_set)
        except (Cancelled, SandboxError, OSError) as error:
            # จำนวนครั้งที่ลองมีเพดาน
            log.warning("โอกาสที่ใช้ AI %s จะลองใหม่: %s", item.id, type(error).__name__)
            store.finish_ai_check(item, status="queued")
            self.stopping.wait(2)
        else:
            store.finish_ai_check(item, status="done", **found.values())

    # ---------- ความคล้าย ----------

    def _compare_loop(self) -> None:
        """ทำทีละชุด เริ่มเฉพาะตอนที่มีช่องตรวจว่าง และตรวจว่ามีงานที่เพิ่งปิดรับหรือไม่"""
        checked = -SWEEP
        while not self.stopping.wait(1):
            try:
                if time.monotonic() - checked > SWEEP:
                    checked = time.monotonic()
                    if count := store.start_due_comparisons():
                        log.info("เริ่มวิเคราะห์ความคล้ายของงานที่ปิดรับแล้ว %s ชุด", count)
                if (self.docker_ok.is_set() and len(self.active) < self.concurrency
                        and (item := store.claim_comparison())):
                    self._compare(item)
            except SQLAlchemyError as error:
                log.warning("ฐานข้อมูลมีปัญหา จะลองใหม่: %s", type(error).__name__)
            except Exception:
                log.exception("วิเคราะห์ความคล้ายไม่สำเร็จ")

    def _compare(self, item: store.Comparison) -> None:
        lost = threading.Event()
        with self.lock:
            self.comparing = (item, lost)
        started = time.monotonic()
        try:
            programs, base = item.read()
            outcome = similarity.analyse(
                item.language, programs, base, labels=(f"online-judge.worker={self.name}",),
                cancelled=lambda: lost.is_set() or self.stopping.is_set())
            saved = store.finish_comparison(item, outcome, similarity.MIN_TOKENS[item.language])
            log.info("ความคล้าย %s: %s ชุด %s คู่ (%.1f วินาที)%s", item.id, len(programs),
                     len(outcome.pairs), time.monotonic() - started, "" if saved else " ไม่บันทึก")
        except similarity.SimilarityError as error:
            log.warning("ความคล้าย %s ไม่สำเร็จ: %s", item.id, error.code)
            store.end_comparison(item, "failed", error.code)
        except Cancelled:
            store.release_comparison(item)
        except SQLAlchemyError:
            raise  # ครบเวลาจองแล้วจะถูกหยิบใหม่เอง
        except Exception as error:
            # จำนวนครั้งที่ลองมีเพดาน
            log.warning("ความคล้าย %s จะลองใหม่: %s: %s", item.id, type(error).__name__, error)
            store.end_comparison(item, "queued")
            self.stopping.wait(2)
        finally:
            with self.lock:
                self.comparing = None


    # ---------- ไฟล์รายงาน ----------

    def _export_loop(self) -> None:
        """ทำทีละไฟล์ เฉพาะตอนที่มีช่องตรวจว่าง"""
        checked = -SWEEP
        while not self.stopping.wait(1):
            try:
                if time.monotonic() - checked > SWEEP:
                    checked = time.monotonic()
                    store.expire_exports()
                if (self.docker_ok.is_set() and len(self.active) < self.concurrency
                        and (item := store.claim_export())):
                    self._export(*item)
            except SQLAlchemyError as error:
                log.warning("ฐานข้อมูลมีปัญหา จะลองใหม่: %s", type(error).__name__)
            except Exception:
                log.exception("สร้างไฟล์รายงานไม่สำเร็จ")

    def _export(self, item: store.Export, content: reports.Content) -> None:
        try:
            data = reports.render(content, item.format,
                                  labels=(f"online-judge.worker={self.name}",),
                                  cancelled=self.stopping.is_set)
        except Cancelled:
            store.requeue_export(item, count=False)
        except Exception as error:
            # จำนวนครั้งที่ลองมีเพดาน
            log.warning("รายงาน %s จะลองใหม่: %s: %s", item.id, type(error).__name__, error)
            store.requeue_export(item, count=True)
            self.stopping.wait(2)
        else:
            store.finish_export(item, data)
            log.info("รายงาน %s: %s %s ไบต์", item.id, item.format, len(data))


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
        if not line.strip():  # บรรทัดว่างแทน container ที่หายไปแล้ว
            continue
        name, created = line.split()
        age = datetime.now(UTC) - datetime.fromisoformat(created)
        if age > max_age:
            old.append(name)
    if old:
        docker("rm", "--force", *old)
        log.info("ลบ container ที่ค้างอยู่ %s รายการ", len(old))
    return len(old)
