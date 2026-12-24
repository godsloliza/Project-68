"""รันโค้ดที่ไม่น่าเชื่อถือใน container ที่ถูกจำกัด

หนึ่ง container ใช้กับหนึ่งคำสั่งเท่านั้น แล้วถูกลบ container เปิดรอไว้ก่อนได้ (prepare)
โปรแกรมเริ่มเมื่อได้รับบรรทัด go เวลาที่วัดจึงไม่รวมเวลาเปิด container
ไม่มีการ mount อะไรจากเครื่อง ไฟล์และข้อมูลเข้าส่งผ่าน stdin
"""
import contextlib
import io
import os
import re
import subprocess
import tarfile
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass

# แต่ละระบบในเครื่องเดียวกันลบ container ค้างของตัวเองเท่านั้น
LABEL = os.environ.get("SANDBOX_LABEL", "online-judge.sandbox=1")
MB = 1024 * 1024
OUTPUT_LIMIT = MB
EXIT_GRACE = 1.0  # โปรแกรมจบแล้วแต่ container ยังปิดไม่เสร็จ ไม่นับเป็นเวลาของโปรแกรม
START_TIMEOUT = 60.0  # เปิด container และส่งไฟล์
DOCKER_TIMEOUT = 30.0  # คำสั่งของ Docker เอง ไม่ใช่โค้ดนักศึกษา
WRAPPER_MEMORY_MB = 8  # ส่วนของ shell ที่ครอบโปรแกรม
# Ctrl+C ที่หน้าต่าง worker ต้องไม่ไปถึง docker ที่กำลังทำงาน
FLAGS = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

# $1 ขนาดไฟล์ tar, $2 คำลับประจำ container, $3 วินาทีสำรอง, $4 โฟลเดอร์ทำงาน, $5 ไฟล์ที่ส่งกลับ
# หลัง go ใช้เฉพาะคำสั่งในตัวของ shell เพราะโปรแกรมอาจใช้จำนวน process จนเต็ม
SCRIPT = r"""
size=$1 mark=$2 backstop=$3 dir=$4 result=$5; shift 5
head -c "$size" | tar -x -C /work && cd "$dir" || exit 90
echo "$mark ready" >&2
read -r go && [ "$go" = go ] || exit 91
read -r began rest < /proc/uptime
if [ -n "$result" ]; then timeout -s KILL "$backstop" "$@" >&2 </dev/null
else timeout -s KILL "$backstop" "$@"; fi
code=$?
read -r ended rest < /proc/uptime
oom=0 peak=0 full=0
while read -r key value; do [ "$key" = oom_kill ] && oom=$value; done < /sys/fs/cgroup/memory.events
read -r peak < /sys/fs/cgroup/memory.peak
while read -r key value; do [ "$key" = max ] && full=$value; done < /sys/fs/cgroup/pids.events
printf '\n%s done %s %s %s %s %s %s\n' "$mark" "$code" "$oom" "$peak" "$full" "$began" "$ended" >&2
[ -n "$result" ] && [ "$code" = 0 ] && cat "$result"
exit 0
"""


class SandboxError(RuntimeError):
    """Docker หรือ sandbox มีปัญหา ไม่ใช่ความผิดของนักศึกษา"""


class Cancelled(Exception):
    """worker กำลังหยุด หรืองานนี้ถูกส่งให้ตรวจใหม่แล้ว"""


@dataclass
class Ran:
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    seconds: float
    timed_out: bool = False
    output_exceeded: bool = False
    out_of_memory: bool = False
    peak_kb: int | None = None
    processes_full: bool = False  # เคยสร้าง process หรือ thread เกินเพดาน
    reported: bool = True  # False เมื่อ shell ที่ครอบโปรแกรมถูกปิดก่อนรายงาน


def docker(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["docker", *args], capture_output=True, timeout=DOCKER_TIMEOUT, creationflags=FLAGS)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SandboxError(f"docker {args[0]}: {type(error).__name__}") from error


def pack(files: dict[str, bytes], executable: str = "") -> bytes:
    """ชื่อไฟล์ผ่านการตรวจตอนส่งแล้ว ตรวจซ้ำที่นี่เพราะเป็นด่านสุดท้ายก่อนเขียน"""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            if name.startswith("/") or ".." in name.split("/"):
                raise SandboxError("unsafe path in stored files")
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o500 if name == executable else 0o400
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


