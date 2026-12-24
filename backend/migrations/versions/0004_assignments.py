"""assignments: กำหนดเวลารายกลุ่ม, test case แบบละเอียด, ไฟล์ที่ส่ง และคิวตรวจ

Revision ID: 0004
Revises: 0003
"""
import hashlib
import uuid

import sqlalchemy as sa
from alembic import op

from app.core.config import settings

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

MAIN_FILES = {
    "python": "main.py", "c": "main.c", "cpp": "main.cpp", "java": "Main.java",
    "csharp": "Program.cs",
}


def column(name, type_, default):
    return sa.Column(name, type_, nullable=False, server_default=default)


def upgrade() -> None:
    # งาน: งานเดิมนักศึกษาเห็นอยู่แล้ว จึงถือว่าเผยแพร่แล้ว
    op.add_column("assignments", column("status", sa.String(20), "published"))
    op.alter_column("assignments", "status", server_default="draft")
    op.add_column("assignments", column("max_score", sa.Integer, "100"))
    op.add_column("assignments", column("late_penalty_percent", sa.Integer, "0"))
    op.add_column("assignments", sa.Column("max_attempts", sa.Integer))
    op.create_table(
        "assignment_schedules",
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"),
                  primary_key=True, autoincrement=False),
        sa.Column("section_id", sa.Integer, sa.ForeignKey("sections.id"),
                  primary_key=True, autoincrement=False),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("late_until", sa.DateTime(timezone=True)),
        sa.CheckConstraint("due_at > opens_at", name="assignment_schedules_due_check"),
        sa.CheckConstraint("late_until > due_at", name="assignment_schedules_late_check"),
    )
    op.create_index("ix_assignment_schedules_section_id", "assignment_schedules", ["section_id"])
    op.execute(
        "INSERT INTO assignment_schedules (assignment_id, section_id, opens_at, due_at) "
        "SELECT a.id, s.id, LEAST(now(), a.deadline - interval '1 minute'), a.deadline "
        "FROM assignments a JOIN sections s ON s.course_id = a.course_id"
    )
    op.drop_column("assignments", "deadline")

    # test case
    op.add_column("test_cases", column("position", sa.Integer, "0"))
    op.execute(
        "UPDATE test_cases SET position = numbered.n FROM (SELECT id, row_number() "
        "OVER (PARTITION BY assignment_id ORDER BY id) AS n FROM test_cases) AS numbered "
        "WHERE numbered.id = test_cases.id"
    )
    op.add_column("test_cases", column("weight", sa.Integer, "1"))
    op.add_column("test_cases", column("compare_mode", sa.String(10), "trim"))
    op.add_column("test_cases", sa.Column("tolerance", sa.Float))
    op.alter_column("test_cases", "is_hidden", server_default=sa.false())

    # การส่ง
    op.add_column(
        "submissions", sa.Column("section_id", sa.Integer, sa.ForeignKey("sections.id"))
    )
    op.create_index("ix_submissions_section_id", "submissions", ["section_id"])
    op.execute(
        "UPDATE submissions SET section_id = s.id FROM enrollments e "
        "JOIN sections s ON s.id = e.section_id, assignments a "
        "WHERE a.id = submissions.assignment_id AND s.course_id = a.course_id "
        "AND e.user_id = submissions.user_id"
    )
    op.add_column("submissions", sa.Column("attempt", sa.Integer))
    op.execute(
        "UPDATE submissions SET attempt = numbered.n FROM (SELECT id, row_number() "
        "OVER (PARTITION BY assignment_id, user_id ORDER BY submitted_at, id) AS n "
        "FROM submissions) AS numbered WHERE numbered.id = submissions.id"
    )
    op.alter_column("submissions", "attempt", nullable=False)
    op.create_unique_constraint(
        "submissions_assignment_id_user_id_attempt_key", "submissions",
        ["assignment_id", "user_id", "attempt"],
    )
    op.add_column("submissions", column("is_late", sa.Boolean, sa.false()))
    op.add_column("submissions", column("late_penalty_percent", sa.Integer, "0"))
    op.alter_column("submissions", "score", nullable=True)
    op.execute("UPDATE submissions SET status = 'queued', score = NULL WHERE status = 'pending'")
    op.alter_column("submissions", "status", server_default="queued")

    files = op.create_table(
        "submission_files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id"), nullable=False),
        sa.Column("path", sa.String(200), nullable=False),
        sa.Column("storage_name", sa.String(32), nullable=False, unique=True),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint("submission_id", "path"),
    )
    connection = op.get_bind()
    for old in connection.execute(sa.text("SELECT id, language, code FROM submissions")).all():
        content = old.code.encode()
        name = uuid.uuid4().hex
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        (settings.storage_dir / name).write_bytes(content)
        connection.execute(files.insert().values(
            submission_id=old.id, path=MAIN_FILES.get(old.language, "main.txt"),
            storage_name=name, size=len(content), sha256=hashlib.sha256(content).hexdigest(),
        ))
    op.drop_column("submissions", "code")

    op.create_table(
        "execution_jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id"),
                  nullable=False, unique=True),
        column("status", sa.String(20), "queued"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index(
        "ix_execution_jobs_queued", "execution_jobs", ["id"],
        postgresql_where=sa.text("status = 'queued'"),
    )
    op.execute(
        "INSERT INTO execution_jobs (submission_id) "
        "SELECT id FROM submissions WHERE status = 'queued' ORDER BY id"
    )


def downgrade() -> None:
    """รวมไฟล์ของแต่ละการส่งกลับเป็นข้อความเดียว กำหนดเวลารายกลุ่มเหลือเวลาส่งที่ช้าที่สุด"""
    connection = op.get_bind()
    op.drop_table("execution_jobs")
    op.add_column("submissions", sa.Column("code", sa.Text))
    for submission_id in connection.scalars(sa.text("SELECT id FROM submissions")).all():
        names = connection.scalars(
            sa.text("SELECT storage_name FROM submission_files WHERE submission_id = :id "
                    "ORDER BY path"), {"id": submission_id},
        ).all()
        code = "\n".join((settings.storage_dir / name).read_text("utf-8") for name in names)
        connection.execute(
            sa.text("UPDATE submissions SET code = :code WHERE id = :id"),
            {"code": code, "id": submission_id},
        )
    op.alter_column("submissions", "code", nullable=False)
    op.drop_table("submission_files")
    op.execute("UPDATE submissions SET status = 'pending' WHERE status = 'queued'")
    op.execute("UPDATE submissions SET score = 0 WHERE score IS NULL")
    op.alter_column("submissions", "status", server_default=None)
    op.alter_column("submissions", "score", nullable=False)
    for name in ("late_penalty_percent", "is_late", "attempt", "section_id"):
        op.drop_column("submissions", name)
    op.alter_column("test_cases", "is_hidden", server_default=None)
    for name in ("tolerance", "compare_mode", "weight", "position"):
        op.drop_column("test_cases", name)
    op.add_column("assignments", sa.Column("deadline", sa.DateTime(timezone=True)))
    op.execute(
        "UPDATE assignments SET deadline = (SELECT max(due_at) FROM assignment_schedules "
        "WHERE assignment_id = assignments.id)"
    )
    op.drop_table("assignment_schedules")
    for name in ("max_attempts", "late_penalty_percent", "max_score", "status"):
        op.drop_column("assignments", name)
