"""The app's complaint routes (spec 007 contracts/app-complaints.md).

POST   /app/complaints                  start (or resume) a complaint from a recorded check
POST   /app/complaints/{id}/answer      one helper turn: text, or confirm / change / skip
PUT    /app/complaints/{id}/fields      the whole-form view and the basic form
POST   /app/complaints/{id}/review      build the statement the user approves
PUT    /app/complaints/{id}/identity    name, NIC, phone, district, with consent (encrypted)
POST   /app/complaints/{id}/submit      the approved text -> one ticket with an SP reference
DELETE /app/complaints/{id}             discard an unfinished complaint
GET    /app/departments                 the department picker for Low / "not a scam" reports
GET    /app/reports                     "My reports": the device's complaints, read-only status
GET    /app/reports/{ref_no}            one report: status steps, approved statement, advice

Every user-facing string comes from the templates in the complaint's language. Identity is
never returned to the app and never sent to Gemini.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Path,
    Query,
    Response,
    status,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_complaint_ai, get_session_opener, settings_dep
from app.api.mobile import current_device
from app.complaints import intake
from app.complaints.data import (
    FOLLOWUP_KEYS,
    load_complaint_fields,
    load_departments,
    load_followups,
    load_institutions,
)
from app.complaints.draft import build_statement
from app.complaints.fields import FieldError, display, today_in_sri_lanka
from app.complaints.gemini import GeminiComplaints
from app.complaints.identity import (
    IdentityCipher,
    IdentityError,
    IdentityUnavailable,
    delete_for_user,
    normalise_identity,
)
from app.complaints.intake import PREFILL_KEYS, Form
from app.complaints.routing import route
from app.complaints.summary import SessionOpener, summarise_case
from app.config import Settings
from app.data import load_templates
from app.db import db_session
from app.family.contact import delete_contact
from app.models import (
    Analysis,
    Case,
    CaseEvent,
    CaseStatus,
    Complainant,
    Complaint,
    ComplaintStatus,
    Device,
    Message,
    StatementSource,
    User,
)
from app.schemas import ReplyLanguage, Risk, ScamType
from app.storage import complaints as store

log = logging.getLogger(__name__)

router = APIRouter(prefix="/app", tags=["app"])

COLOMBO = timezone(timedelta(hours=5, minutes=30))
MAX_ANSWER = 1000

DeviceDep = Annotated[Device, Depends(current_device)]
SessionDep = Annotated[AsyncSession, Depends(db_session)]
SettingsDep = Annotated[Settings, Depends(settings_dep)]
AiDep = Annotated[GeminiComplaints | None, Depends(get_complaint_ai)]


# --- Request shapes --------------------------------------------------------------------------


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartRequest(_Body):
    check_id: int
    followups: dict[str, bool] = Field(default_factory=dict[str, bool])
    departments: list[str] | None = None


class FieldRef(_Body):
    field: Annotated[str, StringConstraints(max_length=40)]


class FieldChange(_Body):
    field: Annotated[str, StringConstraints(max_length=40)]
    value: str | int | bool


class AnswerRequest(_Body):
    text: Annotated[str, StringConstraints(min_length=1, max_length=MAX_ANSWER)] | None = None
    confirm: FieldRef | None = None
    change: FieldChange | None = None
    skip: FieldRef | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> AnswerRequest:
        given = [x for x in (self.text, self.confirm, self.change, self.skip) if x is not None]
        if len(given) != 1:
            raise ValueError("send exactly one of text, confirm, change or skip")
        return self


class FieldsRequest(_Body):
    values: dict[Annotated[str, StringConstraints(max_length=40)], str | int | bool]


class IdentityRequest(_Body):
    name: Annotated[str, StringConstraints(max_length=200)]
    nic: Annotated[str, StringConstraints(max_length=20)]
    phone: Annotated[str, StringConstraints(max_length=20)]
    district: Annotated[str, StringConstraints(max_length=40)]
    consent: bool


class SubmitRequest(_Body):
    draft_hash: Annotated[str, StringConstraints(min_length=64, max_length=64)]
    approve: Literal[True]


# --- Helpers ---------------------------------------------------------------------------------


def _notice(status_code: int, key: str, lang: str, **extra: Any) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"notice": load_templates(lang)[key], **extra}
    )


def _lang(user: User | None) -> ReplyLanguage:
    lang = (user.preferred_lang if user else None) or "en"
    return lang if lang in ("en", "si", "ta") else "en"  # type: ignore[return-value]


def _type_name(t: dict[str, str], scam_type: ScamType | None) -> str:
    label = t[f"type.{scam_type.value}" if scam_type else "type.unknown"]
    return label.split(": ", 1)[1] if ": " in label else label


def _needs_pick(analysis: Analysis) -> bool:
    """Low or "not a scam" checks: the user picks the departments (FR-022)."""
    return analysis.scam_type in (None, ScamType.OK) or analysis.risk == Risk.LOW


def _bank_first(analysis: Analysis, followups: dict[str, bool]) -> bool:
    return bool(
        analysis.bank_first
        or followups.get("sent_money")
        or followups.get("shared_code")
        or followups.get("used_bank_card")
    )


def _risk(analysis: Analysis, followups: dict[str, bool]) -> Risk:
    return store.ticket_risk(Risk(analysis.risk), followups, load_followups().acted_keys)


def _options(
    t: dict[str, str], key: str, kind: str, options: tuple[str, ...]
) -> list[dict[str, str]]:
    if kind == "choice":
        return [{"value": o, "label": t.get(f"option.{key}.{o}", o)} for o in options]
    inst = load_institutions()
    if kind == "bank":
        return [{"value": b.code, "label": b.name} for b in inst.banks]
    if kind == "insurer":
        return [{"value": i.code, "label": i.name} for i in inst.insurers]
    return []


def _departments_out(t: dict[str, str], codes: list[str]) -> list[dict[str, Any]]:
    return [
        {"code": code, "name": t.get(f"dept.{code}", code), "lead": i == 0}
        for i, code in enumerate(codes)
    ]


def _view(c: Complaint, form: Form, analysis: Analysis) -> dict[str, Any]:
    t = load_templates(c.lang)
    spec = load_complaint_fields().fields
    required = intake.required(form)
    keys = [k for k in PREFILL_KEYS if k in form.fields]
    keys += required
    keys += sorted(
        (k for k in form.fields if k in spec and k not in required), key=lambda k: spec[k].order
    )
    fields_out: list[dict[str, Any]] = []
    for key in keys:
        entry = form.fields.get(key)
        proposal = form.pending.get(key)
        kind = "prefill" if key in PREFILL_KEYS else spec[key].kind
        if entry and "value" in entry:
            state, value, by = "confirmed", entry["value"], entry["by"]
        elif entry and entry.get("skipped"):
            state, value, by = "skipped", None, None
        elif proposal:
            state, value, by = "pending", proposal["value"], "helper"
        else:
            state, value, by = "empty", None, None
        shown = None
        if value is not None:
            if kind == "prefill":
                shown = str(value)
            elif kind == "choice":
                shown = t.get(f"option.{key}.{value}", str(value))
            else:
                shown = display(key, value)
        out: dict[str, Any] = {
            "key": key,
            "label": t.get(f"label.{key}", key),
            "kind": kind,
            "required": key in required,
            "value": value,
            "display": shown,
            "state": state,
            "by": by,
        }
        if kind not in ("prefill",):
            opts = _options(t, key, kind, spec[key].options)
            if opts:
                out["options"] = opts
        fields_out.append(out)

    question = intake.next_question(form) if c.status == ComplaintStatus.COLLECTING else None
    return {
        "complaint_id": c.id,
        "status": c.status.value,
        "mode": form.mode,
        "mode_label": t["basic_form_label"] if form.mode == "form" else None,
        "risk": _risk(analysis, form.followups).value,
        "bank_first": _bank_first(analysis, form.followups),
        "departments": _departments_out(t, form.departments),
        "fields": fields_out,
        "question": (
            {"field": question, "text": t.get(f"question.{question}", question)}
            if question
            else None
        ),
        "questions_asked": form.questions_asked,
        "ready_for_review": intake.ready_for_review(form),
        "notice": None,
    }


def _review_view(c: Complaint) -> dict[str, Any]:
    t = load_templates(c.lang)
    return {
        "complaint_id": c.id,
        "status": c.status.value,
        "statement_local": c.statement_local,
        "statement_en": c.statement_en,
        "statement_source": c.statement_source.value if c.statement_source else None,
        "draft_hash": c.draft_hash,
        "departments": _departments_out(t, list(c.departments)),
        "identity_required": True,
    }


async def _owned(session: AsyncSession, device: Device, complaint_id: int) -> Complaint:
    c = await store.get_for_user(session, complaint_id=complaint_id, user_id=device.user_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown complaint")
    return c


async def _analysis(session: AsyncSession, c: Complaint) -> Analysis:
    check = await store.load_check(session, user_id=c.user_id, message_id=c.message_id)
    if check is None:  # pragma: no cover - the complaint row cascades with its check
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown check")
    return check[1]


async def _redraft(
    c: Complaint, form: Form, ai: GeminiComplaints | None, settings: Settings
) -> None:
    s = await build_statement(form, ai, timeout_s=settings.gemini_timeout_s)
    c.statement_en = s.statement_en
    c.statement_local = s.statement_local
    c.statement_source = StatementSource(s.source)
    c.suggested_department = s.suggested_department
    c.draft_hash = s.draft_hash


def _prefill(t: dict[str, str], message: Message, analysis: Analysis) -> dict[str, str]:
    received = message.created_at.astimezone(COLOMBO).strftime("%d %b %Y, %H:%M")
    links = ", ".join(
        i["value"]
        for i in analysis.indicators
        if i.get("kind") in ("url", "domain", "phone", "account")
    )
    return {
        "scam_type": _type_name(t, analysis.scam_type),
        "origin": t.get(f"origin.{message.origin}", message.origin or ""),
        "received_at": received,
        "message": message.extracted_text or "",
        "links": links,
    }


# --- Routes ----------------------------------------------------------------------------------


@router.post("/complaints", status_code=status.HTTP_201_CREATED)
async def start_complaint(
    body: StartRequest,
    response: Response,
    device: DeviceDep,
    session: SessionDep,
) -> Any:
    user = await session.get(User, device.user_id)
    lang = _lang(user)
    check = await store.load_check(session, user_id=device.user_id, message_id=body.check_id)
    if check is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown check")
    message, analysis = check

    existing = await store.find_open(session, user_id=device.user_id, message_id=message.id)
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return _view(existing, store.to_form(existing), analysis)
    ref = await store.find_submitted_ref(session, user_id=device.user_id, message_id=message.id)
    if ref is not None:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"ref_no": ref})
    now = datetime.now(UTC)
    if await store.submits_last_day(session, user_id=device.user_id, now=now) >= store.DAILY_LIMIT:
        return _notice(status.HTTP_429_TOO_MANY_REQUESTS, "complaint_limit", lang)

    scam = analysis.scam_type
    if _needs_pick(analysis):
        active = load_departments().active_codes
        if (
            not body.departments
            or len(body.departments) > 4
            or len(set(body.departments)) != len(body.departments)
            or any(d not in active for d in body.departments)
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "choose 1-4 departments")
        allowed = set(FOLLOWUP_KEYS)
        departments = list(body.departments)
    else:
        if body.departments is not None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "departments are routed")
        assert scam is not None
        allowed = set(load_followups().by_type.get(scam.value, ()))
        departments = []
    unknown = set(body.followups) - allowed
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"unknown follow-up: {sorted(unknown)}"
        )
    followups = {k: bool(v) for k, v in body.followups.items()}
    if not departments:
        assert scam is not None
        departments = route(scam, followups)

    c = await store.create(
        session,
        user_id=device.user_id,
        message_id=message.id,
        lang=lang,
        scam_type=scam,
        followups=followups,
        departments=departments,
        prefill=_prefill(load_templates(lang), message, analysis),
    )
    await session.commit()
    return _view(c, store.to_form(c), analysis)


@router.post("/complaints/{complaint_id}/answer")
async def answer(
    complaint_id: int,
    body: AnswerRequest,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    ai: AiDep,
) -> Any:
    c = await _owned(session, device, complaint_id)
    if c.status not in store.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "complaint is not open")
    form = store.to_form(c)
    today = today_in_sri_lanka()
    try:
        if body.text is not None:
            form = await intake.answer(
                form, body.text, ai, timeout_s=settings.gemini_timeout_s, today=today
            )
        elif body.confirm is not None:
            if body.confirm.field not in form.pending:
                raise HTTPException(status.HTTP_409_CONFLICT, "nothing to confirm")
            intake.confirm(form, body.confirm.field)
        elif body.change is not None:
            intake.change(form, body.change.field, body.change.value, today=today)
        elif body.skip is not None:
            intake.skip(form, body.skip.field)
    except FieldError as e:
        return _notice(status.HTTP_422_UNPROCESSABLE_CONTENT, f"field_error.{e.reason}", c.lang)
    store.save_form(c, form)
    if c.status == ComplaintStatus.REVIEW:
        await _redraft(c, form, ai, settings)
    await session.commit()
    return _view(c, form, await _analysis(session, c))


@router.put("/complaints/{complaint_id}/fields")
async def put_fields(
    complaint_id: int,
    body: FieldsRequest,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    ai: AiDep,
) -> Any:
    c = await _owned(session, device, complaint_id)
    if c.status not in store.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "complaint is not open")
    form = store.to_form(c)
    try:
        intake.set_values(form, body.values, today=today_in_sri_lanka())
    except FieldError as e:
        return _notice(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"field_error.{e.reason}", c.lang, field=e.field
        )
    store.save_form(c, form)
    if c.status == ComplaintStatus.REVIEW:
        await _redraft(c, form, ai, settings)
    await session.commit()
    return _view(c, form, await _analysis(session, c))


@router.post("/complaints/{complaint_id}/review")
async def review(
    complaint_id: int,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    ai: AiDep,
) -> Any:
    c = await _owned(session, device, complaint_id)
    if c.status not in store.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "complaint is not open")
    if c.status == ComplaintStatus.COLLECTING or c.draft_hash is None:
        form = store.to_form(c)
        form.pending = {}  # unconfirmed proposals are never used
        store.save_form(c, form)
        await _redraft(c, form, ai, settings)
        c.status = ComplaintStatus.REVIEW
        await session.commit()
    return _review_view(c)


@router.put("/complaints/{complaint_id}/identity", status_code=status.HTTP_204_NO_CONTENT)
async def put_identity(
    complaint_id: int,
    body: IdentityRequest,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
) -> Response:
    c = await _owned(session, device, complaint_id)
    if c.status not in store.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "complaint is not open")
    if not body.consent:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "consent is required")
    try:
        cipher = IdentityCipher(settings.identity_key)
    except IdentityUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "identity not available") from None
    try:
        clean = normalise_identity(
            name=body.name, nic=body.nic, phone=body.phone, district=body.district
        )
    except IdentityError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"invalid {e.field}") from None
    row = await session.get(Complainant, c.id)
    if row is None:
        row = Complainant(complaint_id=c.id)
        session.add(row)
    row.name_enc = cipher.encrypt(clean["name"])
    row.nic_enc = cipher.encrypt(clean["nic"])
    row.phone_enc = cipher.encrypt(clean["phone"])
    row.district = clean["district"]
    row.consent_at = datetime.now(UTC)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/complaints/{complaint_id}/submit", status_code=status.HTTP_201_CREATED)
async def submit(
    complaint_id: int,
    body: SubmitRequest,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    ai: AiDep,
    background: BackgroundTasks,
    open_session: Annotated[SessionOpener, Depends(get_session_opener)],
) -> Any:
    c = await _owned(session, device, complaint_id)
    if c.status != ComplaintStatus.REVIEW or c.draft_hash is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "review the statement first")
    if await session.get(Complainant, c.id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "identity and consent needed")
    if body.draft_hash != c.draft_hash:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=_review_view(c))
    now = datetime.now(UTC)
    if await store.submits_last_day(session, user_id=device.user_id, now=now) >= store.DAILY_LIMIT:
        return _notice(status.HTTP_429_TOO_MANY_REQUESTS, "complaint_limit", c.lang)
    analysis = await _analysis(session, c)
    case = await store.submit(
        session,
        complaint=c,
        analysis=analysis,
        risk=_risk(analysis, dict(c.followups)),
        not_judged_scam=_needs_pick(analysis),
        suggested_department=c.suggested_department,
        now=now,
    )
    await session.commit()
    log.info("complaint %s submitted as %s", c.id, case.ref_no)
    # The admin's AI summary comes after the answer; the ticket exists either way (FR-033).
    background.add_task(
        summarise_case, case.id, ai, open_session, timeout_s=settings.gemini_timeout_s
    )
    t = load_templates(c.lang)
    return {"ref_no": case.ref_no, "status": "received", "status_text": t["report_status.received"]}


@router.delete("/complaints/{complaint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def discard(complaint_id: int, device: DeviceDep, session: SessionDep) -> Response:
    c = await _owned(session, device, complaint_id)
    if c.status == ComplaintStatus.SUBMITTED:
        raise HTTPException(status.HTTP_409_CONFLICT, "a submitted complaint cannot be discarded")
    c.status = ComplaintStatus.ABANDONED
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/departments")
async def departments(
    device: DeviceDep, lang: Annotated[ReplyLanguage, Query()] = "en"
) -> list[dict[str, str]]:
    t = load_templates(lang)
    return [{"code": code, "name": t[f"dept.{code}"]} for code in load_departments().active_codes]


_CITIZEN_STATUS = {
    CaseStatus.NEW: "received",
    CaseStatus.IN_REVIEW: "looking",
    CaseStatus.ACTION_TAKEN: "action",
    CaseStatus.CLOSED: "closed",
}
# "My reports" follows the app's language at once; the saved one is only the fallback.
LangQuery = Annotated[ReplyLanguage | None, Query()]
_STEPS = (CaseStatus.NEW, CaseStatus.IN_REVIEW, CaseStatus.ACTION_TAKEN, CaseStatus.CLOSED)


def _report_row(
    t: dict[str, str], case: Case, comp: Complaint, has_identity: bool
) -> dict[str, Any]:
    key = _CITIZEN_STATUS[case.status]
    return {
        "ref_no": case.ref_no,
        "submitted_at": (comp.submitted_at or case.created_at).isoformat(),
        "scam_type_label": comp.fields.get("scam_type", {}).get("value"),
        "departments": [t.get(f"dept.{d}", d) for d in case.departments],
        "status": key,
        "status_text": t[f"report_status.{key}"],
        "details_deleted": not has_identity,
    }


def _report_steps(
    t: dict[str, str], case: Case, comp: Complaint, events: list[CaseEvent]
) -> list[dict[str, Any]]:
    """Received → Being looked at → Action taken → Closed, with the day each was reached.

    Only the desk's status moves are read; notes and other events never reach the citizen.
    A step the desk skipped on the way to Closed is left out.
    """
    reached: dict[CaseStatus, datetime | None] = {
        CaseStatus.NEW: comp.submitted_at or case.created_at
    }
    for e in events:
        if e.action != "status_changed" or not e.note:
            continue
        try:
            target = CaseStatus(e.note.rsplit(" -> ", 1)[-1])
        except ValueError:
            continue
        reached.setdefault(target, e.created_at)
    if case.status == CaseStatus.CLOSED and reached.get(CaseStatus.CLOSED) is None:
        reached[CaseStatus.CLOSED] = case.closed_at
    now = _STEPS.index(case.status)
    out: list[dict[str, Any]] = []
    for i, step in enumerate(_STEPS):
        if case.status == CaseStatus.CLOSED and step not in reached:
            continue
        at = reached.get(step) if i <= now else None
        key = _CITIZEN_STATUS[step]
        out.append(
            {
                "status": key,
                "text": t[f"report_status.{key}"],
                "at": at.isoformat() if at else None,
                "done": i <= now,
                "current": i == now,
            }
        )
    return out


@router.get("/reports")
async def my_reports(
    device: DeviceDep, session: SessionDep, lang: LangQuery = None
) -> list[dict[str, Any]]:
    """The device's own complaints, newest first, with a read-only status (FR-035).

    Internal notes, the AI summary and outcomes are never included. `lang` is the app's current
    language; without it, the language the server last saw from this install.
    """
    user = await session.get(User, device.user_id)
    t = load_templates(lang or _lang(user))
    rows = (
        await session.execute(
            select(Case, Complaint, Complainant.complaint_id)
            .join(Complaint, Case.complaint_id == Complaint.id)
            .outerjoin(Complainant, Complainant.complaint_id == Complaint.id)
            .where(Complaint.user_id == device.user_id)
            .order_by(Case.created_at.desc(), Case.id.desc())
            .limit(50)
        )
    ).all()
    return [_report_row(t, case, comp, cid is not None) for case, comp, cid in rows]


@router.get("/reports/{ref_no}")
async def my_report(
    ref_no: Annotated[str, Path(max_length=32)],
    device: DeviceDep,
    session: SessionDep,
    lang: LangQuery = None,
) -> dict[str, Any]:
    """One of the device's own complaints: its status steps, the statement the user approved,
    and what to do while waiting (FR-035). Still read-only: no notes, AI summary or outcome.
    """
    row = (
        await session.execute(
            select(Case, Complaint, Complainant.complaint_id)
            .join(Complaint, Case.complaint_id == Complaint.id)
            .outerjoin(Complainant, Complainant.complaint_id == Complaint.id)
            .where(Case.ref_no == ref_no, Complaint.user_id == device.user_id)
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown report")
    case, comp, complainant_id = row
    user = await session.get(User, device.user_id)
    t = load_templates(lang or _lang(user))
    events = list(
        await session.scalars(
            select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)
        )
    )
    analysis = await session.get(Analysis, case.analysis_id)
    scam_type = analysis.scam_type if analysis else None
    advice = (
        t.get(f"todo.{scam_type.value}")
        if scam_type is not None and scam_type != ScamType.OK
        else None
    )
    return {
        **_report_row(t, case, comp, complainant_id is not None),
        "steps": _report_steps(t, case, comp, events),
        "statement_local": comp.statement_local,
        "statement_en": comp.statement_en,
        "advice": advice,
        "wait_advice": t["report_wait"].format(bank_note=t["bank_note"]),
    }


@router.delete("/me/details", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_details(device: DeviceDep, session: SessionDep) -> Response:
    """ "Delete my details" (FR-036): removes name, NIC, phone and district from every complaint."""
    case_ids = await delete_for_user(session, device.user_id)
    await delete_contact(session, device.user_id)  # and the family contact (app/family/)
    await session.commit()
    if case_ids:
        log.info("complainant details deleted by the user on %d tickets", len(case_ids))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
