"""tambahkan harga modal produk

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-27 13:20:00
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.add_column(sa.Column("cost_price", sa.Numeric(18, 2, asdecimal=False), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.drop_column("cost_price")
