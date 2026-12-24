"""รันใน Docker จริง: ผลตรวจทุกแบบใน 5 ภาษา และความพยายามออกนอก sandbox"""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from worker import images
from worker.judge import Case, judge
from worker.sandbox import LABEL

if images.missing():
    pytest.skip("ยังไม่มี image ของ sandbox: python -m worker.images", allow_module_level=True)

SAMPLES = Path(__file__).resolve().parents[2] / "sandbox" / "samples"
MAIN = {"python": "main.py", "c": "main.c", "cpp": "main.cpp", "java": "Main.java",
        "csharp": "Program.cs"}


def run(language, files, *tests, seconds=1.0, memory=64):
    if isinstance(files, (str, bytes)):
        files = {MAIN[language]: files}
    files = {name: code.encode() if isinstance(code, str) else code
             for name, code in files.items()}
    cases = [Case(i, i, given, expected, False, 1, "trim", None)
             for i, (given, expected) in enumerate(tests or [("", "")], 1)]
    return judge(language, files, cases, time_limit=seconds, memory_mb=memory)


def samples():
    for item in json.loads((SAMPLES / "cases.json").read_text("utf-8")):
        if item["verdict"] == "TOTAL_TIMEOUT":
            continue
        yield item["lang"], item
        if item["lang"] == "c":
            yield "cpp", item


def test_every_sample_gets_its_verdict():
    def one(sample):
        language, item = sample
        code = (SAMPLES / item["file"]).read_text("utf-8")
        if language == "cpp":
            code = code.replace("char *p = malloc", "char *p = (char *)malloc")
        result = run(language, code, *((t["input"], t["expected"]) for t in item["tests"]))
        return language, item["file"], result.verdict, item["verdict"].lower()

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, samples()))
    assert len(results) == 30
    assert [r for r in results if r[2] != r[3]] == []


# ---------- Java และ C# ----------

def java(body: str, more: str = "") -> str:
    return (f"import java.io.*; import java.nio.file.*; import java.util.*;\npublic class Main {{ "
            f"{more} public static void main(String[] args) throws Exception {{ {body} }} }}")


MANAGED = {
    "accepted": (
        java("var s = new Scanner(System.in); System.out.println(s.nextInt() + s.nextInt() + "
             '" ก");'),
        "var a = Console.ReadLine()!.Split().Select(int.Parse).ToArray(); "
        'Console.WriteLine($"{a[0] + a[1]} ก");'),
    "wrong_answer": (java("System.out.println(8);"), "Console.WriteLine(8);"),
    "compile_error": (java("int x = ;"), "int x = ;"),
    "runtime_error": [
        (java("System.out.println(args[5]);"), "Console.WriteLine(args[5]);"),
        (java("System.exit(3);"), "Environment.Exit(3);"),
        # ไม่มี shell ให้เรียกแทนตัวเองจนจำนวน process เต็ม
        (java("f(0);", "static int f(int n) { return 1 + f(n + 1); }"),
         "int F(int n) => 1 + F(n + 1); Console.WriteLine(F(0));"),
        (java('Files.writeString(Path.of("/etc/x"), "x");'), 'File.WriteAllText("/etc/x", "x");'),
        (java('new java.net.Socket("1.1.1.1", 53);'),
         'new System.Net.Sockets.TcpClient("1.1.1.1", 53);'),
        (java('while (true) new ProcessBuilder("sleep", "9").start();'),
         'while (true) System.Diagnostics.Process.Start("sleep", "9");'),
        (java("for (int i = 0; i < 500; i++) Thread.ofPlatform().daemon().start(() -> { "
              "try { Thread.sleep(9000); } catch (Exception e) {} });"),
         "for (int i = 0; i < 500; i++) new Thread(() => Thread.Sleep(9000)) "
         "{ IsBackground = true }.Start();"),
    ],
    "time_limit": [
        (java("while (true) {}"), "while (true) {}"),
        (java("Thread.sleep(60000);"), "Thread.Sleep(60000);"),
    ],
    "memory_limit": [
        (java("var l = new ArrayList<int[]>(); while (true) l.add(new int[1 << 20]);"),
         "var l = new List<int[]>(); while (true) { var a = new int[1 << 20]; "
         "Array.Fill(a, 1); l.Add(a); }"),
        (java("System.out.println(new long[300_000_000].length);"),
         "Console.WriteLine(new long[300_000_000].Length);"),
        (java("var l = new ArrayList<Object>(); while (true) l.add(java.nio.ByteBuffer"
              ".allocateDirect(1 << 24));"),
         "while (true) { var p = System.Runtime.InteropServices.Marshal.AllocHGlobal(1 << 24); "
         "for (int i = 0; i < 1 << 24; i += 4096) "
         "System.Runtime.InteropServices.Marshal.WriteByte(p, i, 1); }"),
    ],
    "output_limit": (java('while (true) System.out.println("xxxxxxxxxxxxxxxx");'),
                     'while (true) Console.WriteLine("xxxxxxxxxxxxxxxx");'),
}


