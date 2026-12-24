"""ตั้งรหัสผ่านใหม่ให้ผู้ดูแลระบบ: python reset_password.py"""
import sys
from getpass import getpass

from pydantic import TypeAdapter, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import Role, User
from app.schemas.user import NewPassword
from app.services import rate_limit
from app.services.auth import reset_password


def choose(admins: list[User]) -> User | None:
    print("บัญชีผู้ดูแลระบบ")
    for number, admin in enumerate(admins, 1):
        status = "" if admin.is_active else " [ปิดใช้งาน]"
        print(f"  {number}. {admin.email} ({admin.full_name}){status}")
    if len(admins) == 1:
        answer = input("กด Enter เพื่อใช้บัญชีนี้ หรือพิมพ์ x เพื่อยกเลิก: ").strip() or "1"
    else:
        answer = input(f"พิมพ์หมายเลข 1-{len(admins)} หรือ x เพื่อยกเลิก: ").strip()
    if answer.isdecimal() and 1 <= int(answer) <= len(admins):
        return admins[int(answer) - 1]
    return None


def ask_password() -> str | None:
    print("ตัวอักษรของรหัสผ่านจะไม่แสดงขณะพิมพ์ เป็นเรื่องปกติ")
    for _ in range(3):
        password = getpass("รหัสผ่านใหม่ (อย่างน้อย 8 ตัวอักษร): ")
        try:
            TypeAdapter(NewPassword).validate_python(password)
        except ValidationError:
            print("ใช้รหัสผ่านนี้ไม่ได้ ต้องยาวอย่างน้อย 8 ตัวอักษร และไม่เกิน 72 ไบต์ "
                  "(อังกฤษ 72 ตัว หรือไทย 24 ตัว)")
            continue
        if getpass("พิมพ์รหัสผ่านใหม่อีกครั้ง: ") == password:
            return password
        print("รหัสผ่านทั้งสองครั้งไม่ตรงกัน กรุณาพิมพ์ใหม่")
    return None


def run(db: Session) -> int:
    admins = db.scalars(
        select(User).join(User.role_ref).where(Role.name == "admin").order_by(User.id)
    ).all()
    if not admins:
        print("ยังไม่มีบัญชีผู้ดูแลระบบ สร้างด้วย create_admin.py")
        return 1
    user = choose(list(admins))
    if user is None:
        print("ยกเลิกแล้ว ไม่มีการเปลี่ยนแปลง")
        return 1
    password = ask_password()
    if password is None:
        print("ไม่ได้เปลี่ยนรหัสผ่าน กรุณาเริ่มใหม่")
        return 1
    reset_password(db, user, password)
    print(f"ตั้งรหัสผ่านใหม่ของ {user.email} แล้ว")
    if not user.is_active:
        print("บัญชีนี้ถูกปิดใช้งานอยู่ จึงยังเข้าสู่ระบบไม่ได้")
    try:
        rate_limit.clear_account(user.email, user.id)
    except RedisError:
        print("แต่ล้างจำนวนครั้งที่ลองผิดไม่ได้ เพราะ Redis ไม่ทำงาน "
              "ถ้าเข้าสู่ระบบไม่ได้ให้รอ 15 นาที")
    return 0


def main() -> int:
    print("กำลังเชื่อมต่อฐานข้อมูล")
    try:
        with SessionLocal() as db:
            return run(db)
    except OperationalError:
        print("เชื่อมต่อฐานข้อมูลไม่ได้ เปิด Docker Desktop แล้วรัน start.cmd จากนั้นลองใหม่")
    except ProgrammingError:
        print("โครงสร้างฐานข้อมูลยังไม่ล่าสุด ดูขั้นตอน alembic ใน README.md")
    except (KeyboardInterrupt, EOFError):
        print("\nยกเลิกแล้ว ไม่มีการเปลี่ยนแปลง")
    return 1


if __name__ == "__main__":
    sys.exit(main())
