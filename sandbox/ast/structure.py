"""ตรวจโครงสร้างของโค้ดเพื่อให้คะแนน อ่านโค้ดเท่านั้น ไม่รัน

    python structure.py <ภาษา> <โหนดขั้นต่ำ>

/work/new/<โฟลเดอร์>/<เลข>  โค้ดที่ส่ง     /work/ref/<เฉลย>/<เลข>  เฉลยอ้างอิง
/work/base/<เลข>            โค้ดตั้งต้น    /work/elements.json     ส่วนที่ผู้สอนกำหนด

ไม่นับโค้ดตั้งต้น คอมเมนต์ คำสั่งที่ไม่มีทางทำงาน และฟังก์ชันที่ไม่มีใครเรียก
ใกล้เคียงเฉลย = โหนดที่อยู่ในกิ่งที่ตรงกัน หารด้วยขนาดของฝั่งที่ใหญ่กว่า การใส่โค้ดเกินมาจึงไม่ช่วยให้ได้มากขึ้น
"""
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from compare import GRAMMARS, LOOPS, Shapes, compare
from compare import read as read_shapes
from tree_sitter import Language, Parser

FUNCTIONS = {"function_definition", "method_declaration", "constructor_declaration",
             "local_function_statement", "destructor_declaration", "operator_declaration",
             "compact_constructor_declaration", "conversion_operator_declaration"}
CLASSES = {"class_definition", "class_specifier", "struct_specifier", "class_declaration",
           "struct_declaration", "record_declaration", "interface_declaration",
           "enum_declaration", "enum_specifier", "record_struct_declaration"}
CALLS = {"call", "call_expression", "method_invocation", "invocation_expression"}
COMPREHENSIONS = {"list_comprehension", "set_comprehension", "dictionary_comprehension",
                  "generator_expression"}
CHOICES = {"if_statement", "switch_statement", "switch_expression", "match_statement"}
SHORT_CHOICES = {"conditional_expression", "ternary_expression"}
LEAVES = {"return_statement", "break_statement", "continue_statement", "raise_statement",
          "throw_statement"}
EMPTY = {"comment", "line_comment", "block_comment", "pass_statement", "empty_statement",
         "ellipsis", ";", "{", "}", "string"}
LIBRARIES = (b"System.", b"Console.", b"std::")


def walk(root, dead: set[int] = frozenset()) -> Iterator:
    stack = [root]
    while stack:
        node = stack.pop()
        if node.id in dead:
            continue
        yield node
        stack.extend(reversed(node.children))


def plain(node) -> bytes:
    """ข้อความที่ไม่สนใจการเว้นวรรค ใช้เทียบกับโค้ดตั้งต้น"""
    return b" ".join(node.text.split())


def inner(node):
    while node is not None and node.type in ("parenthesized_expression", "condition_clause"):
        node = next((child for child in node.named_children if child.type != "comment"), None)
    return node


# ---------- ชื่อ ----------

BROKEN = {"for": "loop", "while": "loop", "do": "loop", "foreach": "loop",
          "if": "choice", "switch": "choice", "match": "choice"}


def name_node(node):
    """โหนดที่เป็นชื่อของฟังก์ชันหรือคลาส"""
    found = node.child_by_field_name("name")
    if found is None:
        found = node.child_by_field_name("declarator")
        while found is not None and found.child_by_field_name("declarator") is not None:
            found = found.child_by_field_name("declarator")
        if found is not None and found.type in ("reference_declarator", "pointer_declarator"):
            found = found.named_children[-1] if found.named_children else None
            while found is not None and found.child_by_field_name("declarator") is not None:
                found = found.child_by_field_name("declarator")
    while found is not None and found.type == "qualified_identifier":
        found = found.child_by_field_name("name")
    return found


def name_of(node) -> str:
    found = name_node(node)
    return found.text.decode(errors="replace") if found is not None else ""


