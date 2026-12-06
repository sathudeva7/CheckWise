"""The mobile app's API (spec 002; contracts: specs/002-app-check/contracts/app-api.md).

POST /app/devices  register an install: no sign-in, no personal data; returns a device token
POST /app/check    check one message and return the verdict with its wording, in one request
DELETE /app/me     "Delete my data": the install, its checks and its details (storage/erase.py)

The server keeps only a hash of each device token. Checks run the spec 001 pipeline (redact,
rules, enrich, Gemini within the budget, guard); the wording comes from
`respond.build_reply_parts`, in the language the user chose in the app.
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import Annotated, Any, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_analyser,
    get_directory,
    get_mailer,
    get_redis,
    get_session_opener,
    settings_dep,
)
from app.api.rate_limit import Counters, over_limit
from app.complaints.identity import IdentityCipher
from app.complaints.summary import SessionOpener
from app.config import Settings
from app.data import Contact
from app.db import db_session
from app.family.alert import Mailer, send_family_alert
from app.models import Device
from app.pipeline.analyse import Analyser
from app.pipeline.check import check_text
from app.pipeline.playbooks import PlaybookPart
from app.pipeline.respond import build_notice, build_reply_parts
from app.schemas import IndicatorKind, ReplyLanguage, Risk, ScamType, VerdictSource
from app.storage.checks import save_app_check
from app.storage.devices import device_for_token, register_device, touch
from app.storage.erase import erase_user

log = logging.getLogger(__name__)

router = APIRouter(prefix="/app", tags=["app"])

CHECKS_PER_MINUTE = 10  # per device (spec 002 FR-015)
REGISTRATIONS_PER_HOUR = 10  # per caller address
MAX_TEXT = 4000

# "viber" came with automatic alerts (spec 003 auto-alerts); "automation" is the iPhone "Check
# message" action run by a Shortcuts automation (spec 003 iPhone message checks).
Origin = Literal["paste", "sms", "whatsapp", "viber", "share", "automation"]


# --- Request and response shapes -------------------------------------------------------------


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # no field for a name, phone or email can sneak in

    platform: Literal["android", "ios"]  # "ios" since spec 003
    lang: ReplyLanguage


class RegisterResponse(BaseModel):
    device_token: str


# The device hit the app adds when its scam classifier flags a message (spec 006). It can only
# raise a risk (guard rule 8), so a client sending it without reason gains nothing.
PHONE_CLASSIFIER_HIT = "model.scam"


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT)
    ]
    origin: Origin
    lang: ReplyLanguage
    sender: Annotated[str, StringConstraints(max_length=100)] | None = None  # not stored or used
    device_hits: list[Annotated[str, StringConstraints(max_length=64)]] = Field(
        default_factory=list, max_length=20
    )  # never lowers a risk; not stored


class FlagOut(BaseModel):
    text: str
    evidence: str


class ContactOut(BaseModel):
    org: str
    phones: list[str]
    url: str | None
    email: str | None
    note: str | None

    @classmethod
    def of(cls, c: Contact) -> ContactOut:
        return cls(org=c.org, phones=list(c.phones), url=c.url, email=c.email, note=c.note)


class FollowupOut(BaseModel):
    key: str
    text: str


class DepartmentOut(BaseModel):
    code: str
    name: str


class PlanStepOut(BaseModel):
    key: str
    title: str
    body: str
    action: Literal["call_bank", "report"] | None


class PlanOut(BaseModel):
    when: list[str]  # the "yes" answers this plan is for
    urgent: bool
    title: str
    sub: str
    steps: list[PlanStepOut]


class PlaybookOut(BaseModel):
    open: str  # label of the button that opens the steps
    plans: list[PlanOut]

    @classmethod
    def of(cls, p: PlaybookPart) -> PlaybookOut:
        return cls(
            open=p.open_label,
            plans=[
                PlanOut(
                    when=list(plan.when),
                    urgent=plan.urgent,
                    title=plan.title,
                    sub=plan.sub,
                    steps=[
                        PlanStepOut(key=s.key, title=s.title, body=s.body, action=s.action)
                        for s in plan.steps
                    ],
                )
                for plan in p.plans
            ],
        )


class Wording(BaseModel):
    basic_label: str | None
    headline: str | None
    type_label: str | None
    bank_step: str | None
    flags_heading: str | None
    flags: list[FlagOut]
    report_heading: str | None
    contacts: list[ContactOut]
    advice: str | None
    offer_report: bool
    universal_rule: str
    notice: str | None
    followups: list[FollowupOut] = []  # spec 007 FR-003: High verdicts only
    todo: str | None = None  # spec 007 FR-002: what to do for this scam type
    report_to: list[DepartmentOut] = []  # spec 007 FR-006: High and Critical only
    # What to do once the user says they acted, one plan per combination of "yes" answers.
    # None when the scam type, or the language, has no playbook: the app keeps its general screen.
    playbook: PlaybookOut | None = None


class IndicatorOut(BaseModel):
    kind: IndicatorKind
    value: str


class CheckResponse(BaseModel):
    check_id: int | None
    risk: Risk
    source: VerdictSource
    uncertain: bool
    off_topic: bool
    scam_type: ScamType | None
    bank_first: bool
    user_acted: bool
    redacted_text: str
    lang: ReplyLanguage
    indicators: list[IndicatorOut]
    wording: Wording


class Notice(BaseModel):
    notice: str


# --- Helpers ---------------------------------------------------------------------------------


def _slow_down(lang: ReplyLanguage) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"notice": build_notice("slow_down", lang)},
    )


async def current_device(
    session: Annotated[AsyncSession, Depends(db_session)],
    authorization: Annotated[str | None, Header()] = None,
) -> Device:
    """The device behind `Authorization: Bearer <token>`, or 401 (nothing is checked or stored)."""
    scheme, _, token = (authorization or "").partition(" ")
    device = None
    if scheme.lower() == "bearer" and token.strip():
        device = await device_for_token(session, token.strip())
    if device is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown device")
    return device


# --- Routes ----------------------------------------------------------------------------------


@router.post(
    "/devices",
    status_code=status.HTTP_201_CREATED,
    response_model=RegisterResponse,
    responses={429: {"model": Notice}},
)
async def register(
    body: RegisterRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(db_session)],
    redis: Annotated[Counters, Depends(get_redis)],
) -> Any:
    ip = request.client.host if request.client else "unknown"
    ip_key = hashlib.sha256(ip.encode()).hexdigest()[:16]  # the counters never hold the address
    hour = int(time.time() // 3600)
    if await over_limit(redis, f"rl:app:reg:{ip_key}:{hour}", REGISTRATIONS_PER_HOUR, 3600):
        return _slow_down(body.lang)

    reg = await register_device(session, platform=body.platform, lang=body.lang)
    await session.commit()
    log.info("registered app device %s", reg.device_id)
    return RegisterResponse(device_token=reg.token)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_data(
    device: Annotated[Device, Depends(current_device)],
    session: Annotated[AsyncSession, Depends(db_session)],
) -> Response:
    """ "Delete my data": the install, its checks, its unfinished complaints and its details.

    The token stops working. Complaints already sent stay with the Authority Desk as tickets,
    without the complainant's details.
    """
    kept = await erase_user(session, device.user_id)
    await session.commit()
    log.info("an app user deleted their data; %d sent complaints stay as tickets", kept)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/check", response_model=CheckResponse, responses={429: {"model": Notice}})
async def check(
    body: CheckRequest,
    device: Annotated[Device, Depends(current_device)],
    session: Annotated[AsyncSession, Depends(db_session)],
    redis: Annotated[Counters, Depends(get_redis)],
    analyser: Annotated[Analyser | None, Depends(get_analyser)],
    directory: Annotated[tuple[Contact, ...], Depends(get_directory)],
    settings: Annotated[Settings, Depends(settings_dep)],
    background: BackgroundTasks,
    mailer: Annotated[Mailer | None, Depends(get_mailer)],
    open_session: Annotated[SessionOpener, Depends(get_session_opener)],
) -> Any:
    started = time.perf_counter()
    # Read now: a failed save rolls the session back, and the device cannot be read after that.
    device_id, user_id = device.id, device.user_id
    minute = int(time.time() // 60)
    if await over_limit(redis, f"rl:app:dev:{device_id}:{minute}", CHECKS_PER_MINUTE, 60):
        return _slow_down(body.lang)

    result = await check_text(
        body.text,
        analyser=analyser,
        timeout_s=settings.gemini_timeout_s,
        reply_language=body.lang,
        device_flagged=PHONE_CLASSIFIER_HIT in body.device_hits,
    )
    verdict = result.verdict
    parts = build_reply_parts(verdict, directory=directory, message_text=result.redacted_text)

    if body.device_hits:
        server_rules = sum(1 for f in verdict.red_flags if f.origin == "rule")
        log.info(
            "app check: %d on-device hits, %d server rule flags",
            len(body.device_hits),
            server_rules,
        )

    latency_ms = int((time.perf_counter() - started) * 1000)
    check_id: int | None = None
    try:
        await touch(session, device, lang=body.lang)
        check_id = await save_app_check(
            session,
            user_id=user_id,
            origin=body.origin,
            result=result,
            latency_ms=latency_ms,
        )
        await session.commit()
    except Exception:
        # The user's answer comes first (research R7).
        log.exception("could not store app check for device %s (verdict was returned)", device_id)
        await session.rollback()
        check_id = None

    # Family alert: after the answer, tell the person this user chose (app/family/). Only for a
    # clear High or Critical verdict, never for "not sure" or a message that is not about scams.
    tell_family = (
        verdict.risk in (Risk.HIGH, Risk.CRITICAL)
        and not verdict.uncertain
        and not verdict.off_topic
    )
    if tell_family and mailer is not None and settings.family_alert_available:
        background.add_task(
            send_family_alert,
            user_id,
            "found",
            scam_type=verdict.scam_type,
            lang=body.lang,
            mailer=mailer,
            cipher=IdentityCipher(settings.identity_key),
            counters=redis,
            open_session=open_session,
        )

    return CheckResponse(
        check_id=check_id,
        risk=verdict.risk,
        source=verdict.source,
        uncertain=verdict.uncertain,
        off_topic=verdict.off_topic,
        scam_type=verdict.scam_type,
        bank_first=verdict.bank_first,
        user_acted=verdict.user_acted,
        redacted_text=result.redacted_text,
        lang=verdict.reply_language,
        indicators=[IndicatorOut(kind=i.kind, value=i.value) for i in verdict.indicators],
        wording=Wording(
            basic_label=parts.basic_label,
            headline=parts.headline,
            type_label=parts.type_label,
            bank_step=parts.bank_step,
            flags_heading=parts.flags_heading,
            flags=[FlagOut(text=f.text, evidence=f.evidence) for f in parts.flags],
            report_heading=parts.report_heading,
            contacts=[ContactOut.of(c) for c in parts.contacts],
            advice=parts.advice,
            offer_report=parts.offer_report,
            universal_rule=parts.universal_rule,
            notice=parts.notice,
            followups=[FollowupOut(key=k, text=v) for k, v in parts.followups],
            todo=parts.todo,
            report_to=[DepartmentOut(code=c, name=n) for c, n in parts.report_to],
            playbook=PlaybookOut.of(parts.playbook) if parts.playbook else None,
        ),
    )
