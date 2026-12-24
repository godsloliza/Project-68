from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401  (ลงทะเบียนตารางทั้งหมด)
from app.core.config import settings
from app.core.database import Base


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("ไม่รองรับ offline mode เพราะ migration ต้องอ่านข้อมูลเดิม")

shared = context.config.attributes.get("connection")  # ชุดทดสอบส่ง connection มาเอง
if shared is not None:
    run(shared)
else:
    engine = create_engine(settings.database_url.get_secret_value(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        run(connection)
