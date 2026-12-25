"""ที่อยู่ทั้งหมดของระบบสาธิต และการป้องกันไม่ให้ไปถึงระบบจริง

ต้องเรียก enter() ก่อน import โมดูลใน app เพราะ app อ่านค่าตั้งตอน import
"""
import os
import secrets
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SERVER = "postgresql+psycopg://judge:judge@127.0.0.1:55433/"
DATABASE = "judge_demo"
INITIAL = "judge_demo_initial"  # สำเนาหลังสร้างข้อมูลเสร็จ ใช้ตอนคืนค่าเริ่มต้น
REDIS = "redis://127.0.0.1:56380/0"
FOLDER = BACKEND / "storage-demo"
FILES = FOLDER / "files"
INITIAL_FILES = FOLDER / "initial"
STATE = FOLDER / "state.json"
SECRET = BACKEND / ".env.demo"
ACCOUNTS = ROOT / "demo-accounts.txt"
API_PORT = 8001
WEB_PORT = 5183
# ใช้ 127.0.0.1 ไม่ใช่ localhost เพราะ cookie แยกตามชื่อเครื่อง ไม่แยกตามพอร์ต
WEB = f"http://127.0.0.1:{WEB_PORT}"


class NotDemo(RuntimeError):
    """ค่าที่ตั้งไว้ไม่ใช่ของระบบสาธิต จึงไม่ทำต่อ"""


def check(database_url: str, redis_url: str, storage: Path, secret_key: str) -> None:
    """เรียกก่อนทุกขั้นที่เขียนหรือลบข้อมูล"""
    database, redis = make_url(database_url), make_url(redis_url)
    if database.database != DATABASE:
        raise NotDemo(f"ฐานข้อมูลต้องชื่อ {DATABASE}")
    if (database.host, database.port) != ("127.0.0.1", 55433) or database.query:
        raise NotDemo("ฐานข้อมูลต้องอยู่ใน docker-compose.demo.yml")
    if (redis.host, redis.port) != ("127.0.0.1", 56380) or redis.query:
        raise NotDemo("Redis ต้องอยู่ใน docker-compose.demo.yml")
    if Path(storage).resolve() != FILES.resolve():
        raise NotDemo("โฟลเดอร์ไฟล์ต้องเป็นของระบบสาธิต")
    if secret_key == dotenv_values(BACKEND / ".env").get("SECRET_KEY"):
        raise NotDemo("ระบบสาธิตใช้ SECRET_KEY ของระบบจริงไม่ได้")


def enter() -> None:
    if not SECRET.exists():
        SECRET.write_text(f"SECRET_KEY={secrets.token_urlsafe(48)}\n", encoding="utf-8")
    # ตั้งทุกค่าที่ .env ของระบบจริงมี ค่าใน environment มาก่อนไฟล์เสมอ
    os.environ.update({
        "SECRET_KEY": dotenv_values(SECRET)["SECRET_KEY"] or "",
        "DATABASE_URL": SERVER + DATABASE,
        "REDIS_URL": REDIS,
        "ALLOWED_ORIGINS": f'["{WEB}"]',
        "COOKIE_SECURE": "false",
        "API_DOCS": "false",
        "DEMO_MODE": "true",
        "STORAGE_DIR": str(FILES),
        "SANDBOX_LABEL": "online-judge.demo=1",
    })
    verify()


def verify() -> None:
    """ตรวจค่าที่ app ใช้จริง ไม่ใช่เพียงค่าที่ตั้งใจจะใช้"""
    from app.core.config import settings

    check(settings.database_url.get_secret_value(), settings.redis_url.get_secret_value(),
          settings.storage_dir, settings.secret_key.get_secret_value())
