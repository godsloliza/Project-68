"""โปรแกรมสำหรับทดสอบความคล้าย: โจทย์เดียวกัน เขียนแยกกันสามแบบ และฉบับดัดแปลงของแบบแรก"""
import re
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "sandbox" / "samples" / "similarity"
EXTENSIONS = {"python": "py", "c": "c", "cpp": "cpp", "java": "java", "csharp": "cs"}
NAMES = {"scores": "items", "score": "item", "total": "acc", "groups": "boxes", "place": "spot",
         "highest": "top", "count": "size", "average": "avg_of", "histogram": "bars_of",
         "Average": "AvgOf", "Histogram": "BarsOf", "readScores": "loadAll",
         "ReadScores": "LoadAll", "read_scores": "load_all", "amount": "many"}
SPLIT = re.compile(r"[ ]*(?:#|/\*)%%(?:\*/)?\n")
SHORT = {
    "python": ["a, b = map(int, input().split())\nprint(a + b)\n",
               "x = input().split()\nprint(int(x[0]) + int(x[1]))\n"],
    "c": ['#include <stdio.h>\nint main(void) { int a, b; scanf("%d %d", &a, &b);'
          ' printf("%d", a + b); }\n'] * 2,
    "cpp": ["#include <iostream>\nint main() { int a, b; std::cin >> a >> b;"
            " std::cout << a + b; }\n"] * 2,
    "java": ["import java.util.Scanner;\npublic class Main {"
             " public static void main(String[] args) { Scanner in = new Scanner(System.in);"
             " System.out.println(in.nextInt() + in.nextInt()); } }\n"] * 2,
    "csharp": ["using System;\nclass Program { static void Main() {"
               " string[] p = Console.ReadLine().Split();"
               " Console.WriteLine(int.Parse(p[0]) + int.Parse(p[1])); } }\n"] * 2,
}


def _read(language: str, name: str) -> list[str]:
    text = (FOLDER / f"{name}.{EXTENSIONS[language]}").read_text(encoding="utf-8")
    return SPLIT.split(text)


def original(language: str) -> str:
    return "\n".join(_read(language, "one"))


def renamed(language: str) -> str:
    text = re.sub(r'"[^"]*"|\w+', lambda word: NAMES.get(word[0], word[0]), original(language))
    mark = "#" if language == "python" else "//"
    lines = [f"{line}  {mark} note {number}" if line.strip() and number % 3 == 0 else line
             for number, line in enumerate(text.split("\n"))
             if not line.startswith("#include") or True]
    return "\n".join(lines).replace("\n\n", f"\n\n{mark} a comment\n\n")


def reordered(language: str) -> str:
    head, *functions, tail = _read(language, "one")
    return "\n".join([head, *reversed(functions), tail])


def independent(language: str) -> list[str]:
    return ["\n".join(_read(language, name)) for name in ("two", "three")]
