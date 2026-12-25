"""โปรแกรมที่ใช้วัดความแม่นยำ และการดัดแปลงแบบต่าง ๆ

programs/<โจทย์>/a.*  โปรแกรมต้นฉบับ มีเครื่องหมาย %% คั่นส่วน และ @ ... @@ ครอบส่วนที่แยกเป็นฟังก์ชันได้
programs/<โจทย์>/b-d  เขียนแยกกันด้วยโครงสร้างอื่น   e-h (เฉพาะ grades ของ Python) เขียนแบบผู้เริ่มเรียน
"""
import json
import re
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTENSIONS = {"python": "py", "c": "c", "cpp": "cpp", "java": "java", "csharp": "cs"}
FILE_NAMES = {"python": "main.py", "c": "main.c", "cpp": "main.cpp", "java": "Main.java",
              "csharp": "Program.cs"}
PROBLEMS: dict[str, dict] = json.loads((ROOT / "problems.json").read_text(encoding="utf-8"))
OTHERS = "bcd"
BEGINNERS = "efgh"

SPLIT = re.compile(r"^(?:#|//)%%\n", re.MULTILINE)
BLOCK = re.compile(r"^( *)(?:#|//)@ ([^\n]*?) \| ([^\n]*?) \|([^\n]*)\n(.*?)^ *(?:#|//)@@\n",
                   re.MULTILINE | re.DOTALL)
TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|(?<![\w.])[A-Za-z_]\w*')
TYPES = ("int|long|double|float|char|bool|boolean|string|String|void|auto|List|Map|vector|map|"
         "Scanner|Dictionary")
DECLARED = re.compile(rf"\b(?:{TYPES})\b(?:<[\w<>, ]+>)?(?:\[,?\])*\s*[*&]?\s*([A-Za-z_]\w*)")
KEPT = {"main", "Main", "Program", "args"}
WORDS = """river stone cloud maple tiger lemon ocean piano silver garden rocket candle forest violin
marble button winter summer orange purple basket ladder mirror pencil pepper planet pocket ribbon
saddle shadow spider sugar temple ticket tunnel turtle valley velvet walnut window yellow zipper
anchor badger bridge camera carpet castle cherry copper cotton dragon engine falcon
feather""".split()


def read(problem: str, language: str, letter: str) -> str:
    path = ROOT / "programs" / problem / f"{letter}.{EXTENSIONS[language]}"
    return path.read_text(encoding="utf-8")


def clean(text: str) -> str:
    """ตัดเครื่องหมายของชุดทดลองออก เหลือโปรแกรมตามที่คนเขียน"""
    return re.sub(r"^ *(?:#|//)(?:%%|@).*\n", "", text, flags=re.MULTILINE)


# ---------- การดัดแปลง แต่ละแบบรับและคืนข้อความที่ยังมีเครื่องหมายอยู่ ----------

def comments(text: str, language: str) -> str:
    mark = "#" if language == "python" else "//"
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        out.append(line)
        if line.strip() and not line.lstrip().startswith(mark) and number % 3 == 0:
            out[-1] += f"  {mark} step {number}"
    return "\n".join(out) + "\n"


def renamed(text: str, language: str) -> str:
    code = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)
    if language == "python":
        found = re.findall(r"\bdef (\w+)", code)
        for names in re.findall(r"\bdef \w+\((.*?)\)", code):
            found += re.findall(r"\w+", names)
        for names in re.findall(r"^\s*([\w, ]+?) = ", code, re.MULTILINE):
            found += re.findall(r"\w+", names)
        found += re.findall(r"\bfor (\w+) in", code)
    else:
        found = DECLARED.findall(code)
    names = [name for name in dict.fromkeys(found) if name not in KEPT]
    assert len(names) <= len(WORDS)
    new = {name: word.title() if name[0].isupper() else word
           for name, word in zip(names, WORDS, strict=False)}
    return TOKEN.sub(lambda word: new.get(word[0], word[0]), text)


def reordered(text: str, language: str) -> str:
    head, *functions, tail = SPLIT.split(text)
    mark = "#%%\n" if language == "python" else "//%%\n"
    return mark.join([head, *reversed(functions), tail])


def loops(text: str, language: str) -> str:
    """for ที่นับเลขกลายเป็น while"""
    lines = text.splitlines()
    pattern = (r"( *)for (\w+) in range\((.*)\):" if language == "python"
               else r"( *)for \((\w.* = .*); (.*); (.*)\) \{")
    while (at := next((i for i, line in enumerate(lines) if re.fullmatch(pattern, line)), -1)) >= 0:
        space, *parts = re.fullmatch(pattern, lines[at]).groups()
        if language == "python":
            end = at + 1
            while end < len(lines) and (not lines[end].strip()
                                        or lines[end].startswith(space + " ")):
                end += 1
            while not lines[end - 1].strip():
                end -= 1
            name, limits = parts
            first, last, step = _limits(limits)
            sign = ">" if step.startswith("-") else "<"
            lines[at:end] = [f"{space}{name} = {first}", f"{space}while {name} {sign} {last}:",
                             *lines[at + 1:end], f"{space}    {name} += {step}"]
        else:
            end = lines.index(space + "}", at)
            begin, condition, step = parts
            lines[at:end] = [f"{space}{begin};", f"{space}while ({condition}) {{",
                             *lines[at + 1:end], f"{space}    {step};"]
    return "\n".join(lines) + "\n"


