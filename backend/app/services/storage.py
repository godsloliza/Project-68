"""เก็บไฟล์ด้วยชื่อสุ่ม ชื่อที่ผู้ใช้ตั้งไม่เคยกลายเป็นที่อยู่บนดิสก์"""
import re
import uuid
from pathlib import Path

from app.core.config import settings


def save(content: bytes) -> str:
    name = uuid.uuid4().hex
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    with open(settings.storage_dir / name, "xb") as file:
        file.write(content)
    return name


def path(name: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", name):
        raise ValueError("bad storage name")
    return settings.storage_dir / name


def discard(names: list[str]) -> None:
    for name in names:
        path(name).unlink(missing_ok=True)