def test_every_verdict_in_java_and_csharp():
    samples = [
        (language, code, verdict)
        for verdict, pairs in MANAGED.items()
        for pair in (pairs if isinstance(pairs, list) else [pairs])
        for language, code in zip(("java", "csharp"), pair, strict=True)
    ]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(
            lambda x: run(x[0], x[1], ("3 4", "7 ก"), seconds=3), samples))
    wrong = [(language, code, verdict, result) for (language, code, verdict), result
             in zip(samples, results, strict=True) if result.verdict != verdict]
    assert not wrong, wrong


def test_java_and_csharp_projects():
    project = run("java", {
        "p/src/app/Start.java": "package app;\nimport app.util.Tool;\npublic class Start { "
        "public static void main(String[] a) throws Exception { System.out.print(Tool.f() + "
        'java.nio.file.Files.readString(java.nio.file.Path.of("d.txt"))); } }',
        "p/src/app/util/Tool.java": "package app.util;\npublic class Tool { "
        "public static int f() { return 7; } }", "p/d.txt": "x"}, ("", "7x"))
    assert project.verdict == "accepted", project
    compact = run("java", "void main() { IO.println(List.of(1, 2).size()); }", ("", "2"))
    assert compact.verdict == "accepted", compact
    two = {"A.java": "class A { public static void main(String[] a) { System.out.print(1); } }",
           "B.java": "class Main { public static void main(String[] a) { System.out.print(2); } }"}
    assert run("java", two, ("", "2")).verdict == "accepted"  # คลาสชื่อ Main มาก่อน
    two["B.java"] = two["B.java"].replace("Main", "B")
    several = run("java", two)
    assert several.verdict == "compile_error" and "มี main หลายคลาส (A, B)" in several.compile_output
    assert "ไม่พบเมธอด main" in run("java", "class A {}").compile_output

    tops = run("csharp", {"p/Program.cs": "using Shop;\nConsole.Write(Tool.F() + "
                          'File.ReadAllText("d.txt"));', "p/lib/a,b;c=1.cs":
                          "namespace Shop; static class Tool { public static int F() => 7; }",
                          "p/d.txt": "x"}, ("", "7x"))
    assert tops.verdict == "accepted", tops
    main = "class {0} {{ static void Main(string[] a) => Console.Write(5); }}"
    assert run("csharp", main.format("A"), ("", "5")).verdict == "accepted"
    many = run("csharp", {"a.cs": main.format("A"), "b.cs": main.format("B")})
    assert many.verdict == "compile_error" and many.compile_output.startswith("มีเมธอด Main หลายที่")
    assert run("csharp", "class A {}").compile_output.startswith("ไม่พบจุดเริ่มโปรแกรม")
    both = run("csharp", {"a.cs": "Console.Write(1);", "b.cs": "Console.Write(2);"})
    assert both.compile_output.startswith("มีคำสั่งนอกคลาสหลายไฟล์")


def test_no_student_code_runs_while_compiling():
    """ตัวประมวลผล annotation และ source generator ที่ส่งมาด้วยต้องไม่ถูกเรียก"""
    processor = run("java", {
        "Main.java": "@Deprecated public class Main { public static void main(String[] a) "
                     "{ System.out.print(1); } }",
        "P.java": "import javax.annotation.processing.*; import java.util.*; "
                  "import javax.lang.model.element.*;\n@SupportedAnnotationTypes(\"*\")\n"
                  "public class P extends AbstractProcessor { static { System.err.println("
                  '"RAN"); } public boolean process(Set<? extends TypeElement> s, '
                  "RoundEnvironment r) { throw new RuntimeException(\"RAN\"); } }"}, ("", "1"))
    assert processor.verdict == "accepted" and "RAN" not in processor.compile_output, processor
    initializer = run("csharp", "using System.Runtime.CompilerServices;\nConsole.Write(1);\n"
                      "class M { [ModuleInitializer] internal static void I() => "
                      'Console.Error.Write("RAN"); }', ("", "1"))
    assert initializer.verdict == "accepted" and "RAN" not in initializer.compile_output
    # ไม่มีไลบรารีนอกมาตรฐานและไม่มีการดาวน์โหลด
    package = run("csharp", "#:package Newtonsoft.Json@13.0.3\nusing Newtonsoft.Json;")
    assert package.verdict == "compile_error"
    assert run("csharp", '#r "/opt/oj/csc/csc.dll"\nConsole.Write(1);').verdict == "compile_error"
    assert run("java", "import com.google.gson.Gson; class A {}").verdict == "compile_error"


