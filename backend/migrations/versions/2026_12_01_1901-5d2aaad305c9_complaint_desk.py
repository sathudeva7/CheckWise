"""complaint desk (spec 007)

New tables complaints and complainants; cases become Authority Desk tickets; officers get one
role (admin), an email and an active flag; the scam taxonomy gains INS.

The enum columns are VARCHAR with CHECK constraints (native_enum=False), which autogenerate
does not compare, so those constraints are replaced by hand here. Old case statuses Triaged and
Referred become "In review" (data-model.md cases.status); other officer roles become admin.

Revision ID: 5d2aaad305c9
Revises: a103f9f66cdc
Create Date: 2026-12-01 19:01:57.980142

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "5d2aaad305c9"
down_revision: str | Sequence[str] | None = "a103f9f66cdc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_TYPES = ("OTP", "IMP", "BNK", "APK", "JOB", "INV", "LOT", "LOAN", "ROM", "SHOP", "FAM", "OK")
_NEW_TYPES = (*_OLD_TYPES[:-1], "INS", "OK")


def _in(column: str, values: Sequence[str]) -> str:
    quoted = ", ".join("'" + v.replace("'", "''") + "'" for v in values)
    return f"{column} IN ({quoted})"


def _enum(*values: str, name: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def upgrade() -> None:
    op.create_table(
        "complaints",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            _enum("collecting", "review", "submitted", "abandoned", name="complaint_status"),
            nullable=False,
        ),
        sa.Column("source", _enum("helper", "form", name="complaint_source"), nullable=False),
        sa.Column("lang", sa.String(length=8), nullable=False),
        sa.Column("followups", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("departments", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("pending", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("questions_asked", sa.Integer(), nullable=False),
        sa.Column("narrative_masked", sa.Text(), nullable=False),
        sa.Column("statement_en", sa.Text(), nullable=True),
        sa.Column("statement_local", sa.Text(), nullable=True),
        sa.Column(
            "statement_source", _enum("gemini", "template", name="statement_source"), nullable=True
        ),
        sa.Column("suggested_department", sa.String(length=16), nullable=True),
        sa.Column("draft_hash", sa.CHAR(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    # One open complaint per check (research R12); submitted ones are guarded in code (409).
    op.create_index(
        "uq_complaints_open_per_check",
        "complaints",
        ["user_id", "message_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('collecting', 'review')"),
    )
    op.create_index("ix_complaints_user_submitted", "complaints", ["user_id", "submitted_at"])
    op.create_table(
        "complainants",
        sa.Column("complaint_id", sa.BigInteger(), nullable=False),
        sa.Column("name_enc", sa.LargeBinary(), nullable=False),
        sa.Column("nic_enc", sa.LargeBinary(), nullable=False),
        sa.Column("phone_enc", sa.LargeBinary(), nullable=False),
        sa.Column("district", sa.String(length=32), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("complaint_id"),
    )

    # cases -> Authority Desk tickets
    op.add_column("cases", sa.Column("complaint_id", sa.BigInteger(), nullable=True))
    op.add_column(
        "cases",
        sa.Column(
            "departments",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("cases", sa.Column("suggested_department", sa.String(length=16), nullable=True))
    op.add_column(
        "cases",
        sa.Column("not_judged_scam", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "cases",
        sa.Column(
            "outcome",
            _enum("resolved", "not_actionable", "duplicate", name="case_outcome"),
            nullable=True,
        ),
    )
    op.add_column("cases", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "cases",
        sa.Column("risk", _enum("Low", "Medium", "High", "Critical", name="risk"), nullable=True),
    )
    op.create_unique_constraint("uq_cases_complaint_id", "cases", ["complaint_id"])
    op.create_foreign_key(
        "fk_cases_complaint_id",
        "cases",
        "complaints",
        ["complaint_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.drop_constraint("case_status", "cases", type_="check")
    op.execute("UPDATE cases SET status = 'In review' WHERE status IN ('Triaged', 'Referred')")
    op.create_check_constraint(
        "case_status", "cases", _in("status", ("New", "In review", "Action taken", "Closed"))
    )

    # officers: one role
    op.add_column("officers", sa.Column("email", sa.String(length=200), nullable=True))
    op.add_column(
        "officers",
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.drop_constraint("officer_role", "officers", type_="check")
    op.execute("UPDATE officers SET role = 'admin'")
    op.create_check_constraint("officer_role", "officers", _in("role", ("admin",)))

    # the taxonomy gains INS
    op.drop_constraint("scam_type", "analyses", type_="check")
    op.create_check_constraint("scam_type", "analyses", _in("scam_type", _NEW_TYPES))


def downgrade() -> None:
    op.drop_constraint("scam_type", "analyses", type_="check")
    op.execute("UPDATE analyses SET scam_type = NULL WHERE scam_type = 'INS'")
    op.create_check_constraint("scam_type", "analyses", _in("scam_type", _OLD_TYPES))

    op.drop_constraint("officer_role", "officers", type_="check")
    op.create_check_constraint(
        "officer_role", "officers", _in("role", ("admin", "analyst", "bank_officer"))
    )
    op.drop_column("officers", "active")
    op.drop_column("officers", "email")

    op.drop_constraint("case_status", "cases", type_="check")
    op.execute("UPDATE cases SET status = 'Triaged' WHERE status IN ('In review', 'Action taken')")
    op.create_check_constraint(
        "case_status", "cases", _in("status", ("New", "Triaged", "Referred", "Closed"))
    )
    op.drop_constraint("fk_cases_complaint_id", "cases", type_="foreignkey")
    op.drop_constraint("uq_cases_complaint_id", "cases", type_="unique")
    for col in (
        "risk",
        "closed_at",
        "outcome",
        "not_judged_scam",
        "suggested_department",
        "departments",
        "complaint_id",
    ):
        op.drop_column("cases", col)
    op.drop_table("complainants")
    op.drop_index("ix_complaints_user_submitted", table_name="complaints")
    op.drop_index("uq_complaints_open_per_check", table_name="complaints")
    op.drop_table("complaints")