def call_names(node) -> tuple[str, str]:
    """ชื่อที่เรียก แบบสั้นและแบบเต็ม เช่น sqrt กับ Math.sqrt"""
    target = node.child_by_field_name("function")
    if target is None:  # Java
        name = node.child_by_field_name("name")
        owner = node.child_by_field_name("object")
        short = name.text.decode(errors="replace") if name is not None else ""
        before = owner.text.decode(errors="replace") + "." if owner is not None else ""
        return short, before + short
    full = b"".join(target.text.split())
    last = target
    for part in ("attribute", "field", "name"):
        while (deeper := last.child_by_field_name(part)) is not None:
            last = deeper
    return last.text.decode(errors="replace"), full.decode(errors="replace")


# ---------- ส่วนที่มีโอกาสทำงาน ----------

@dataclass
class Unit:
    """ฟังก์ชันหรือคลาสหนึ่งอัน และชื่อทั้งหมดที่ส่วนนี้อ้างถึง ไม่รวมส่วนที่ซ้อนอยู่ข้างใน"""

    node: object
    name: str
    parent: Unit | None
    is_class: bool = False
    special: bool = False  # ระบบเรียกให้เองเมื่อคลาสถูกใช้ เช่น constructor
    uses: set[str] = field(default_factory=set)
    calls: list[tuple[str, str]] = field(default_factory=list)


def never_runs(root) -> set[int]:
    """คำสั่งหลัง return และส่วนที่เงื่อนไขเป็นเท็จเสมอ"""
    dead: set[int] = set()
    for node in walk(root):
        ended = False
        for child in node.children:
            if child.type in FUNCTIONS or child.type == "labeled_statement" or (
                    "case" in child.type or "label" in child.type):
                ended = False if child.type not in FUNCTIONS else ended
                continue
            if ended and child.is_named:
                dead.add(child.id)
            ended = ended or child.type in LEAVES
        if node.type in ("if_statement", "while_statement", "preproc_if"):
            test = inner(node.child_by_field_name("condition"))
            if test is not None and test.text in (b"0", b"false", b"False", b"None"):
                if node.type == "preproc_if":
                    other = node.child_by_field_name("alternative")
                    dead |= {child.id for child in node.named_children if child != other}
                elif (body := node.child_by_field_name("consequence")
                      or node.child_by_field_name("body")) is not None:
                    dead.add(body.id)
    return dead


def is_special(node, name: str, language: str) -> bool:
    if language == "python":
        return name.startswith("__") and name.endswith("__")
    if node.type in ("constructor_declaration", "compact_constructor_declaration",
                     "destructor_declaration", "operator_declaration",
                     "conversion_operator_declaration"):
        return True
    head = node.text[:200]
    if language == "cpp":
        return "operator" in name or name.startswith("~") or b"override" in head
    return b"@Override" in head or b" override " in head


def units(root, language: str, dead: set[int]) -> tuple[Unit, list[Unit]]:
    top = Unit(root, "", None)
    found: list[Unit] = []
    stack = [(root, top)]
    while stack:
        node, unit = stack.pop()
        if node.id in dead:
            continue
        kind = node.type
        if kind in FUNCTIONS or (kind in CLASSES and node.child_by_field_name("body")):
            name = name_of(node)
            is_class = kind in CLASSES
            special = not is_class and (is_special(node, name, language) or (
                language == "cpp" and unit.is_class and name == unit.name))
            unit = Unit(node, name, unit, is_class, special)
            found.append(unit)
        elif kind in CALLS:
            unit.calls.append(call_names(node))
        named = name_node(node) if kind in FUNCTIONS or kind in CLASSES or (
            kind in ("function_declarator", "declaration")
            and _prototype(node)) else None
        if "identifier" in kind and not node.named_children:
            unit.uses.add(node.text.decode(errors="replace"))
        for child in reversed(node.children):
            if named is None or child != named:
                stack.append((child, unit))
            # ชื่อของตัวเองไม่นับเป็นการเรียกใช้
    return top, found


def _prototype(node) -> bool:
    """ประกาศหัวฟังก์ชันของ C ไม่ใช่การเรียกใช้"""
    return node.type == "function_declarator"


