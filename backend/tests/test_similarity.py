"""ความคล้ายของโค้ด: JPlag จริงใน Docker สิทธิ์การดู และการเริ่มเอง"""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import similar_code as code
from sqlalchemy import func, select, text, update
from test_assignments import World, at
from test_submissions import on_disk, send
from test_worker import start, statuses, wait  # noqa: F401

from app.models import AuditLog, SimilarityResult, SimilarityRun, Submission
from app.services import similarity as service
from worker import images, similarity, store
from worker.similarity import FILLERS, SHORT_TOKENS, SimilarityError, analyse

if images.missing():
    pytest.skip("ยังไม่มี image ของ sandbox: python -m worker.images", allow_module_level=True)

LANGUAGES = list(code.EXTENSIONS)
NAMES = {"python": "main.py", "c": "main.c", "cpp": "main.cpp", "java": "Main.java",
         "csharp": "Program.cs"}


def files(language: str, *texts: str) -> dict[str, bytes]:
    end = code.EXTENSIONS[language]
    return {f"part{number}.{end}" if number else NAMES[language]: item.encode()
            for number, item in enumerate(texts)}


def by_pair(outcome) -> dict[tuple[int, int], similarity.Pair]:
    return {(pair.first, pair.second): pair for pair in outcome.pairs}


# ---------- JPlag ----------

@pytest.mark.parametrize("language", LANGUAGES)
def test_what_counts_as_similar(language):
    original, short = code.original(language), code.SHORT[language]
    first, second = code.independent(language)
    outcome = analyse(language, {
        1: files(language, original), 2: files(language, code.renamed(language)),
        3: files(language, code.reordered(language)), 4: files(language, first),
        5: files(language, second), 6: files(language, short[0]), 7: files(language, short[1]),
        8: files(language, 'def ((( {{{ \n "'),
    }, {})
    pairs = by_pair(outcome)
    assert outcome.version == "6.3.0"
    assert pairs[1, 2].average == 100 and not pairs[1, 2].identical  # เปลี่ยนชื่อและเพิ่มคอมเมนต์
    assert pairs[1, 3].average >= 65  # สลับลำดับฟังก์ชัน
    independent = [pairs[pair].average for pair in ((1, 4), (1, 5), (4, 5))]
    assert max(independent) < 30, independent
    assert not any(pairs[pair].short for pair in ((1, 2), (1, 3), (1, 4), (4, 5)))
    assert outcome.members[6][0] == outcome.members[7][0] == "short"
    assert all(pair.short for key, pair in pairs.items() if {6, 7} & set(key))
    assert outcome.members[8] == ("unparsable", 0)
    assert not any(8 in key for key in pairs)
    lines = original.split("\n")
    longest = pairs[1, 2].matches[0]
    assert longest.first_path == NAMES[language]
    assert 1 <= longest.first_lines[0] < longest.first_lines[1] <= len(lines)
    assert longest.second_lines[1] <= len(code.renamed(language).split("\n"))


@pytest.mark.parametrize("language", LANGUAGES)
def test_structure_of_programs(language):
    first, second = code.independent(language)
    outcome = analyse(language, {
        1: files(language, code.original(language)), 2: files(language, code.renamed(language)),
        3: files(language, code.reordered(language)),
        4: files(language, code.other_loops(language)), 5: files(language, first),
        6: files(language, second), 7: files(language, 'def ((( {{{ \n "'),
    }, {})
    pairs = by_pair(outcome)
    print(f"\n{language}:", *(f"{key} {pair.average}/{pair.structure}" 
          for key, pair in pairs.items() if key[0] in (1, 5)))
    assert outcome.structure_version
    assert pairs[1, 2].structure == 100
    assert pairs[1, 3].structure >= 95  # สลับลำดับฟังก์ชัน
    assert pairs[1, 4].structure >= 50  # for เป็น while
    independent = [pairs[key].structure for key in ((1, 5), (1, 6), (5, 6))]
    assert max(independent) < 25, independent
    assert outcome.structure_members[7][0] == "unparsable"
    assert not any(7 in key for key in pairs)


