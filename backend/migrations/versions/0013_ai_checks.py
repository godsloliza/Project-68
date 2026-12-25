"""ai_checks: ค่าประมาณโอกาสที่ใช้ AI และข้อกำหนดการใช้ AI ของแต่ละงาน เพิ่มอย่างเดียว

Revision ID: 0013
Revises: 0012
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

EMPTY = sa.text("'[]'")


def upgrade() -> None:
    # ว่างคือผู้สอนยังไม่ได้กำหนด งานเดิมจึงไม่ถูกตีความว่าห้ามหรืออนุญาต
    op.add_column("assignments", sa.Column("ai_policy", sa.String(10)))
    time = sa.DateTime(timezone=True)
    op.create_table(
        "ai_checks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id"), nullable=False,
                  unique=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", time),
        sa.Column("tries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("model_version", sa.String(40), nullable=False, server_default=""),
        sa.Column("outcome", sa.String(20)),
        sa.Column("percent", sa.Numeric(5, 2)),
        sa.Column("level", sa.String(10)),
        sa.Column("reasons", postgresql.JSONB, nullable=False, server_default=EMPTY),
        sa.Column("traces", postgresql.JSONB, nullable=False, server_default=EMPTY),
        sa.Column("features", postgresql.JSONB),
        sa.Column("review", sa.String(20), nullable=False, server_default="new"),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("reviewed_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", time),
        sa.Column("created_at", time, nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", time),
        sa.CheckConstraint("percent BETWEEN 0 AND 100", name="ai_checks_percent_check"),
    )
    op.create_index("ix_ai_checks_active", "ai_checks", ["id"],
                    postgresql_where=sa.text("status IN ('queued', 'running')"))


def downgrade() -> None:
    op.drop_table("ai_checks")
    op.drop_column("assignments", "ai_policy")