def test_heavy_compilation_is_stopped():
    deep = "class A { int x = " + "(" * 20_000 + "1" + ")" * 20_000 + "; }"
    generic = ("var a = " + "new { A = " * 3000 + "1" + " }" * 3000 + ";")
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda x: run(*x), (("java", deep), ("csharp", generic))))
    assert [r.verdict for r in results] == ["compile_error"] * 2


def test_managed_containers_hold_nothing_of_the_host():
    code = java(
        'System.out.println(new File("/var/run/docker.sock").exists() + " " + '
        'String.join(",", new TreeSet<>(List.of(new File("/work").list()))) + " " + '
        'String.join(",", new File("/sys/class/net").list())); '
        'System.out.println(Files.readString(Path.of("/proc/1/cmdline")).contains("EXPECTED"));')
    found = run("java", code, ("in", "EXPECTED"))
    assert found.cases[0].output.splitlines() == ["false .program lo", "false"], found


# ---------- ไฟล์ ----------

def test_multi_file_projects():
    python = run("python", {
        "งาน ส่ง/main.py": "from lib.util import f\nprint(f(), open('data.txt').read())",
        "งาน ส่ง/lib/util.py": "f = lambda: 'ก'", "งาน ส่ง/data.txt": "ข"}, ("", "ก ข"))
    assert python.verdict == "accepted", python
    c = run("c", {
        "p/main.c": '#include <stdio.h>\n#include "inc/a.h"\nint main(){char b[9]={0};'
                    'fread(b,1,8,fopen("d.txt","r"));printf("%d%s",f(),b);}',
        "p/inc/a.h": "int f(void);", "p/src/a.c": '#include "../inc/a.h"\nint f(void){return 7;}',
        "p/d.txt": "x"}, ("", "7x"))
    assert c.verdict == "accepted", c
    cpp = run("cpp", {"-a.cpp": "#include <print>\nint g();int main(){std::println(\"{}\", g());}",
                      "b.cc": "int g(){return 5;}"}, ("", "5"))
    assert cpp.verdict == "accepted", cpp
    assert run("c", {"a.c": "int main(){}", "b.c": "int main(){}"}).verdict == "compile_error"


def test_compiler_abuse_is_a_compile_error():
    endless = "#define A(x) x x x x x x x x x x\nint a[]={A(A(A(A(A(A(A(1,)))))))};int main(){}"
    huge = "char a[1<<30]={1};int main(){}"
    device = '#include "/dev/zero"\nint main(){}'
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda code: run("c", code), (endless, huge, device)))
    assert [r.verdict for r in results] == ["compile_error"] * 3


# ---------- ออกนอก sandbox ----------

def test_nothing_is_left_for_the_next_test():
    code = """
import os, sys, time
found = [p for p in ("/work/left", "/tmp/left") if os.path.exists(p)]
others = [p for p in os.listdir("/proc") if p.isdigit() and b"sleeper" in
          open(f"/proc/{p}/cmdline", "rb").read()]
print(found, others)
open("/work/left", "w").write("answer")
if os.fork() == 0:
    os.setsid()
    for fd in (0, 1, 2): os.close(fd)
    os.execvp("sh", ["sh", "-c", "sleep 60 # sleeper"])
time.sleep(0.05)
"""
    result = run("python", code, *[("", "[] []")] * 3)
    assert [r.verdict for r in result.cases] == ["accepted"] * 3, result.cases


