"""TEST_PART=2 ถึง 4 รันพร้อมชุดหลักได้ เพราะใช้ฐานข้อมูล Redis และป้ายของ container คนละตัว"""
import os

PART = int(os.environ.get("TEST_PART", "1"))
DATABASE = "judge_test" if PART == 1 else f"judge_test_{PART}"
SERVER = "postgresql+psycopg://judge:judge@127.0.0.1:55432/"
REDIS_URL = f"redis://127.0.0.1:56379/{0 if PART == 1 else PART}"
LABEL = f"online-judge.test={PART}"
