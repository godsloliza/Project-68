"""foundation: roles, สถานะบัญชี, assignments, timestamptz, join code และ audit log

Revision ID: 0002
Revises: 0001
"""
import secrets

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

ROLES = ("student", "teacher", "admin")
TIMESTAMPS = (
    ("users", "created_at", False),
    ("assignments", "deadline", True),
    ("submissions", "submitted_at", False),
)
INDEXES = (
    ("courses", "teacher_id"),
    ("enrollments", "user_id"),
    ("assignments", "course_id"),
    ("test_cases", "assignment_id"),
    ("submissions", "assignment_id"),
    ("submissions", "user_id"),
)
# ชื่อที่ PostgreSQL ตั้งตามชื่อตารางและคอลัมน์เดิม
RENAMED_CONSTRAINTS = (
    ("assignments", "problems_pkey", "assignments_pkey"),
    ("assignments", "problems_course_id_fkey", "assignments_course_id_fkey"),
    ("test_cases", "test_cases_problem_id_fkey", "test_cases_assignment_id_fkey"),
    ("submissions", "submissions_problem_id_fkey", "submissions_assignment_id_fkey"),
)


def upgrade() -> None:
    connection = op.get_bind()

    # บัญชีและ role
    unknown = connection.scalar(
        sa.text("SELECT count(*) FROM users WHERE role NOT IN :roles").bindparams(
            sa.bindparam("roles", ROLES, expanding=True)
        )
    )
    if unknown:
        raise RuntimeError(f"พบผู้ใช้ {unknown} คนที่มี role นอกเหนือจาก {ROLES} กรุณาแก้ก่อน")
    op.add_column(
        "users", sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true())
    )
    op.add_column(
        "users", sa.Column("token_version", sa.Integer, nullable=False, server_default="0")
    )
    roles = op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(20), nullable=False, unique=True),
    )
    op.bulk_insert(roles, [{"name": name} for name in ROLES])
    op.create_table(
        "user_roles",
        sa.Column(
            "user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True, autoincrement=False,
        ),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), nullable=False),
    )
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"])
    op.execute(
        "INSERT INTO user_roles (user_id, role_id) "
        "SELECT users.id, roles.id FROM users JOIN roles ON roles.name = users.role"
    )
    op.drop_column("users", "role")

    # problems -> assignments
    op.rename_table("problems", "assignments")
    op.execute("ALTER SEQUENCE problems_id_seq RENAME TO assignments_id_seq")
    op.alter_column("test_cases", "problem_id", new_column_name="assignment_id")
    op.alter_column("submissions", "problem_id", new_column_name="assignment_id")
    for table, old, new in RENAMED_CONSTRAINTS:
        op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {old} TO {new}")

    # เวลาเดิมบันทึกด้วย utcnow() โดยไม่มีเขตเวลา
    for table, column, nullable in TIMESTAMPS:
        op.alter_column(
            table, column, type_=sa.DateTime(timezone=True), existing_nullable=nullable,
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
    op.alter_column("users", "created_at", server_default=sa.func.now())
    op.alter_column("submissions", "submitted_at", server_default=sa.func.now())

    # รหัสเข้าร่วมวิชา
    op.add_column("courses", sa.Column("join_code", sa.String(16)))
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    for course_id in connection.scalars(sa.text("SELECT id FROM courses")).all():
        connection.execute(
            sa.text("UPDATE courses SET join_code = :code WHERE id = :id"),
            {"code": "".join(secrets.choice(alphabet) for _ in range(10)), "id": course_id},
        )
    op.alter_column("courses", "join_code", nullable=False)
    op.create_unique_constraint("courses_join_code_key", "courses", ["join_code"])

    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("actor_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("target_user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("ip_address", sa.String(45)),
        sa.Column("detail", postgresql.JSONB, nullable=False, server_default="{}"),
    )
    for column in ("action", "actor_id", "target_user_id"):
        op.create_index(f"ix_audit_logs_{column}", "audit_logs", [column])


def downgrade() -> None:
    """กลับไปโครงสร้างเดิม audit log สถานะบัญชี และรหัสเข้าร่วมวิชาจะหายไป"""
    op.drop_table("audit_logs")
    for table, column in INDEXES:
        op.drop_index(f"ix_{table}_{column}", table_name=table)
    op.drop_column("courses", "join_code")
    op.alter_column("users", "created_at", server_default=None)
    op.alter_column("submissions", "submitted_at", server_default=None)
    for table, column, nullable in TIMESTAMPS:
        op.alter_column(
            table, column, type_=sa.DateTime(), existing_nullable=nullable,
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
    for table, old, new in RENAMED_CONSTRAINTS:
        op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {new} TO {old}")
    op.alter_column("submissions", "assignment_id", new_column_name="problem_id")
    op.alter_column("test_cases", "assignment_id", new_column_name="problem_id")
    op.execute("ALTER SEQUENCE assignments_id_seq RENAME TO problems_id_seq")
    op.rename_table("assignments", "problems")
    op.add_column("users", sa.Column("role", sa.String(20)))
    op.execute(
        "UPDATE users SET role = roles.name FROM user_roles "
        "JOIN roles ON roles.id = user_roles.role_id WHERE user_roles.user_id = users.id"
    )
    op.alter_column("users", "role", nullable=False)
    op.drop_table("user_roles")
    op.drop_table("roles")
    op.drop_column("users", "token_version")
    op.drop_column("users", "is_active")
