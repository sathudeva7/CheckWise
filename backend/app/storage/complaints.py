"""Complaints and tickets in the database (spec 007 data-model.md).

- A complaint belongs to the app user who made the check. Only one open complaint per check
  (research R12).
- Submitting creates the ticket: the `cases` row with its SP reference.
- Unfinished complaints are deleted 7 days after their last change.

The caller commits.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.complaints.intake import Form, Mode
from app.models import (
    CASE_REF_SEQ,
    Analysis,
    Case,
    CaseEvent,
    CaseStatus,
    Complainant,
    Complaint,
    ComplaintSource,
    ComplaintStatus,
    Message,
)
from app.ref_no import make_ref_no
from app.schemas import Risk, ScamType

UNFINISHED_DAYS = 7
DAILY_LIMIT = 3
OPEN = (ComplaintStatus.COLLECTING, ComplaintStatus.REVIEW)


async def load_check(
    session: AsyncSession, *, user_id: int, message_id: int
) -> tuple[Message, Analysis] | None:
    """The check (message + analysis) if it belongs to this user."""
    row = (
        await session.execute(
            select(Message, Analysis)
            .join(Analysis, Analysis.message_id == Message.id)
            .where(Message.id == message_id, Message.user_id == user_id)
            .order_by(Analysis.id.desc())
            .limit(1)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def find_open(session: AsyncSession, *, user_id: int, message_id: int) -> Complaint | None:
    return await session.scalar(
        select(Complaint).where(
            Complaint.user_id == user_id,
            Complaint.message_id == message_id,
            Complaint.status.in_(OPEN),
        )
    )


async def find_submitted_ref(session: AsyncSession, *, user_id: int, message_id: int) -> str | None:
    return await session.scalar(
        select(Case.ref_no)
        .join(Complaint, Case.complaint_id == Complaint.id)
        .where(
            Complaint.user_id == user_id,
            Complaint.message_id == message_id,
            Complaint.status == ComplaintStatus.SUBMITTED,
        )
    )


async def get_for_user(
    session: AsyncSession, *, complaint_id: int, user_id: int
) -> Complaint | None:
    return await session.scalar(
        select(Complaint).where(Complaint.id == complaint_id, Complaint.user_id == user_id)
    )


async def submits_last_day(session: AsyncSession, *, user_id: int, now: datetime) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Complaint)
            .where(
                Complaint.user_id == user_id,
                Complaint.submitted_at.is_not(None),
                Complaint.submitted_at > now - timedelta(days=1),
            )
        )
        or 0
    )


def to_form(c: Complaint) -> Form:
    scam = (
        ScamType(c.fields.get("_scam_type", {}).get("value")) if "_scam_type" in c.fields else None
    )
    mode: Mode = "form" if c.source == ComplaintSource.FORM else "helper"
    return Form(
        scam_type=scam,
        lang=c.lang,
        departments=list(c.departments),
        followups=dict(c.followups),
        fields={k: dict(v) for k, v in c.fields.items() if not k.startswith("_")},
        pending={k: dict(v) for k, v in c.pending.items()},
        questions_asked=c.questions_asked,
        narrative=c.narrative_masked,
        mode=mode,
    )


def save_form(c: Complaint, form: Form) -> None:
    hidden = {k: v for k, v in c.fields.items() if k.startswith("_")}
    c.fields = {**hidden, **form.fields}
    c.pending = dict(form.pending)
    c.questions_asked = form.questions_asked
    c.narrative_masked = form.narrative
    c.source = ComplaintSource.FORM if form.mode == "form" else ComplaintSource.HELPER


async def create(
    session: AsyncSession,
    *,
    user_id: int,
    message_id: int,
    lang: str,
    scam_type: ScamType | None,
    followups: dict[str, bool],
    departments: list[str],
    prefill: dict[str, str],
) -> Complaint:
    fields: dict[str, Any] = {k: {"value": v, "by": "prefill"} for k, v in prefill.items() if v}
    if scam_type is not None:
        fields["_scam_type"] = {"value": scam_type.value}
    c = Complaint(
        user_id=user_id,
        message_id=message_id,
        status=ComplaintStatus.COLLECTING,
        source=ComplaintSource.HELPER,
        lang=lang,
        followups=followups,
        departments=departments,
        fields=fields,
        pending={},
        questions_asked=0,
        narrative_masked="",
    )
    session.add(c)
    await session.flush()
    return c


def ticket_risk(
    analysis_risk: Risk, followups: dict[str, bool], acted_keys: tuple[str, ...]
) -> Risk:
    """Critical is set by code: High and the user acted (constitution II)."""
    if analysis_risk == Risk.CRITICAL:
        return Risk.CRITICAL
    if analysis_risk == Risk.HIGH and any(followups.get(k) for k in acted_keys):
        return Risk.CRITICAL
    return analysis_risk


async def submit(
    session: AsyncSession,
    *,
    complaint: Complaint,
    analysis: Analysis,
    risk: Risk,
    not_judged_scam: bool,
    suggested_department: str | None,
    now: datetime,
) -> Case:
    district = await session.scalar(
        select(Complainant.district).where(Complainant.complaint_id == complaint.id)
    )
    seq = int(await session.scalar(CASE_REF_SEQ.next_value()) or 0)
    case = Case(
        ref_no=make_ref_no(now.year, seq),
        user_id=complaint.user_id,
        analysis_id=analysis.id,
        status=CaseStatus.NEW,
        priority={Risk.CRITICAL: 3, Risk.HIGH: 2, Risk.MEDIUM: 1}.get(risk, 0),
        district=district,
        complaint_id=complaint.id,
        departments=list(complaint.departments),
        suggested_department=(
            suggested_department
            if suggested_department and suggested_department not in complaint.departments
            else None
        ),
        not_judged_scam=not_judged_scam,
        risk=risk,
    )
    session.add(case)
    complaint.status = ComplaintStatus.SUBMITTED
    complaint.approved_at = now
    complaint.submitted_at = now
    await session.flush()
    session.add(CaseEvent(case_id=case.id, actor="citizen", action="submitted"))
    await session.flush()
    return case


async def cleanup_unfinished(session: AsyncSession, *, now: datetime | None = None) -> int:
    """Delete complaints left unfinished for 7 days (FR-020). Returns how many."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=UNFINISHED_DAYS)
    result = await session.execute(
        delete(Complaint).where(
            Complaint.status.in_((*OPEN, ComplaintStatus.ABANDONED)),
            Complaint.updated_at < cutoff,
        )
    )
    return int(getattr(result, "rowcount", 0) or 0)
