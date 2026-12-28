"""add priority to signals

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("signals") as batch:
        batch.add_column(
            sa.Column(
                "priority",
                sa.Enum("low", "normal", "high", name="priority"),
                nullable=False,
                server_default="normal",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("signals") as batch:
        batch.drop_column("priority")
