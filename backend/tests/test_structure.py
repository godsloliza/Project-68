"""ตัวอ่านโครงสร้างใน sandbox จริง ทุกภาษา"""
import pytest

from worker import images, structure

if images.missing():
    pytest.skip("ยังไม่มี image ของ sandbox: python -m worker.images", allow_module_level=True)

NAMES = {"python": "a.py", "c": "a.c", "cpp": "a.cpp", "java": "Main.java", "csharp": "P.cs"}
# is_prime มีลูปและเงื่อนไข fact เรียกตัวเอง แล้วใช้ทั้งคู่ในลูปซ้อน
GOOD = {
    "python": """
def is_prime(n):
    for d in range(2, n):
        if n % d == 0:
            return False
    return n > 1

def fact(n):
    if n < 2:
        return 1
    return n * fact(n - 1)

for i in range(3):
    for j in range(4):
        print(is_prime(i), fact(j))
""",
    "c": """#include <stdio.h>
int fact(int n);
int is_prime(int n) { for (int d = 2; d < n; d++) { if (n % d == 0) return 0; } return n > 1; }
int fact(int n) { if (n < 2) return 1; return n * fact(n - 1); }
int main(void) { for (int i = 0; i < 3; i++) { for (int j = 0; j < 4; j++) {
  printf("%d %d", is_prime(i), fact(j)); } } return 0; }
""",
}
GOOD["cpp"] = GOOD["c"]
GOOD["java"] = """class Main {
static boolean is_prime(int n) { for (int d = 2; d < n; d++) { if (n % d == 0) return false; }
  return n > 1; }
static int fact(int n) { if (n < 2) return 1; return n * fact(n - 1); }
public static void main(String[] a) { for (int i = 0; i < 3; i++) { for (int j = 0; j < 4; j++) {
  System.out.println(is_prime(i) + " " + fact(j)); } } } }
"""
GOOD["csharp"] = GOOD["java"].replace("boolean", "bool").replace("main(String", "Main(string")\
    .replace("System.out.println", "System.Console.WriteLine")
PRINT = {"python": "print", "c": "printf", "cpp": "printf", "java": "println",
         "csharp": "Console.WriteLine"}
LANGUAGES = list(NAMES)


def wanted(kind: str, name: str = "") -> dict:
    return {"kind": kind, "name": name, "deduct": 0, "hidden": False}


ALL = [wanted("function", "is_prime"), wanted("function", "Is_prime"), wanted("recursion"),
       wanted("recursion", "fact"), wanted("recursion", "is_prime"), wanted("loop"),
       wanted("nested_loop"), wanted("condition"), wanted("no_call", "sorted")]
EXPECTED = [True, False, True, True, False, True, True, True, True]


def check(language, programs, elements=(), references=(), base=None):
    name = NAMES[language]
    found = structure.check(
        language, {key: {name: text.encode()} for key, text in enumerate(programs)},
        {name: base.encode()} if base else {}, [{name: text.encode()} for text in references],
        list(elements))
    assert len(found) == len(programs)
    return [found[key] for key in range(len(programs))]


@pytest.mark.parametrize("language", LANGUAGES)
def test_elements_and_reference(language):
    good = GOOD[language]
    middle = good.index("fact(n - 1)") - 8
    renamed = good.replace("is_prime", "check").replace("(n", "(num").replace(" n ", " num ")
    same, cut, other, empty = check(
        language, [good, good[:middle], renamed, " \n"],
        [*ALL, wanted("call", PRINT[language])], [good])
    assert (same.reference, same.elements, same.unused) == (100, [*EXPECTED, True], [])
    # โค้ดที่เขียนไม่จบและคอมไพล์ไม่ผ่าน ยังได้ส่วนที่เขียนแล้ว
    assert 20 < cut.reference < 80
    assert cut.elements[0] and cut.elements[5] and not cut.elements[6]
    assert other.elements[0] is False and other.reference > 60
    assert (empty.size, empty.reference) == (0, 0)
    assert empty.elements == [False] * 8 + [True, False]


@pytest.mark.parametrize("language", LANGUAGES)
def test_starter_code_earns_nothing(language):
    good = GOOD[language]
    given, more = check(
        language, [good, good.replace("n > 1", "n > 1 and n > 0" if language == "python"
                                      else "n > 1 && n > 0")], ALL, [good], base=good)
    assert given.size == 0 and given.reference == 0
    assert given.elements == [False] * 8 + [True]
    assert more.size > 0


