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
from decimal import Decimal
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "backend")]

from programs import EXTENSIONS, FILE_NAMES, KINDS, PROBLEMS, everything  # noqa: E402

from worker.similarity import _structure, analyse, level  # noqa: E402

RESULTS = ROOT / "results.json"
TABLES = ROOT / "tables.md"
CHARTS = ROOT.parent / "docs" / "images"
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
    _levels(rows, programs, language)
    return rows


def _levels(rows: list[dict], programs: dict[str, str], language: str) -> None:
    """ระดับของแต่ละคู่ในห้องสมมติ 5 คน: ต้นฉบับ ฉบับดัดแปลงหนึ่งแบบ และอีก 3 คนที่เขียนเอง

    ทุกฉบับดัดแปลงอยู่ห้องเดียวกันไม่ได้ เพราะของที่ลอกกันทั้งห้องจะกลายเป็นสิ่งที่คนส่วนใหญ่เขียน
    """
    beginners = [name for name in programs if name in "efgh"]
    for kind in KINDS:
        names = ["a", kind, "b", "c", "d", *beginners]
        trees = _structure(language, {
            number: {FILE_NAMES[language]: programs[name].encode()}
            for number, name in enumerate(names)}, {}, set(), ("online-judge.evaluation=1",),
            lambda: False)
        found = {(names[pair.first], names[pair.second]): pair for pair in trees.pairs}
        for row in rows:
            pair = found.get((row["first"], row["second"]))
            if pair is None or "level" in row:
                continue
            pair.average = Decimal(str(row["token"]))
            row["statements"] = (pair.signals or {}).get("statements", 0.0)
            row["shared"] = (pair.signals or {}).get("shared", 0)
            row["adjusted"] = pair.adjusted
            row["level"] = level(pair)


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


def by_level(rows: list[dict]) -> list[str]:
    """ระดับที่แอปแสดง ค่าที่ใช้แบ่งเลือกจากชุดเลือก จึงแยกผลของชุดวัดไว้ต่างหาก"""
    names = {"check": "ควรตรวจสอบ", "some": "พบบางส่วน", "basic": "พื้นฐานร่วม", "none": "ไม่พบ"}
    out = ["## ระดับที่แอปแสดง ในห้องสมมติ 5 คน\n"]
    groups = [("เขียนแยกกัน", "independent"), *((title, kind) for kind, (title, _) in KINDS.items()),
              ("แบบผู้เริ่มเรียน", "beginner")]
    for title, wanted in (("ชุดเลือก", TRAIN), ("ชุดวัด", TEST)):
        lines = []
        for name, kind in groups:
            chosen = [row["level"] for row in rows
                      if row["kind"] == kind and row["problem"] in wanted]
            if chosen:
                lines.append([name, str(len(chosen)), *(str(chosen.count(key)) for key in names)])
        out += [f"### {title}\n", table(["คู่", "จำนวน", *names.values()], lines)]
    lines = []
    for language in NAMES:
        chosen = [row["level"] for row in rows if row["language"] == language
                  and row["kind"] == "heavy" and row["problem"] in TEST]
        lines.append([NAMES[language], str(len(chosen)),
                      *(str(chosen.count(key)) for key in names)])
    out += ["### ผสมทุกแบบ แยกตามภาษา (ชุดวัด)\n",
            table(["ภาษา", "จำนวน", *names.values()], lines)]
    return out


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
    beginners = [row for row in rows if row["kind"] == "beginner"]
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
    out += by_level(rows)
    return "\n".join(out)


# ---------- กราฟ: SVG ล้วน พื้นขาว ใช้ในเอกสารและพิมพ์ได้ ----------

def _svg(width: int, height: int, title: str, body: list[str]) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{title}" font-family="Sarabun, Tahoma, sans-serif" font-size="14" '
            f'fill="#666666">\n<rect width="{width}" height="{height}" fill="#ffffff"/>\n'
            f'<text x="24" y="32" font-size="18" font-weight="600" fill="#191919">{title}</text>\n'
            + "\n".join(body) + "\n</svg>\n")


def _text(x: float, y: float, value: str, anchor: str = "start", ink: str = "#666666") -> str:
    return f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" fill="{ink}">{value}</text>'


def _legend(items: list[tuple[str, str]], y: int) -> list[str]:
    return [part for number, (name, color) in enumerate(items) for part in (
        f'<rect x="{24 + number * 190}" y="{y - 11}" width="12" height="12" rx="2" '
        f'fill="{color}"/>', _text(42 + number * 190, y, name))]


