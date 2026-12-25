"""วัดลักษณะการเขียนของโค้ด ใช้ประเมินว่าคล้ายโค้ดที่ AI เขียนแค่ไหน อ่านโค้ดเท่านั้น ไม่รัน

    python style.py <ภาษา>

/work/new/<โฟลเดอร์>/<เลข>  โค้ดที่ส่ง     /work/base/<เลข>  โค้ดตั้งต้น

ค่าทั้งหมดเป็นสัดส่วนหรือค่าเฉลี่ย จึงไม่ขึ้นกับความยาวโดยตรง ไม่นับคอมเมนต์และบรรทัดของโค้ดตั้งต้น
ข้อความที่หลงเหลือจากการคุยกับ AI แยกไว้ต่างหาก ไม่รวมในค่าที่ใช้คำนวณ
"""
import json
import re
import sys
from collections.abc import Iterator
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from statistics import fmean, pstdev

from compare import GRAMMARS
from tree_sitter import Language, Parser

FUNCTIONS = {"function_definition", "method_declaration", "constructor_declaration",
             "local_function_statement"}
OPERATORS = {"=", "+", "-", "*", "/", "%", "<", ">", "<=", ">=", "==", "!=", "+=", "-=", "&&",
             "||"}
BINARY = {"binary_expression", "assignment_expression", "assignment", "comparison_operator",
          "binary_operator", "boolean_operator", "augmented_assignment", "init_declarator",
          "variable_declarator"}
STRINGS = {"string", "string_literal", "raw_string_literal", "verbatim_string_literal",
           "char_literal", "character_literal", "interpolated_string_expression"}
# ข้อความที่มักติดมาเมื่อคัดลอกคำตอบทั้งก้อน ตรวจเฉพาะในคอมเมนต์ docstring และบรรทัดที่อ่านเป็นโค้ดไม่ได้
# คำที่คนเขียนเองบ่อย เช่น here is the loop หรือ ai ในเกม ต้องมีคำอื่นประกอบจึงนับ
_WORK = r"(?:code|solution|program|script|implementation)"
_TOOL = r"(?:chat ?gpt|gpt-?\d|claude|gemini|copilot|deepseek)"
_TH_WORK = r"(?:ซอร์ส)?(?:โค้ด|โค๊ด|โปรแกรม)"
TRACES = re.compile("|".join((
    r"^\W*```",
    r"\bas an ai\b", r"\bai[- ]generated\b", r"\b(?:chat ?gpt|github copilot)",
    rf"\b(?:generated|written|created|made|coded|produced|assisted) (?:by|with|using) (?:an? )?"
    rf"(?:google |anthropic |microsoft )?(?:ai\b|{_TOOL})",
    r"^\W*(?:certainly|sure|absolutely|of course)(?: thing)?!",
    r"^\W*(?:certainly|sure|absolutely|of course)(?: thing)?, (?:here|below|i can|i'll|let me)\b",
    rf"\bhere(?:'s| is) (?:the|a|an|your) .{{0,60}}\b{_WORK}\b",
    r"\bhere(?:'s| is) how you can\b",
    rf"\bbelow is (?:the|a|an|your) .{{0,60}}\b{_WORK}\b",
    r"^\W*(?:i )?hope this helps", r"\blet me know if (?:you|anything)\b",
    r"\bfeel free to (?:ask|modify|adjust|reach)\b", r"\bas you requested\b",
    rf"\bi(?:'ve| have) (?:updated|modified|fixed|corrected|improved) (?:the|your) {_WORK}\b",
    r"^\W*(?:แน่นอน|ได้เลย|ได้)(?:ครับ|ค่ะ|คะ)",
    r"นี่คือ(?:ตัวอย่าง)?(?:ซอร์ส)?(?:โค้ด|โค๊ด)(?!ของ(?:ผม|ฉัน|หนู|เรา|กลุ่ม))",
    r"นี่คือตัวอย่างโปรแกรม",
    rf"(?:ต่อไปนี้|ด้านล่าง(?:นี้)?)\s*(?:คือ|เป็น)(?:ตัวอย่าง)?{_TH_WORK}",
    rf"{_TH_WORK}.{{0,40}}ที่คุณ(?:ขอ|ต้องการ)",
    r"หวังว่า.{0,20}(?:ช่วย(?:คุณ)?ได้|ช่วยคุณ|เป็นประโยชน์)",
    r"(?:หาก|ถ้า)(?:คุณ)?(?:มีคำถาม|มีข้อสงสัย|ต้องการให้(?:อธิบาย|ปรับ|แก้|ช่วย))",
    rf"(?:เขียน|สร้าง|ทำ)(?:ขึ้น)?(?:โดย|ด้วย|จาก)\s*(?:{_TOOL}|ai\b|เอไอ)",
    rf"(?:ใช้|ถาม|ให้|จาก)\s*{_TOOL}",
    rf"(?:{_TOOL}|\bai|เอไอ)\s*(?:ช่วย)?(?:เขียน|สร้าง)(?:โค้ด|โค๊ด|โปรแกรม|ให้|ส่วนนี้|ทั้งหมด)",
)), re.IGNORECASE | re.ASCII)  # ASCII: ตัวอักษรไทยที่ติดกับคำอังกฤษถือเป็นขอบคำ
MAX_TRACES = 5
ALONE = {"expression_statement", "module", "block"}  # ข้อความลอย ๆ ที่ไม่ได้ถูกใช้ในโค้ด


