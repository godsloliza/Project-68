"""เทียบโครงสร้างโปรแกรม (AST) ทุกคู่ อ่านโค้ดเท่านั้น ไม่รัน

    python compare.py <ภาษา> <โหนดขั้นต่ำ> [โฟลเดอร์ที่ต้องการบรรทัดที่ตรงกัน ...]

แต่ละโปรแกรมกลายเป็นต้นไม้ที่ตัดชื่อ ค่าคงที่ ชนิดข้อมูล วงเล็บ และคอมเมนต์ออก แล้วหา "กิ่ง" ที่เหมือนกันทุกโหนด
จากใหญ่ไปเล็ก ความคล้าย = โหนดที่อยู่ในกิ่งที่ตรงกันของทั้งสองฝั่ง หารด้วยโหนดทั้งหมดของทั้งสองฝั่ง
"""
import json
import sys
import time
from collections import Counter
from importlib import import_module
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

from tree_sitter import Language, Parser

GRAMMARS = {"python": "python", "c": "c", "cpp": "cpp", "java": "java", "csharp": "c_sharp"}
SECONDS = 90  # เวลารวมของการเทียบทุกคู่
MAX_MATCHES = 60  # ช่วงบรรทัดต่อคู่
EXPLAINED = 600  # คู่ที่คล้ายที่สุดเท่านี้มีข้อมูลประกอบ คู่ที่เหลือต่ำเกินกว่าจะต้องอธิบาย
OWN = 60  # ส่วนที่เหลือหลังตัดของร่วมต้องมีอย่างน้อยเท่านี้จึงพอเทียบ ค่าเดียวกับ SHORT_NODES
LOW = 20.0  # ต่ำกว่านี้ทั้งสองค่าไม่ต้องอธิบาย

# ทุกโปรแกรมมีเหมือนกัน จึงไม่บอกอะไร
SKIP = {"comment", "line_comment", "block_comment", "import_statement", "import_from_statement",
        "future_import_statement", "import_declaration", "package_declaration", "using_directive",
        "preproc_include", "using_declaration", "modifiers", "modifier", "empty_statement"}
# ห่อเฉย ๆ เอาลูกขึ้นมาแทน: ใส่หรือไม่ใส่วงเล็บและปีกกาไม่ทำให้โปรแกรมต่างกัน
UNWRAP = {"parenthesized_expression", "block", "compound_statement", "global_statement",
          "expression_statement", "declaration_list", "condition_clause", "else_clause",
          "parenthesized_variable_declarator"}
LOOPS = {"for_statement", "while_statement", "do_statement", "enhanced_for_statement",
         "for_range_loop", "foreach_statement"}
LITERALS = {"true", "false", "none", "null", "null_literal", "nullptr", "concatenated_string"}
TYPES = {"primitive_type", "type_identifier", "predefined_type", "integral_type", "void_type",
         "floating_point_type", "boolean_type", "sized_type_specifier", "implicit_type",
         "placeholder_type_specifier", "generic_type", "template_type", "generic_name",
         "array_type", "nullable_type", "qualified_name", "scoped_type_identifier"}


def label(node) -> tuple[str, bool]:
    """ชื่อที่ใช้เทียบ และจะลงไปดูลูกหรือไม่"""
    kind = node.type
    if kind in LOOPS:
        return "loop", True
    if kind in TYPES:
        return "type", False
    if "identifier" in kind:
        return "name", False
    if kind in LITERALS or kind.endswith("literal") or kind in ("string", "integer", "float",
                                                                "interpolated_string_expression"):
        return "value", False
    return kind, True


class Shapes:
    """กิ่งที่เหมือนกันทุกโหนดได้เลขเดียวกัน จึงเทียบกิ่งด้วยเลขตัวเดียว"""

    def __init__(self):
        self.ids: dict[tuple, int] = {}

    def of(self, name: str, children: list[int]) -> int:
        return self.ids.setdefault((name, *children), len(self.ids))


class Program:
    def __init__(self):
        self.size = 0
        self.branches: dict[int, list[int]] = {}  # เลขกิ่ง -> ตำแหน่งเริ่มต้น
        self.sizes: dict[int, int] = {}
        self.lines: list[tuple[int, int, int]] = []  # ไฟล์, บรรทัดแรก, บรรทัดสุดท้าย ของแต่ละโหนด
        self.broken = 0
        self.bytes = 0