def used(top: list[Unit], found: list[Unit], language: str, keep: set[str]) -> set[int]:
    """เลขโหนดของส่วนที่มีทางถูกเรียกจากจุดเริ่มโปรแกรม หรือชื่อตรงกับที่โจทย์กำหนด"""
    live: set[int] = set()
    names: set[str] = set().union(*(unit.uses for unit in top)) if top else set()
    waiting = list(found)

    def enter(unit: Unit) -> None:
        while unit is not None and unit.parent is not None and unit.node.id not in live:
            live.add(unit.node.id)
            names.update(unit.uses)
            unit = unit.parent

    changed = True
    while changed:
        changed = False
        rest = []
        for unit in waiting:
            start = language != "python" and unit.name in ("main", "Main") and not unit.is_class
            attached = unit.special and (
                unit.parent is None or not unit.parent.is_class or unit.parent.node.id in live)
            if unit.node.id in live:
                continue
            if start or attached or unit.name in names or unit.name in keep:
                enter(unit)
                changed = True
            else:
                rest.append(unit)
        waiting = rest
    return live


# ---------- ส่วนที่ผู้สอนกำหนด ----------

def has_body(node, dead: set[int], *, constants: bool = False) -> bool:
    """มีคำสั่งจริงข้างใน ไม่ใช่โครงเปล่า constants คือนับการคืนค่าคงที่ด้วย"""
    body = node.child_by_field_name("body") or node.child_by_field_name("consequence")
    if body is None:
        return bool(node.named_children)
    for part in body.named_children or [body]:
        if part.id in dead or body.id in dead:
            continue
        if part.type == "expression_statement" and part.named_children:
            part = part.named_children[0]
        if part.type in EMPTY or part.type in ("block", "compound_statement") and (
                not part.named_children):
            continue
        if part.type == "return_statement" and not constants and not any(
                "identifier" in item.type or item.type in CALLS for item in walk(part)):
            continue
        return True
    return False


@dataclass
class Source:
    """โค้ดหนึ่งชุดที่ตัดส่วนซึ่งไม่ทำงานออกแล้ว"""

    trees: list
    dead: set[int]
    units: list[Unit]
    unused: list[str]

    def nodes(self) -> Iterator:
        for tree in self.trees:
            yield from walk(tree.root_node, self.dead)


def load(parser: Parser, folder: Path, language: str, keep: set[str]) -> Source:
    trees = [parser.parse(path.read_bytes())
             for path in sorted(folder.iterdir(), key=lambda path: int(path.stem))]
    dead: set[int] = set()
    for tree in trees:
        dead |= never_runs(tree.root_node)
    tops, found = [], []
    for tree in trees:
        top, inside = units(tree.root_node, language, dead)
        tops.append(top)
        found += inside
    live = used(tops, found, language, keep)
    gone = [unit for unit in found if unit.node.id not in live]
    dead |= {unit.node.id for unit in gone}
    return Source(trees, dead, [unit for unit in found if unit.node.id in live],
                  sorted({unit.name for unit in gone if unit.name}))


def broken_keywords(node, dead: set[int]) -> Iterator[tuple[str, str]]:
    """คำสั่งที่เขียนผิดไวยากรณ์จนตัวอ่านจัดเป็นข้อผิดพลาด เช่น for ที่ลืม : ต้องมีเนื้อหาตามหลังด้วย"""
    if node.type != "ERROR" and not (node.parent is not None and node.parent.type == "ERROR"):
        return
    children = [child for child in node.children if child.id not in dead]
    beyond, outer = [], node  # คำสั่งกับเนื้อหาของมันอาจถูกแยกไว้คนละโหนด
    while outer.type == "ERROR" and outer.parent is not None and not beyond:
        beyond = [item for item in outer.parent.named_children
                  if item.start_byte >= outer.end_byte and item.id not in dead]
        outer = outer.parent
    for at, child in enumerate(children):
        after = [item for item in children[at + 1:] if item.is_named] + beyond
        if child.type == "def" and after and after[0].type == "identifier":
            yield "def", after[0].text.decode(errors="replace")
        elif len(after) > 1 and child.type in BROKEN:
            yield BROKEN[child.type], ""


