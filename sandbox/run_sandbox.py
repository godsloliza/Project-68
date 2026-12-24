"""Phase 1 spike: judge untrusted Python and C code in locked-down containers.

The source is compiled once in its own container. Every test case then runs in
a fresh container, so a submission cannot carry state from one test to the next.
Nothing from the host is mounted: source and artifact travel over stdin/stdout.
Only a test's input enters the container. The expected output stays here.

    python sandbox/run_sandbox.py judge --lang c --source a.c --tests tests.json
    python sandbox/run_sandbox.py samples --json sandbox/results/sandbox.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

LABEL = "online-judge.sandbox=1"
TEST_TIMEOUT = 2.0
COMPILE_TIMEOUT = 10.0
TOTAL_TIMEOUT = 60.0
OUTPUT_LIMIT = 1024 * 1024
ARTIFACT_LIMIT = 16 * 1024 * 1024
CONTAINER_LIFETIME = 75  # the container ends by itself if this runner dies
DOCKER_TIMEOUT = 20.0    # for docker's own commands, never for student code

LANGUAGES = {
    "python": {
        "image": "oj-sandbox-python",
        "source": "main.py",
        "compile": ["python", "-I", "-m", "py_compile", "/work/main.py"],
        "artifact": "main.py",
        "run": ["python", "/work/main.py"],
    },
    "c": {
        "image": "oj-sandbox-c-cpp",
        "source": "main.c",
        "compile": ["gcc", "-std=c17", "-O2", "-Wall", "-o", "/work/main",
                    "/work/main.c", "-lm"],
        "artifact": "main",
        "run": ["/work/main"],
    },
}


class SandboxError(RuntimeError):
    """Docker or the sandbox failed. This is never the student's fault."""


@dataclass
class ExecResult:
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    seconds: float
    timed_out: bool = False
    output_exceeded: bool = False


@dataclass
class TestResult:
    verdict: str
    seconds: float
    exit_code: int | None = None
    memory_peak_mb: float | None = None
    stdout: str = ""
    stderr: str = ""


@dataclass
class JudgeResult:
    verdict: str
    total_seconds: float
    compile_seconds: float | None = None
    compile_output: str = ""
    tests: list[TestResult] = field(default_factory=list)


def docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, timeout=DOCKER_TIMEOUT)


