"""users and courses: รหัสนักศึกษา รหัสผ่านชั่วคราว และกลุ่มเรียน

Revision ID: 0003
Revises: 0002
"""
import secrets

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

DEFAULT_SECTION = "กลุ่มเดิม"
DEFAULT_TERM = "ไม่ระบุ"


def upgrade() -> None:
    op.add_column("users", sa.Column("student_code", sa.String(20)))
    op.create_unique_constraint("users_student_code_key", "users", ["student_code"])
    op.add_column(
        "users",
        sa.Column("must_change_password", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "courses", sa.Column("is_closed", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.create_table(
        "sections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("teacher_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("term", sa.String(20), nullable=False),
        sa.Column("join_code", sa.String(16), unique=True),
        sa.Column("is_closed", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("course_id", "term", "name"),
    )
    op.create_index("ix_sections_teacher_id", "sections", ["teacher_id"])

    # วิชาเดิมทุกวิชาได้กลุ่มเรียนหนึ่งกลุ่ม พร้อมรหัสเข้าร่วมและนักศึกษาเดิม
    op.get_bind().execute(
        sa.text(
            "INSERT INTO sections (course_id, teacher_id, name, term, join_code) "
            "SELECT id, teacher_id, :name, :term, join_code FROM courses ORDER BY id"
        ),
        {"name": DEFAULT_SECTION, "term": DEFAULT_TERM},
    )
    op.add_column(
        "enrollments", sa.Column("section_id", sa.Integer, sa.ForeignKey("sections.id"))
    )
    op.execute(
        "UPDATE enrollments SET section_id = sections.id FROM sections "
        "WHERE sections.course_id = enrollments.course_id"
    )
    op.alter_column("enrollments", "section_id", nullable=False)
    op.drop_column("enrollments", "course_id")  # unique เดิมถูกลบไปพร้อมคอลัมน์
    op.create_unique_constraint(
        "enrollments_section_id_user_id_key", "enrollments", ["section_id", "user_id"]
    )
    op.drop_column("courses", "join_code")


def downgrade() -> None:
    """รวมทุกกลุ่มกลับเป็นวิชา ข้อมูลกลุ่มเรียนและรหัสนักศึกษาจะหายไป"""
    connection = op.get_bind()
    op.add_column("courses", sa.Column("join_code", sa.String(16)))
    op.execute(
        "UPDATE courses SET join_code = (SELECT join_code FROM sections "
        "WHERE course_id = courses.id AND join_code IS NOT NULL ORDER BY id LIMIT 1)"
    )
    missing = sa.text("SELECT id FROM courses WHERE join_code IS NULL")
    for course_id in connection.scalars(missing).all():
        connection.execute(
            sa.text("UPDATE courses SET join_code = :code WHERE id = :id"),
            {"code": secrets.token_hex(5).upper(), "id": course_id},
        )
    op.alter_column("courses", "join_code", nullable=False)
    op.create_unique_constraint("courses_join_code_key", "courses", ["join_code"])
    op.add_column(
        "enrollments", sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"))
    )
    op.execute(
        "UPDATE enrollments SET course_id = sections.course_id FROM sections "
        "WHERE sections.id = enrollments.section_id"
    )
    op.alter_column("enrollments", "course_id", nullable=False)
    op.drop_column("enrollments", "section_id")
    op.create_unique_constraint(
        "enrollments_course_id_user_id_key", "enrollments", ["course_id", "user_id"]
    )
    op.drop_table("sections")
    op.drop_column("courses", "is_closed")
    op.drop_column("users", "must_change_password")
    op.drop_column("users", "student_code")
