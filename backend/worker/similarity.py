"""ความคล้ายของโค้ดสองวิธีใน sandbox เดียวกับการตรวจ: token (JPlag) และโครงสร้าง (AST)

ทั้งสองวิธีอ่านโค้ดเท่านั้น ไม่รัน และเก็บเป็นคนละตัวเลข ไม่รวมกัน

การส่งแต่ละชุดเข้าไปในชื่อโฟลเดอร์แบบสุ่ม และไฟล์เปลี่ยนชื่อเป็นตัวเลข เพราะชื่อไฟล์อาจเป็นชื่อคน
"""
import io
import json
import logging
import re
import time
import uuid
import zipfile
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import combinations
from pathlib import PurePosixPath

from app.services.uploads import SOURCES
from worker.images import image
from worker.sandbox import MB, Sandbox, pack

log = logging.getLogger("worker")

SECONDS = 120.0  # ต่อการเปิด JPlag หนึ่งครั้ง
TOTAL_SECONDS = 600.0  # รวมการหาไฟล์ที่ทำให้ JPlag หยุด
MEMORY_MB = 1024
MAX_SOURCE_BYTES = 256 * 1024  # ต่อการส่งหนึ่งครั้ง
MAX_PAIRS = 5000  # เก็บเฉพาะคู่ที่คล้ายที่สุด ครบทุกคู่เมื่อไม่เกิน 100 คน
MAX_REPORT = 512 * MB

LANGUAGES = {"python": "python3", "c": "c", "cpp": "cpp", "java": "java", "csharp": "csharp"}
# ช่วงที่ตรงกันต้องยาวอย่างน้อยเท่านี้จึงนับ เลือกจากการทดลองใน docs/phase-7-similarity.md
MIN_TOKENS = {"python": 9, "c": 9, "cpp": 9, "java": 9, "csharp": 9}
# โค้ดที่เขียนเองสั้นกว่านี้มักเหมือนกันโดยบังเอิญ จึงไม่จัดอันดับรวมกับคู่อื่น
SHORT_TOKENS = 30
# กิ่งของต้นไม้ที่เล็กกว่านี้ไม่นับ และโปรแกรมที่เล็กกว่านี้ถือว่าสั้นเมื่อ JPlag อ่านไม่ออก
MIN_NODES = 7
SHORT_NODES = 60

# ---------- ระดับของคู่ ไม่ใช่คำตัดสินว่าลอก ----------
# ค่าเลือกจากโจทย์ชุดเลือกของ evaluation/ เท่านั้น เหตุผลอยู่ใน docs/similarity-accuracy.md
LEVELS_VERSION = 1
CHECK_STATEMENTS, CHECK_STRUCTURE, CHECK_TOKEN = 65, 50, 50
SOME_STATEMENTS, SOME_STRUCTURE, SOME_TOKEN = 40, 35, 35
FEW_STATEMENTS = 5  # คำสั่งที่เหมือนกันน้อยกว่านี้ไม่พอบอกอะไร
ALMOST_ALL = 90  # เหมือนกันแทบทั้งหมด แม้หลายคนในห้องจะเขียนคล้ายกันด้วย

# JPlag ไม่ออกรายงานถ้าเหลืองานที่อ่านได้ไม่ถึงสองงาน จึงใส่โปรแกรมของเราไปด้วยสองชุดเสมอ
_LINES = "a = 1;" * 12
FILLERS = {
    "python": "a = 1\n" * 12, "c": f"void f(void) {{ int a; {_LINES} }}",
    "cpp": f"void f() {{ int a; {_LINES} }}",
    "java": f"class A {{ void f() {{ int a; {_LINES} }} }}",
    "csharp": f"class A {{ void F() {{ int a; {_LINES} }} }}",
}
# JPlag รับไฟล์ที่อ่านได้ไม่ครบโดยบอกไว้ใน log เท่านั้น จึงนับข้อความของแต่ละการส่งส่งกลับทาง stderr
SCRIPT = r"""
java -XX:+UseSerialGC -XX:-UsePerfData -Xmx768m -Djava.io.tmpdir=/work -Duser.home=/work \
  --enable-native-access=ALL-UNNAMED -jar /opt/jplag.jar "$@" 2>&1 \
  | { grep -aoE 'ANTLR error - in /work/new/[0-9a-f]{32}/' || true; } | sort | uniq -c >&2
"""


