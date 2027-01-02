"""cadangan biner file dataset untuk disk ephemeral produksi

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2027-01-02 18:50:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "dataset_files" not in inspector.get_table_names():
        op.create_table(
            "dataset_files",
            sa.Column("dataset_id", sa.String(length=36), nullable=False),
            sa.Column("content", sa.LargeBinary(), nullable=False),
            sa.PrimaryKeyConstraint("dataset_id"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "dataset_files" in inspector.get_table_names():
        op.drop_table("dataset_files")
