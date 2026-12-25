"""คะแนนแบบแยกเกณฑ์ เป็นการคำนวณล้วน ข้อมูลเดิมกับเกณฑ์เดิมได้คะแนนเดิมเสมอ

- ผลงานจริง คือค่าที่มากกว่าระหว่างสัดส่วน test case ที่ผ่านกับสัดส่วนโครงสร้าง
  คะแนนคอมไพล์และคุณภาพได้เต็มเมื่อมีผลงานจริงอย่างน้อยครึ่งหนึ่ง ไฟล์เปล่าจึงไม่ได้คะแนนฟรี
- ผ่านทุก test case แล้วได้คะแนนโครงสร้างเต็ม เพราะวิธีที่ต่างจากเฉลยไม่ใช่ข้อผิดพลาด
- ด้านที่ตรวจไม่ได้เฉลี่ยน้ำหนักไปด้านอื่น นักศึกษาไม่เสียคะแนนเพราะเครื่องมือ
"""
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

COMPONENTS = ("tests", "compile", "structure", "quality")
NEAR_PERCENT = 20  # ใกล้เคียงเฉลยน้อยกว่านี้พบได้ในโปรแกรมที่ไม่เกี่ยวกัน ดู docs/smart-grading.md
ISSUE_PERCENT = 10  # หักคะแนนคุณภาพต่อข้อแนะนำหนึ่งข้อ
CENT = Decimal("0.01")


@dataclass
class Facts:
    """สิ่งที่ตรวจพบ ยังไม่มีการให้คะแนน"""

    compiled: bool
    results: Sequence[tuple[int, bool]] = ()  # น้ำหนัก, ผ่านหรือไม่
    size: int = 0  # ขนาดโค้ดที่เขียนเอง
    reference: float | None = None  # ร้อยละที่ตรงกับเฉลยที่ใกล้ที่สุด
    elements: list[bool] | None = None  # ว่างเมื่ออ่านโครงสร้างไม่ได้
    unused: list[str] = field(default_factory=list)
    issues: int | None = None  # ว่างเมื่อไม่ได้ตรวจคุณภาพ


def test_share(results: Sequence[tuple[int, bool]]) -> Decimal:
    """ถ้าน้ำหนักทุกชุดเป็น 0 ให้นับเท่ากันทุกชุด เหมือนการให้คะแนนแบบเดิม"""
    if not sum(weight for weight, _ in results):
        results = [(1, ok) for _, ok in results]
    total = sum(weight for weight, _ in results)
    return Decimal(sum(weight for weight, ok in results if ok)) / total if total else Decimal(0)


def structure_share(rubric: dict[str, Any], facts: Facts) -> Decimal | None:
    """เฉลี่ยส่วนที่กำหนดกับความใกล้เคียงเฉลย ใช้เท่าที่มี ว่างเมื่อไม่มีอะไรให้เทียบ"""
    if facts.elements is None:
        return None
    parts = []
    wanted = [ok for item, ok in zip(rubric["elements"], facts.elements, strict=True)
              if item["kind"] != "no_call"]
    if wanted:
        parts.append(Decimal(sum(wanted)) / len(wanted))
    if facts.reference is not None:
        near = Decimal(str(facts.reference)) / 100
        parts.append(near if facts.reference >= NEAR_PERCENT else Decimal(0))
    if not parts:
        return None
    return sum(parts) / len(parts) if facts.size else Decimal(0)


def evaluate(
    rubric: dict[str, Any], version: int, max_score: int, late_penalty_percent: int, facts: Facts
) -> tuple[Decimal, dict[str, Any]]:
    """คืนคะแนน กับรายละเอียดที่เก็บไว้กับคะแนนนั้น"""
    tests = test_share(facts.results) if facts.compiled else Decimal(0)
    complete = facts.compiled and bool(facts.results) and all(ok for _, ok in facts.results)
    structure = Decimal(1) if complete else structure_share(rubric, facts)
    ready = min(Decimal(1), 2 * max(tests, structure or Decimal(0)))
    quality: Decimal | None = Decimal(0)
    if facts.compiled:
        quality = None if facts.issues is None else ready * max(
            Decimal(0), 1 - Decimal(facts.issues * ISSUE_PERCENT) / 100)
    shares = {"tests": tests, "compile": ready if facts.compiled else Decimal(0),
              "structure": structure, "quality": quality}

    weights = {key: rubric["weights"][key] for key in COMPONENTS}
    full = _split(max_score, {key: weight for key, weight in weights.items()
                              if weight and shares[key] is not None})
    components = []
    for key in COMPONENTS:
        if weights[key]:
            share = shares[key]
            earned = _round(full[key] * share) if key in full else Decimal(0)
            components.append({
                "key": key, "weight": weights[key], "max": float(full.get(key, 0)),
                "earned": float(earned),
                "percent": None if share is None else float(_round(share * 100))})
    before = left = sum((Decimal(str(item["earned"])) for item in components), Decimal(0))

    deductions: list[dict[str, Any]] = []

    def deduct(points: Decimal, **reason: Any) -> None:
        nonlocal left
        points = min(_round(points), left)
        if points > 0:
            left -= points
            deductions.append(reason | {"points": float(points)})

    cap = Decimal(max_score * rubric["failed_cap"]) / 100
    if not facts.compiled and left > cap:
        deduct(left - cap, kind="cap", percent=rubric["failed_cap"])
    found = facts.elements or []
    for number, (item, ok) in enumerate(zip(rubric["elements"], found, strict=False)):
        # โค้ดที่ไวยากรณ์ผิดอ่านได้ไม่ครบ จึงไม่หักเพราะหาไม่พบ แต่ยังหักเมื่อพบสิ่งที่ห้ามใช้
        if not ok and item["deduct"] and (facts.compiled or item["kind"] == "no_call"):
            deduct(Decimal(max_score * item["deduct"]) / 100, kind="element", element=number,
                   percent=item["deduct"])
    if late_penalty_percent:
        deduct(left * late_penalty_percent / 100, kind="late", percent=late_penalty_percent)

    return left.quantize(CENT), {
        "rubric_version": version, "max_score": max_score, "components": components,
        "deductions": deductions, "before": float(before), "total": float(left),
        "progress": float(_round(before * 100 / max_score)),
        "elements": [item | {"found": found[number] if number < len(found) else None}
                     for number, item in enumerate(rubric["elements"])],
        "compiled": facts.compiled, "complete": complete,
        "tests": [sum(ok for _, ok in facts.results), len(facts.results)],
        "reference": facts.reference, "unused": facts.unused, "issues": facts.issues,
    }


def _split(total: int, weights: dict[str, int]) -> dict[str, Decimal]:
    """แบ่งคะแนนเต็มตามน้ำหนัก ผลรวมเท่ากับคะแนนเต็มพอดีเสมอ"""
    everything, given = sum(weights.values()), Decimal(0)
    full = {}
    for key, weight in weights.items():
        full[key] = _round(Decimal(total * weight) / everything)
        given += full[key]
    if full:
        full[max(weights, key=lambda key: weights[key])] += total - given
    return full


def _round(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def for_student(breakdown: dict[str, Any] | None) -> dict[str, Any] | None:
    """ข้อกำหนดที่ไม่เปิดเผยบอกเพียงว่าครบหรือไม่ และหักเท่าไร"""
    if breakdown is None:
        return None
    return breakdown | {"elements": [
        item | {"kind": None, "name": ""} if item["hidden"] else item
        for item in breakdown["elements"]]}
