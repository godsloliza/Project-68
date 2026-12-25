"""structure: ความคล้ายของโครงสร้าง (AST) เพิ่มคอลัมน์เท่านั้น ผลเดิมไม่เปลี่ยน

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("similarity_runs", sa.Column(
        "structure_version", sa.String(40), nullable=False, server_default=""))
    op.add_column("similarity_runs", sa.Column(
        "min_nodes", sa.Integer, nullable=False, server_default="0"))
    op.add_column("similarity_results", sa.Column("structure", sa.Numeric(5, 2)))
    op.add_column("similarity_results", sa.Column(
        "structure_partial", sa.Boolean, nullable=False, server_default=sa.false()))


def downgrade() -> None:
    for table, column in (
        ("similarity_results", "structure_partial"), ("similarity_results", "structure"),
        ("similarity_runs", "min_nodes"), ("similarity_runs", "structure_version"),
    ):
        op.drop_column(table, column)