def read(parser: Parser, folder: Path, shapes: Shapes, least: int, given: set[int],
         dead: set[int] = frozenset(), trees: list | None = None) -> Program:
    """dead คือเลขโหนดที่ไม่นับ ใช้กับ trees ซึ่งอ่านมาแล้วเท่านั้น"""
    program = Program()
    for number, path in enumerate(sorted(folder.iterdir(), key=lambda path: int(path.stem))):
        source = path.read_bytes()
        program.bytes += len(source)
        tree = trees[number] if trees else parser.parse(source)
        _add(program, tree.root_node, int(path.stem), shapes, least, given, dead)
    return program


def _add(program: Program, root, file: int, shapes: Shapes, least: int, given: set[int],
         dead: set[int]) -> None:
    # แต่ละชั้น: โหนด, ชื่อ, ลูกที่เหลือ, รูปทรงเต็มของลูก, ลูกที่เก็บไว้ (รูปทรง, ขนาด, บรรทัด, ลูก ๆ)
    top: tuple[list, list] = ([], [])
    stack = [("", None, iter([root]), *top)]
    while stack:
        name, node, rest, raw, kept = stack[-1]
        child = next(rest, None)
        if child is not None:
            if child.is_missing:
                program.broken += 1
                continue
            if dead and child.id in dead:
                continue
            operator = not child.is_named and node is not None and child == (
                node.child_by_field_name("operator"))
            if operator:
                raw.append(shapes.of(child.type, []))
                kept.append((raw[-1], 1, node, []))
            if not child.is_named or child.type in SKIP:
                continue
            if child.is_error:
                program.broken += child.end_byte - child.start_byte + 1
            if child.type in UNWRAP or child.is_error:
                stack.append(("", child, iter(child.children), raw, kept))  # ลูกไปอยู่กับแม่
                continue
            title, inside = label(child)
            stack.append((title, child, iter(child.children if inside else ()), [], []))
            continue
        stack.pop()
        if not name:
            continue
        shape = shapes.of(name, raw)
        parent = stack[-1]
        parent[3].append(shape)
        if shape in given:
            continue
        own = shapes.of(name, [item[0] for item in kept])
        parent[4].append((own, 1 + sum(item[1] for item in kept), node, kept))
    # วางตำแหน่งแบบแม่ก่อนลูก กิ่งหนึ่งจึงเป็นช่วงที่ติดกัน
    todo = list(reversed(top[1]))
    while todo:
        shape, size, node, children = todo.pop()
        if size >= least:
            program.branches.setdefault(shape, []).append(program.size)
            program.sizes[shape] = size
        program.lines.append((file, node.start_point[0] + 1, node.end_point[0] + 1))
        program.size += 1
        todo.extend(reversed(children))


def compare(first: Program, second: Program) -> list[tuple[int, int, int]]:
    """กิ่งที่ตรงกัน: ตำแหน่งในฝั่งแรก ฝั่งที่สอง และขนาด แต่ละโหนดใช้ได้ครั้งเดียว"""
    used = bytearray(first.size), bytearray(second.size)
    found = []
    shared = first.branches.keys() & second.branches.keys()
    for shape in sorted(shared, key=lambda shape: (-first.sizes[shape], shape)):
        size = first.sizes[shape]
        free = [[start for start in side.branches[shape] if not mark[start]]
                for side, mark in zip((first, second), used, strict=True)]
        for one, two in zip(*free, strict=False):
            used[0][one:one + size] = used[1][two:two + size] = b"\1" * size
            found.append((one, two, size))
    return found


def spans(first: Program, second: Program, found: list[tuple[int, int, int]]) -> list[list[int]]:
    """รวมกิ่งที่อยู่ติดกันทั้งสองฝั่งเป็นช่วงบรรทัดเดียว"""
    joined: list[list[int]] = []
    for one, two, size in sorted(found):
        near = joined and joined[-1][0] + joined[-1][2] == one and (
            joined[-1][1] + joined[-1][2] == two)
        if near and first.lines[one][0] == first.lines[joined[-1][0]][0] and (
                second.lines[two][0] == second.lines[joined[-1][1]][0]):
            joined[-1][2] += size
        else:
            joined.append([one, two, size])
    result = []
    for one, two, size in sorted(joined, key=lambda item: -item[2])[:MAX_MATCHES]:
        row = []
        for side, start in ((first, one), (second, two)):
            part = side.lines[start:start + size]
            row += [part[0][0], min(item[1] for item in part), max(item[2] for item in part)]
        result.append([*row, size])
    return result


