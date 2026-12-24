"""ชุดทดสอบใช้ PostgreSQL และ Redis จริงจาก docker-compose.test.yml เท่านั้น"""
import os
import secrets
import shutil
import tempfile
from pathlib import Path

os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)  # ค่าใหม่ทุกครั้งที่รัน
# TEST_PART=2 หรือ 3 ให้รันพร้อมชุดหลักได้ เพราะใช้ฐานข้อมูลและ Redis คนละตัว
PART = os.environ.get("TEST_PART", "1")
DATABASE = "judge_test" if PART == "1" else f"judge_test_{PART}"
SERVER = "postgresql+psycopg://judge:judge@127.0.0.1:55432/"
os.environ["DATABASE_URL"] = SERVER + DATABASE
os.environ["REDIS_URL"] = f"redis://127.0.0.1:56379/{PART if PART != '1' else 0}"
os.environ["ALLOWED_ORIGINS"] = '["http://testserver"]'
os.environ["COOKIE_SECURE"] = "false"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="judge-test-")

import guard
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core import security
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.main import app
from app.schemas.user import RegisterIn
from app.services.users import create_user

guard.check(*(os.environ[name] for name in ("SECRET_KEY", "DATABASE_URL", "REDIS_URL")))
security.BCRYPT_ROUNDS = 4  # ให้ชุดทดสอบเร็ว ระบบจริงใช้ 12

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "correct horse battery"
ORIGIN = {"Origin": "http://testserver"}


def alembic(connection, action, revision: str) -> None:
    config = Config(BACKEND / "alembic.ini")
    config.attributes["connection"] = connection
    action(config, revision)


@pytest.fixture(scope="session", autouse=True)
def schema():
    if PART != "1":
        admin = create_engine(SERVER + "judge_test", isolation_level="AUTOCOMMIT")
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"))
            connection.execute(text(f"CREATE DATABASE {DATABASE}"))
        admin.dispose()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        alembic(connection, command.upgrade, "head")
    yield
    engine.dispose()
    shutil.rmtree(settings.storage_dir, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean(schema):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, courses RESTART IDENTITY CASCADE"))
    redis_client.flushdb()
    for file in settings.storage_dir.iterdir():
        file.unlink()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app, headers=ORIGIN) as c:
        yield c


@pytest.fixture
def login_as(db):
    """สร้างบัญชีแล้วคืน client ที่เข้าสู่ระบบแล้ว ดู id ได้จาก client.user"""

    def make(role: str, email: str | None = None) -> TestClient:
        email = email or f"{role}@example.com"
        create_user(db, RegisterIn(email=email, password=PASSWORD, full_name=role), role)
        c = TestClient(app, headers=ORIGIN)
        response = c.post("/api/auth/login", json={"email": email, "password": PASSWORD})
        assert response.status_code == 200, response.text
        c.user = response.json()
        return c

    return make


@pytest.fixture
def scratch_engine():
    """ฐานข้อมูลเปล่าแยกต่างหากสำหรับทดสอบ migration"""
    admin = create_engine(settings.database_url.get_secret_value(), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE}_migration WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {DATABASE}_migration"))
    scratch = create_engine(admin.url.set(database=f"{DATABASE}_migration"))
    yield scratch
    scratch.dispose()
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {DATABASE}_migration WITH (FORCE)"))
    admin.dispose()