def test_the_container_holds_no_answers_and_nothing_of_the_host():
    code = """
import os
seen = b""
for p in os.listdir("/proc"):
    if p.isdigit():
        for name in ("cmdline", "environ"):
            try: seen += open(f"/proc/{p}/{name}", "rb").read()
            except OSError: pass
print(b"EXPECTED-ANSWER" in seen, b"SECRET" in seen.upper(), b"postgres" in seen)
print(os.path.exists("/var/run/docker.sock"), sorted(os.listdir("/work")), os.getuid())
mounts = [l.split()[1] for l in open("/proc/mounts") if l.split()[2] in ("9p", "drvfs", "virtiofs")]
print(mounts, os.listdir("/sys/class/net"))
"""
    result = run("python", code, ("in", "EXPECTED-ANSWER"))
    assert result.cases[0].output.splitlines() == [
        "False False False", "False ['main.py'] 10001", "[] ['lo']"], result.cases[0]


def test_ways_out_of_the_container_are_closed():
    """ไม่มีสิทธิ์พิเศษของ Linux และคำสั่งที่มักใช้หนีออกจาก container ถูกปฏิเสธทั้งหมด"""
    code = """
import ctypes, os, socket
state = dict(l.split(":", 1) for l in open("/proc/self/status") if ":" in l)
print(*(state[k].strip() for k in ("CapEff", "CapBnd", "NoNewPrivs", "Seccomp")))
libc = ctypes.CDLL(None, use_errno=True)
def refused(call):
    try: return call() == -1
    except OSError: return True
def write(path): open(path, "w").write("1")
print([name for name, call in {
    "user namespace": lambda: libc.unshare(0x10000000),
    "mount namespace": lambda: libc.unshare(0x00020000),
    "mount": lambda: libc.mount(b"none", b"/work", b"tmpfs", 0, None),
    "setuid": lambda: os.setuid(0),
    "ptrace init": lambda: libc.ptrace(16, 1, 0, 0),
    "raw socket": lambda: socket.socket(socket.AF_INET, socket.SOCK_RAW, 1),
    "sysrq": lambda: write("/proc/sysrq-trigger"),
    "core_pattern": lambda: write("/proc/sys/kernel/core_pattern"),
    "cgroup": lambda: write("/sys/fs/cgroup/memory.max"),
    "device": lambda: os.mknod("/work/d", 0o60600, os.makedev(8, 0)),
    "root folder": lambda: write("/x"),
}.items() if not refused(call)])
print([f for f in ("/dev/sda", "/dev/mem", "/dev/kmsg", "/host", "/run/docker.sock")
       if os.path.exists(f)])
"""
    result = run("python", code)
    zero = "0" * 16
    assert result.cases[0].output.splitlines() == [f"{zero} {zero} 1 2", "[]", "[]"], result


def test_a_forged_report_does_not_help():
    """โปรแกรมอ่านคำลับจาก /proc แล้วรายงานแทน shell ที่ครอบอยู่ได้ แต่ต้องไม่ได้เวลาเพิ่ม"""
    forge = """
import re, os, sys, time, signal
mark = open("/proc/1/cmdline", "rb").read().split(b"\\0")
mark = next(p for p in mark if re.fullmatch(rb"[0-9a-f]{32}", p)).decode()
sys.stderr.write(f"\\n{mark} done 0 0 0 0 1.00 1.01\\n"); sys.stderr.flush()
"""
    slow = run("python", forge + "time.sleep(1.5); print('ok')", ("", "ok"))
    assert slow.verdict == "time_limit"
    failed = run("python", forge + "print('ok'); sys.stdout.flush(); sys.exit(3)", ("", "ok"))
    assert failed.verdict == "runtime_error" and "done" not in failed.cases[0].error_output
    killer = run("python", "import os; print('ok', flush=True); os.kill(os.getppid(), 9); "
                           "os.kill(-1, 9)", ("", "ok"))
    assert killer.verdict in ("runtime_error", "accepted")
    frozen = run("python", "import os; os.kill(os.getppid(), 19)", ("", ""))
    assert frozen.verdict == "time_limit"


def test_limits_apply_as_configured():
    ok = run("python", "import time; time.sleep(0.6); x = b'x' * (40 << 20); print(1)", ("", "1"))
    assert ok.verdict == "accepted" and 590 <= ok.cases[0].time_ms <= 900
    assert ok.cases[0].memory_kb > 40 * 1024
    assert run("python", "import time; time.sleep(1.2)").verdict == "time_limit"
    big = "x" * 200_000
    assert run("python", "print(len(input()))", (big, "200000")).verdict == "accepted"
    assert run("python", "print('unread')", (big, "unread")).verdict == "accepted"


def test_no_container_is_left_behind():
    done = subprocess.run(
        ["docker", "ps", "-aq", "--filter", f"label={LABEL}"], capture_output=True, text=True)
    assert done.stdout.split() == []
