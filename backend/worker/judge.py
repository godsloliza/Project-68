"""ตรวจงานหนึ่งรายการ: คอมไพล์ครั้งเดียว แล้วรันแต่ละ test case ใน container ใหม่

คำตอบที่ถูกต้องเทียบที่นี่ ไม่เคยเข้าไปใน container
"""
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.services import entry
from worker.images import image
from worker.sandbox import START_TIMEOUT, Cancelled, Ran, Sandbox, SandboxError, pack

COMPILE_SECONDS = 30.0
COMPILE_MEMORY_MB = 512
CORE_DUMPED = b"timeout: the monitored command dumped core\n"  # ข้อความของ shell ที่ครอบอยู่
SHOWN = 10_000  # ตัวอักษรที่เก็บไว้แสดงต่อช่อง

FOLDERS = {"python": "python", "c": "c-cpp", "cpp": "c-cpp", "java": "java", "csharp": "csharp"}
JVM = ["java", "-XX:+UseSerialGC", "-XX:-UsePerfData", "-Xlog:disable", "-Dstdin.encoding=UTF-8",
       "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8"]
CSC = ["dotnet", "/opt/oj/csc/csc.dll", "-noconfig", "-nostdlib+", "@/opt/oj/refs.rsp", "-nologo",
       "-utf8output", "-langversion:14", "-nullable:annotations", "-optimize+", "-debug-",
       "/opt/oj/Usings.cs"]
# ตัวรันของ Java และ .NET ใช้หน่วยความจำของตัวเองด้วย จึงได้อย่างน้อยเท่านี้
RUNTIME_MEMORY_MB = {"java": 512, "csharp": 512}


@dataclass
class Case:
    id: int
    position: int
    input_data: str
    expected_output: str
    is_hidden: bool
    weight: int
    compare_mode: str
    tolerance: float | None


@dataclass
class CaseResult:
    case: Case
    verdict: str
    time_ms: int | None = None
    memory_kb: int | None = None
    output: str = ""
    error_output: str = ""


@dataclass
class Result:
    verdict: str
    compile_output: str = ""
    cases: list[CaseResult] = field(default_factory=list)


def total_limit(count: int, seconds: float) -> float:
    """เวลาสูงสุดของงานหนึ่งรายการ ทุกขั้นได้เต็มเพดานของตน งานที่ถูกต้องจึงไม่ถูกตัดกลางคัน"""
    return START_TIMEOUT + COMPILE_SECONDS + count * (seconds + 10)