@pytest.mark.parametrize("language", list(code.MODERN))
def test_modern_programs_get_a_structure_result(language):
    one, two = code.modern(language)
    outcome = analyse(language, {1: files(language, one), 2: files(language, two),
                                 3: files(language, code.original(language))}, {})
    pairs = by_pair(outcome)
    print(f"\n{language}: JPlag {outcome.members[1]} {pairs[1, 2].average}, "
          f"AST {outcome.structure_members[1]} {pairs[1, 2].structure}")
    assert outcome.structure_members[1][0] == outcome.structure_members[2][0] == "ok"
    assert pairs[1, 2].structure == 100 and not pairs[1, 2].structure_partial
    assert pairs[1, 3].structure < 25
    assert not pairs[1, 2].short
    if outcome.members[1][0] == "unparsable":  # บรรทัดที่ตรงกันต้องมาจากโครงสร้าง
        assert pairs[1, 2].average is None and pairs[1, 2].matches


def test_the_result_survives_when_structure_fails(monkeypatch):
    monkeypatch.setattr(similarity, "MIN_NODES", "x")  # โปรแกรมใน container จบด้วยข้อผิดพลาด
    outcome = analyse("python", {1: files("python", code.original("python")),
                                 2: files("python", code.renamed("python"))}, {})
    assert outcome.structure_version == "" and outcome.structure_members == {}
    assert by_pair(outcome)[1, 2].average == 100 and by_pair(outcome)[1, 2].structure is None


def test_starter_code_is_not_counted():
    parts = code._read("python", "one")
    starter = "\n".join(parts[:3])
    programs = {1: files("python", code.original("python")),
                2: files("python", starter + code.independent("python")[1]),
                3: files("python", starter)}
    without, given = analyse("python", programs, {}), analyse(
        "python", programs, files("python", starter))
    assert by_pair(without)[1, 2].average > 30
    assert by_pair(given)[1, 2].average < 15
    assert by_pair(without)[1, 2].structure > 30 > 15 > by_pair(given)[1, 2].structure
    assert given.members[3][0] == "short"
    assert given.members[1][1] < without.members[1][1]
    with pytest.raises(SimilarityError, match="base_code"):
        analyse("c", {1: files("c", code.original("c")), 2: files("c", code.renamed("c"))},
                files("c", "int x;"))


def test_partly_read_and_many_files():
    modern = "\nmatch len('x'):\n    case 1:\n        print(1)\ntype A = int\n"
    original, other = code.original("python"), code.independent("python")[1]
    outcome = analyse("python", {
        1: files("python", original), 2: files("python", original + modern),
        3: files("python", original, other),
        4: {"ก/สมชาย.PY": other.encode(), "ก/main.py": original.encode(), "n.txt": b"x"},
        5: files("python", "x" * (similarity.MAX_SOURCE_BYTES + 1)),
    }, {})
    pairs = by_pair(outcome)
    assert outcome.members[2][0] == "partial" and pairs[1, 2].partial
    assert outcome.members[1][0] == "ok" and not pairs[1, 3].partial
    assert outcome.members[5][0] == "too_large"
    assert pairs[3, 4].average == 100 and pairs[3, 4].identical
    assert {match.second_path for match in pairs[3, 4].matches} == {"ก/สมชาย.PY", "ก/main.py"}


def test_a_file_that_stops_jplag_does_not_stop_the_class(monkeypatch):
    real = similarity._run

    def fragile(language, programs, *rest):
        if any(b"BOOM" in body for item in programs.values() for body in item.values()):
            return None
        return real(language, programs, *rest)

    monkeypatch.setattr(similarity, "_run", fragile)
    outcome = analyse("python", {
        1: files("python", code.original("python")), 2: files("python", code.renamed("python")),
        3: files("python", "BOOM"), 4: files("python", code.independent("python")[0])}, {})
    assert outcome.members[3] == ("unparsable", 0)
    assert by_pair(outcome)[1, 2].average == 100