def common_nodes(programs: dict[str, Program]) -> dict[str, bytearray]:
    """โหนดที่อยู่ในกิ่งซึ่งคนอื่นอย่างน้อยครึ่งห้อง (และไม่น้อยกว่า 3 คน) ก็เขียน"""
    seen = Counter(shape for item in programs.values() for shape in item.branches)
    need = max(3, (len(programs) - 1) / 2)
    marks = {}
    for name, item in programs.items():
        marks[name] = mark = bytearray(item.size)
        for shape, starts in item.branches.items():
            if seen[shape] - 1 >= need:
                size = item.sizes[shape]
                for start in starts:
                    mark[start:start + size] = b"\1" * size
    return marks


def without_common(
    first: Program, second: Program, found: list[tuple[int, int, int]], marks: list[bytearray]
) -> float:
    """ร้อยละของโครงสร้างที่ตรงกัน เมื่อไม่นับส่วนที่คนส่วนใหญ่เขียนเหมือนกัน"""
    own = [first.size - sum(marks[0]), second.size - sum(marks[1])]
    if any(any(mark) for mark in marks) and min(own) < OWN:
        return 0.0  # แทบไม่มีส่วนที่คิดเองให้เทียบ
    total = sum(own)
    same = sum(2 * size - sum(marks[0][one:one + size]) - sum(marks[1][two:two + size])
               for one, two, size in found)
    return round(100 * same / total, 2) if total else 0.0


def main() -> None:
    import signals  # ไฟล์นั้นใช้ตารางชนิดโหนดของไฟล์นี้

    language, least, detailed = sys.argv[1], int(sys.argv[2]), set(sys.argv[3:])
    deadline = time.monotonic() + SECONDS
    grammar = import_module(f"tree_sitter_{GRAMMARS[language]}")
    parser, shapes = Parser(Language(grammar.language())), Shapes()
    work = Path("/work")
    given: set[int] = set()
    given_facts = None
    if (work / "base").is_dir():
        given = set(read(parser, work / "base", shapes, least, set()).branches)
        given_facts = signals.read([parser.parse(path.read_bytes()).root_node
                                    for path in (work / "base").iterdir()])
    programs, facts = {}, {}
    for folder in sorted((work / "new").iterdir()):
        trees = [parser.parse(path.read_bytes())
                 for path in sorted(folder.iterdir(), key=lambda path: int(path.stem))]
        programs[folder.name] = read(parser, folder, shapes, least, given, trees=trees)
        facts[folder.name] = signals.read([tree.root_node for tree in trees], given_facts)
    # ส่วนที่อ่านไม่ออกเกินครึ่งถือว่าอ่านไม่ได้ เพราะที่เหลือไม่ใช่โปรแกรมของนักศึกษาจริง ๆ
    members = {}
    for name, item in programs.items():
        lost = item.broken * 2 > item.bytes
        members[name] = ["unparsable" if lost else "partial" if item.broken else "ok", item.size]
    pairs: list[list] = []
    readable = [name for name in programs if members[name][0] != "unparsable"]
    marks = common_nodes({name: programs[name] for name in readable})
    everyone = signals.Everyone([facts[name] for name in readable])
    for one, two in combinations(readable, 2):
        if time.monotonic() > deadline:
            sys.exit("timeout")
        first, second = programs[one], programs[two]
        found = compare(first, second)
        total = first.size + second.size
        percent = round(200 * sum(item[2] for item in found) / total, 2) if total else 0
        lines = spans(first, second, found) if {one, two} & detailed else []
        adjusted = without_common(first, second, found, [marks[one], marks[two]])
        pairs.append([one, two, percent, lines, adjusted, None])
    rough = {(row[0], row[1]): signals.overlap(
        facts[row[0]].statements, facts[row[1]].statements)[0] for row in pairs}
    for row in sorted(pairs, key=lambda row: -max(row[2], rough[row[0], row[1]]))[:EXPLAINED]:
        if max(row[2], rough[row[0], row[1]]) >= LOW and time.monotonic() < deadline:
            row[5] = signals.pair(facts[row[0]], facts[row[1]], everyone, MAX_MATCHES)
    json.dump({"version": version("tree-sitter"), "members": members, "pairs": pairs},
              open("/work/result.json", "w"))


if __name__ == "__main__":
    main()
