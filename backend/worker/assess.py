"""รวบรวมสิ่งที่ใช้ให้คะแนนแบบแยกเกณฑ์ เรียกเฉพาะเครื่องมือของด้านที่มีน้ำหนัก"""
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.services import grading
from worker import quality, structure
from worker.similarity import Files

log = logging.getLogger("worker")


@dataclass
class Assessment:
    facts: grading.Facts
    # ผลตรวจคุณภาพที่เพิ่งได้ ว่างเมื่อใช้ผลเดิมหรือไม่ได้ตรวจ
    analysis: tuple[str, str, list[quality.Issue]] | None = None


def assess(
    rubric: dict[str, Any], language: str, files: Files, *, compiled: bool,
    results: list[tuple[int, bool]], base: Files, references: list[Files],
    known_issues: int | None, labels: tuple[str, ...] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> Assessment:
    facts = grading.Facts(compiled, results, issues=known_issues)
    if needs_structure(rubric):
        found = structure.check(language, {0: files}, base, references, rubric["elements"],
                                labels=labels, cancelled=cancelled)
        apply(facts, found.get(0))
    analysis = None
    if compiled and known_issues is None and rubric["weights"]["quality"]:
        try:
            version, issues = quality.analyse(language, files, labels=labels, cancelled=cancelled)
        except quality.AnalysisError as error:
            log.warning("ตรวจคุณภาพเพื่อให้คะแนนไม่สำเร็จ: %s", error)
        else:
            analysis = quality.TOOLS[language], version, issues
            facts.issues = len(issues)
    return Assessment(facts, analysis)


def needs_structure(rubric: dict[str, Any]) -> bool:
    return bool(rubric["weights"]["structure"] or rubric["elements"])


def apply(facts: grading.Facts, found: structure.Structure | None) -> None:
    if found:
        facts.size, facts.reference = found.size, found.reference
        facts.elements, facts.unused = found.elements, found.unused