def test_the_container_never_sees_names(monkeypatch):
    seen = {}
    real = similarity.pack
    monkeypatch.setattr(similarity, "pack", lambda items: seen.update(items) or real(items))
    analyse("python", {71: {"somchai/main.py": code.original("python").encode()},
                       72: {"somsri.py": code.renamed("python").encode()}}, {})
    assert len(seen) == 6 and FILLERS["python"].encode() in seen.values()
    assert not any(word in " ".join(seen) for word in ("som", "main"))


# ---------- ระบบเต็ม ----------

@pytest.fixture
def world(login_as):
    return World(login_as)


def compare(work: int, language: str = "python") -> SimilarityRun:
    """ทำงานของ worker หนึ่งรอบใน process นี้"""
    item = store.claim_comparison()
    assert item.assignment_id == work and item.language == language
    programs, base = item.read()
    outcome = analyse(language, programs, base)
    assert store.finish_comparison(item, outcome, similarity.MIN_TOKENS[language])
    return item.id


def test_signals_explain_a_disguised_copy():
    copied = similarity.analyse("python", {1: _f(DISGUISED[0]), 2: _f(DISGUISED[1])}, {})
    pair, = copied.pairs
    assert pair.level == "check" and pair.signals["statements"] == 100
    assert pair.signals["shown"] == "statements" and pair.matches
    assert pair.signals["names"] == [] and pair.signals["comments"] == [
        "remember the biggest gap so far"]
    assert {(row[0], row[2], row[4]) for row in pair.signals["functions"]} == {
        ("widest", "zzz", 100), ("scaled", "aaa", 100)}
    # บรรทัดที่ชี้ต้องเป็นคำสั่งเดียวกันจริง
    lines = [text.splitlines() for text in DISGUISED]
    places = {(match.first_lines[0], match.second_lines[0]) for match in pair.matches}
    assert any("abs(" in lines[0][one - 1] and "abs(" in lines[1][two - 1]
               for one, two in places), places


def _f(text: str) -> dict[str, bytes]:
    return {"main.py": text.encode()}


DISGUISED = ("""
def widest(readings, limit):
    # remember the biggest gap so far
    biggest = 0
    for i in range(1, len(readings)):
        gap = abs(readings[i] - readings[i - 1])
        if gap > biggest and gap < limit:
            biggest = gap
    return biggest

def scaled(readings, ratio):
    changed = []
    for i in range(0, len(readings)):
        changed.append(round(readings[i] * ratio + 32, 2))
    return changed

values = [float(x) for x in input().split()]
print(widest(scaled(values, 1.8), 500))
""", """
def aaa(p, w):
    r1 = []
    k = 0
    while k < len(p):
        dummy1 = 5
        r1.append(round(p[k] * w + 32, 2))
        k = k + 1
    return r1

def zzz(p, w):
    dummy2 = 7
    q7 = 0
    k = 1
    # remember the biggest gap so far
    while k < len(p):
        g = abs(p[k] - p[k - 1])
        if g > q7 and g < w:
            q7 = g
        k = k + 1
    return q7

m = [float(t) for t in input().split()]
dummy3 = 9
print(zzz(aaa(m, 1.8), 500))
""")


def test_what_the_whole_class_writes_is_not_evidence():
    """ทุกคนใช้ตัวอ่านข้อมูลเดียวกัน แต่ส่วนที่คิดเองต่างกัน"""
    shared = """
def read_table():
    rows = []
    for number in range(int(input())):
        name, price, amount = input().split()
        rows.append((name, float(price) * 1.07, int(amount) + 10))
    return sorted(rows, key=lambda row: (row[1], row[0]), reverse=True)

def show(rows):
    for position in range(0, len(rows)):
        print(position + 1, rows[position][0], round(rows[position][1], 2))
"""
    endings = ["print(sum(row[2] for row in read_table()) // 3)",
               "table = read_table()\nshow(table)\nprint(max(table)[0].upper())",
               "best = None\nfor row in read_table():\n    if best is None or row[2] > best[2]:\n"
               "        best = row\nprint(best)",
               "print(*(row[0][::-1] for row in read_table() if row[1] > 50), sep='-')",
               "names = {row[0] for row in read_table()}\nwhile names:\n    print(names.pop())",
               "import math\nprint(math.prod(row[2] for row in read_table()) % 97)"]
    outcome = similarity.analyse("python", {
        number: _f(shared + ending) for number, ending in enumerate(endings)}, {})
    assert {pair.level for pair in outcome.pairs} == {"basic"}
    assert all(pair.structure > 60 for pair in outcome.pairs)
    # คนที่ลอกส่วนที่คิดเองด้วย ยังเห็นแม้อยู่ในห้องเดียวกัน
    copied = similarity.analyse("python", {
        number: _f(shared + DISGUISED[0].replace("input()", "'1 2'") + ending)
        for number, ending in enumerate(endings[:2])} | {
        number: _f(shared + ending) for number, ending in enumerate(endings[2:], 2)}, {})
    levels = {(pair.first, pair.second): pair.level for pair in copied.pairs}
    assert levels.pop((0, 1)) == "check"
    assert set(levels.values()) == {"basic"}