class SimilarityError(Exception):
    """วิเคราะห์ชุดนี้ไม่สำเร็จ code คือ base_code หรือ timeout"""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Match:
    first_path: str
    first_lines: tuple[int, int]
    second_path: str
    second_lines: tuple[int, int]
    tokens: int


@dataclass
class Pair:
    first: int
    second: int
    average: Decimal | None = None
    maximum: Decimal | None = None
    structure: Decimal | None = None
    structure_partial: bool = False
    identical: bool = False
    short: bool = False
    partial: bool = False
    matches: list[Match] = field(default_factory=list)
    # โครงสร้างที่ตรงกันเมื่อไม่นับส่วนที่คนส่วนใหญ่ในห้องเขียนเหมือนกัน
    adjusted: float | None = None
    signals: dict | None = None  # ข้อมูลประกอบจาก sandbox/ast/signals.py และเหตุผลของระดับ
    level: str | None = None
    statement_matches: list[Match] = field(default_factory=list)


@dataclass
class Outcome:
    version: str
    members: dict[int, tuple[str, int]]  # สถานะ, token ที่เขียนเอง
    pairs: list[Pair]
    clusters: list[dict]
    structure_version: str = ""  # ว่างเมื่อเทียบโครงสร้างไม่สำเร็จ
    structure_members: dict[int, tuple[str, int]] = field(default_factory=dict)


type Files = dict[str, bytes]
type Run = Callable[[dict[int, Files]], "_Report | None"]


