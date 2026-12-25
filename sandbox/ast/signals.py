"""ข้อมูลประกอบที่อธิบายได้ว่าโค้ดสองชุดคล้ายกันตรงไหน อ่านจากต้นไม้เดียวกับ compare.py ไม่รันโค้ด

หน่วยที่ใช้คือ "คำสั่ง" ที่แทนชื่อที่นักศึกษาตั้งเองด้วยเครื่องหมายเดียวกัน แต่คงชื่อของไลบรารี ตัวเลข และตัวดำเนินการไว้
การเปลี่ยนชื่อ สลับฟังก์ชัน แทรกบรรทัด แยกฟังก์ชัน หรือเปลี่ยน for เป็น while จึงเหลือคำสั่งส่วนใหญ่เหมือนเดิม
"""
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from compare import LITERALS, LOOPS, SKIP, TYPES

FUNCTIONS = {"function_definition", "method_declaration", "local_function_statement",
             "constructor_declaration", "destructor_declaration", "lambda", "lambda_expression"}
NAMED = FUNCTIONS - {"lambda", "lambda_expression"}
CLASSES = {"class_definition", "class_specifier", "struct_specifier", "class_declaration",
           "struct_declaration", "record_declaration", "interface_declaration",
           "enum_declaration", "enum_specifier"}
CALLS = {"call", "call_expression", "method_invocation", "invocation_expression"}
BRANCHES = {"if_statement", "elif_clause", "switch_statement", "switch_expression",
            "match_statement", "conditional_expression", "ternary_expression"}
DECLARATIONS = {"declaration", "field_declaration", "local_variable_declaration",
                "local_declaration_statement", "variable_declaration", "property_declaration"}
STRINGS = {"string", "string_literal", "raw_string_literal", "interpolated_string_expression",
           "verbatim_string_literal", "char_literal", "character_literal", "concatenated_string"}
PLAIN = 3  # คำสั่งที่มีส่วนประกอบไม่เกินนี้ เช่น v = 0 พบได้ทุกโปรแกรม
COMMENT = 12  # คอมเมนต์สั้นกว่านี้ไม่บอกอะไร


@dataclass
class Function:
    name: str
    line: int
    statements: Counter = field(default_factory=Counter)
    end: int = 0


@dataclass
class Facts:
    statements: Counter = field(default_factory=Counter)
    places: dict[tuple, list[tuple[int, int, int]]] = field(default_factory=dict)
    functions: list[Function] = field(default_factory=list)
    names: set[str] = field(default_factory=set)  # ชื่อที่นักศึกษาตั้งเอง
    flow: list[str] = field(default_factory=list)  # ลำดับของลูป เงื่อนไข และการเรียกใช้
    comments: set[str] = field(default_factory=set)
    strings: set[str] = field(default_factory=set)


def _text(node) -> str:
    return node.text.decode(errors="replace")


def _walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def _last_name(node):
    """ชื่อท้ายสุดของสิ่งที่ถูกเรียก เช่น join ใน ",".join"""
    while node is not None:
        inner = None
        for part in ("attribute", "field", "name"):
            inner = inner or node.child_by_field_name(part)
        if inner is None:
            return node if "identifier" in node.type else None
        node = inner
    return None


def _called(node):
    return _last_name(node.child_by_field_name("function") or node)


def _declared(node):
    """ตามตัวประกาศไปถึงชื่อ เช่น *a[10] ของ C"""
    while node is not None and "identifier" not in node.type:
        node = node.child_by_field_name("declarator") or node.child_by_field_name("name") or next(
            (child for child in node.named_children
             if "declarator" in child.type or child.type == "identifier"), None)
    return node