class Sandbox:
    def __init__(
        self, image: str, command: list[str], files: bytes, *, seconds: float, memory_mb: int,
        folder: str = "/work", result: str = "", labels: tuple[str, ...] = (),
        result_limit: int = 16 * MB,
    ):
        self.name = f"oj-sandbox-{uuid.uuid4().hex}"
        self.mark = uuid.uuid4().hex
        self.limit = seconds
        self.has_result = bool(result)
        self.limits = {"out": result_limit if result else OUTPUT_LIMIT, "err": OUTPUT_LIMIT}
        self.chunks: dict[str, list[bytes]] = {"out": [], "err": []}
        self.used = {"out": 0, "err": 0}
        self.lock = threading.Lock()
        self.ready, self.changed = threading.Event(), threading.Event()
        self.exceeded = False
        self.removed = False
        disk = 64 + 2 * len(files) // MB
        memory = f"{memory_mb + WRAPPER_MEMORY_MB + 2 * len(files) // MB}m"
        backstop = int(seconds) + 10
        labelled = [part for label in (LABEL, *labels) for part in ("--label", label)]
        self.process = subprocess.Popen(
            [
                "docker", "run", "--rm", "--interactive", "--init", "--name", self.name, *labelled,
                "--pull", "never",
                "--network", "none",
                "--memory", memory, "--memory-swap", memory,
                "--cpus", "1",
                "--pids-limit", "64",
                "--ulimit", f"cpu={backstop}", "--ulimit", "core=0",
                "--read-only",
                "--tmpfs", f"/work:rw,exec,nosuid,nodev,size={disk}m,uid=10001,gid=10001,mode=0700",
                "--ipc", "none",
                "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges",
                "--log-driver", "none",
                image, "sh", "-c", SCRIPT, "sh",
                str(len(files)), self.mark, str(backstop), folder, result, *command,
            ],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=FLAGS,
        )
        for target, args in (
            (self._read, (self.process.stdout, "out")), (self._read, (self.process.stderr, "err")),
            (self._write, (files, False)), (self._wait, ()),
        ):
            threading.Thread(target=target, args=args, daemon=True).start()

    # ---------- เบื้องหลัง ----------

    def _read(self, stream, key: str) -> None:
        tail = b""
        while chunk := stream.read1(65536):
            with self.lock:
                room = self.limits[key] - self.used[key]
                self.chunks[key].append(chunk[:room])
                self.used[key] += min(len(chunk), room)
                if len(chunk) > room:
                    self.exceeded = True
                    self.changed.set()
                    return
            if key == "err":
                tail = tail[-200:] + chunk
                if not self.ready.is_set() and f"{self.mark} ready".encode() in tail:
                    self.ready.set()

    def _write(self, data: bytes, close: bool) -> None:
        try:
            self.process.stdin.write(data)
            self.process.stdin.flush()
            if close:
                self.process.stdin.close()
        except (OSError, ValueError):
            pass  # โปรแกรมจบก่อนอ่านข้อมูลเข้าหมด

    def _wait(self) -> None:
        self.process.wait()
        self.ready.set()
        self.changed.set()

    # ---------- ใช้งาน ----------

    def run(self, stdin: bytes = b"", cancelled: Callable[[], bool] = lambda: False) -> Ran:
        if not self._until(self.ready, time.monotonic() + START_TIMEOUT, cancelled):
            raise SandboxError("container did not start in time")
        if self.process.poll() is not None:
            raise SandboxError(self._text("err")[-500:].decode(errors="replace") or "no container")
        started = time.monotonic()
        threading.Thread(target=self._write, args=(b"go\n" + stdin, True), daemon=True).start()
        try:
            in_time = self._until(self.changed, started + self.limit + EXIT_GRACE, cancelled)
        except Cancelled:
            self.close()
            raise
        seconds = time.monotonic() - started
        if self.process.poll() == 125:
            raise SandboxError(self._text("err")[-500:].decode(errors="replace"))
        if in_time and not self.exceeded:
            self._drain()
        stderr = self._text("err")
        ran = Ran(None, self._text("out"), self._clean(stderr), seconds, timed_out=not in_time,
                  output_exceeded=self.exceeded)
        if not in_time or self.exceeded:
            return ran
        # ใช้บรรทัดสุดท้าย เพราะโปรแกรมอ่านคำลับจาก /proc แล้วพิมพ์บรรทัดปลอมก่อนได้
        found = re.findall(
            rb"\n" + self.mark.encode()
            + rb" done (\d+) (\d+) (\d+) (\d+) ([\d.]+) ([\d.]+)\n", stderr)
        if not found:
            ran.exit_code, ran.reported = self.process.returncode, False
            return ran
        code, oom, peak, full = map(int, found[-1][:4])
        ran.exit_code, ran.out_of_memory, ran.peak_kb = code, oom > 0, peak // 1024
        ran.processes_full = full > 0
        ran.seconds = max(0.0, float(found[-1][5]) - float(found[-1][4]))
        ran.timed_out = ran.seconds > self.limit
        return ran

    def _drain(self) -> None:
        """รอให้ข้อมูลที่ค้างในท่อหยุดเพิ่ม หลัง container จบแล้ว"""
        before = None
        while before != (now := (self.used["out"], self.used["err"])):
            before = now
            time.sleep(0.005)

    def _text(self, key: str) -> bytes:
        with self.lock:
            return b"".join(self.chunks[key])

    def _clean(self, stderr: bytes) -> bytes:
        mark = re.escape(self.mark.encode())
        return re.sub(rb"\n?" + mark + rb" (ready|done [\d. ]+)\n", b"", stderr)

    @staticmethod
    def _until(event: threading.Event, deadline: float, cancelled: Callable[[], bool]) -> bool:
        while not event.wait(0.05):
            if cancelled():
                raise Cancelled
            if time.monotonic() > deadline:
                return False
        return True

    def close(self) -> None:
        """ลบ container ถ้ายังอยู่ ต้องปิดตัวรับก่อน เพราะ docker rm ค้างเมื่อมีผลลัพธ์ที่ยังไม่ได้อ่าน"""
        if self.removed:
            return
        self.removed = True
        if self.process.poll() is None:
            self.process.kill()
            try:
                docker("rm", "--force", self.name)
            except SandboxError:
                pass  # worker เก็บกวาดซ้ำตามรอบ
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            with contextlib.suppress(OSError, ValueError):
                stream.close()
