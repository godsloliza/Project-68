"""วัดความแม่นยำของความคล้ายด้วยโค้ดชุดเดียวกับที่ตัวตรวจใช้จริง

    backend/.venv/Scripts/python evaluation/measure.py           วิเคราะห์ใหม่ แล้วเขียนผลและตาราง
    backend/.venv/Scripts/python evaluation/measure.py --tables  ใช้ results.json เดิม เขียนเฉพาะตาราง

คู่ที่ลอก คือต้นฉบับกับฉบับดัดแปลง   คู่อิสระ คือสองโปรแกรมที่เขียนแยกกัน
เกณฑ์เลือกจากโจทย์ครึ่งหนึ่ง (TRAIN) แล้ววัดกับอีกครึ่ง กติกาการเลือก: F1 สูงสุด ถ้าเท่ากันเลือกเกณฑ์ที่สูงกว่า
"""
import json
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "backend")]

from programs import EXTENSIONS, FILE_NAMES, KINDS, PROBLEMS, everything  # noqa: E402

from worker.similarity import analyse  # noqa: E402

RESULTS = ROOT / "results.json"
TABLES = ROOT / "tables.md"
NAMES = {"python": "Python", "c": "C", "cpp": "C++", "java": "Java", "csharp": "C#"}
METHODS = {"token": "token (JPlag)", "structure": "โครงสร้าง (AST)", "either": "วิธีใดวิธีหนึ่ง"}
THRESHOLDS = range(10, 100, 10)
TRAIN = list(PROBLEMS)[::2]
TEST = list(PROBLEMS)[1::2]


def measure(problem: str, language: str) -> list[dict]:
    programs = everything(problem, language)
    names = list(programs)
    outcome = analyse(language, {
        number: {FILE_NAMES[language]: text.encode()}
        for number, text in enumerate(programs.values())
    }, {}, labels=("online-judge.evaluation=1",))
    found = {(pair.first, pair.second): pair for pair in outcome.pairs}
    rows = []
    for one, two in combinations(range(len(names)), 2):
        first, second = names[one], names[two]
        if second in KINDS and first != "a":
            continue  # ฉบับดัดแปลงเทียบเฉพาะกับต้นฉบับของมัน
        kind = second if second in KINDS else (
            "beginner" if second in "efgh" else "independent")
        pair = found.get((one, two))
        rows.append({
            "problem": problem, "language": language, "first": first, "second": second,
            "kind": kind,
            "token": float(pair.average) if pair and pair.average is not None else 0.0,
            "structure": float(pair.structure) if pair and pair.structure is not None else 0.0,
            "states": [outcome.members[one][0], outcome.members[two][0]],
            "tokens": [outcome.members[one][1], outcome.members[two][1]],
        })
    return rows


def score(row: dict, method: str) -> float:
    return max(row["token"], row["structure"]) if method == "either" else row[method]


def rates(rows: list[dict], method: str, limit: int) -> dict:
    copies = [row for row in rows if row["kind"] in KINDS]
    others = [row for row in rows if row["kind"] == "independent"]
    hit = sum(score(row, method) >= limit for row in copies)
    false = sum(score(row, method) >= limit for row in others)
    precision = hit / (hit + false) if hit + false else 1.0
    recall = hit / len(copies)
    return {"hit": hit, "copies": len(copies), "false": false, "others": len(others),
            "precision": precision, "recall": recall, "rate": false / len(others),
            "f1": 2 * precision * recall / (precision + recall) if hit else 0.0}


def choose(rows: list[dict], method: str) -> int:
    train = [row for row in rows if row["problem"] in TRAIN]
    return max(range(5, 100, 5), key=lambda limit: (rates(train, method, limit)["f1"], limit))


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(row) + " |" for row in
                      (head, ["---"] + ["---:"] * (len(head) - 1), *rows)]) + "\n"


def percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def spread(values: list[float]) -> list[str]:
    low, middle, high = statistics.quantiles(values, n=4, method="inclusive")
    return [str(len(values)), *(f"{value:.0f}" for value in (
        min(values), low, middle, high, max(values)))]


