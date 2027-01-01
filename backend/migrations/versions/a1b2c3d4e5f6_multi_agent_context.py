"""tambahkan konteks dan pesan antar-agent

Revision ID: a1b2c3d4e5f6
Revises: 6147accd994f
Create Date: 2026-12-27 12:40:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "6147accd994f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("workflows") as batch:
        batch.add_column(sa.Column("context_json", sa.Text(), nullable=False, server_default="{}"))
        batch.add_column(sa.Column("revision_count", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "agent_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("workflow_id", sa.String(length=36), nullable=False),
        sa.Column("sender", sa.String(length=40), nullable=False),
        sa.Column("recipient", sa.String(length=40), nullable=False),
        sa.Column("message_type", sa.String(length=32), nullable=False, server_default="context"),
        sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_messages_workflow_id", "agent_messages", ["workflow_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_messages_workflow_id", table_name="agent_messages")
    op.drop_table("agent_messages")
    with op.batch_alter_table("workflows") as batch:
        batch.drop_column("revision_count")
        batch.drop_column("context_json")
