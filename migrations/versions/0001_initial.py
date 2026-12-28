"""initial tables: signals, digests, api_keys

Revision ID: 0001
Revises:
Create Date: 2026-11-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.Enum("web", "email", "api", name="source"), nullable=False),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status", sa.Enum("new", "triaged", "archived", name="status"), nullable=False
        ),
        sa.Column("tags", sa.JSON(), nullable=False),
    )
    op.create_index("ix_signals_created_at", "signals", ["created_at"])
    op.create_table(
        "digests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("week", sa.String(), nullable=False),
        sa.Column("summary", sa.String(), nullable=False),
        sa.Column("signal_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_digests_week", "digests", ["week"], unique=True)
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("scope", sa.Enum("ingest", "admin", name="scope"), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
    )
    op.create_index("ix_api_keys_token_hash", "api_keys", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_table("api_keys")
    op.drop_table("digests")
    op.drop_table("signals")
