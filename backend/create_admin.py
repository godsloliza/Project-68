from getpass import getpass
from sqlalchemy import select

from database import SessionLocal
from models import User
from security import hash_password

email = input("Admin email: ").strip().lower()
name = input("Full name: ").strip()
password = getpass("Password (at least 8 characters): ")

with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == email)):
        print("Email already exists")
    else:
        db.add(User(email=email, full_name=name, role="admin",
                    password_hash=hash_password(password)))
        db.commit()
        print("Admin created")