@pytest.mark.parametrize(("values", "expected"), [
    ({"identical": True}, "check"),
    ({"identical": True, "short": True}, "some"),
    ({"average": 100, "structure": 100, "short": True}, "basic"),
    ({"average": 20, "structure": 20, "short": True}, "none"),
    ({"average": 0, "structure": 30}, "none"),
    ({"average": 40, "structure": 36}, "some"),
    ({"average": 80, "structure": 60, "adjusted": 10.0}, "basic"),
    ({"average": 95, "structure": 95, "adjusted": 0.0}, "check"),
    ({"average": 0, "structure": 30, "signals": {"statements": 90, "shared": 4}}, "none"),
    ({"average": 0, "structure": 30, "signals": {"statements": 90, "shared": 5}}, "check"),
    ({"average": 0, "structure": 30, "signals": {"statements": 45, "shared": 5}}, "some"),
    ({"average": 0, "structure": 30, "signals": {
        "statements": 45, "shared": 5, "comments": ["x"]}}, "check"),
])
def test_levels(values, expected):
    assert similarity.level(similarity.Pair(1, 2, **values)) == expected


def test_a_teacher_sees_only_pairs_of_their_students(world, login_as, db):
    work = world.assignment()
    a2, b2 = (World.student(login_as, name, section)
              for name, section in (("a2", world.a), ("b2", world.b)))
    original, renamed = code.original("python").encode(), code.renamed("python").encode()
    ids = [send(c, work, ("main.py", body)).json()["id"] for c, body in (
        (world.sa, original), (a2, code.independent("python")[0].encode()), (world.sb, renamed),
        (b2, original), (b2, renamed))]
    url = f"/api/assignments/{work}/similarity"
    assert world.owner.post(url, json={"language": "c"}).status_code == 409
    began = world.other.post(url, json={"language": "python"})
    assert began.status_code == 201, began.text
    assert world.owner.post(url, json={"language": "python"}).status_code == 409  # กำลังรออยู่
    run = compare(work)
    before = world.owner.get(url).json()
    assert before["runs"][0]["status"] == "done" and not before["runs"][0]["outdated"]
    assert before["runs"][0]["submissions"] == 4  # เฉพาะครั้งล่าสุดของแต่ละคน

    pairs = f"/api/similarity/runs/{run}/pairs"

    def seen(c) -> set[frozenset]:
        return {frozenset((item["first"]["section_name"], item["second"]["section_name"]))
                for item in c.get(pairs).json()["items"]}

    assert world.admin.get(pairs).json()["total"] == 6
    assert world.owner.get(pairs).json()["total"] == 5  # ไม่รวมคู่ B กับ B
    assert world.other.get(pairs).json()["total"] == 5
    assert frozenset("B") not in seen(world.owner) and frozenset("A") not in seen(world.other)
    mixed = world.owner.get(pairs, params={"minimum": 90}).json()["items"]
    assert len(mixed) == 2 and all(item["average"] == 100 for item in mixed)
    for item in mixed:
        assert item["first"]["student"]["email"] == "sa@example.com"
        assert item["second"] == {"submission_id": None, "student": None, "section_name": "B"}
    detail = world.owner.get(f"/api/similarity/pairs/{mixed[0]['id']}")
    assert "sb@example.com" not in detail.text and "b2@example.com" not in detail.text
    body = detail.json()
    assert body["second"]["files"][0]["content"] == renamed.decode()
    assert body["matches"][0]["first_file"] == body["first"]["files"][0]["id"]

    both_b = db.scalar(select(SimilarityResult.id).where(
        SimilarityResult.first_id == ids[2], SimilarityResult.second_id == ids[4]))
    assert world.owner.get(f"/api/similarity/pairs/{both_b}").status_code == 403
    assert world.owner.put(f"/api/similarity/pairs/{both_b}/review",
                           json={"review": "cleared"}).status_code == 403
    assert world.other.get(f"/api/similarity/pairs/{both_b}").json()["is_identical"]
    detail = world.owner.get(f"/api/similarity/runs/{run}").json()
    assert sum(detail["distribution"]) == detail["groups"]["similar"] == 5
    assert detail["groups"]["identical"] == 0
    filtered = world.owner.get(pairs, params={"section": "B"}).json()
    assert filtered["total"] == 4
    for path in (url, f"/api/similarity/runs/{run}", pairs, f"/api/similarity/pairs/{both_b}"):
        assert world.sa.get(path).status_code == 403, path
        assert world.outsider.get(path).status_code == 403, path
    for path in ("/api/submissions", f"/api/submissions/{ids[0]}", f"/api/assignments/{work}",
                 "/api/dashboard"):
        assert "similar" not in world.sa.get(path).text
    assert world.sa.post(url, json={"language": "python"}).status_code == 403


