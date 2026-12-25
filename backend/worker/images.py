"""image ของ sandbox

    python -m worker.images          สร้าง image ที่ยังไม่มี
    python -m worker.images --check  ตรวจว่ามีครบ โดยไม่สร้าง

tag มาจากเนื้อหาของทุกไฟล์ในโฟลเดอร์ เมื่อแก้ไฟล์จึงต้องสร้างใหม่เสมอ ไม่มีทางใช้ image เก่าโดยไม่รู้ตัว
"""
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from worker.sandbox import FLAGS, LABEL, SandboxError, docker

SANDBOX = Path(__file__).resolve().parents[2] / "sandbox"
FOLDERS = ("python", "c-cpp", "java", "csharp", "quality", "jplag", "ast", "report")


def image(folder: str) -> str:
    recipe = hashlib.sha256()
    # Windows กับ Linux เรียงตัวพิมพ์ใหญ่เล็กต่างกัน ถ้าไม่กำหนดเองจะได้ tag คนละตัว
    files = [path for path in (SANDBOX / folder).iterdir() if path.is_file()]
    for path in sorted(files, key=lambda path: path.name.lower()):
        recipe.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return f"oj-sandbox-{folder}:{recipe.hexdigest()[:12]}"


def exists(name: str) -> bool:
    done = subprocess.run(["docker", "image", "inspect", name], capture_output=True, timeout=30)
    return done.returncode == 0


def missing() -> list[str]:
    return [folder for folder in FOLDERS if not exists(image(folder))]


def docker_ready() -> bool:
    try:
        done = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"], capture_output=True,
            timeout=15, creationflags=FLAGS)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def versions() -> dict[str, str]:
    """เวอร์ชันจริงที่อยู่ใน image ใช้แสดงในหน้าส่งงาน"""
    def ask(folder: str, *command: str) -> str:
        done = docker("run", "--rm", "--network", "none", "--label", LABEL, image(folder), *command)
        if done.returncode:
            raise SandboxError(done.stderr.decode(errors="replace")[:300])
        return done.stdout.decode().strip()

    with ThreadPoolExecutor() as pool:
        python, gcc, java, dotnet = pool.map(lambda args: ask(*args), (
            ("python", "python", "--version"),
            ("c-cpp", "gcc", "-dumpfullversion"),
            ("java", "java", "--version"),
            ("csharp", "dotnet", "--list-runtimes"),
        ))
    return {"python": python, "c": f"GCC {gcc} (C23)", "cpp": f"GCC {gcc} (C++23)",
            "java": f"Java {java.split()[1]}", "csharp": f".NET {dotnet.split()[1]} (C# 14)"}


def main() -> int:
    if not docker_ready():
        print("Docker ยังไม่ทำงาน กรุณาเปิด Docker Desktop รอจนพร้อม แล้วลองใหม่")
        return 2
    folders = missing()
    if "--check" in sys.argv:
        for folder in folders:
            print(f"ไม่พบ image ของ {folder}")
        return 1 if folders else 0
    for folder in folders:
        print(f"กำลังสร้าง image ของ {folder} ครั้งแรกอาจใช้เวลาหลายนาที", flush=True)
        done = subprocess.run(
            ["docker", "build", "--quiet", "--tag", image(folder), str(SANDBOX / folder)])
        if done.returncode:
            print(f"สร้าง image ของ {folder} ไม่สำเร็จ ดูข้อความด้านบน")
            return 1
    print("image ของตัวตรวจพร้อมแล้ว")
    return 0


if __name__ == "__main__":
    sys.exit(main())
