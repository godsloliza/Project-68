"""Phase 1 spike: run JPlag in a container on every sample set and read its result.

    python sandbox/jplag/run_jplag.py --json sandbox/results/jplag.json

Submissions are mounted read-only. The .jplag file (a zip) comes back over stdout.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
SETS = {name: name.removeprefix("newer-") for name in (
    "java", "cpp", "c", "csharp", "python3", "newer-csharp", "newer-cpp", "newer-python3")}
SCRIPT = ('java -Xmx768m --enable-native-access=ALL-UNNAMED -jar /opt/jplag.jar "$@" '
          "-M RUN -r /work/result /in >&2 && cat /work/result.jplag")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def run_jplag(folder: Path, language: str) -> tuple[int, bytes, str]:
    name = f"oj-jplag-{uuid.uuid4().hex}"
    command = [
        "docker", "run", "--rm", "--name", name, "--network", "none",
        "--memory", "1g", "--memory-swap", "1g", "--cpus", "2", "--pids-limit", "256",
        "--read-only", "--tmpfs", "/work:rw,size=64m,uid=10001,gid=10001",
        "--tmpfs", "/tmp:rw,exec,size=64m",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--volume", f"{folder.resolve()}:/in:ro",
        "--entrypoint", "sh", "oj-jplag", "-c", SCRIPT, "jplag", "-l", language,
    ]
    try:
        done = subprocess.run(command, capture_output=True, timeout=120)
    finally:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True, timeout=30)
    return done.returncode, done.stdout, ANSI.sub("", done.stderr.decode(errors="replace"))


def analyse(name: str) -> dict:
    started = time.monotonic()
    code, archive, log = run_jplag(HERE / "samples" / name, SETS[name])
    row = {"set": name, "language": SETS[name], "exit_code": code,
           "seconds": round(time.monotonic() - started, 1), "submissions": {}, "pairs": []}
    # JPlag can log syntax errors for a file and still accept it, so count them per submission.
    errors = re.findall(r"ANTLR error - in /in/([^/]+)/\S+ (line \d+:\d+ [^\r\n]{0,80})", log)
    if code:
        row["error"] = [x.strip()[:300] for x in re.split(r"[\r\n]", log)
                        if "[ERROR]" in x or "[WARN]" in x][:6] or [log[-600:]]
        return row
    with zipfile.ZipFile(io.BytesIO(archive)) as result:
        read = lambda path: json.loads(result.read(path))
        tokens = {sub: sum(f["tokenCount"] for f in files.values())
                  for sub, files in read("submissionFileIndex.json")["fileIndexes"].items()}
        failed = {f["submissionId"]: f.get("submissionState")
                  for f in read("runInformation.json")["failedSubmissions"]}
        for folder in sorted((HERE / "samples" / name).iterdir()):
            found = [text for sub, text in errors if sub == folder.name]
            row["submissions"][folder.name] = {
                "status": failed.get(folder.name) or ("PARSED_WITH_ERRORS" if found else "PARSED"),
                "tokens": tokens.get(folder.name), "syntax_errors": len(set(found)),
                "first_error": found[0] if found else None}
        for path in sorted(p for p in result.namelist() if p.startswith("comparisons/")):
            pair = read(path)
            row["pairs"].append({
                "first": pair["firstSubmissionId"], "second": pair["secondSubmissionId"],
                "avg": round(pair["similarities"]["AVG"], 3), "max": round(pair["similarities"]["MAX"], 3),
                "matches": [{side: {"file": m[f"{side}FileName"],
                                    "lines": [m[f"startIn{side.title()}"]["line"], m[f"endIn{side.title()}"]["line"]]}
                             for side in ("first", "second")} for m in pair["matches"]]})
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    with ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(analyse, SETS))
    for row in rows:
        print(f"\n{row['set']}: exit {row['exit_code']}, {row['seconds']} s")
        for line in row.get("error", []):
            print("  !", line)
        for sub, info in row["submissions"].items():
            print(f"  {sub:<12} {info['status']:<20} tokens={info['tokens']} "
                  f"syntax errors={info['syntax_errors']} {info['first_error'] or ''}")
        for pair in row["pairs"]:
            spans = [f"{m['first']['lines']}~{m['second']['lines']}" for m in pair["matches"]]
            print(f"  {pair['first']} / {pair['second']}: avg {pair['avg']:.1%} max {pair['max']:.1%} {' '.join(spans)}")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
