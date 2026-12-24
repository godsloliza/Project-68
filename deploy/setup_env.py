"""สร้าง deploy/.env พร้อมค่าลับแบบสุ่ม โดยไม่แสดงค่าบนหน้าจอ

    python deploy/setup_env.py https://judge.example.ac.th
"""
import re
import secrets
import sys
from pathlib import Path

target = Path(__file__).parent / ".env"


def main() -> int:
    origin = sys.argv[1] if len(sys.argv) == 2 else ""
    if not re.fullmatch(r"https://[a-z0-9.-]+(:\d+)?|http://localhost(:\d+)?", origin):
        print("ระบุที่อยู่เว็บ เช่น  python deploy/setup_env.py https://judge.example.ac.th")
        print("ใช้ http ได้เฉพาะ localhost เพราะ cookie ส่งผ่าน HTTPS เท่านั้น")
        return 1
    if target.exists():
        print("deploy/.env มีอยู่แล้ว ไม่ได้แก้ไข")
        return 1
    target.write_text("\n".join((
        "# ห้ามส่งไฟล์นี้ให้ผู้อื่นและห้ามใส่ใน git",
        f"SECRET_KEY={secrets.token_urlsafe(48)}",
        f"POSTGRES_PASSWORD={secrets.token_hex(24)}",
        f"REDIS_PASSWORD={secrets.token_hex(24)}",
        f"PUBLIC_ORIGIN={origin}",
        "WEB_PORT=8080",
        "# จำนวนงานที่ตรวจพร้อมกัน แต่ละงานใช้หน่วยความจำได้ถึง 1 GB",
        "JUDGE_CONCURRENCY=4",
        "# Linux: ใส่ผลของ  stat -c %g /var/run/docker.sock",
        "DOCKER_GID=0",
        "",
    )), encoding="utf-8")
    target.chmod(0o600)
    print("สร้าง deploy/.env แล้ว")
    return 0


if __name__ == "__main__":
    sys.exit(main())
