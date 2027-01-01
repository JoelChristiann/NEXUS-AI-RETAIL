"""kolom uang ke numeric

Revision ID: 6147accd994f
Revises: e90816c18776
Create Date: 2026-12-19 18:59:37.448848
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '6147accd994f'
down_revision: Union[str, None] = 'e90816c18776'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # batch_alter_table: SQLite tidak mendukung ALTER COLUMN langsung; PostgreSQL menjalankan ALTER biasa.
    with op.batch_alter_table("products") as batch:
        batch.alter_column(
            "unit_price",
            existing_type=sa.Float(),
            type_=sa.Numeric(precision=18, scale=2, asdecimal=False),
            existing_nullable=False,
        )
    with op.batch_alter_table("sales") as batch:
        batch.alter_column(
            "total",
            existing_type=sa.Float(),
            type_=sa.Numeric(precision=18, scale=2, asdecimal=False),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("sales") as batch:
        batch.alter_column(
            "total",
            existing_type=sa.Numeric(precision=18, scale=2, asdecimal=False),
            type_=sa.Float(),
            existing_nullable=False,
        )
    with op.batch_alter_table("products") as batch:
        batch.alter_column(
            "unit_price",
            existing_type=sa.Numeric(precision=18, scale=2, asdecimal=False),
            type_=sa.Float(),
            existing_nullable=False,
        )
