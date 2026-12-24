"""คำแนะนำคุณภาพโค้ด รันใน sandbox เดียวกับการตรวจ และไม่มีผลต่อคะแนน

ไฟล์ตั้งค่าและคำสั่งปิดคำเตือนที่มากับโค้ดของนักศึกษาไม่มีผล:
Ruff ใช้ --isolated --ignore-noqa, cppcheck อ่านคำสั่งในโค้ดเมื่อเปิด --inline-suppr เท่านั้น
ส่วน PMD และ Roslyn รายงานรายการที่ถูกปิดไว้ด้วย
"""
import json
import re
from collections.abc import Callable
from urllib.parse import unquote, urlsplit

from app.services import entry
from worker.images import image
from worker.judge import CSC, JVM
from worker.sandbox import MB, Sandbox, SandboxError, pack

SECONDS = 40.0
MEMORY_MB = 512
MAX_ISSUES = 100
MAX_MESSAGE = 500
REPORT = "/work/.report"

RUFF = ("F401,F402,F601,F632,F811,F821,F841,E711,E722,W605,B006,B015,B018,B020,B023,"
        "PLW0127,PLR0124,A001,C901")
# cppcheck: ข้อผิดพลาดและคำเตือนทุกข้อ ส่วนข้อแนะนำเลือกเฉพาะที่ชี้ข้อผิดพลาดจริงได้
CPPCHECK_STYLE = {
    "unusedVariable", "unreadVariable", "unassignedVariable", "redundantAssignment",
    "duplicateBreak", "unreachableCode", "duplicateExpression", "duplicateBranch",
    "duplicateCondition", "knownConditionTrueFalse", "selfAssignment", "clarifyCondition",
    "unsignedLessThanZero", "redundantInitialization",
}
CSHARP = {"CS0162", "CS0168", "CS0219", "CS0642", "CS0665", "CS1717", "CS1718", "CA1502",
          "CA1827", "CA1829", "CA2200", "CA2241", "CA2242", "CA2245"}
TOOLS = {"python": "Ruff", "c": "cppcheck", "cpp": "cppcheck", "java": "PMD",
         "csharp": ".NET analyzers"}
# อ่านเวอร์ชันจากตัวเครื่องมือเอง ต่อท้ายไว้บรรทัดแรกของรายงาน
SCRIPT = r"""
[ -f /opt/oj/quality.editorconfig ] && cat /opt/oj/quality.editorconfig > /work/.editorconfig
version=$1; shift
"$@" || exit 1
{ sh -c "$version" | head -n 1; cat /work/.found; } > /work/.report
"""

type Issue = dict[str, str | int]
type Found = tuple[str, int, str, str]  # เส้นทางเต็ม, บรรทัด, กฎ, ข้อความ


class AnalysisError(Exception):
    """เครื่องมือทำงานไม่สำเร็จกับโค้ดชุดนี้"""


def analyse(
    language: str, files: dict[str, bytes], *, labels: tuple[str, ...] = (),
    cancelled: Callable[[], bool] = lambda: False,
) -> tuple[str, list[Issue]]:
    """คืนเวอร์ชันของเครื่องมือกับรายการที่พบ"""
    paths = [path for path in files if language == "python" and path.lower().endswith(".py")]
    paths = paths or entry.sources(language, list(files))
    version, command, read = _tool(language, [f"/work/{path}" for path in paths])
    box = Sandbox(
        image("csharp" if language == "csharp" else "quality"),
        ["sh", "-c", SCRIPT, "sh", version, *command], pack(files), seconds=SECONDS,
        memory_mb=MEMORY_MB, result=REPORT, result_limit=8 * MB, labels=labels)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.timed_out:
        raise AnalysisError("time limit")
    if ran.exit_code or ran.output_exceeded or not ran.stdout:
        raise AnalysisError(ran.stderr[-300:].decode(errors="replace") or "no report")
    first, _, report = ran.stdout.partition(b"\n")
    number = re.search(rb"\d+(\.\d+)+", first)
    try:
        found = read(report.decode("utf-8-sig", errors="replace"))
    except (ValueError, KeyError, TypeError, IndexError) as error:
        raise AnalysisError(f"unreadable report: {type(error).__name__}") from error
    return number[0].decode() if number else "", _clean(files, found)