def test_structure_is_shown_beside_tokens_and_never_to_students(world, db):
    work = world.assignment()
    for c, body in zip((world.sa, world.sb), code.modern("python"), strict=True):
        send(c, work, ("main.py", body.encode()))
    world.owner.post(f"/api/assignments/{work}/similarity", json={"language": "python"})
    run = compare(work)
    detail = world.owner.get(f"/api/similarity/runs/{run}").json()
    assert detail["structure_version"] and detail["min_nodes"] == similarity.MIN_NODES
    assert detail["groups"]["similar"] == 1
    url = f"/api/similarity/runs/{run}/pairs"
    for sort in ("average", "maximum", "structure"):
        items = world.owner.get(url, params={"minimum": 90, "sort": sort}).json()["items"]
        assert [item["structure"] for item in items] == [100], sort
    pair = f"/api/similarity/pairs/{items[0]['id']}"
    assert world.owner.get(pair).json()["structure"] == 100
    for path in (url, pair, f"/api/similarity/runs/{run}"):
        assert world.sa.get(path).status_code == 403
    # ผลจากก่อนมีวิธีนี้ยังเปิดได้
    db.execute(text("UPDATE similarity_results SET structure = NULL, average = 50"))
    db.execute(text("UPDATE similarity_runs SET structure_version = '', members = "
                    "(SELECT jsonb_agg(m - 'structure') FROM jsonb_array_elements(members) m)"))
    db.commit()
    old = world.owner.get(f"/api/similarity/runs/{run}").json()
    assert old["structure_version"] == "" and all(
        item["structure"] is None for item in old["problems"])
    assert world.owner.get(url).json()["items"][0]["structure"] is None


