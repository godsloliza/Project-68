"""สร้าง backend/.env จาก .env.example พร้อม SECRET_KEY แบบสุ่ม โดยไม่แสดงค่าบนหน้าจอ"""
import secrets
from pathlib import Path

folder = Path(__file__).parent
target = folder / ".env"

if target.exists():
    print(".env มีอยู่แล้ว ไม่ได้แก้ไข")
else:
    text = (folder / ".env.example").read_text(encoding="utf-8")
    text = text.replace("SECRET_KEY=\n", f"SECRET_KEY={secrets.token_urlsafe(48)}\n", 1)
    target.write_text(text, encoding="utf-8")
    print("สร้าง .env แล้ว")
