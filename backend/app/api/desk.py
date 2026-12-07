"""The Authority Desk API (spec 007 contracts/desk-api.md; US2).

GET   /desk/me                        the signed-in admin
GET   /desk/departments               department codes and names, for filters and labels
GET   /desk/tickets                   the inbox: every department, Critical first, filters
GET   /desk/tickets/{id}              one ticket; never the complainant's identity
GET   /desk/tickets/{id}/identity     identity, logged BEFORE it is returned (FR-030)
PATCH /desk/tickets/{id}              status, outcome, department labels
POST  /desk/tickets/{id}/notes        internal note (never shown to the citizen)
GET   /desk/stats                     counts and trends (US7)

One role, admin, sees every ticket (clarification 2026-12-01). Every route needs a signed-in,
active officer (app/api/desk_auth.py). There is no messaging to the citizen (FR-034).
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import settings_dep
from app.api.desk_auth import current_officer
from app.complaints.data import load_complaint_fields, load_departments
from app.complaints.fields import display
from app.complaints.identity import IdentityCipher, IdentityUnavailable
from app.complaints.similar import indicators_and_similar, top_indicators
from app.config import Settings
from app.data import load_templates
from app.db import db_session
from app.models import (
    Analysis,
    Case,
    CaseEvent,
    CaseOutcome,
    CaseStatus,
    Complainant,
    Complaint,
    Message,
    Officer,
)
from app.schemas import Risk

log = logging.getLogger(__name__)

router = APIRouter(prefix="/desk", tags=["desk"])

OfficerDep = Annotated[Officer, Depends(current_officer)]
SessionDep = Annotated[AsyncSession, Depends(db_session)]
PAGE = 50

# Allowed status moves (data-model.md cases.status). Closing straight from New or In review is
# only for duplicates and messages that are not actionable.
_MOVES: dict[CaseStatus, set[CaseStatus]] = {
    CaseStatus.NEW: {CaseStatus.IN_REVIEW, CaseStatus.CLOSED},
    CaseStatus.IN_REVIEW: {CaseStatus.ACTION_TAKEN, CaseStatus.CLOSED},
    CaseStatus.ACTION_TAKEN: {CaseStatus.CLOSED},
    CaseStatus.CLOSED: set(),
}
_EARLY_OUTCOMES = {CaseOutcome.DUPLICATE, CaseOutcome.NOT_ACTIONABLE}


def _actor(officer: Officer) -> str:
    return officer.email or officer.firebase_uid


def _dept_names() -> dict[str, str]:
    t = load_templates("en")
    return {d.code: t.get(f"dept.{d.code}", d.code) for d in load_departments().departments}


def _departments_out(codes: list[str]) -> list[dict[str, Any]]:
    names = _dept_names()
    return [{"code": c, "name": names.get(c, c), "lead": i == 0} for i, c in enumerate(codes)]


def _risk_order() -> Any:
    return case(
        (Case.risk == Risk.CRITICAL, 0),
        (Case.risk == Risk.HIGH, 1),
        (Case.risk == Risk.MEDIUM, 2),
        else_=3,
    )


# --- Shapes ----------------------------------------------------------------------------------


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PatchRequest(_Body):
    status: Literal["New", "In review", "Action taken", "Closed"] | None = None
    outcome: Literal["resolved", "not_actionable", "duplicate"] | None = None
    departments: list[str] | None = None


class NoteRequest(_Body):
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


# --- Routes ----------------------------------------------------------------------------------


@router.get("/me")
async def me(officer: OfficerDep) -> dict[str, str]:
    return {"email": _actor(officer), "role": officer.role.value}


@router.get("/departments")
async def departments(officer: OfficerDep) -> list[dict[str, str]]:
    names = _dept_names()
    return [{"code": c, "name": names[c]} for c in load_departments().active_codes]


@router.get("/tickets")
async def list_tickets(
    officer: OfficerDep,
    session: SessionDep,
    department: Annotated[str | None, Query(max_length=16)] = None,
    status_: Annotated[str | None, Query(alias="status", max_length=16)] = None,
    risk: Annotated[str | None, Query(max_length=16)] = None,
    type_: Annotated[str | None, Query(alias="type", max_length=8)] = None,
    district: Annotated[str | None, Query(max_length=40)] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
    sort: Annotated[Literal["risk", "newest"], Query()] = "risk",
    cursor: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    stmt = (
        select(Case, Complaint, Analysis.scam_type)
        .join(Complaint, Case.complaint_id == Complaint.id)
        .join(Analysis, Analysis.id == Case.analysis_id)
    )
    if department:
        stmt = stmt.where(Case.departments.contains([department]))
    if status_:
        stmt = stmt.where(Case.status == status_)
    if risk:
        stmt = stmt.where(Case.risk == risk)
    if type_:
        stmt = stmt.where(Analysis.scam_type == type_)
    if district:
        stmt = stmt.where(Case.district == district)
    if from_:
        stmt = stmt.where(Case.created_at >= datetime.combine(from_, datetime.min.time(), UTC))
    if to:
        stmt = stmt.where(
            Case.created_at < datetime.combine(to + timedelta(days=1), datetime.min.time(), UTC)
        )
    # Default: the longest-waiting serious ticket on top. "newest": the latest ticket on top.
    if sort == "newest":
        stmt = stmt.order_by(Case.created_at.desc(), Case.id.desc())
    else:
        stmt = stmt.order_by(_risk_order(), Case.created_at.asc(), Case.id.asc())
    rows = (await session.execute(stmt.offset(cursor).limit(PAGE + 1))).all()
    now = datetime.now(UTC)
    items = [
        {
            "id": c.id,
            "ref_no": c.ref_no,
            "risk": c.risk.value if c.risk else None,
            "scam_type": scam.value if scam else None,
            "departments": list(c.departments),
            "status": c.status.value,
            "district": c.district,
            "amount_lost": comp.fields.get("amount_lost", {}).get("value"),
            "created_at": c.created_at.isoformat(),
            "age_hours": int((now - c.created_at).total_seconds() // 3600),
            "not_judged_scam": c.not_judged_scam,
            "has_ai_summary": bool(c.ai_summary),
        }
        for c, comp, scam in rows[:PAGE]
    ]
    return {"items": items, "next_cursor": cursor + PAGE if len(rows) > PAGE else None}


async def _load(session: AsyncSession, ticket_id: int) -> tuple[Case, Complaint]:
    c = await session.get(Case, ticket_id)
    if c is None or c.complaint_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown ticket")
    comp = await session.get(Complaint, c.complaint_id)
    if comp is None:  # pragma: no cover - the complaint row is kept with its ticket
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown ticket")
    return c, comp


async def _detail(session: AsyncSession, c: Case, comp: Complaint) -> dict[str, Any]:
    t = load_templates("en")
    spec = load_complaint_fields().fields
    analysis = await session.get(Analysis, c.analysis_id)
    message = await session.get(Message, comp.message_id)
    complainant = await session.get(Complainant, comp.id)
    fields = [
        {
            "key": key,
            "label": t.get(f"label.{key}", key),
            "value": (
                t.get(f"option.{key}.{entry['value']}", str(entry["value"]))
                if spec[key].kind == "choice"
                else display(key, entry["value"])
            ),
            "by": entry.get("by"),
        }
        for key, entry in sorted(
            ((k, v) for k, v in comp.fields.items() if k in spec and "value" in v),
            key=lambda kv: spec[kv[0]].order,
        )
    ]
    skipped = [k for k, v in comp.fields.items() if k in spec and v.get("skipped")]
    indicators, similar = await indicators_and_similar(session, c.id)
    events = await session.scalars(
        select(CaseEvent).where(CaseEvent.case_id == c.id).order_by(CaseEvent.id)
    )
    return {
        "id": c.id,
        "ref_no": c.ref_no,
        "risk": c.risk.value if c.risk else None,
        "scam_type": analysis.scam_type.value if analysis and analysis.scam_type else None,
        "scam_type_label": (
            comp.fields.get("scam_type", {}).get("value") if "scam_type" in comp.fields else None
        ),
        "status": c.status.value,
        "outcome": c.outcome.value if c.outcome else None,
        "departments": _departments_out(list(c.departments)),
        "suggested_department": c.suggested_department,
        "not_judged_scam": c.not_judged_scam,
        "statement_en": comp.statement_en,
        "statement_local": comp.statement_local,
        "lang": comp.lang,
        "statement_source": comp.statement_source.value if comp.statement_source else None,
        "complaint_source": comp.source.value,
        "fields": fields,
        "skipped": skipped,
        "followups": dict(comp.followups),
        "message_masked": message.extracted_text if message else None,
        "origin": message.origin if message else None,
        "received_at": message.created_at.isoformat() if message else None,
        "indicators": [
            {"kind": i.kind, "value": i.value, "other_tickets": i.other_tickets} for i in indicators
        ],
        "similar": [{"id": s.id, "ref_no": s.ref_no, "shared": s.shared} for s in similar],
        "ai_summary": c.ai_summary,
        "ai_summary_label": "AI summary",
        "identity_available": complainant is not None,
        "identity_deleted": complainant is None,
        "district": c.district,
        "created_at": c.created_at.isoformat(),
        "closed_at": c.closed_at.isoformat() if c.closed_at else None,
        "timeline": [
            {"at": e.created_at.isoformat(), "actor": e.actor, "action": e.action, "note": e.note}
            for e in events
        ],
    }


@router.get("/tickets/{ticket_id}")
async def get_ticket(ticket_id: int, officer: OfficerDep, session: SessionDep) -> dict[str, Any]:
    c, comp = await _load(session, ticket_id)
    return await _detail(session, c, comp)


@router.get("/tickets/{ticket_id}/identity")
async def get_identity(
    ticket_id: int,
    officer: OfficerDep,
    session: SessionDep,
    settings: Annotated[Settings, Depends(settings_dep)],
) -> dict[str, Any]:
    c, comp = await _load(session, ticket_id)
    row = await session.get(Complainant, comp.id)
    if row is None:
        raise HTTPException(status.HTTP_410_GONE, "the complainant deleted their details")
    try:
        cipher = IdentityCipher(settings.identity_key)
    except IdentityUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "identity not available") from None
    # The view is recorded before anything is returned (FR-030).
    session.add(CaseEvent(case_id=c.id, actor=_actor(officer), action="identity_viewed"))
    await session.commit()
    log.info("identity of ticket %s viewed by officer %s", c.ref_no, officer.id)
    return {
        "name": cipher.decrypt(row.name_enc),
        "nic": cipher.decrypt(row.nic_enc),
        "phone": cipher.decrypt(row.phone_enc),
        "district": row.district,
        "consent_at": row.consent_at.isoformat(),
    }


@router.patch("/tickets/{ticket_id}")
async def patch_ticket(
    ticket_id: int, body: PatchRequest, officer: OfficerDep, session: SessionDep
) -> dict[str, Any]:
    c, comp = await _load(session, ticket_id)
    actor = _actor(officer)

    if body.departments is not None:
        known = set(load_departments().codes)
        new = body.departments
        if not 1 <= len(new) <= 5 or len(set(new)) != len(new) or any(d not in known for d in new):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "1-5 known departments")
        if new != list(c.departments):
            note = f"{','.join(c.departments)} -> {','.join(new)}"
            c.departments = list(new)
            session.add(
                CaseEvent(case_id=c.id, actor=actor, action="departments_changed", note=note)
            )

    if body.outcome is not None and body.status != "Closed":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "an outcome closes the ticket")
    if body.status is not None and body.status != c.status.value:
        target = CaseStatus(body.status)
        if target not in _MOVES[c.status]:
            raise HTTPException(status.HTTP_409_CONFLICT, f"cannot move {c.status} -> {target}")
        if target == CaseStatus.CLOSED:
            if body.outcome is None:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT, "closing needs an outcome"
                )
            outcome = CaseOutcome(body.outcome)
            if c.status != CaseStatus.ACTION_TAKEN and outcome not in _EARLY_OUTCOMES:
                raise HTTPException(
                    status.HTTP_409_CONFLICT, "only duplicates or not-actionable close early"
                )
            c.outcome = outcome
            c.closed_at = datetime.now(UTC)
            session.add(CaseEvent(case_id=c.id, actor=actor, action="closed", note=outcome.value))
        session.add(
            CaseEvent(
                case_id=c.id,
                actor=actor,
                action="status_changed",
                note=f"{c.status.value} -> {target.value}",
            )
        )
        c.status = target

    await session.commit()
    await session.refresh(c)
    return await _detail(session, c, comp)


@router.post("/tickets/{ticket_id}/notes", status_code=status.HTTP_201_CREATED)
async def add_note(
    ticket_id: int, body: NoteRequest, officer: OfficerDep, session: SessionDep
) -> dict[str, Any]:
    c, _ = await _load(session, ticket_id)
    event = CaseEvent(case_id=c.id, actor=_actor(officer), action="note_added", note=body.note)
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return {
        "at": event.created_at.isoformat(),
        "actor": event.actor,
        "action": event.action,
        "note": event.note,
    }


@router.get("/stats")
async def stats(
    officer: OfficerDep,
    session: SessionDep,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> dict[str, Any]:
    until_day = to or datetime.now(UTC).date()
    since_day = from_ or until_day - timedelta(days=29)
    since = datetime.combine(since_day, datetime.min.time(), UTC)
    until = datetime.combine(until_day + timedelta(days=1), datetime.min.time(), UTC)
    base = (
        select(Case, Analysis.scam_type)
        .join(Analysis, Analysis.id == Case.analysis_id)
        .where(Case.complaint_id.is_not(None), Case.created_at >= since, Case.created_at < until)
    )
    rows = (await session.execute(base)).all()
    by_status: dict[str, int] = {s.value: 0 for s in CaseStatus}
    by_department: dict[str, int] = {code: 0 for code in load_departments().active_codes}
    by_type: dict[str, int] = {}
    by_day: dict[str, int] = {}
    by_district: dict[str, int] = {}
    for c, scam in rows:
        by_status[c.status.value] = by_status.get(c.status.value, 0) + 1
        for d in c.departments:
            by_department[d] = by_department.get(d, 0) + 1
        key = scam.value if scam else "unknown"
        by_type[key] = by_type.get(key, 0) + 1
        day = c.created_at.astimezone(UTC).date().isoformat()
        by_day[day] = by_day.get(day, 0) + 1
        if c.district:
            by_district[c.district] = by_district.get(c.district, 0) + 1
    days = [
        {"day": (since_day + timedelta(days=i)).isoformat(), "count": 0}
        for i in range((until_day - since_day).days + 1)
    ]
    for d in days:
        d["count"] = by_day.get(str(d["day"]), 0)
    total = int(await session.scalar(select(func.count()).select_from(base.subquery())) or 0)
    return {
        "total": total,
        "by_status": by_status,
        "by_department": by_department,
        "by_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
        "by_day": days,
        "by_district": dict(sorted(by_district.items(), key=lambda kv: -kv[1])),
        "top_indicators": await top_indicators(session, since=since, until=until),
    }