def _limits(text: str) -> tuple[str, str, str]:
    parts, depth = [""], 0
    for letter in text:
        depth += (letter in "([") - (letter in ")]")
        if letter == "," and depth == 0:
            parts.append("")
        else:
            parts[-1] += letter
    parts = [part.strip() for part in parts]
    if len(parts) == 1:
        parts.insert(0, "0")
    return parts[0], parts[1], parts[2] if len(parts) > 2 else "1"


def inserted(text: str, language: str) -> str:
    """แทรกคำสั่งที่ไม่มีผลต่อคำตอบ หลังทุกสามคำสั่ง"""
    python = language == "python"
    depth = 8 if language in ("java", "csharp") else 4
    head, *segments = SPLIT.split(text)
    out, seen, number = [], 0, 0
    for segment in segments:
        lines = []
        for line in segment.splitlines():
            lines.append(line)
            body = line.strip()
            space = line[:len(line) - len(line.lstrip())]
            plain = (body and not body.endswith((":", ",", "(", "[")) if python
                     else body.endswith(";"))
            if (not plain or len(space) < depth
                    or re.match(r"(return|break|continue|#|//)", body)):
                continue
            seen += 1
            if seen % 3:
                continue
            number += 1
            lines += [space + extra for extra in _extra(python, number)]
        out.append("\n".join(lines) + "\n")
    return ("#%%\n" if python else "//%%\n").join([head, *out])


def _extra(python: bool, number: int) -> list[str]:
    name = f"check{number}"
    if python:
        return ([f"{name} = {number} + 1", f"{name} = {name} * 2"] if number % 2
                else [f"{name} = {number}", f"if {name} > 100:", f"    {name} = 0"])
    return ([f"int {name} = {number} + 1;", f"{name} = {name} * 2;"] if number % 2
            else [f"int {name} = {number};", f"if ({name} > 100) {{", f"    {name} = 0;", "}"])


def split(text: str, language: str) -> str:
    """ย้ายส่วนหนึ่งของฟังก์ชันหลักออกไปเป็นฟังก์ชันใหม่"""
    found = BLOCK.search(text)
    space, call, signature, ending, body = found.groups()
    outer = " " * (len(space) - 4)
    lines = [outer + signature, *body.rstrip("\n").split("\n")]
    ending = ending.strip().removesuffix("}").strip()
    if ending:
        lines.append(space + ending)
    if language != "python":
        lines.append(outer + "}")
    text = text[:found.start()] + f"{space}{call}\n" + text[found.end():]
    *before, tail = SPLIT.split(text)
    mark = "#%%\n" if language == "python" else "//%%\n"
    gap = "\n\n\n" if language == "python" else "\n\n"
    return mark.join([*before, "\n".join(lines) + gap, tail])


type Change = Callable[[str, str], str]
KINDS: dict[str, tuple[str, tuple[Change, ...]]] = {
    "comments": ("ใส่คอมเมนต์", (comments,)),
    "renamed": ("เปลี่ยนชื่อทั้งหมด", (renamed,)),
    "reordered": ("สลับลำดับฟังก์ชัน", (reordered,)),
    "loops": ("เปลี่ยน for เป็น while", (loops,)),
    "inserted": ("แทรกคำสั่งที่ไม่มีผล", (inserted,)),
    "split": ("แยกฟังก์ชัน", (split,)),
    "light": ("ผสม: ชื่อ ลำดับ คอมเมนต์", (reordered, renamed, comments)),
    "heavy": ("ผสมทุกแบบ", (reordered, split, loops, inserted, renamed, comments)),
}


def copied(problem: str, language: str, kind: str) -> str:
    text = read(problem, language, "a")
    for change in KINDS[kind][1]:
        text = change(text, language)
    return clean(text)


def original(problem: str, language: str) -> str:
    return clean(read(problem, language, "a"))


def everything(problem: str, language: str) -> dict[str, str]:
    """ทุกโปรแกรมของโจทย์และภาษานี้ ตัวอักษรเดียวคือเขียนแยกกัน นอกนั้นคือฉบับดัดแปลงของ a"""
    letters = OTHERS + (BEGINNERS if (problem, language) == ("grades", "python") else "")
    return ({"a": original(problem, language)}
            | {letter: read(problem, language, letter) for letter in letters}
            | {kind: copied(problem, language, kind) for kind in KINDS})
