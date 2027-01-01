"""tambah snapshot harian dan evaluasi bulanan

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-27 13:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "daily_sales_snapshots",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("transaction_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_sold", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("revenue", sa.Numeric(18, 2, asdecimal=False), nullable=False, server_default="0"),
        sa.Column("filtered_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metrics_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "snapshot_date", name="uq_daily_snapshot_owner_date"),
    )
    op.create_index("ix_daily_sales_snapshots_owner_id", "daily_sales_snapshots", ["owner_id"])
    op.create_index("ix_daily_sales_snapshots_snapshot_date", "daily_sales_snapshots", ["snapshot_date"])
    op.create_table(
        "monthly_evaluations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="completed"),
        sa.Column("evaluation_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "year", "month", name="uq_monthly_eval_owner_period"),
    )
    op.create_index("ix_monthly_evaluations_owner_id", "monthly_evaluations", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_monthly_evaluations_owner_id", table_name="monthly_evaluations")
    op.drop_table("monthly_evaluations")
    op.drop_index("ix_daily_sales_snapshots_snapshot_date", table_name="daily_sales_snapshots")
    op.drop_index("ix_daily_sales_snapshots_owner_id", table_name="daily_sales_snapshots")
    op.drop_table("daily_sales_snapshots")
