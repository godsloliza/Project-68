"""สร้างบัญชีผู้ดูแลระบบ: python create_admin.py"""
import sys
from getpass import getpass

from pydantic import ValidationError

from app.core.database import SessionLocal
from app.schemas.user import RegisterIn
from app.services.users import EmailTaken, create_user


def main() -> int:
    try:
        data = RegisterIn(
            email=input("Admin email: ").strip(),
            full_name=input("Full name: ").strip(),
            password=getpass("Password (at least 8 characters): "),
        )
    except ValidationError as error:
        for problem in error.errors(include_input=False):
            print(f"{problem['loc'][0]}: {problem['msg']}")
        return 1
    with SessionLocal() as db:
        try:
            create_user(db, data, role="admin")
        except EmailTaken:
            print("Email already exists")
            return 1
    print("Admin created")
    return 0


if __name__ == "__main__":
    sys.exit(main())
