"""app is the only channel: drop sessions, and the Telegram and WhatsApp channel values

The Telegram bot and the WhatsApp bot stub are gone (AGENTS.md, "Settled (channels, 2026-12-06)").
Deletes every user who came from them and, by cascade, their checks. Drops the `sessions` table
of the chat state machine, which nothing wrote to.

Revision ID: 3b8f5c1e7a94
Revises: c7e41b9d2a60
Create Date: 2026-12-06 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3b8f5c1e7a94"
down_revision: str | Sequence[str] | None = "c7e41b9d2a60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. Deletes every Telegram and WhatsApp user (and, by cascade, their checks)."""
    op.drop_table("sessions")
    op.execute("DELETE FROM users WHERE channel IN ('wa', 'tg')")
    op.drop_constraint("channel", "users", type_="check")
    op.create_check_constraint("channel", "users", "channel IN ('app')")


def downgrade() -> None:
    """Downgrade schema. The deleted users and checks do not come back."""
    op.drop_constraint("channel", "users", type_="check")
    op.create_check_constraint("channel", "users", "channel IN ('wa', 'tg', 'app')")
    op.create_table(
        "sessions",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "state",
            sa.Enum(
                "IDLE",
                "VERDICT_GIVEN",
                "EMERGENCY",
                "CONSENT",
                "DRAFTING",
                "AWAITING_APPROVAL",
                "FILED",
                name="session_state",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("last_analysis_id", sa.BigInteger(), nullable=True),
        sa.Column("open_case_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["last_analysis_id"], ["analyses.id"]),
        sa.ForeignKeyConstraint(["open_case_id"], ["cases.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