def _own_names(root) -> set[str]:
    found = set()
    for node in _walk(root):
        kind = node.type
        target = None
        if kind in NAMED or kind in CLASSES:
            target = _declared(node.child_by_field_name("name")
                               or node.child_by_field_name("declarator"))
        elif "declarator" in kind and kind != "function_declarator":
            target = _declared(node)
        elif kind in ("parameter_declaration", "formal_parameter", "parameter",
                      "property_declaration", "typed_parameter", "default_parameter"):
            target = _declared(node)
        elif kind in ("assignment", "for_statement", "for_in_clause", "enhanced_for_statement",
                      "foreach_statement", "for_range_loop", "named_expression"):
            left = node.child_by_field_name("left") or node.child_by_field_name("name") or (
                node.child_by_field_name("declarator"))
            for part in _walk(left) if left is not None else ():
                if part.type == "attribute":
                    part = part.child_by_field_name("attribute")
                if part.type == "identifier" and part.parent.type != "subscript":
                    found.add(_text(part))
        elif kind in ("parameters", "lambda_parameters"):
            found |= {_text(part) for part in node.named_children if part.type == "identifier"}
        if target is not None:
            found.add(_text(target))
    return found - {"self", "this", "main", "Main", "args", "cls"}


class Reader:
    def __init__(self, own: set[str]):
        self.own = own

    def tokens(self, node, out: list[str]) -> None:
        """คำสั่งหนึ่งคำสั่งในรูปที่ไม่ขึ้นกับชื่อ"""
        kind = node.type
        if kind in SKIP or kind == "block" or kind == "compound_statement":
            return
        if kind in TYPES:
            return
        if kind in STRINGS:
            out.append("s")
            return
        if "identifier" in kind:
            name = _text(node)
            parent = node.parent
            member = parent is not None and (
                parent.child_by_field_name("attribute") == node
                or parent.child_by_field_name("field") == node
                or parent.type in ("member_access_expression", "method_invocation", "field_access")
                and parent.child_by_field_name("name") == node)
            called = parent is not None and parent.type in CALLS and (
                parent.child_by_field_name("function") == node)
            out.append(name if (member or called) and name not in self.own else "v")
            return
        if kind in LITERALS or kind.endswith("literal") or kind in ("integer", "float"):
            out.append(_text(node))
            return
        if kind in ("update_expression", "postfix_unary_expression", "prefix_unary_expression",
                    "augmented_assignment", "augmented_assignment_expression"):
            text = "".join(_text(node).split())
            for sign in "+-":
                if sign * 2 in text or text.endswith(f"{sign}=1"):
                    out += ["v", "step", sign]
                    return
        if not node.children:
            if node.is_named or kind not in "(){}[];,.":
                out.append(kind)
            return
        for child in node.children:
            self.tokens(child, out)

    def one(self, *nodes, head: str = "") -> tuple[str, ...]:
        out = [head] if head else []
        for node in nodes:
            if node is not None:
                self.tokens(node, out)
        # x = x + 1 กับ x += 1 คือคำสั่งเดียวกัน
        if len(out) == 5 and out[0] == out[2] == "v" and out[1] == "=" and (
                out[3] in "+-" and out[4] == "1"):
            out = ["v", "step", out[3]]
        return tuple(out)


def _pieces(node, reader: Reader):
    """คำสั่งของโหนดนี้ ไม่รวมคำสั่งที่ซ้อนอยู่ข้างใน ลูปแตกเป็นค่าเริ่ม เงื่อนไข และการขยับ"""
    kind = node.type
    get = node.child_by_field_name
    if kind == "for_statement" and get("right") is not None:  # Python
        right = get("right")
        head = _text(right.child_by_field_name("function")) if right.type == "call" and (
            right.child_by_field_name("function")) else ""
        if head == "range":
            given = right.child_by_field_name("arguments").named_children
            start = reader.one(given[0]) if len(given) > 1 else ("0",)
            stop = reader.one(given[1] if len(given) > 1 else given[0]) if given else ()
            yield ("v", "=", *start)
            yield ("?", "v", "<", *stop)
            if len(given) < 3:
                yield ("v", "step", "+")
        else:
            yield reader.one(right, head="each")
    elif kind == "for_statement":
        for part, head in (("initializer", ""), ("init", ""), ("condition", "?"), ("update", "")):
            if get(part) is not None:
                yield reader.one(get(part), head=head)
    elif kind in ("enhanced_for_statement", "for_range_loop", "foreach_statement"):
        yield reader.one(get("value") or get("right"), head="each")
    elif kind in ("while_statement", "do_statement", "if_statement", "elif_clause"):
        yield reader.one(get("condition"), head="?")
    elif kind in ("switch_statement", "switch_expression", "match_statement"):
        yield reader.one(get("condition") or get("value") or get("subject"), head="switch")
    elif kind in ("expression_statement", "return_statement", "throw_statement",
                  "raise_statement", "assert_statement") or kind in DECLARATIONS:
        yield reader.one(node)


