"""API สำหรับเทสต์ในเบราว์เซอร์: ฐานข้อมูล judge_e2e ใหม่ทุกครั้ง พร้อมบัญชีทดสอบ"""
import os
import secrets
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]
SERVER = "postgresql+psycopg://judge:judge@127.0.0.1:55432/"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["DATABASE_URL"] = SERVER + "judge_e2e"
os.environ["REDIS_URL"] = "redis://127.0.0.1:56379/1"
os.environ["ALLOWED_ORIGINS"] = '["http://127.0.0.1:5174"]'
os.environ["COOKIE_SECURE"] = "false"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="judge-e2e-")

import guard
import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.core import security
from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.main import app
from app.models import Course, Section, User
from app.services.users import get_role

guard.check(*(os.environ[name] for name in ("SECRET_KEY", "DATABASE_URL", "REDIS_URL")))
security.BCRYPT_ROUNDS = 4
PASSWORD = "e2e only password"  # ตรงกับ frontend/e2e/helpers.ts


def prepare() -> None:
    server = create_engine(SERVER + "judge_test", isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS judge_e2e WITH (FORCE)"))
        connection.execute(text("CREATE DATABASE judge_e2e"))
    server.dispose()
    redis_client.flushdb()
    with engine.begin() as connection:
        config = Config(BACKEND / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def seed() -> None:
    with SessionLocal() as db:
        def add(role: str, email: str, password: str = PASSWORD, **values) -> User:
            user = User(
                email=email, full_name=email.split("@")[0], role_ref=get_role(db, role),
                password_hash=security.hash_password(password), **values,
            )
            db.add(user)
            db.flush()
            return user

        add("admin", "admin@example.com")
        add("teacher", "teacher@example.com")
        add("student", "student@example.com", student_code="650001")
        add("student", "first@example.com", "e2e-temporary", must_change_password=True)
        other = add("teacher", "other@example.com")
        course = Course(code="SEED1", name="วิชาตัวอย่าง", teacher_id=other.id)
        db.add(course)
        db.flush()
        for name, code in (("นำเข้า", None), ("เข้าร่วม", "E2EJOINCDE")):
            db.add(Section(
                course_id=course.id, teacher_id=other.id, name=name, term="1/2569",
                join_code=code,
            ))
            db.flush()
        db.commit()


if __name__ == "__main__":
    prepare()
    seed()
    uvicorn.run(app, host="127.0.0.1", port=8100, log_level="warning")