def analyse(
    language: str, programs: dict[int, Files], base: Files, *, labels: tuple[str, ...] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> Outcome:
    programs = {key: _sources(language, files) for key, files in programs.items()}
    base = _sources(language, base)
    members = {key: ("too_large", 0) for key, files in programs.items()
               if sum(map(len, files.values())) > MAX_SOURCE_BYTES}
    readable = {key: files for key, files in programs.items() if key not in members}
    deadline = time.monotonic() + TOTAL_SECONDS

    def run(group: dict[int, Files]) -> _Report | None:
        if time.monotonic() > deadline:
            raise SimilarityError("timeout")
        return _run(language, group, base, labels, cancelled)

    report = run(readable)
    if report is None:
        if base and run({}) is None:
            raise SimilarityError("base_code")
        for key in _culprits(run, readable):
            members[key] = ("unparsable", 0)
            del readable[key]
        report = run(readable)
        if report is None:
            raise SimilarityError("timeout")
    members |= report.members
    pairs = {(pair.first, pair.second): pair for pair in report.pairs}
    for key in _identical(programs, base):
        pairs.setdefault(key, Pair(*key)).identical = True
    trees = _structure(language, {
        key: files for key, files in programs.items() if members[key][0] != "too_large"},
        base, {key for key, (state, _) in members.items() if state == "unparsable"},
        labels, cancelled) or _Trees("", {}, [])
    for tree in trees.pairs:
        pair = pairs.setdefault((tree.first, tree.second), tree)
        pair.structure, pair.matches = tree.structure, pair.matches or tree.matches
        pair.adjusted, pair.signals = tree.adjusted, tree.signals
        pair.statement_matches = tree.statement_matches
        pair.structure_partial = any(
            trees.members[key][0] == "partial" for key in (pair.first, pair.second))

    def is_short(key: int) -> bool:
        state, tokens = members[key]
        if state in ("unparsable", "partial") and key in trees.members:
            # token ที่นับได้ขาดไป จึงดูขนาดของโครงสร้างแทน
            return trees.members[key][1] < SHORT_NODES
        return state in ("ok", "partial", "short") and tokens < SHORT_TOKENS

    for pair in pairs.values():
        pair.partial = any(members[key][0] == "partial" for key in (pair.first, pair.second))
        pair.short = is_short(pair.first) or is_short(pair.second)
        pair.level = level(pair) if trees.version else None
        shown = "structure" if pair.average is None else "token"
        # โค้ดที่ดัดแปลงมากเหลือช่วงยาวที่ JPlag เห็นน้อย จึงแสดงคำสั่งที่เหมือนกันแทน
        if (pair.average or 0) < CHECK_TOKEN and pair.signals and pair.statement_matches:
            pair.matches = pair.statement_matches
            shown = "statements"
        if pair.signals:
            pair.signals |= {"adjusted": pair.adjusted, "shown": shown}
    ranked = sorted(pairs.values(), key=lambda pair: (
        not pair.identical, pair.short, -max(pair.average or 0, pair.structure or 0),
        -(pair.maximum or 0), pair.first, pair.second))
    clusters = []
    for average, keys in report.clusters:
        keys = [key for key in keys if members[key][1] >= SHORT_TOKENS]
        if len(keys) > 1:
            clusters.append({"average": average, "members": sorted(keys)})
    return Outcome(report.version, members, ranked[:MAX_PAIRS], clusters,
                   trees.version, trees.members)


def level(pair: Pair) -> str:
    """check ควรตรวจสอบ, some พบบางส่วน, basic น่าจะเป็นพื้นฐานร่วมกัน, none ไม่พบที่น่าสังเกต"""
    token, structure = float(pair.average or 0), float(pair.structure or 0)
    found = pair.signals or {}
    statements = found.get("statements", 0) if found.get("shared", 0) >= FEW_STATEMENTS else 0
    adjusted = structure if pair.adjusted is None else pair.adjusted
    highest = max(token, structure, found.get("statements_all", 0))
    if pair.short:
        return "some" if pair.identical else "basic" if highest >= SOME_STRUCTURE else "none"
    if pair.identical or min(token, structure) >= ALMOST_ALL:
        return "check"
    # ส่วนที่ตรงกันเป็นของที่ทั้งห้องเขียนเหมือนกัน token จึงใช้ยืนยันได้เมื่อวิธีอื่นยังเห็นด้วย
    own = pair.adjusted is None or max(adjusted, statements) >= SOME_STRUCTURE
    if statements >= CHECK_STATEMENTS or adjusted >= CHECK_STRUCTURE or (
            token >= CHECK_TOKEN and own):
        return "check"
    if statements >= SOME_STATEMENTS or adjusted >= SOME_STRUCTURE or token >= SOME_TOKEN and own:
        return "check" if found.get("comments") else "some"
    if len(found.get("comments", ())) > 1:
        return "some"
    return "basic" if highest >= CHECK_STRUCTURE else "none"


def _sources(language: str, files: Files) -> Files:
    return {path: files[path] for path in sorted(files)
            if PurePosixPath(path).suffix.lower() in SOURCES[language]}


def _identical(programs: dict[int, Files], base: Files) -> list[tuple[int, int]]:
    """การส่งที่ไฟล์โค้ดเหมือนกันทุกไบต์ ไม่สนใจชื่อไฟล์ และไม่นับไฟล์ที่ผู้สอนแจก"""
    given = set(base.values())
    groups: dict[tuple[bytes, ...], list[int]] = {}
    for key, files in programs.items():
        if own := tuple(sorted(content for content in files.values() if content not in given)):
            groups.setdefault(own, []).append(key)
    return [pair for keys in groups.values() for pair in combinations(sorted(keys), 2)]


def _culprits(run: Run, group: dict[int, Files]) -> list[int]:
    """แบ่งครึ่งหาไฟล์ที่ทำให้ JPlag หยุดทั้งชุด คนอื่นจึงยังได้ผล"""
    if len(group) == 1:
        return list(group)
    keys = list(group)
    middle = len(keys) // 2
    found = []
    for half in (keys[:middle], keys[middle:]):
        part = {key: group[key] for key in half}
        if run(part) is None:
            found += _culprits(run, part)
    return found


# ---------- JPlag ----------

@dataclass
class _Report:
    version: str
    members: dict[int, tuple[str, int]]
    pairs: list[Pair]
    clusters: list[tuple[float, list[int]]]


def _run(
    language: str, programs: dict[int, Files], base: Files, labels: tuple[str, ...],
    cancelled: Callable[[], bool],
) -> _Report | None:
    """คืน None เมื่อ JPlag หยุดกลางคัน หมดเวลา หรือหน่วยความจำไม่พอ"""
    suffix = sorted(SOURCES[language])[0] if language != "c" else ".c"
    folders = {uuid.uuid4().hex: key for key in programs}
    paths: dict[str, str] = {}  # เส้นทางใน container -> ชื่อเดิม
    packed: Files = {}
    for folder, key in folders.items():
        for number, (path, content) in enumerate(programs[key].items(), 1):
            name = f"{folder}/{number}{PurePosixPath(path).suffix.lower()}"
            paths[name] = path
            packed[f"new/{name}"] = content
    for _ in range(2):
        packed[f"new/{uuid.uuid4().hex}/1{suffix}"] = FILLERS[language].encode()
    options = ["-l", LANGUAGES[language], "-t", str(MIN_TOKENS[language]), "-n", str(MAX_PAIRS * 2),
               "--encoding", "UTF-8", "-p", ",".join(sorted(SOURCES[language]))]
    for number, (path, content) in enumerate(base.items(), 1):
        packed[f"base/{number}{PurePosixPath(path).suffix.lower()}"] = content
    if base:
        options += ["-bc", "/work/base"]
    box = Sandbox(
        image("jplag"),
        ["bash", "-o", "pipefail", "-c", SCRIPT, "jplag", *options, "-M", "RUN",
         "-r", "/work/result", "/work/new"],
        pack(packed), seconds=SECONDS, memory_mb=MEMORY_MB, result="/work/result.jplag",
        result_limit=128 * MB, labels=labels)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.timed_out or ran.out_of_memory or ran.output_exceeded or ran.exit_code or not ran.stdout:
        return None
    errors = Counter(found.decode() for found in re.findall(
        rb"in /work/new/([0-9a-f]{32})/", ran.stderr))
    return _read(ran.stdout, folders, paths, errors)


def _read(
    archive: bytes, folders: dict[str, int], paths: dict[str, str], errors: Counter[str]
) -> _Report:
    with zipfile.ZipFile(io.BytesIO(archive)) as report:
        if sum(info.file_size for info in report.infolist()) > MAX_REPORT:
            raise ValueError("report is too large")

        def read(name: str):
            return json.loads(report.read(name))

        info = read("runInformation.json")
        index = read("submissionFileIndex.json")["fileIndexes"]
        names = set(report.namelist())
        failed = {item["submissionId"]: item["submissionState"]
                  for item in info["failedSubmissions"]}
        members = {}
        for folder, key in folders.items():
            if folder in failed:
                # สั้นเพราะอ่านไม่ออก ไม่ใช่เพราะเขียนสั้น
                short = failed[folder] == "TOO_SMALL" and not errors[folder]
                members[key] = ("short" if short else "unparsable", 0)
                continue
            tokens = sum(file["tokenCount"] for file in index[folder].values())
            if f"basecode/{folder}.json" in names:
                tokens -= sum(item["tokens"] for item in read(f"basecode/{folder}.json"))
            state = "partial" if errors[folder] else "ok" if tokens >= SHORT_TOKENS else "short"
            members[key] = (state, max(tokens, 0))
        pairs = [_pair(read(name), folders, paths) for name in names
                 if name.startswith("comparisons/")
                 and set(PurePosixPath(name).stem.split("-")) <= set(folders)]
        clusters = [(round(item["averageSimilarity"] * 100, 1),
                     [folders[name] for name in item["members"] if name in folders])
                    for item in read("cluster.json")]
    version = ".".join(str(info["version"][part]) for part in ("major", "minor", "patch"))
    return _Report(version, members, pairs, clusters)


def _pair(data: dict, folders: dict[str, int], paths: dict[str, str]) -> Pair:
    sides = ["first", "second"]
    if folders[data["firstSubmissionId"]] > folders[data["secondSubmissionId"]]:
        sides.reverse()
    first, second = (folders[data[f"{side}SubmissionId"]] for side in sides)

    def place(match: dict, side: str) -> tuple[str, tuple[int, int]]:
        name = side.title()
        return (paths[match[f"{side}FileName"]],
                (match[f"startIn{name}"]["line"], match[f"endIn{name}"]["line"]))

    similar = data["similarities"]
    return Pair(
        first, second, average=_percent(similar["AVG"]), maximum=_percent(similar["MAX"]),
        matches=[
            Match(*place(match, sides[0]), *place(match, sides[1]),
                  tokens=max(match["lengthOfFirst"], match["lengthOfSecond"]))
            for match in sorted(data["matches"], key=lambda item: -item["lengthOfFirst"])
        ])


# ---------- โครงสร้าง (AST) ----------

@dataclass
class _Trees:
    version: str
    members: dict[int, tuple[str, int]]
    pairs: list[Pair]


def _structure(
    language: str, programs: dict[int, Files], base: Files, unread: set[int],
    labels: tuple[str, ...], cancelled: Callable[[], bool],
) -> _Trees | None:
    """คืน None เมื่อไม่สำเร็จ ผลของ JPlag ยังใช้ได้ตามปกติ

    unread คือการส่งที่ JPlag อ่านไม่ออก คู่ของคนเหล่านี้ใช้บรรทัดที่ตรงกันจากวิธีนี้แทน
    """
    folders = {uuid.uuid4().hex: key for key in programs}
    packed: Files = {}
    for folder, key in folders.items():
        for number, content in enumerate(programs[key].values(), 1):
            packed[f"new/{folder}/{number}"] = content
    for number, content in enumerate(base.values(), 1):
        packed[f"base/{number}"] = content
    box = Sandbox(
        image("ast"),
        ["python", "/opt/oj/compare.py", language, str(MIN_NODES),
         *(folder for folder, key in folders.items() if key in unread)],
        pack(packed), seconds=SECONDS, memory_mb=MEMORY_MB, result="/work/result.json",
        result_limit=64 * MB, labels=labels)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.timed_out or ran.out_of_memory or ran.output_exceeded or ran.exit_code or not ran.stdout:
        log.warning("เทียบโครงสร้างไม่สำเร็จ: %s", ran.stderr.decode(errors="replace")[-300:])
        return None
    data = json.loads(ran.stdout)
    names = {key: list(files) for key, files in programs.items()}
    pairs = []
    for one, two, percent, lines, adjusted, found in data["pairs"]:
        first, second = folders[one], folders[two]
        swapped = first > second

        def places(rows: list[list[int]], first=first, second=second,
                   swapped=swapped) -> list[Match]:
            matches = []
            for file_1, start_1, end_1, file_2, start_2, end_2, nodes in rows:
                sides = [(names[first][file_1 - 1], (start_1, end_1)),
                         (names[second][file_2 - 1], (start_2, end_2))]
                if swapped:
                    sides.reverse()
                matches.append(Match(*sides[0], *sides[1], tokens=nodes))
            return matches

        statements: list[Match] = []
        if found:
            statements = places(found.pop("places"))
            if swapped:
                found["functions"] = [[row[2], row[3], row[0], row[1], row[4]]
                                      for row in found["functions"]]
        pairs.append(Pair(min(first, second), max(first, second), matches=places(lines),
                          structure=Decimal(str(percent)), adjusted=adjusted, signals=found,
                          statement_matches=statements))
    return _Trees(data["version"], {folders[name]: (state, nodes) for name, (state, nodes)
                                    in data["members"].items()}, pairs)


def _percent(value: float) -> Decimal:
    return Decimal(str(round(min(max(value, 0), 1) * 100, 2)))
