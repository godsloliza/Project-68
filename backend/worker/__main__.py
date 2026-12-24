"""เปิดตัวตรวจ: python -m worker   หยุดด้วย Ctrl+C งานที่ค้างจะกลับเข้าคิว"""
import signal
import sys

from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from worker import images
from worker.runner import Worker
from worker.sandbox import SandboxError


def main() -> int:
    try:
        if not images.docker_ready():
            print("Docker ยังไม่ทำงาน กรุณาเปิด Docker Desktop รอจนพร้อม แล้วลองใหม่")
            return 2
        if missing := images.missing():
            print(f"ไม่พบ image ของ {', '.join(missing)}")
            print("สร้างด้วยคำสั่งนี้ในโฟลเดอร์ backend แล้วลองใหม่")
            print(r"  .\.venv\Scripts\python -m worker.images")
            return 3
        worker = Worker(settings.judge_concurrency)
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), lambda *_: worker.stop())
        worker.run()
    except (SQLAlchemyError, RedisError):
        print("เชื่อมต่อฐานข้อมูลหรือ Redis ไม่ได้ กรุณาเปิดระบบด้วย start.cmd")
        return 4
    except SandboxError as error:
        print(f"เปิดตัวตรวจไม่สำเร็จ: {error}")
        return 5
    return 0


if __name__ == "__main__":
    sys.exit(main())
