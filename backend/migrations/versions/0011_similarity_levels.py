"""ระดับและเหตุผลของคู่ที่คล้ายกัน ผลเดิมคงอยู่โดยไม่มีระดับ

Revision ID: 0011
Revises: 0010
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("similarity_runs", sa.Column(
        "levels_version", sa.Integer(), server_default="0", nullable=False))
    op.add_column("similarity_results", sa.Column("level", sa.String(10)))
    op.add_column("similarity_results", sa.Column("signals", postgresql.JSONB()))


def downgrade() -> None:
    op.drop_column("similarity_results", "signals")
    op.drop_column("similarity_results", "level")
    op.drop_column("similarity_runs", "levels_version")
