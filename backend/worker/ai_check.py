"""ค่าประมาณว่าโค้ดคล้ายที่ AI เขียนแค่ไหน อ่านลักษณะการเขียนใน sandbox แล้วคำนวณในเครื่องนี้

ตัวประเมินเป็นสมการถ่วงน้ำหนัก เก็บเป็นตัวเลขใน ai_model.json ไม่มีการส่งโค้ดออกไปที่อื่น
ภาษาหรือความยาวที่วัดแล้วยังไม่ดีพอ จะตอบว่าประเมินไม่ได้แทนการให้ตัวเลข
รุ่นนี้ยังไม่มีภาษาใดผ่านเกณฑ์ จึงไม่มีไฟล์ ai_model.json ดู docs/ai-likelihood.md
"""
import json
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from worker.images import image
from worker.sandbox import MB, Sandbox, SandboxError, pack
from worker.similarity import MAX_SOURCE_BYTES, Files, _sources

SECONDS = 30.0
MEMORY_MB = 512
LEAST_TOKENS = 50  # สั้นกว่านี้สัดส่วนต่าง ๆ แกว่งเกินกว่าจะบอกลักษณะการเขียน
MAX_BROKEN = 0.05  # ส่วนที่อ่านเป็นโค้ดไม่ได้มากกว่านี้ ลักษณะที่วัดได้เชื่อไม่ได้
REASONS = 4
MODEL = Path(__file__).with_name("ai_model.json")


@dataclass
class Estimate:
    outcome: str  # ok / short / language / unparsable
    model_version: str = ""
    percent: float | None = None
    level: str | None = None
    reasons: list[dict[str, Any]] = field(default_factory=list)
    traces: list[dict[str, Any]] = field(default_factory=list)
    features: dict[str, float] | None = None

    def values(self) -> dict[str, Any]:
        return asdict(self)


@cache
def model() -> dict[str, Any]:
    if not MODEL.is_file():
        return {"version": "", "languages": {}}
    return json.loads(MODEL.read_text(encoding="utf-8"))


def score(language: str, measured: dict[str, Any], used: dict[str, Any]) -> Estimate:
    """used คือเนื้อหาของ ai_model.json"""
    known = used["languages"].get(language)
    features = measured["features"]
    found = Estimate("ok", used["version"], traces=measured["traces"], features=features)
    if measured["tokens"] < LEAST_TOKENS:
        found.outcome, found.features = "short", None
    elif measured["broken"] > MAX_BROKEN:
        found.outcome, found.features = "unparsable", None
    elif known is None:
        found.outcome = "language"
    elif measured["tokens"] < known["least_tokens"]:
        found.outcome = "short"
    if found.outcome != "ok":
        return found
    parts = []
    for name, item in known["features"].items():
        away = max(-4.0, min(4.0, (features[name] - item["mean"]) / item["spread"]))
        parts.append((away * item["weight"], name))
    total = known["bias"] + sum(part for part, _ in parts)
    found.percent = round(100 / (1 + math.exp(-max(-30.0, min(30.0, total)))), 2)
    found.level = ("high" if found.percent >= known["high"]
                   else "some" if found.percent >= known["some"] else "low")
    # ทั้งสองทิศทาง ผู้สอนจึงเห็นสิ่งที่ค้านด้วย
    strongest = sorted(parts, key=lambda part: -abs(part[0]))[:REASONS]
    found.reasons = [
        {"name": name, "value": features[name], "usual": known["features"][name]["human"],
         "toward": "ai" if part > 0 else "human"} for part, name in strongest]
    return found


def analyse(
    language: str, files: Files, base: Files, *, labels: tuple[str, ...] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> Estimate:
    own = _sources(language, files)
    version = model()["version"]
    if not own:
        return Estimate("short", version)
    if sum(map(len, own.values())) > MAX_SOURCE_BYTES:
        return Estimate("unparsable", version)
    packed: Files = {}
    for folder, sources in (("new/0", own), ("base", _sources(language, base))):
        for number, content in enumerate(sources.values(), 1):
            packed[f"{folder}/{number}"] = content
    box = Sandbox(
        image("ast"), ["python", "/opt/oj/style.py", language], pack(packed), seconds=SECONDS,
        memory_mb=MEMORY_MB, result="/work/result.json", result_limit=MB, labels=labels)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.timed_out or ran.out_of_memory or ran.output_exceeded:
        return Estimate("unparsable", version)
    if ran.exit_code or not ran.stdout:
        raise SandboxError(ran.stderr.decode(errors="replace")[-300:])
    return score(language, json.loads(ran.stdout)["programs"]["0"], model())