def elements(source: Source, wanted: list[dict], given: set[bytes]) -> list[bool]:
    own = [unit for unit in source.units
           if has_body(unit.node, source.dead) and plain(unit.node) not in given]
    functions = [unit for unit in own if not unit.is_class]
    classes = [unit for unit in own if unit.is_class]
    calls, depths, choice, unclosed = [], [], False, set()
    for tree in source.trees:
        stack = [(tree.root_node, 0)]
        while stack:
            node, depth = stack.pop()
            if node.id in source.dead:
                continue
            kind = node.type
            if kind in FUNCTIONS:
                depth = 0
            for what, name in broken_keywords(node, source.dead):
                if what == "def":
                    unclosed.add(name)
                elif what == "loop":
                    depths.append(depth + 1)
                else:
                    choice = True
            shaped = kind in LOOPS or kind in COMPREHENSIONS or kind in CHOICES or (
                kind in SHORT_CHOICES)
            if shaped and plain(node) not in given:
                if kind in LOOPS and has_body(node, source.dead):
                    depth += 1
                    depths.append(depth)
                elif kind in COMPREHENSIONS:
                    depth += sum(child.type == "for_in_clause" for child in node.children)
                    depths.append(depth)
                elif kind in SHORT_CHOICES or kind in CHOICES and has_body(
                        node, source.dead, constants=True):
                    choice = True
            if kind in CALLS:
                calls.append(call_names(node))
            stack.extend((child, depth) for child in node.children)
    targets = {}
    for unit in functions:
        targets.setdefault(unit.name, set()).update(
            short for short, full in unit.calls if not full.encode().startswith(LIBRARIES))

    def repeats(name: str) -> bool:
        seen, stack = set(), list(targets.get(name, ()))
        while stack:
            item = stack.pop()
            if item == name:
                return True
            if item not in seen:
                seen.add(item)
                stack.extend(targets.get(item, ()))
        return False

    def called(name: str) -> bool:
        return any(name == short or full == name or full.endswith("." + name)
                   for short, full in calls)

    def check(item: dict) -> bool:
        kind, name = item["kind"], item.get("name") or ""
        if kind == "function":
            return name in unclosed or any(unit.name == name for unit in functions)
        if kind == "class":
            return any(not name or unit.name == name for unit in classes)
        if kind == "recursion":
            return any(repeats(unit.name) for unit in functions if not name or unit.name == name)
        return {"loop": bool(depths), "nested_loop": max(depths, default=0) > 1,
                "condition": choice, "call": called(name), "no_call": not called(name)}[kind]

    return [check(item) for item in wanted]


def main() -> None:
    language, least = sys.argv[1], int(sys.argv[2])
    grammar = import_module(f"tree_sitter_{GRAMMARS[language]}")
    parser, shapes = Parser(Language(grammar.language())), Shapes()
    work = Path("/work")
    wanted = json.loads((work / "elements.json").read_text(encoding="utf-8"))
    names = {item["name"] for item in wanted
             if item["kind"] in ("function", "class", "recursion") and item.get("name")}
    given: set[int] = set()
    texts: set[bytes] = set()
    if (work / "base").is_dir():
        given = set(read_shapes(parser, work / "base", shapes, least, set()).branches)
        for path in (work / "base").iterdir():
            texts |= {plain(node) for node in walk(parser.parse(path.read_bytes()).root_node)
                      if node.named_children}
    references = []
    if (work / "ref").is_dir():
        for folder in sorted((work / "ref").iterdir()):
            source = load(parser, folder, language, names)
            names |= {unit.name for unit in source.units if unit.name}
            references.append(read_shapes(parser, folder, shapes, least, given,
                                          source.dead, source.trees))
    programs = {}
    for folder in sorted((work / "new").iterdir()):
        source = load(parser, folder, language, names)
        own = read_shapes(parser, folder, shapes, least, given, source.dead, source.trees)
        best = max((sum(item[2] for item in compare(own, other)) / max(own.size, other.size)
                    for other in references if other.size and own.size), default=0)
        programs[folder.name] = {
            "size": max(own.size - len(source.trees), 0),  # ไม่นับโหนดบนสุดของแต่ละไฟล์
            "reference": round(best * 100, 2) if references else None,
            "elements": elements(source, wanted, texts), "unused": source.unused[:20]}
    json.dump({"version": version("tree-sitter"), "programs": programs},
              open("/work/result.json", "w"))


if __name__ == "__main__":
    main()
