"""ใช้เป็น healthcheck: ตัวตรวจใน container นี้ยังรายงานตัวอยู่หรือไม่"""
import socket
import sys

from app.core.redis import redis_client
from app.services.judging import WORKER_KEY

sys.exit(0 if any(redis_client.scan_iter(f"{WORKER_KEY}{socket.gethostname()}-*")) else 1)
