"""app devices (spec 002)

Adds the "app" channel, the devices table (only a hash of each device token) and
messages.origin. See specs/002-app-check/data-model.md.

Revision ID: a103f9f66cdc
Revises: fe10bd2506e2
Create Date: 2026-11-28 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a103f9f66cdc"
down_revision: str | Sequence[str] | None = "fe10bd2506e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint("channel", "users", type_="check")
    op.create_check_constraint("channel", "users", "channel IN ('wa', 'tg', 'app')")

    op.create_table(
        "devices",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )

    op.add_column("messages", sa.Column("origin", sa.String(length=16), nullable=True))


def downgrade() -> None:
    """Downgrade schema. Deletes every app user (and, by cascade, their devices and checks)."""
    op.drop_column("messages", "origin")
    op.drop_table("devices")
    op.execute("DELETE FROM users WHERE channel = 'app'")
    op.drop_constraint("channel", "users", type_="check")
    op.create_check_constraint("channel", "users", "channel IN ('wa', 'tg')")
