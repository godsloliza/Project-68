"""reports: ไฟล์รายงาน การแจ้งเตือน และค่าของระบบ ไม่แตะตารางเดิม

Revision ID: 0008
Revises: 0007
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

Time = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "report_exports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("format", sa.String(10), nullable=False),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id")),
        sa.Column("section_id", sa.Integer, sa.ForeignKey("sections.id")),
        sa.Column("section_ids", JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("created_at", Time, nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", Time),
        sa.Column("expires_at", Time),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", Time),
        sa.Column("tries", sa.Integer, nullable=False, server_default="0"),
        sa.Column("storage_name", sa.String(32), unique=True),
        sa.Column("size", sa.Integer),
    )
    op.create_index("ix_report_exports_user_id", "report_exports", ["user_id"])
    op.create_index("ix_report_exports_active", "report_exports", ["id"],
                    postgresql_where=sa.text("status IN ('queued', 'running')"))
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("target_id", sa.Integer, nullable=False),
        sa.Column("data", JSONB, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", Time, nullable=False, server_default=sa.func.now()),
        sa.Column("read_at", Time),
        sa.UniqueConstraint("user_id", "kind", "target_id"),
    )
    op.create_index("ix_notifications_user_id_created_at", "notifications",
                    ["user_id", "created_at"])
    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(40), primary_key=True),
        sa.Column("value", JSONB, nullable=False),
        sa.Column("updated_at", Time, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_by", sa.Integer, sa.ForeignKey("users.id")),
    )


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_table("notifications")
    op.drop_table("report_exports")