def test_reviews_are_kept_and_scores_never_change(world, db):
    work = world.assignment()
    send(world.sa, work, ("main.py", code.original("python").encode()))
    send(world.sb, work, ("main.py", code.renamed("python").encode()))
    db.execute(text("INSERT INTO grades (submission_id, auto_score) VALUES (1, 70), (2, 80)"))
    db.commit()
    url = f"/api/assignments/{work}/similarity"
    world.owner.post(url, json={"language": "python"})
    compare(work)
    grades = "SELECT g::text FROM grades g ORDER BY 1"
    before = db.scalars(text(grades)).all()
    pair = db.scalar(select(SimilarityResult.id))
    done = world.owner.put(f"/api/similarity/pairs/{pair}/review", json={
        "review": "suspected", "note": "<b>คุยกับนักศึกษา</b>"})
    assert done.status_code == 200, done.text
    assert done.json()["reviewed_by"]["id"] == world.owner.user["id"]
    log = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    assert log.action == "similarity_reviewed" and log.detail["review_to"] == "suspected"
    assert "คุย" not in str(log.detail)

    world.owner.post(url, json={"language": "python"})
    second = compare(work)
    item = world.owner.get(f"/api/similarity/runs/{second}/pairs").json()["items"][0]
    assert item["review"] == "suspected" and item["id"] != pair
    assert len(world.owner.get(url).json()["runs"]) == 2  # ครั้งก่อนยังอยู่
    db.rollback()
    assert db.scalars(text(grades)).all() == before

    send(world.sb, work, ("main.py", b"print(1)"))
    assert [run["outdated"] for run in world.owner.get(url).json()["runs"]] == [True, True]


def test_starter_code_can_be_replaced_and_marks_results_old(world, db):
    work = world.assignment()
    for c in (world.sa, world.sb):
        send(c, work, ("main.py", code.original("python").encode()))
    url, stored = f"/api/assignments/{work}/base-code", on_disk()

    def upload(c, *items, language="python"):
        return c.post(url, data={"language": language}, files=[("files", item) for item in items])

    part = "\n".join(code._read("python", "one")[:3]).encode()
    assert upload(world.other, ("a.py", part)).status_code == 403
    assert upload(world.sa, ("a.py", part)).status_code == 403
    assert upload(world.owner, ("a.exe", part)).status_code == 400
    assert upload(world.owner, ("Main.java", part), language="java").status_code == 409
    assert on_disk() == stored
    # ไม่ต้องมี main.py เพราะไม่ใช่โปรแกรมที่ครบ
    done = upload(world.owner, ("a.py", part), ("b.py", b"x = 1\n"))
    assert done.status_code == 200, done.text
    assert len(done.json()["languages"][0]["base_files"]) == 2 and on_disk() == stored + 2
    world.owner.post(f"/api/assignments/{work}/similarity", json={"language": "python"})
    run = compare(work)
    assert world.owner.get(f"/api/similarity/runs/{run}").json()["has_base_code"]
    removed = world.owner.delete(f"{url}/python").json()
    assert removed["languages"][0]["base_files"] == [] and removed["runs"][0]["outdated"]
    assert on_disk() == stored


def test_starts_once_by_itself_when_every_section_has_closed(world, login_as, db):
    past = {"opens_at": at(hours=-2), "due_at": at(hours=1)}
    work = world.assignment(schedule=past)
    for c, language, name in ((world.sa, "python", "a.py"), (world.sb, "python", "a.py"),
                              (World.student(login_as, "a2", world.a), "c", "a.c")):
        send(c, work, (name, code.original(language).encode()), language=language)
    assert store.start_due_comparisons() == 0
    db.execute(text("UPDATE assignment_schedules SET due_at = now() - interval '1 minute' "
                    "WHERE section_id = :a"), {"a": world.a["id"]})
    db.commit()
    assert store.start_due_comparisons() == 0  # กลุ่ม B ยังส่งได้
    db.execute(text("UPDATE assignment_schedules SET due_at = now() - interval '1 minute', "
                    "late_until = now() + interval '1 minute'"))
    db.commit()
    assert store.start_due_comparisons() == 0  # ยังรับส่งช้า
    db.execute(text("UPDATE assignment_schedules SET late_until = NULL"))
    db.commit()
    assert store.start_due_comparisons() == 1  # ภาษา C มีคนเดียว
    assert store.start_due_comparisons() == 0
    compare(work)
    assert store.start_due_comparisons() == 0
    run = world.owner.get(f"/api/assignments/{work}/similarity").json()["runs"][0]
    assert run["automatic"] and run["created_by"] is None

    other = world.assignment()
    for c in (world.sa, world.sb):
        send(c, other, ("a.py", code.original("python").encode()))
    world.owner.post(f"/api/assignments/{other}/similarity", json={"language": "python"})
    compare(other)
    world.owner.patch(f"/api/assignments/{other}/status", json={"status": "closed"})
    assert store.start_due_comparisons() == 0  # ผู้สอนวิเคราะห์ไว้แล้วหลังการส่งครั้งสุดท้าย