def histogram(rows: list[dict]) -> str:
    """ร้อยละของคู่ในแต่ละช่วงคะแนน แยกแผงตามวิธี"""
    groups = (("เขียนแยกกัน 240 คู่", {"independent"}, "#257de0"),
              ("ลอกแล้วดัดแปลง 320 คู่", set(KINDS), "#f47230"))
    body = _legend([(name, color) for name, _, color in groups], 60)
    for panel, method in enumerate(("token", "structure")):
        left, base, high = 60 + panel * 420, 300, 200
        body.append(_text(left, 88, METHODS[method], ink="#191919"))
        for share in (0, 50, 100):
            y = base - high * share / 100
            body += [f'<line x1="{left}" x2="{left + 360}" y1="{y:g}" y2="{y:g}" '
                     'stroke="#e4e4e4"/>', _text(left - 8, y + 5, f"{share}%", "end")]
        for number, (_, wanted, color) in enumerate(groups):
            values = [row[method] for row in rows if row["kind"] in wanted]
            for bin_ in range(10):
                share = sum(min(int(value // 10), 9) == bin_ for value in values) / len(values)
                if share:
                    height = max(high * share, 1.5)
                    x = left + bin_ * 36 + 3 + number * 16
                    round_ = min(3.0, height)
                    body.append(
                        f'<path d="M{x} {base}v{round_ - height:.1f}q0-{round_:.1f} {round_:.1f}-'
                        f'{round_:.1f}h{14 - 2 * round_:.1f}q{round_:.1f} 0 {round_:.1f} '
                        f'{round_:.1f}V{base}z" fill="{color}"/>')
        body += [_text(left + bin_ * 36, base + 20, str(bin_ * 10), "middle")
                 for bin_ in range(0, 11, 2)]
        body.append(_text(left + 180, base + 44, "ความคล้าย (%)", "middle"))
    return _svg(860, 360, "คู่ที่เขียนแยกกันกับคู่ที่ลอก ได้คะแนนต่างกันแค่ไหน", body)


def by_kind(rows: list[dict]) -> str:
    """สัดส่วนที่พบที่เกณฑ์ 50% แยกตามแบบของการดัดแปลง"""
    methods = (("token", "#00a888"), ("structure", "#6a4ce2"))
    body = _legend([(METHODS[method], color) for method, color in methods], 60)
    left, wide = 210, 560
    for share in (0, 25, 50, 75, 100):
        x = left + wide * share / 100
        body += [f'<line x1="{x:g}" x2="{x:g}" y1="80" y2="{84 + len(KINDS) * 44}" '
                 'stroke="#e4e4e4"/>', _text(x, 104 + len(KINDS) * 44, f"{share}%", "middle")]
    for number, (kind, (title, _)) in enumerate(KINDS.items()):
        top = 88 + number * 44
        body.append(_text(left - 12, top + 20, title, "end", "#191919"))
        chosen = [row for row in rows if row["kind"] == kind]
        for line, (method, color) in enumerate(methods):
            share = sum(row[method] >= 50 for row in chosen) / len(chosen)
            y = top + line * 16
            if share:
                body.append(f'<path d="M{left} {y}h{wide * share - 3:.1f}q3 0 3 3v8q0 3-3 3'
                            f'H{left}z" fill="{color}"/>')
            body.append(_text(left + wide * share + 8, y + 12, f"{share * 100:.0f}%"))
    return _svg(860, 124 + len(KINDS) * 44, "พบคู่ที่ลอกได้กี่ส่วน ที่เกณฑ์ 50%", body)


def main() -> None:
    if "--tables" not in sys.argv:
        work = [(problem, language) for problem in PROBLEMS for language in EXTENSIONS]
        with ThreadPoolExecutor(4) as pool:
            rows = [row for part in pool.map(lambda item: measure(*item), work) for row in part]
        RESULTS.write_text("[\n" + ",\n".join(json.dumps(row) for row in rows) + "\n]\n",
                           encoding="utf-8", newline="\n")
    rows = json.loads(RESULTS.read_text(encoding="utf-8"))
    TABLES.write_text(tables(rows), encoding="utf-8", newline="\n")
    CHARTS.mkdir(exist_ok=True)
    for name, draw in (("similarity-distribution", histogram), ("similarity-by-kind", by_kind)):
        (CHARTS / f"{name}.svg").write_text(draw(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} คู่ เขียน {RESULTS.name} และ {TABLES.name} แล้ว")


if __name__ == "__main__":
    main()
