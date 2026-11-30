"""Database tables (docs/project-document.md, "Data model and API outline").

Change a table here, then create a migration:
    uv run alembic revision --autogenerate -m "what changed"
and review the generated file before committing it.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Sequence,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.conversation.states import State
from app.schemas import Risk, ScamType, VerdictSource


class Base(DeclarativeBase):
    pass


def _enum(cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(
        cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda e: [m.value for m in e],
    )


class Channel(StrEnum):
    WHATSAPP = "wa"
    TELEGRAM = "tg"
    APP = "app"  # the mobile app (spec 002); one users row per install


class MessageType(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"


class CaseStatus(StrEnum):
    NEW = "New"
    TRIAGED = "Triaged"
    REFERRED = "Referred"
    CLOSED = "Closed"


class ReferralTarget(StrEnum):
    BANK = "bank"
    CERT = "CERT"
    CID = "CID"
    CBSL = "CBSL"


class OfficerRole(StrEnum):
    ADMIN = "admin"
    ANALYST = "analyst"
    BANK_OFFICER = "bank_officer"


# Numbers the public case reference SP-<year>-<seq>; see app/ref_no.py.
CASE_REF_SEQ = Sequence("case_ref_seq", metadata=Base.metadata)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("channel", "channel_user_hash"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel: Mapped[Channel] = mapped_column(_enum(Channel, "channel"))
    channel_user_hash: Mapped[str] = mapped_column(String(128))  # hash, never the raw chat id
    preferred_lang: Mapped[str | None] = mapped_column(String(16))
    consent_report_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Device(Base):
    """One app install's registration (spec 002, data-model.md "devices").

    Only the SHA-256 of the device token is stored; the token itself never is.
    """

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    platform: Mapped[str] = mapped_column(String(16))  # "android" or "ios" (spec 003)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    state: Mapped[State] = mapped_column(_enum(State, "session_state"), default=State.IDLE)
    last_analysis_id: Mapped[int | None] = mapped_column(ForeignKey("analyses.id"))
    open_case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[MessageType] = mapped_column(_enum(MessageType, "message_type"))
    raw_ref: Mapped[str | None] = mapped_column(
        String(256)
    )  # media store key; deleted after 30 days
    extracted_text: Mapped[str | None] = mapped_column(Text)  # always the REDACTED text
    # app: paste | sms | whatsapp | share | automation (spec 003)
    origin: Mapped[str | None] = mapped_column(String(16))
    lang: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"))
    scam_type: Mapped[ScamType | None] = mapped_column(_enum(ScamType, "scam_type"))
    risk: Mapped[Risk] = mapped_column(_enum(Risk, "risk"))
    red_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    user_acted: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[VerdictSource] = mapped_column(_enum(VerdictSource, "verdict_source"))
    overrides: Mapped[list[str]] = mapped_column(JSONB, default=list)  # guard audit trail
    model_version: Mapped[str | None] = mapped_column(String(64))
    prompt_version: Mapped[str | None] = mapped_column(String(32))  # hash of the system prompt
    latency_ms: Mapped[int | None] = mapped_column(Integer)  # job start -> reply sent
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    bank_first: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    indicators: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IndicatorRow(Base):
    __tablename__ = "indicators"
    __table_args__ = (UniqueConstraint("kind", "value_normalised"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # url | domain | phone | account | app
    value_normalised: Mapped[str] = mapped_column(String(512))
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    report_count: Mapped[int] = mapped_column(Integer, default=0)
    verdict: Mapped[str | None] = mapped_column(String(32))


class MessageIndicator(Base):
    __tablename__ = "message_indicators"

    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True
    )
    indicator_id: Mapped[int] = mapped_column(
        ForeignKey("indicators.id", ondelete="CASCADE"), primary_key=True
    )


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    case_count: Mapped[int] = mapped_column(Integer, default=0)


class Officer(Base):
    __tablename__ = "officers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True)
    org: Mapped[str] = mapped_column(String(200))
    role: Mapped[OfficerRole] = mapped_column(_enum(OfficerRole, "officer_role"))
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ref_no: Mapped[str] = mapped_column(
        String(32), unique=True
    )  # SP-2026-000123, see app/ref_no.py
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id"))
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"))
    status: Mapped[CaseStatus] = mapped_column(
        _enum(CaseStatus, "case_status"), default=CaseStatus.NEW
    )
    priority: Mapped[int] = mapped_column(Integer, default=0)
    district: Mapped[str | None] = mapped_column(String(64))
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("officers.id"))
    ai_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CaseEvent(Base):
    """The case timeline and audit trail."""

    __tablename__ = "case_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    target: Mapped[ReferralTarget] = mapped_column(_enum(ReferralTarget, "referral_target"))
    target_org: Mapped[str | None] = mapped_column(String(200))
    channel: Mapped[str] = mapped_column(String(16))  # email | portal | phone
    draft_text: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )  # required before send
    external_ref: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="draft")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ack_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DirectoryEntry(Base):
    """Hotlines. Seeded from app/data/directory.json, which is the reviewed source of truth."""

    __tablename__ = "directory"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    org: Mapped[str] = mapped_column(String(200))
    purpose: Mapped[str] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(32))
    url: Mapped[str | None] = mapped_column(String(512))
    lang: Mapped[str | None] = mapped_column(String(16))
    verified_on: Mapped[date | None] = mapped_column(Date)
