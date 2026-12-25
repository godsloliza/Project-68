"""ตรวจว่าโปรแกรมทุกฉบับถูกต้อง: ทุกฉบับของโจทย์เดียวกันต้องคอมไพล์ผ่านและตอบตรงกับ expected.json

    backend/.venv/Scripts/python evaluation/check.py            ตรวจ
    backend/.venv/Scripts/python evaluation/check.py split c    ตรวจเฉพาะชื่อหรือภาษาที่ระบุ
    backend/.venv/Scripts/python evaluation/check.py --write    สร้าง expected.json ใหม่จากคำตอบส่วนใหญ่
"""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "backend")]

from programs import EXTENSIONS, FILE_NAMES, KINDS, PROBLEMS, everything  # noqa: E402

from worker.judge import Case, judge  # noqa: E402

EXPECTED = ROOT / "expected.json"
LABELS = ("online-judge.evaluation=1",)


def run(problem: str, language: str, text: str) -> list[str] | str:
    cases = [Case(i, i, data, "", False, 1, "trim", None)
             for i, data in enumerate(PROBLEMS[problem]["cases"])]
    result = judge(language, {FILE_NAMES[language]: text.encode()}, cases,
                   time_limit=5, memory_mb=256, labels=LABELS)
    if result.verdict == "compile_error":
        return result.compile_output
    bad = [item for item in result.cases if item.verdict not in ("accepted", "wrong_answer")]
    if bad:
        return f"{bad[0].verdict}: {bad[0].error_output}"
    return ["\n".join(line.rstrip() for line in item.output.rstrip().splitlines())
            for item in result.cases]


def main() -> int:
    work = [(problem, language, name, text) for problem in PROBLEMS for language in EXTENSIONS
            for name, text in everything(problem, language).items()]
    only = [word for word in sys.argv[1:] if word != "--write"]
    for choices in (list(EXTENSIONS), [*KINDS, *"abcdefgh"]):
        if chosen := {word for word in only if word in choices and (word != "c" or
                      choices[0] == "python")}:
            work = [item for item in work if chosen & {item[1], item[2]}]
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda item: run(item[0], item[1], item[3]), work))
    if "--write" in sys.argv:
        expected = {}
        for problem in PROBLEMS:
            votes = Counter(json.dumps(answer) for item, answer in zip(work, answers, strict=True)
                            if item[0] == problem and isinstance(answer, list))
            expected[problem] = json.loads(votes.most_common(1)[0][0])
        EXPECTED.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8", newline="\n")
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    wrong = 0
    for (problem, language, name, _), answer in zip(work, answers, strict=True):
        if answer != expected[problem]:
            wrong += 1
            print(f"ผิด {problem} {language} {name}: {str(answer)[:400]}")
    print(f"ตรวจ {len(work)} โปรแกรม ไม่ผ่าน {wrong}")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