def walk(root) -> Iterator[tuple[object, int]]:
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        yield node, depth
        stack.extend((child, depth + 1) for child in reversed(node.children))


def share(part: float, whole: float) -> float:
    return part / whole if whole else 0.0


class Program:
    """สิ่งที่นับได้จากทุกไฟล์ของการส่งหนึ่งครั้ง"""

    def __init__(self, given: set[str]):
        self.given = given
        self.lines: list[str] = []
        self.blank = self.nodes = self.broken = self.functions = 0
        self.spaced = self.operators = self.commas = self.after_comma = 0
        self.tokens = self.literals = 0
        self.depths: list[int] = []
        self.names: list[str] = []
        self.spans: list[int] = []
        self.traces: list[dict] = []

    def add(self, number: int, source: bytes, root) -> None:
        raw = source.decode(errors="replace").splitlines()
        own = {at for at, line in enumerate(raw) if " ".join(line.split()) not in self.given}
        comments: set[int] = set()
        notes: set[int] = set()  # docstring ค้นข้อความได้ แต่ยังนับเป็นโค้ดในค่าอื่น
        cut = bytearray(source)
        for node, depth in walk(root):
            row = node.start_point[0]
            if "comment" in node.type:
                comments.update(range(row, node.end_point[0] + 1))
                for at in range(node.start_byte, node.end_byte):
                    if cut[at] not in b"\r\n":
                        cut[at] = 32
                continue
            if row not in own:
                continue
            if node.type == "ERROR" or node.is_missing:
                self.broken += 1
                comments.update(range(row, node.end_point[0] + 1))
            self.nodes += 1
            if node.type in FUNCTIONS:
                self.functions += 1
                self.spans.append(node.end_point[0] - row + 1)
            if node.type in STRINGS:
                self.literals += 1
                if node.parent is not None and node.parent.type in ALONE:
                    notes.update(range(row, node.end_point[0] + 1))
            if node.children:
                continue
            self.tokens += 1
            self.depths.append(depth)
            self._leaf(node, source)
        for at in sorted((comments | notes) & own):
            if at < len(raw) and TRACES.search(raw[at]) and len(self.traces) < MAX_TRACES:
                self.traces.append(
                    {"file": number, "line": at + 1, "text": raw[at].strip()[:120]})
        shown = bytes(cut).decode(errors="replace").splitlines()
        for at, line in enumerate(shown):
            if at not in own:
                continue
            if line.strip():
                self.lines.append(line.rstrip("\r\n"))
            elif at not in comments:
                self.blank += 1

    def _leaf(self, node, source: bytes) -> None:
        after = source[node.end_byte:node.end_byte + 1]
        if node.type in OPERATORS and node.parent is not None and node.parent.type in BINARY:
            self.operators += 1
            self.spaced += source[node.start_byte - 1:node.start_byte].isspace() and after.isspace()
        elif node.type == ",":
            self.commas += 1
            self.after_comma += after.isspace()
        elif node.type == "identifier":
            self.names.append(node.text.decode(errors="replace"))

    def features(self) -> dict[str, float]:
        code = [line.strip() for line in self.lines]
        widths = [len(line) for line in code] or [0]
        indents = [line[:len(line) - len(line.lstrip())] for line in self.lines]
        deep = [indent for indent in indents if indent]
        spaces = [indent for indent in deep if "\t" not in indent]
        names = set(self.names)
        long = [name for name in names if len(name) > 1]
        count = len(code)
        return {
            "line_mean": fmean(widths), "line_spread": pstdev(widths),
            "line_long": share(sum(width > 79 for width in widths), count),
            "blank": share(self.blank, self.blank + count),
            "tab_indent": share(sum("\t" in indent for indent in deep), len(deep)),
            "indent_four": share(sum(len(indent) % 4 == 0 for indent in spaces), len(spaces)),
            "trailing_space": share(sum(line != line.rstrip() for line in self.lines), count),
            "lone_brace": share(sum(line == "{" for line in code), count),
            "many_on_line": share(
                sum(line.count(";") > 1 and not line.startswith("for") for line in code), count),
            "operator_space": share(self.spaced, self.operators),
            "comma_space": share(self.after_comma, self.commas),
            "name_length": fmean(map(len, names)) if names else 0.0,
            "name_single": share(sum(len(name) == 1 for name in self.names), len(self.names)),
            "name_snake": share(sum("_" in name.strip("_") for name in long), len(long)),
            "name_camel": share(
                sum(name[0].islower() and name.lower() != name and "_" not in name
                    for name in long), len(long)),
            "name_reuse": share(len(self.names), len(names)) ** 0.5,
            "tokens_per_line": share(self.tokens, count),
            "depth_mean": fmean(self.depths) if self.depths else 0.0,
            "functions": share(self.functions * 10, count),
            "function_lines": fmean(self.spans) ** 0.5 if self.spans else 0.0,
            "strings": share(self.literals * 10, self.tokens),
        }

    def result(self) -> dict:
        return {"lines": len(self.lines), "tokens": self.tokens,
                "broken": round(share(self.broken, self.nodes), 4), "traces": self.traces,
                "features": {name: round(value, 5) for name, value in self.features().items()}}


def files(folder: Path) -> list[Path]:
    return sorted(folder.iterdir(), key=lambda path: int(path.stem)) if folder.is_dir() else []


def main() -> None:
    grammar = import_module(f"tree_sitter_{GRAMMARS[sys.argv[1]]}")
    parser, work = Parser(Language(grammar.language())), Path("/work")
    # บรรทัดสั้น เช่น } พบได้ทุกโปรแกรม จึงไม่ถือว่ามาจากโค้ดตั้งต้น
    given = {text for path in files(work / "base")
             for line in path.read_bytes().decode(errors="replace").splitlines()
             if len(text := " ".join(line.split())) > 3}
    programs = {}
    for folder in sorted((work / "new").iterdir()):
        program = Program(given)
        for number, path in enumerate(files(folder), 1):
            source = path.read_bytes()
            program.add(number, source, parser.parse(source).root_node)
        programs[folder.name] = program.result()
    with open("/work/result.json", "w", encoding="utf-8") as out:
        json.dump({"version": version("tree-sitter"), "programs": programs}, out)


if __name__ == "__main__":
    main()
