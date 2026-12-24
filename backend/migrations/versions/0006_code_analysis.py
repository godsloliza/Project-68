"""code analysis: คำแนะนำคุณภาพโค้ด ไม่แตะตารางเดิม และไม่สั่งตรวจการส่งที่มีอยู่แล้ว

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

Time = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "code_analysis",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id"), nullable=False,
                  unique=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", Time),
        sa.Column("tries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tool", sa.String(40), nullable=False, server_default=""),
        sa.Column("version", sa.String(40), nullable=False, server_default=""),
        sa.Column("issues", JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", Time, nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", Time),
    )
    op.create_index("ix_code_analysis_active", "code_analysis", ["id"],
                    postgresql_where=sa.text("status IN ('queued', 'running')"))


def downgrade() -> None:
    op.drop_table("code_analysis")