def read(roots: list, given: Facts | None = None) -> Facts:
    """given คือโค้ดตั้งต้นที่แจก สิ่งที่อยู่ในนั้นไม่นับ"""
    given = given or Facts()
    facts, own = Facts(), set()
    for root in roots:
        own |= _own_names(root)
    facts.names = {name for name in own if name not in given.names}
    reader = Reader(own)
    for number, root in enumerate(roots, 1):
        stack = [(root, None)]
        while stack:
            node, function = stack.pop()
            kind = node.type
            if "comment" in kind:
                words = " ".join(_text(node).strip("#/* \n").split())
                if len(words) >= COMMENT and words not in given.comments:
                    facts.comments.add(words)
                continue
            if kind in STRINGS:
                text = _text(node)
                if len(text) >= COMMENT and text not in given.strings:
                    facts.strings.add(text)
            if kind in SKIP:
                continue
            if kind in NAMED:
                target = _declared(node.child_by_field_name("name")
                                   or node.child_by_field_name("declarator"))
                function = Function(_text(target) if target is not None else "",
                                    node.start_point[0] + 1, end=node.end_point[0] + 1)
                facts.functions.append(function)
            if kind in LOOPS:
                facts.flow.append("loop")
            elif kind in BRANCHES:
                facts.flow.append("if")
            elif kind == "return_statement":
                facts.flow.append("return")
            elif kind in CALLS:
                name = _called(node)
                if name is not None:
                    text = _text(name)
                    facts.flow.append("own" if text in own else text)
            for piece in _pieces(node, reader):
                if piece and piece not in given.statements:
                    facts.statements[piece] += 1
                    line = node.start_point[0] + 1
                    body = node.child_by_field_name("body") or (
                        node.child_by_field_name("consequence"))
                    end = line if body is not None else node.end_point[0] + 1
                    facts.places.setdefault(piece, []).append((number, line, end))
                    if function is not None:
                        function.statements[piece] += 1
            stack.extend((child, function) for child in reversed(node.children))
    return facts


def weight(piece: tuple[str, ...]) -> int:
    return max(len(piece) - PLAIN, 0)


def total(items: Counter, common: set) -> int:
    return sum(weight(piece) * count for piece, count in items.items() if piece not in common)


def overlap(first: Counter, second: Counter, common: set = frozenset()) -> tuple[float, int]:
    """ร้อยละเทียบกับฝั่งที่สั้นกว่า เพราะโค้ดที่แทรกเพิ่มไม่ควรทำให้ค่าลดลง และจำนวนคำสั่งที่เหมือนกัน"""
    shared = first & second
    least = min(total(first, common), total(second, common))
    got = total(shared, common)
    number = sum(count for piece, count in shared.items()
                 if piece not in common and weight(piece))
    return (100 * got / least if least else 0.0), number


def order(first: list[str], second: list[str]) -> float:
    if not first or not second:
        return 0.0
    return 100 * SequenceMatcher(None, first[:600], second[:600], autojunk=False).ratio()



# ---------- ของแต่ละคู่ ----------

