"""rubric: เกณฑ์คะแนนแยกด้าน เฉลยอ้างอิง และตัวอย่างผล เพิ่มเท่านั้น คะแนนเดิมไม่เปลี่ยน

Revision ID: 0010
Revises: 0009
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column("assignments", sa.Column("rubric", JSONB))
    op.add_column("assignments", sa.Column(
        "rubric_version", sa.Integer, nullable=False, server_default="0"))
    op.add_column("grades", sa.Column("breakdown", JSONB))
    op.create_table(
        "reference_files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("language", sa.String(20), nullable=False),
        sa.Column("solution", sa.Integer, nullable=False),
        sa.Column("path", sa.String(200), nullable=False),
        sa.Column("storage_name", sa.String(32), nullable=False, unique=True),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint("assignment_id", "language", "solution", "path"),
    )
    op.create_table(
        "rubric_previews",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False,
                  index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("rubric", JSONB, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", TIME),
        sa.Column("tries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("results", JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", TIME, nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", TIME),
    )
    op.create_index("ix_rubric_previews_active", "rubric_previews", ["id"],
                    postgresql_where=sa.text("status IN ('queued', 'running')"))


def downgrade() -> None:
    op.drop_table("rubric_previews")
    op.drop_table("reference_files")
    op.drop_column("grades", "breakdown")
    op.drop_column("assignments", "rubric_version")
    op.drop_column("assignments", "rubric")