class Container:
    """An idle locked-down container. Commands are sent to it with docker exec."""

    def __init__(self, image: str):
        self.name = f"oj-sandbox-{uuid.uuid4().hex}"
        self.image = image

    def __enter__(self) -> "Container":
        try:
            done = docker(
                "run", "--detach", "--rm", "--name", self.name, "--label", LABEL,
                "--network", "none",
                "--memory", "256m", "--memory-swap", "256m",
                "--cpus", "1",
                "--pids-limit", "64",
                "--read-only",
                "--tmpfs", "/work:rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700",
                "--ipc", "none",
                "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges",
                "--log-driver", "none",
                self.image, "sleep", str(CONTAINER_LIFETIME),
            )
            if done.returncode:
                raise SandboxError(done.stderr.decode(errors="replace"))
        except BaseException:
            self.remove()
            raise
        return self

    def __exit__(self, *_exc) -> None:
        self.remove()

    def remove(self) -> None:
        """Kills every process in the container too, which killing docker exec does not."""
        try:
            docker("rm", "--force", self.name)
        except subprocess.TimeoutExpired:
            pass  # --rm and CONTAINER_LIFETIME still remove it

    def exec(self, command: list[str], stdin: bytes, timeout: float,
             limit: int = OUTPUT_LIMIT) -> ExecResult:
        started = time.monotonic()
        process = subprocess.Popen(
            ["docker", "exec", "--interactive", self.name, *command],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        chunks = {"stdout": [], "stderr": []}
        used = 0
        lock = threading.Lock()
        stop = threading.Event()
        exceeded = threading.Event()

        def read(stream, key: str) -> None:
            nonlocal used
            while chunk := stream.read1(65536):
                with lock:
                    room = limit - used
                    chunks[key].append(chunk[:room])
                    used += min(len(chunk), room)
                    if len(chunk) > room:
                        exceeded.set()
                        stop.set()
                        return

        def write() -> None:
            try:
                process.stdin.write(stdin)
                process.stdin.close()
            except OSError:
                pass  # the program ended without reading all of its input

        def wait() -> None:
            process.wait()
            stop.set()

        readers = [
            threading.Thread(target=read, args=(process.stdout, "stdout"), daemon=True),
            threading.Thread(target=read, args=(process.stderr, "stderr"), daemon=True),
        ]
        for thread in [*readers, threading.Thread(target=write, daemon=True),
                       threading.Thread(target=wait, daemon=True)]:
            thread.start()

        timed_out = not stop.wait(max(0.0, timeout))
        seconds = time.monotonic() - started
        if timed_out or exceeded.is_set():
            process.kill()  # first: docker rm stalls while this client holds unread output
            self.remove()
        for thread in readers:
            thread.join(5)
        with lock:
            stdout, stderr = b"".join(chunks["stdout"]), b"".join(chunks["stderr"])
        return ExecResult(process.poll(), stdout, stderr, seconds, timed_out, exceeded.is_set())

    def put(self, path: str, data: bytes, mode: str) -> None:
        done = self.exec(["sh", "-c", f"cat > {path} && chmod {mode} {path}"], data, DOCKER_TIMEOUT)
        if done.exit_code != 0:
            raise SandboxError(f"could not write {path}: {done.stderr.decode(errors='replace')}")

    def memory(self) -> tuple[bool, float | None]:
        """(was anything OOM-killed, peak MB), read from the cgroup as another user."""
        done = docker("exec", "--user", "65534:65534", self.name, "cat",
                      "/sys/fs/cgroup/memory.events", "/sys/fs/cgroup/memory.peak")
        if done.returncode:
            return False, None
        lines = done.stdout.decode().split("\n")
        kills = [int(x.split()[1]) for x in lines if x.startswith("oom_kill ")]
        peak = [int(x) for x in lines if x.strip().isdigit()]
        return any(kills), round(peak[0] / 2**20, 1) if peak else None


def normalise(text: bytes) -> list[bytes]:
    """Ignore trailing spaces on a line and trailing blank lines."""
    return [line.rstrip() for line in text.rstrip().splitlines()]


def shorten(data: bytes, size: int = 600) -> str:
    text = data.decode("utf-8", errors="replace")
    return text if len(text) <= size else text[:size] + f"... [{len(data)} bytes]"


def run_test(spec: dict, artifact: bytes, test: dict, deadline: float) -> TestResult:
    with Container(spec["image"]) as box:
        box.put(f"/work/{spec['artifact']}", artifact, "0500")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return TestResult("TOTAL_TIMEOUT", 0.0)
        ran = box.exec(spec["run"], test["input"].encode(), min(TEST_TIMEOUT, remaining))
        oom, peak = (False, None) if ran.timed_out or ran.output_exceeded else box.memory()

    if ran.output_exceeded:
        verdict = "OUTPUT_LIMIT"
    elif ran.timed_out:
        verdict = "TIME_LIMIT" if remaining > TEST_TIMEOUT else "TOTAL_TIMEOUT"
    elif oom:
        verdict = "MEMORY_LIMIT"
    elif ran.exit_code != 0:
        verdict = "RUNTIME_ERROR"
    elif normalise(ran.stdout) == normalise(test["expected"].encode()):
        verdict = "ACCEPTED"
    else:
        verdict = "WRONG_ANSWER"
    return TestResult(verdict, round(ran.seconds, 3), ran.exit_code, peak,
                      shorten(ran.stdout), shorten(ran.stderr))


def judge(lang: str, source: bytes, tests: list[dict],
          total_timeout: float = TOTAL_TIMEOUT) -> JudgeResult:
    spec = LANGUAGES[lang]
    started = time.monotonic()
    deadline = started + total_timeout

    def finish(verdict: str, **extra) -> JudgeResult:
        return JudgeResult(verdict, round(time.monotonic() - started, 3), **extra)

    with Container(spec["image"]) as box:
        box.put(f"/work/{spec['source']}", source, "0400")
        built = box.exec(spec["compile"], b"",
                         min(COMPILE_TIMEOUT, deadline - time.monotonic()))
        info = {"compile_seconds": round(built.seconds, 3),
                "compile_output": shorten(built.stdout + built.stderr, 2000)}
        if built.timed_out or built.output_exceeded or built.exit_code != 0:
            return finish("COMPILE_ERROR", **info)
        fetched = box.exec(["cat", f"/work/{spec['artifact']}"], b"",
                           DOCKER_TIMEOUT, ARTIFACT_LIMIT)
        if fetched.output_exceeded:
            return finish("COMPILE_ERROR", **info)
        if fetched.exit_code != 0:
            raise SandboxError("could not read the compiled artifact")

    results = []
    for test in tests:
        if time.monotonic() >= deadline:
            results.append(TestResult("TOTAL_TIMEOUT", 0.0))
        else:
            results.append(run_test(spec, fetched.stdout, test, deadline))
    failed = [r.verdict for r in results if r.verdict != "ACCEPTED"]
    return finish(failed[0] if failed else "ACCEPTED", tests=results, **info)


def leftovers() -> list[str]:
    done = docker("ps", "--all", "--filter", f"label={LABEL}", "--format", "{{.Names}} {{.Status}}")
    if done.returncode:
        raise SandboxError(done.stderr.decode(errors="replace"))
    return done.stdout.decode().split("\n")[:-1]


def run_samples(json_path: Path | None, jobs: int) -> int:
    folder = Path(__file__).parent / "samples"
    rows, wrong = [], 0
    print(f"{'sample':<30}{'expected':<16}{'actual':<16}{'test s':>8}{'total s':>9}  match")
    cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))

    def run(case: dict) -> JudgeResult:
        return judge(case["lang"], (folder / case["file"]).read_bytes(), case["tests"],
                     case.get("total_timeout", TOTAL_TIMEOUT))

    with ThreadPoolExecutor(jobs) as pool:
        judged = list(zip(cases, pool.map(run, cases)))
    for case, result in judged:
        ok = result.verdict == case["verdict"]
        wrong += not ok
        slowest = max((t.seconds for t in result.tests), default=0.0)
        name = case.get("name", case["file"])
        print(f"{name:<30}{case['verdict']:<16}{result.verdict:<16}{slowest:>8.2f}"
              f"{result.total_seconds:>9.2f}  {'yes' if ok else 'NO'}", flush=True)
        rows.append({"sample": name, "expected": case["verdict"], "match": ok, **asdict(result)})
    left = leftovers()
    print(f"\n{len(rows) - wrong}/{len(rows)} as expected. Containers left behind: {left or 'none'}")
    if json_path:
        json_path.write_text(json.dumps({"results": rows, "containers_left": left}, indent=2,
                                        ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 1 if wrong or left else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("judge", help="judge one source file")
    one.add_argument("--lang", choices=LANGUAGES, required=True)
    one.add_argument("--source", type=Path, required=True)
    one.add_argument("--tests", type=Path, required=True, help='JSON: [{"input": "", "expected": ""}]')
    many = commands.add_parser("samples", help="run sandbox/samples and compare the verdicts")
    many.add_argument("--json", type=Path)
    many.add_argument("--jobs", type=int, default=4, help="submissions judged at once (1 CPU each)")
    args = parser.parse_args()
    if args.command == "samples":
        return run_samples(args.json, args.jobs)
    result = judge(args.lang, args.source.read_bytes(),
                   json.loads(args.tests.read_text(encoding="utf-8")))
    print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
    return 0 if result.verdict == "ACCEPTED" else 1


if __name__ == "__main__":
    sys.exit(main())