GENERIC = set("""result value values total count index number numbers data item items text line
lines temp first second left right average amount string array list input output answer length
size word words name start stop scanner reader""".split())


def same_functions(first: Facts, second: Facts) -> list[list]:
    """ฟังก์ชันที่เนื้อในเหมือนกันแม้ชื่อต่างกัน: ชื่อ บรรทัด ชื่อ บรรทัด ร้อยละ"""
    found = []
    for one in first.functions:
        for two in second.functions:
            size = [total(item.statements, set()) for item in (one, two)]
            if min(size) < 8:
                continue
            percent = 200 * total(one.statements & two.statements, set()) / sum(size)
            if percent >= 70:
                found.append((percent, one, two))
    used, rows = set(), []
    for percent, one, two in sorted(found, key=lambda item: (-item[0], item[1].line, item[2].line)):
        if id(one) not in used and id(two) not in used:
            used |= {id(one), id(two)}
            rows.append([one.name, one.line, two.name, two.line, round(percent)])
    return rows[:10]


def same_places(first: Facts, second: Facts, common: set, most: int) -> list[list[int]]:
    """บรรทัดของคำสั่งที่เหมือนกัน คำสั่งที่เรียงติดกันทั้งสองฝั่งรวมเป็นช่วงเดียว"""
    pairs = []
    for piece in first.places.keys() & second.places.keys():
        if piece not in common and weight(piece):
            pairs += [(*one, *two, weight(piece)) for one, two in zip(
                first.places[piece], second.places[piece], strict=False)]
    rows: list[list[int]] = []
    for file_1, start_1, end_1, file_2, start_2, end_2, size in sorted(pairs):
        last = rows[-1] if rows else None
        if last and last[0] == file_1 and last[3] == file_2 and (
                last[2] <= start_1 <= last[2] + 2 and last[5] <= start_2 <= last[5] + 2):
            last[2], last[5], last[6] = max(last[2], end_1), max(last[5], end_2), last[6] + size
        else:
            rows.append([file_1, start_1, end_1, file_2, start_2, end_2, size])
    return sorted(rows, key=lambda row: -row[6])[:most]


class Everyone:
    """สิ่งที่คนส่วนใหญ่ในห้องเขียนเหมือนกัน ไม่ใช่หลักฐานว่าคู่ใดลอกกัน ใช้เมื่อมีอย่างน้อย 5 คน"""

    LEAST = 5

    def __init__(self, everyone: list[Facts]):
        self.people = len(everyone)
        self.statements = Counter(piece for facts in everyone for piece in facts.statements)
        self.names = Counter(name for facts in everyone for name in facts.names)

    def common(self, first: Facts, second: Facts) -> set:
        """นับจากคนอื่นเท่านั้น คู่ที่ลอกกันจึงไม่ทำให้สิ่งที่ลอกกลายเป็นเรื่องปกติ"""
        others = self.people - 2
        if self.people < self.LEAST:
            return set()
        return {piece for piece in first.statements.keys() & second.statements.keys()
                if (self.statements[piece] - 2) * 2 >= others}

    def rare_names(self, first: Facts, second: Facts) -> list[str]:
        others = self.people - 2
        return sorted(name for name in first.names & second.names
                      if len(name) > 3 and name.lower() not in GENERIC
                      and (self.names[name] - 2) * 4 <= others)[:12]


def pair(first: Facts, second: Facts, everyone: Everyone, most: int) -> dict:
    common = everyone.common(first, second)
    percent, shared = overlap(first.statements, second.statements, common)
    whole, _ = overlap(first.statements, second.statements)
    return {
        "statements": round(percent, 1), "statements_all": round(whole, 1), "shared": shared,
        "flow": round(order(first.flow, second.flow), 1),
        "functions": same_functions(first, second),
        "names": everyone.rare_names(first, second),
        "comments": sorted(item[:80] for item in first.comments & second.comments)[:5],
        "places": same_places(first, second, common, most),
    }
