"""similarity: ผลวิเคราะห์ความคล้าย และโค้ดตั้งต้นของงาน ไม่แตะตารางเดิม

Revision ID: 0007
Revises: 0006
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

Time = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "base_files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("language", sa.String(20), nullable=False),
        sa.Column("path", sa.String(200), nullable=False),
        sa.Column("storage_name", sa.String(32), nullable=False, unique=True),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint("assignment_id", "language", "path"),
    )
    op.create_table(
        "similarity_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("language", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", Time, nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", Time),
        sa.Column("finished_at", Time),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", Time),
        sa.Column("tries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error", sa.String(20)),
        sa.Column("tool_version", sa.String(40), nullable=False, server_default=""),
        sa.Column("min_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("base_sha", sa.String(64)),
        sa.Column("members", JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("clusters", JSONB, nullable=False, server_default=sa.text("'[]'")),
    )
    op.create_index("ix_similarity_runs_assignment_id", "similarity_runs", ["assignment_id"])
    op.create_index(
        "uq_similarity_runs_active", "similarity_runs", ["assignment_id", "language"],
        unique=True, postgresql_where=sa.text("status IN ('queued', 'running')"))
    op.create_index(
        "uq_similarity_runs_auto", "similarity_runs", ["assignment_id", "language"],
        unique=True, postgresql_where=sa.text("created_by IS NULL"))
    op.create_table(
        "similarity_results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.Integer, sa.ForeignKey("similarity_runs.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("first_id", sa.Integer, sa.ForeignKey("submissions.id"), nullable=False),
        sa.Column("second_id", sa.Integer, sa.ForeignKey("submissions.id"), nullable=False),
        sa.Column("average", sa.Numeric(5, 2)),
        sa.Column("maximum", sa.Numeric(5, 2)),
        sa.Column("is_identical", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_short", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_partial", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("review", sa.String(20), nullable=False, server_default="new"),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("reviewed_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", Time),
        sa.UniqueConstraint("run_id", "first_id", "second_id"),
        sa.CheckConstraint("first_id < second_id", name="similarity_results_order_check"),
    )
    op.create_index("ix_similarity_results_first_id", "similarity_results", ["first_id"])
    op.create_index("ix_similarity_results_second_id", "similarity_results", ["second_id"])
    op.create_table(
        "similarity_details",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("result_id", sa.Integer,
                  sa.ForeignKey("similarity_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("first_file_id", sa.Integer, sa.ForeignKey("submission_files.id"),
                  nullable=False),
        sa.Column("first_start", sa.Integer, nullable=False),
        sa.Column("first_end", sa.Integer, nullable=False),
        sa.Column("second_file_id", sa.Integer, sa.ForeignKey("submission_files.id"),
                  nullable=False),
        sa.Column("second_start", sa.Integer, nullable=False),
        sa.Column("second_end", sa.Integer, nullable=False),
        sa.Column("tokens", sa.Integer, nullable=False),
    )
    op.create_index("ix_similarity_details_result_id", "similarity_details", ["result_id"])


def downgrade() -> None:
    for table in ("similarity_details", "similarity_results", "similarity_runs", "base_files"):
        op.drop_table(table)
