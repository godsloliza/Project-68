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
# ไวยากรณ์ใหม่ที่ JPlag รุ่นนี้อ่านไม่ครบหรืออ่านไม่ได้ โครงสร้างเดียวกันแต่เปลี่ยนชื่อทั้งหมด
MODERN = {
    "python": """type Pair[T] = tuple[T, T]


def {0}[T: int]({1}: list[T]) -> dict[str, int]:
    {2}: dict[str, int] = {{}}
    for {3} in {1}:
        match {3}:
            case int() if {3} > 10:
                {2}["big"] = {2}.get("big", 0) + {3}
            case 0 | 1:
                {2}["bit"] = {2}.get("bit", 0) + 1
            case _:
                {2}["other"] = ({4} := {2}.get("other", 0)) + 1
                print(f"{{{4}!r:>4}}")
    return {2}


print({0}([int({3}) for {3} in input().split()]))
""",
    "cpp": """#include <iostream>
#include <map>
#include <vector>
#include <concepts>
template<typename T> concept Num = requires(T a) {{ a + a; }};
template<Num T> auto {0}(const std::vector<T>& {1}) {{
    std::map<int, T> {2};
    for (auto&& {3} : {1}) {{
        if (auto {4} = {3} % 7; {4} > 2) {2}[{4}] += {3};
        else {2}[0] -= {3};
    }}
    auto better = []<typename U>(U a, U b) {{ return (a <=> b) > 0 ? a : b; }};
    T top{{}};
    for (auto& [key, value] : {2}) top = better(top, value);
    return top;
}}
int main() {{
    std::vector<int> {1};
    for (int {3}; std::cin >> {3};) {1}.push_back({3});
    std::cout << {0}({1});
}}
""",
    "csharp": """using System;
int[] {1} = [.. Array.ConvertAll(Console.ReadLine()!.Split(), int.Parse)];
var {2} = new Box({1});
Console.WriteLine({2}.{0}());
record Pair(int Low, int High);
class Box(int[] {3})
{{
    public required string? Name {{ get; init; }}
    public string {0}()
    {{
        var {4} = 0;
        foreach (var item in {3})
            {4} += item switch {{ > 10 and < 50 => item, 0 or 1 => 1, _ => -1 }};
        if ({3} is [var head, .., var tail] && head < tail) {4} *= 2;
        return $"{{{4}}}" + new Pair({4}, {3}.Length);
    }}
}}
""",
}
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
             for number, line in enumerate(text.split("\n"))]
    return "\n".join(lines).replace("\n\n", f"\n\n{mark} a comment\n\n")


def reordered(language: str) -> str:
    head, *functions, tail = _read(language, "one")
    return "\n".join([head, *reversed(functions), tail])


def other_loops(language: str) -> str:
    """เปลี่ยน for เป็น while โดยผลเหมือนเดิม"""
    text = original(language)
    if language == "python":
        changed = re.sub(r"( *)for (\w+) in range\((\w+)\):\n( +)",
                         r"\1\2 = -1\n\1while \2 + 1 < \3:\n\4\2 += 1\n\4", text)
    else:
        changed = re.sub(r"for \((int|size_t|std::size_t|var) (\w+) = ([^;]+); ([^;]+); [^)]+\)",
                         r"\1 \2 = \3; while (\4)", text)
    assert changed != text
    return changed


def independent(language: str) -> list[str]:
    return ["\n".join(_read(language, name)) for name in ("two", "three")]


def modern(language: str) -> list[str]:
    names = (("solve", "values", "found", "value", "rest"), ("run", "data", "box", "n", "left"))
    return [MODERN[language].format(*item) for item in names]