JUNK = {
    "python": ('print("hi")\n', """
def is_prime(n):
    return True
    for d in range(2, n):
        if n % d == 0:
            return False
if False:
    for i in range(3):
        for j in range(4):
            print(is_prime(i), fact(j))
def helper(n):
    if n < 2:
        return 1
    return n * helper(n - 1)
# for i in range(3): fact(i)
text = '''for i in range(3): fact(i)'''
"""),
    "c": ("int main(void) { return 0; ", """for (int i = 0; i < 3; i++) { if (i) i++; } }
int helper(int n) { if (n < 2) return 1; return n * helper(n - 1); }
int is_prime(int n) { return 1; for (int d = 2; d < n; d++) { if (n % d == 0) return 0; } }
void other(void) { while (0) { helper(3); } if (0) { for (;;) { is_prime(1); } } }
// for (int i = 0; i < 3; i++) fact(i);
#if 0
int fact(int n) { if (n < 2) return 1; return n * fact(n - 1); }
#endif
"""),
}
JUNK["cpp"] = JUNK["c"]
JUNK["java"] = ("class Main { public static void main(String[] a) { ", """return;
 for (int i = 0; i < 3; i++) { if (i > 0) i++; } }
static int helper(int n) { if (n < 2) return 1; return n * helper(n - 1); }
static int is_prime(int n) { return 1; for (int d = 2; d < n; d++) { if (n % d == 0) return 0; } }
}
class Unused { int other(int n) { if (n < 2) { return 1; } return n * other(n - 1); } }
""")
JUNK["csharp"] = (JUNK["java"][0].replace("main(String", "Main(string"), JUNK["java"][1])


@pytest.mark.parametrize("language", LANGUAGES)
def test_dead_code_earns_nothing(language):
    text = "".join(JUNK[language])
    found, = check(language, [text], ALL[:8], [GOOD[language]])
    assert "helper" in found.unused
    assert found.elements[2:4] == [False, False]  # recursion อยู่ในฟังก์ชันที่ไม่มีใครเรียก
    assert found.elements[0] is False and found.elements[5:7] == [False, False]
    assert found.reference < 20


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_best_reference_counts_and_padding_does_not_help(language):
    good, junk = GOOD[language], "".join(JUNK[language])
    one, = check(language, [good], references=[junk, good])
    assert one.reference == 100
    copies = "\n".join(good.replace("is_prime", f"is_prime{n}").replace("fact", f"fact{n}")
                       for n in range(4)) if language == "python" else good
    padded, = check(language, [copies], references=[good])
    assert padded.reference <= (30 if language == "python" else 100)


@pytest.mark.parametrize(("language", "text"), [
    ("python", "n = int(input())\nfor i in range(n)\n    print(i)\n"),
    ("python", "def loop(n:\n    while n > 0:\n        n = n - 1\nloop(3)\n"),
    ("c", "int main(void) { int n = 3; for (int i = 0; i < n; i++ { printf(\"%d\", i); } }"),
    ("java", "class Main { public static void main(String[] a) { "
             "for (int i = 0; i < 3; i++ { System.out.println(i); } } }"),
])
def test_a_loop_with_a_typing_mistake_is_still_seen(language, text):
    found, nothing = check(language, [text, "for"], [wanted("loop"), wanted("nested_loop")])
    assert found.elements == [True, False] and nothing.elements == [False, False]


def test_classes_and_methods():
    text = """
class Stack:
    def __init__(self):
        self.items = []
    def push(self, x):
        self.items.append(x)
    def never(self):
        for x in self.items:
            print(x)
class Empty:
    pass
s = Stack()
s.push(1)
"""
    found, = check("python", [text], [
        wanted("class", "Stack"), wanted("class", "Empty"), wanted("class"),
        wanted("function", "push"), wanted("call", "append"), wanted("loop"),
        wanted("function", "__init__")])
    assert found.elements == [True, False, True, True, True, False, True]
    assert found.unused == ["never"]


def test_hostile_input_is_survived():
    deep = "x = " + "(" * 20_000 + "1" + ")" * 20_000
    long = "if x:\n" * 200
    bad = check("python", [deep, long, "\x01\x02 def ((", "é = 1\nprint(é)"], ALL,
                [GOOD["python"]])
    assert all(item.reference < 20 for item in bad)