def judge(
    language: str, files: dict[str, bytes], cases: list[Case], *, time_limit: float,
    memory_mb: int, labels: tuple[str, ...] = (),
    progress: Callable[[int], None] = lambda _done: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Result:
    deadline = time.monotonic() + total_limit(len(cases), time_limit)

    def stopped() -> bool:
        if time.monotonic() > deadline:
            raise SandboxError("total time limit reached")
        return cancelled()

    try:
        sources = entry.sources(language, list(files))
    except entry.NoEntry as error:
        return Result("compile_error", str(error))
    folder = "/work/" + entry.root_folder(files).rstrip("/")
    built, program = _compile(language, files, sources, labels, stopped)
    if program is None:
        return Result("compile_error", built)
    result = Result("accepted", built)
    memory_mb = max(memory_mb, RUNTIME_MEMORY_MB.get(language, 0))
    packed, path = program
    command = run_command(language, path, memory_mb)

    def prepare() -> Sandbox:
        return Sandbox(
            image(FOLDERS[language]), command, packed, seconds=time_limit, memory_mb=memory_mb,
            folder=folder, labels=labels)

    progress(0)
    boxes: list[Sandbox] = []
    try:
        for index, case in enumerate(cases):
            if stopped():
                raise Cancelled
            box = boxes.pop() if boxes else prepare()
            try:
                if index + 1 < len(cases):
                    boxes.append(prepare())  # เปิด container ถัดไปรอไว้ระหว่างที่ชุดนี้รัน
                ran = box.run(case.input_data.encode(), stopped)
            finally:
                box.close()
            if not ran.reported:
                ran = _again(prepare, case, stopped)
            result.cases.append(_case_result(language, case, ran))
            progress(index + 1)
    finally:
        for box in boxes:
            box.close()
    failed = [item.verdict for item in result.cases if item.verdict != "accepted"]
    result.verdict = failed[0] if failed else "accepted"
    return result


def _again(prepare: Callable[[], Sandbox], case: Case, stopped: Callable[[], bool]) -> Ran:
    """container หายไปโดยไม่รายงาน รันใหม่หนึ่งครั้งเพื่อแยกปัญหาของ Docker ออกจากของโปรแกรม"""
    box = prepare()
    try:
        return box.run(case.input_data.encode(), stopped)
    finally:
        box.close()


def build_command(language: str, paths: list[str], output: str) -> list[str]:
    """paths เป็นเส้นทางเต็ม ชื่อไฟล์จึงไม่ถูกอ่านเป็นตัวเลือกของตัวแปลภาษา"""
    if language == "python":
        return ["python", "-I", "-c", CHECK_SYNTAX, *paths]
    if language == "java":
        return [*JVM, "-XX:TieredStopAtLevel=1", "-Xmx320m", "-cp", "/opt/oj", "Build", output,
                *paths]
    if language == "csharp":
        return [*CSC, f"-out:{output}", *paths]
    compiler = {"c": ["gcc", "-std=gnu23"], "cpp": ["g++", "-std=gnu++23"]}[language]
    return [*compiler, "-O2", "-Wall", "-I", "/work", "-o", output, *paths, "-lm"]


def run_command(language: str, path: str, memory_mb: int) -> list[str]:
    if language == "python":
        return ["python", path]
    if language == "java":  # เหลือหนึ่งในสี่ไว้ให้ส่วนอื่นของ JVM
        return [*JVM, f"-Xmx{memory_mb * 3 // 4}m", "-Xss8m", "-XX:+ExitOnOutOfMemoryError",
                "-jar", path]
    if language == "csharp":
        return ["env", f"DOTNET_GCHeapHardLimit={memory_mb * 3 // 4 << 20:#x}", "dotnet", "exec",
                "--runtimeconfig", "/opt/oj/runtimeconfig.json", path]
    return [path]


def _compile(
    language: str, files: dict[str, bytes], sources: list[str], labels: tuple[str, ...],
    stopped: Callable[[], bool],
) -> tuple[str, tuple[bytes, str] | None]:
    """คืนข้อความจากตัวแปลภาษา กับไฟล์และเส้นทางของโปรแกรม"""
    if language == "python":
        checked = [path for path in files if path.lower().endswith(".py")]
        name = ""
    else:
        checked = sources
        name = ".program.dll" if language == "csharp" else ".program"
    output = f"/work/{name}" if name else ""
    box = Sandbox(
        image(FOLDERS[language]),
        build_command(language, [f"/work/{path}" for path in checked], output), pack(files),
        seconds=COMPILE_SECONDS, memory_mb=COMPILE_MEMORY_MB, result=output, labels=labels)
    try:
        ran = box.run(cancelled=stopped)
    finally:
        box.close()
    text = shorten(ran.stderr.replace(b"/work/", b""))
    if ran.timed_out:
        return f"คอมไพล์นานเกิน {COMPILE_SECONDS:.0f} วินาที\n{text}", None
    if ran.output_exceeded:
        return f"ข้อความหรือไฟล์จากการคอมไพล์ใหญ่เกินกำหนด\n{text}", None
    if ran.out_of_memory or (ran.exit_code and _runtime_out_of_memory(language, ran)):
        return f"คอมไพล์ใช้หน่วยความจำเกิน {COMPILE_MEMORY_MB} MB\n{text}", None
    if not ran.reported:
        raise SandboxError("compiler container ended without a report")
    if ran.exit_code:
        hints = [hint for code, hint in CSHARP_HINTS.items() if f"error {code}:" in text]
        return "\n".join([*hints[:1], text]), None
    if language == "python":
        return text, (pack(files), f"/work/{sources[0]}")
    if not ran.stdout:
        raise SandboxError("compiled program is missing")
    data = {path: content for path, content in files.items() if path not in sources}
    # โฟลเดอร์ทำงานต้องมีอยู่ แม้ไม่มีไฟล์ประกอบ
    program = entry.root_folder(files) + name
    return text, (pack({**data, program: ran.stdout}, executable=program), f"/work/{program}")


CSHARP_HINTS = {
    "CS5001": "ไม่พบจุดเริ่มโปรแกรม เขียนคำสั่งไว้นอกคลาส หรือเพิ่มเมธอด static void Main()",
    "CS0017": "มีเมธอด Main หลายที่ ให้เหลือเพียงที่เดียว",
    "CS8802": "มีคำสั่งนอกคลาสหลายไฟล์ ให้เหลือเพียงไฟล์เดียว",
}
CHECK_SYNTAX = """
import sys, traceback
bad = False
for path in sys.argv[1:]:
    try:
        with open(path, "rb") as file:
            compile(file.read(), path.removeprefix("/work/"), "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        bad = True
        print("".join(traceback.format_exception_only(error)), file=sys.stderr)
sys.exit(bad)
"""


def _runtime_out_of_memory(language: str, ran: Ran) -> bool:
    """JVM และ .NET หยุดเองก่อนถึงเพดานของ container จึงต้องดูจากข้อความของตัวรัน"""
    if ran.processes_full:
        return False  # สร้าง thread ไม่ได้ ทั้งสองตัวรันก็รายงานว่าหน่วยความจำหมด
    if language == "java":
        return b"java.lang.OutOfMemoryError" in ran.stderr + ran.stdout[-200:]
    return language == "csharp" and (
        b"System.OutOfMemoryException" in ran.stderr or b"Out of memory." in ran.stderr)


def _case_result(language: str, case: Case, ran: Ran) -> CaseResult:
    if ran.output_exceeded:
        verdict = "output_limit"
    elif ran.timed_out:
        verdict = "time_limit"
    elif ran.out_of_memory or (ran.exit_code and _runtime_out_of_memory(language, ran)):
        verdict = "memory_limit"
    elif ran.exit_code != 0:
        verdict = "runtime_error"
    elif matches(case, ran.stdout):
        verdict = "accepted"
    else:
        verdict = "wrong_answer"
    return CaseResult(case, verdict, round(ran.seconds * 1000), ran.peak_kb,
                      shorten(ran.stdout),
                      shorten(ran.stderr.replace(CORE_DUMPED, b"")))


def matches(case: Case, output: bytes) -> bool:
    expected = case.expected_output.encode()
    if case.compare_mode == "exact":
        return output == expected
    if case.compare_mode == "numeric":
        left, right = output.split(), expected.split()
        return len(left) == len(right) and all(
            _close(a, b, case.tolerance or 0) for a, b in zip(left, right, strict=True))
    return _trimmed(output) == _trimmed(expected)


def _trimmed(text: bytes) -> list[bytes]:
    """ไม่สนใจช่องว่างท้ายบรรทัดและบรรทัดว่างท้ายผลลัพธ์"""
    return [line.rstrip() for line in text.rstrip().split(b"\n")]


def _close(left: bytes, right: bytes, tolerance: float) -> bool:
    try:
        a, b = float(left), float(right)
    except ValueError:
        return left == right
    if not (math.isfinite(a) and math.isfinite(b)):
        return left == right
    return abs(a - b) <= tolerance


def shorten(data: bytes | str) -> str:
    text = data if isinstance(data, str) else data[: SHOWN * 4].decode("utf-8", errors="replace")
    text = text.replace("\x00", "\ufffd")  # PostgreSQL เก็บ NUL ไม่ได้
    whole = len(text) <= SHOWN and len(data) <= SHOWN * 4
    return text if whole else text[:SHOWN] + "\n... (ตัดให้สั้นลง)"