def _clean(files: dict[str, bytes], found: list[Found]) -> list[Issue]:
    """รายงานมาจาก container ที่มีโค้ดของนักศึกษา รับเฉพาะรายการที่ชี้ไปยังไฟล์ที่ส่งมาจริง"""
    unique = {
        (path.removeprefix("/work/"), line, rule[:80], message.replace("\x00", "")[:MAX_MESSAGE])
        for path, line, rule, message in found
    }
    kept = sorted(item for item in unique if item[0] in files and item[1] > 0)
    return [{"path": path, "line": line, "rule": rule, "message": message}
            for path, line, rule, message in kept[:MAX_ISSUES]]


def _tool(
    language: str, paths: list[str]
) -> tuple[str, list[str], Callable[[str], list[Found]]]:
    if language == "python":
        return "ruff --version", [
            "ruff", "check", "--isolated", "--no-cache", "--ignore-noqa", "--exit-zero", "--quiet",
            "--select", RUFF, "--output-format", "json", "--output-file", "/work/.found", *paths,
        ], _ruff
    if language == "java":
        return "ls /opt/tools/lib/pmd-core-*", [
            *JVM, "-XX:TieredStopAtLevel=1", "-Xmx384m", "-cp", "/opt/tools/lib/*",
            "net.sourceforge.pmd.cli.PmdCli", "check", "--no-progress", "--no-cache",
            "--no-fail-on-violation", "--show-suppressed", "--rulesets", "/opt/oj/pmd.xml",
            "--format", "json", "--report-file", "/work/.found",
            *(part for path in paths for part in ("--dir", path)),
        ], _pmd
    if language == "csharp":
        libraries = ("Microsoft.CodeAnalysis.NetAnalyzers.dll",
                     "Microsoft.CodeAnalysis.CSharp.NetAnalyzers.dll")
        return "dotnet --list-runtimes", [
            *CSC, *(f"-analyzer:/opt/oj/analyzers/{name}" for name in libraries),
            "-analyzerconfig:/work/.editorconfig", "-errorlog:/work/.found,version=2.1",
            "-out:/work/.program.dll", *paths,
        ], _sarif
    return "cppcheck --version", [
        "cppcheck", "--quiet", "--enable=warning,style", "--max-configs=4",
        *(["--language=c", "--std=c23"] if language == "c" else ["--language=c++", "--std=c++23"]),
        "--template={file}\\t{line}\\t{severity}\\t{id}\\t{message}",
        "--output-file=/work/.found", *paths,
    ], _cppcheck


def _ruff(report: str) -> list[Found]:
    return [(item["filename"], item["location"]["row"], item["code"], item["message"])
            for item in json.loads(report) if item["code"] and item["code"][-1].isdigit()]


def _cppcheck(report: str) -> list[Found]:
    found = []
    for line in report.splitlines():
        parts = line.split("\t", 4)
        if len(parts) == 5 and parts[1].isdigit():
            path, number, severity, rule, message = parts
            if severity in ("error", "warning") or rule in CPPCHECK_STYLE:
                found.append((path, int(number), rule, message))
    return found


def _pmd(report: str) -> list[Found]:
    data = json.loads(report)
    if data["processingErrors"]:
        raise ValueError("processing error")
    return [(file["filename"], item["beginline"], item["rule"], item["description"])
            for key in ("files", "suppressedViolations") for file in data[key]
            for item in file["violations"]]


def _sarif(report: str) -> list[Found]:
    found = []
    for item in json.loads(report)["runs"][0]["results"]:
        if item["ruleId"] in CSHARP and item.get("locations"):
            place = item["locations"][0]["physicalLocation"]
            path = unquote(urlsplit(place["artifactLocation"]["uri"]).path)
            found.append((path, place["region"]["startLine"], item["ruleId"],
                          item["message"]["text"]))
    return found


__all__ = ["TOOLS", "AnalysisError", "SandboxError", "analyse"]
