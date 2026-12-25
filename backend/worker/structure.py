"""โครงสร้างของโค้ดสำหรับให้คะแนน อ่านใน sandbox เดียวกับการเทียบความคล้าย ไม่รันโค้ด"""
import json
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.services.uploads import SOURCES
from worker.images import image
from worker.sandbox import MB, Sandbox, pack
from worker.similarity import MAX_SOURCE_BYTES, Files, _sources

SECONDS = 40.0
MEMORY_MB = 512
MIN_NODES = 5  # เล็กกว่าที่ใช้เทียบความคล้าย เพราะต้องเห็นคำสั่งสั้น ๆ ของโค้ดที่เขียนไม่จบ

log = logging.getLogger("worker")


@dataclass
class Structure:
    size: int
    reference: float | None  # ร้อยละที่ตรงกับเฉลยที่ใกล้ที่สุด ว่างเมื่อไม่มีเฉลย
    elements: list[bool]
    unused: list[str]


def check(
    language: str, programs: dict[int, Files], base: Files, references: list[Files],
    elements: list[dict], *, labels: tuple[str, ...] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> dict[int, Structure]:
    """คืนเฉพาะรายการที่อ่านได้ ว่างทั้งหมดเมื่อเครื่องมือทำงานไม่สำเร็จ"""
    folders: dict[str, int] = {}
    packed: Files = {"elements.json": json.dumps(elements).encode()}
    for key, files in programs.items():
        own = _sources(language, files)
        if own and sum(map(len, own.values())) <= MAX_SOURCE_BYTES:
            folder = uuid.uuid4().hex
            folders[folder] = key
            _add(packed, f"new/{folder}", own)
    if not folders:
        return {}
    _add(packed, "base", _sources(language, base))
    for number, files in enumerate(references, 1):
        _add(packed, f"ref/{number}", _sources(language, files))
    box = Sandbox(
        image("ast"), ["python", "/opt/oj/structure.py", language, str(MIN_NODES)], pack(packed),
        seconds=SECONDS, memory_mb=MEMORY_MB, result="/work/result.json", result_limit=16 * MB,
        labels=labels)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.timed_out or ran.out_of_memory or ran.output_exceeded or ran.exit_code or not ran.stdout:
        log.warning("ตรวจโครงสร้างไม่สำเร็จ: %s", ran.stderr.decode(errors="replace")[-300:])
        return {}
    return {folders[name]: Structure(**item)
            for name, item in json.loads(ran.stdout)["programs"].items()}


def _add(packed: Files, folder: str, files: Files) -> None:
    for number, content in enumerate(files.values(), 1):
        packed[f"{folder}/{number}"] = content


__all__ = ["MIN_NODES", "SOURCES", "Structure", "check"]