def tables(rows: list[dict]) -> str:
    out = ["<!-- สร้างโดย evaluation/measure.py ห้ามแก้ด้วยมือ -->\n"]
    main = [row for row in rows if row["kind"] != "beginner"]
    out.append("## การกระจายของคะแนน (ร้อยละ)\n")
    head = ["ภาษา / วิธี", "คู่", "ต่ำสุด", "Q1", "มัธยฐาน", "Q3", "สูงสุด"]
    for title, wanted in (("คู่อิสระ", {"independent"}), ("คู่ที่ลอก", set(KINDS))):
        lines = []
        for method in ("token", "structure"):
            for language in (*NAMES, None):
                values = [row[method] for row in main if row["kind"] in wanted
                          and language in (None, row["language"])]
                lines.append([f"{NAMES.get(language, 'รวม')} / {METHODS[method]}", *spread(values)])
        out += [f"### {title}\n", table(head, lines)]

    out.append("## จำนวนคู่ในแต่ละช่วงคะแนน (ทุกภาษา)\n")
    lines = []
    for low in range(0, 100, 10):
        cells = [f"{low}-{low + 10 if low == 90 else low + 9.99:g}"]
        for method in ("token", "structure"):
            for wanted in ({"independent"}, set(KINDS)):
                cells.append(str(sum(
                    min(int(row[method] // 10), 9) == low // 10
                    for row in main if row["kind"] in wanted)))
        lines.append(cells)
    out.append(table(["คะแนน", "token อิสระ", "token ลอก", "AST อิสระ", "AST ลอก"], lines))

    out.append("## ผลที่แต่ละเกณฑ์ (ทุกภาษา ทุกโจทย์)\n")
    head = ["เกณฑ์", "precision", "recall", "false positive", "F1", "ลอกที่พบ", "อิสระที่ขึ้นผิด"]

    def line(name: str, result: dict) -> list[str]:
        return [name, percent(result["precision"]), percent(result["recall"]),
                percent(result["rate"]), f"{result['f1']:.3f}",
                f"{result['hit']}/{result['copies']}", f"{result['false']}/{result['others']}"]

    for method, title in METHODS.items():
        out += [f"### {title}\n", table(head, [
            line(f"{limit}%", rates(main, method, limit)) for limit in THRESHOLDS])]

    out.append("## recall ตามแบบของการดัดแปลง\n")
    limits = (30, 50, 70)
    head = ["แบบ", "คู่", *(f"{name} มัธยฐาน (ต่ำสุด)" for name in ("token", "AST")),
            *(f"{name} ≥{limit}%" for name in ("token", "AST") for limit in limits)]
    lines = []
    for kind, (title, _) in KINDS.items():
        chosen = [row for row in main if row["kind"] == kind]
        cells = [title, str(len(chosen))]
        for method in ("token", "structure"):
            values = [row[method] for row in chosen]
            cells.append(f"{statistics.median(values):.0f} ({min(values):.0f})")
        for method in ("token", "structure"):
            cells += [percent(sum(row[method] >= limit for row in chosen) / len(chosen))
                      for limit in limits]
        lines.append(cells)
    out.append(table(head, lines))

    out.append("## recall ตามภาษาและแบบ ที่เกณฑ์ 50%\n")
    for method in ("token", "structure"):
        lines = []
        for kind, (title, _) in KINDS.items():
            cells = [title]
            for language in NAMES:
                chosen = [row for row in main if row["kind"] == kind
                          and row["language"] == language]
                cells.append(f"{sum(row[method] >= 50 for row in chosen)}/{len(chosen)}")
            lines.append(cells)
        out += [f"### {METHODS[method]}\n", table(["แบบ", *NAMES.values()], lines)]

    out.append("## เกณฑ์ที่เลือกจากโจทย์ชุดเลือก แล้ววัดกับโจทย์ที่ไม่ได้ใช้เลือก\n")
    out.append(f"ชุดเลือก: {', '.join(PROBLEMS[name]['title'] for name in TRAIN)}  \n"
               f"ชุดวัด: {', '.join(PROBLEMS[name]['title'] for name in TEST)}\n")
    head = ["ภาษา / วิธี", "เกณฑ์", "precision", "recall", "false positive", "F1", "ลอกที่พบ",
            "อิสระที่ขึ้นผิด"]
    lines = []
    for method, title in METHODS.items():
        for language in (*NAMES, None):
            chosen = [row for row in main if language in (None, row["language"])]
            limit = choose(chosen, method)
            result = line("", rates([row for row in chosen if row["problem"] in TEST],
                                    method, limit))
            lines.append([f"{NAMES.get(language, 'รวม')} / {title}", f"{limit}%", *result[1:]])
    out.append(table(head, lines))

    out.append("## โปรแกรมแบบผู้เริ่มเรียน (ตัดเกรด ภาษา Python เขียนแยกกัน)\n")
    beginners = [row for row in rows if row["kind"] == "beginner"
                 and row["first"] in "aefgh"]
    out.append(table(["คู่", "token", "AST"], [
        [f"{row['first']}-{row['second']}", f"{row['token']:.0f}", f"{row['structure']:.0f}"]
        for row in beginners]))

    worst = sorted((row for row in main if row["kind"] == "independent"),
                   key=lambda row: -score(row, "either"))[:10]
    out.append("## คู่อิสระที่คะแนนสูงที่สุด\n")
    out.append(table(["คู่", "ภาษา", "token", "AST"], [
        [f"{row['problem']} {row['first']}-{row['second']}", NAMES[row["language"]],
         f"{row['token']:.0f}", f"{row['structure']:.0f}"] for row in worst]))
    missed = sorted((row for row in main if row["kind"] in KINDS),
                    key=lambda row: score(row, "either"))[:10]
    out.append("## คู่ที่ลอกแต่คะแนนต่ำที่สุด\n")
    out.append(table(["โจทย์และแบบ", "ภาษา", "token", "AST"], [
        [f"{row['problem']} {KINDS[row['kind']][0]}", NAMES[row["language"]],
         f"{row['token']:.0f}", f"{row['structure']:.0f}"] for row in missed]))
    return "\n".join(out)


def main() -> None:
    if "--tables" not in sys.argv:
        work = [(problem, language) for problem in PROBLEMS for language in EXTENSIONS]
        with ThreadPoolExecutor(4) as pool:
            rows = [row for part in pool.map(lambda item: measure(*item), work) for row in part]
        RESULTS.write_text("[\n" + ",\n".join(json.dumps(row) for row in rows) + "\n]\n",
                           encoding="utf-8", newline="\n")
    rows = json.loads(RESULTS.read_text(encoding="utf-8"))
    TABLES.write_text(tables(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} คู่ เขียน {RESULTS.name} และ {TABLES.name} แล้ว")


if __name__ == "__main__":
    main()
