"""กันไม่ให้ชุดทดสอบแตะฐานข้อมูลจริงหรือใช้ค่าลับจริง"""
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ENV_FILES = (Path(__file__).resolve().parents[1] / ".env",)
SCRATCH_PORTS = {"postgresql": 55432, "redis": 56379}
SCRATCH_DATABASES = {"judge_test", "judge_test_2", "judge_test_3", "judge_test_4", "judge_e2e"}


def check(secret_key: str, database_url: str, redis_url: str, env_files=ENV_FILES) -> None:
    database, redis = make_url(database_url), make_url(redis_url)
    for url in (database, redis):
        port = SCRATCH_PORTS[url.get_backend_name()]
        if url.host != "127.0.0.1" or url.port != port or url.query:
            raise RuntimeError("ชุดทดสอบใช้ได้เฉพาะบริการใน docker-compose.test.yml")
    if database.database not in SCRATCH_DATABASES:
        raise RuntimeError("ชุดทดสอบใช้ได้เฉพาะฐานข้อมูล judge_test กับ judge_e2e")
    for path in env_files:
        if secret_key == dotenv_values(path).get("SECRET_KEY"):
            raise RuntimeError("ชุดทดสอบใช้ SECRET_KEY เดียวกับ .env ไม่ได้")