def test_an_old_worker_cannot_overwrite(world, db):
    work = world.assignment()
    for c in (world.sa, world.sb):
        send(c, work, ("a.py", code.original("python").encode()))
    world.owner.post(f"/api/assignments/{work}/similarity", json={"language": "python"})
    old = store.claim_comparison()
    assert store.claim_comparison() is None
    outcome = analyse("python", *old.read())
    db.execute(update(SimilarityRun).values(lease_until=text("now() - interval '1 second'")))
    db.commit()
    new = store.claim_comparison()
    assert not store.renew_comparison(old) and not store.finish_comparison(old, outcome, 9)
    assert store.release_comparison(new) and store.finish_comparison(
        store.claim_comparison(), outcome, 9)
    assert db.scalar(select(func.count()).select_from(SimilarityResult)) == 1
    for _ in range(2):
        world.owner.post(f"/api/assignments/{work}/similarity", json={"language": "python"})
        while item := store.claim_comparison():
            store.end_comparison(item, "queued")
    run = world.owner.get(f"/api/assignments/{work}/similarity").json()["runs"][0]
    assert (run["status"], run["error"]) == ("failed", "system")
    assert SHORT_TOKENS == service.SHORT_TOKENS


def test_a_failed_comparison_does_not_block_judging(world, db, start):  # noqa: F811
    work = world.assignment()
    for c in (world.sa, world.sb):
        send(c, work, ("a.py", b"print(3)"))
    upload = world.owner.post(
        f"/api/assignments/{work}/base-code", data={"language": "python"},
        files=[("files", ("a.py", b"x = 1\n"))])
    assert upload.status_code == 200, upload.text
    world.owner.post(f"/api/assignments/{work}/similarity", json={"language": "python"})
    start()
    wait(lambda: "queued" not in statuses(db), 40)
    wait(lambda: db.rollback() or db.scalar(select(SimilarityRun.status)) == "failed", 40)
    assert db.scalar(select(SimilarityRun.error)) == "base_code"
    send(world.sa, work, ("a.py", b"print(3)"))
    wait(lambda: "queued" not in statuses(db), 40)


@pytest.mark.parametrize("language", ["python", "java"])
def test_a_class_of_fifty(world, login_as, db, start, language):  # noqa: F811
    """พิมพ์เวลาด้วย pytest -s"""
    from test_worker import lowest_memory

    work = world.assignment(sections=[world.a], allowed_languages=[language])
    students = [World.student(login_as, f"s{i}", world.a) for i in range(50)]
    texts = [code.original(language), code.renamed(language), code.reordered(language),
             *code.independent(language)]
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda c, n: send(
            c, work, (NAMES[language], texts[n % 5].encode()), language=language),
            students, range(50)))
    db.execute(update(Submission).values(status="accepted"))
    db.execute(text("UPDATE execution_jobs SET status = 'done'"))
    db.commit()
    world.owner.post(f"/api/assignments/{work}/similarity", json={"language": language})
    with lowest_memory() as free:
        began = time.monotonic()
        start()
        wait(lambda: db.rollback() or db.scalar(select(SimilarityRun.status)) == "done", 90)
    run = db.scalar(select(SimilarityRun))
    print(f"\n{language}: 50 programs, {(run.finished_at - run.started_at).total_seconds():.1f}s "
          f"(with worker start {time.monotonic() - began:.1f}s), "
          f"Docker memory +{free[0] - free[1]:.0f} MB")
    assert db.scalar(select(func.count()).select_from(SimilarityResult)) == 1225
    assert run.clusters and all(len(item["members"]) > 1 for item in run.clusters)
    items = world.owner.get(f"/api/similarity/runs/{run.id}/pairs",
                            params={"minimum": 60, "limit": 1}).json()
    assert items["total"] == 30 * 29 // 2 + 2 * (10 * 9 // 2)
