"""The app's family alert routes (owner decision 2026-12-06; see app/family/).

GET    /app/me/family-contact            the contact this install chose, and whether email works
PUT    /app/me/family-contact            set or replace it; the contact gets a first email
DELETE /app/me/family-contact            remove it
POST   /app/checks/{check_id}/family-alert   the user said they clicked, shared or paid

Only the install that owns the contact can read, set or remove it. The contact is saved only
after the mail server took the first email, so the app never shows the alert as on when no
email can be sent. The "scam found" email is sent from POST /app/check (api/mobile.py).
"""

from __future__ import annotations

import logging
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_mailer, get_redis, get_session_opener, settings_dep
from app.api.mobile import current_device
from app.api.rate_limit import Counters, over_limit
from app.complaints.identity import IdentityCipher
from app.complaints.summary import SessionOpener
from app.config import Settings
from app.db import db_session
from app.family.alert import Mailer, hello_mail, send_family_alert
from app.family.contact import (
    Contact,
    ContactError,
    clean_email,
    clean_name,
    delete_contact,
    get_contact,
    save_contact,
)
from app.models import Analysis, Device, Message
from app.pipeline.respond import build_notice
from app.schemas import ReplyLanguage, Risk

log = logging.getLogger(__name__)

router = APIRouter(prefix="/app", tags=["family"])

CHANGES_PER_DAY = 5  # per install: each change sends an email to an address the user typed

DeviceDep = Annotated[Device, Depends(current_device)]
SessionDep = Annotated[AsyncSession, Depends(db_session)]
SettingsDep = Annotated[Settings, Depends(settings_dep)]
MailerDep = Annotated[Mailer | None, Depends(get_mailer)]
CountersDep = Annotated[Counters, Depends(get_redis)]


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(max_length=200)]
    email: Annotated[str, StringConstraints(max_length=400)]
    lang: ReplyLanguage


class ActedIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    acted: Literal["clicked", "shared", "paid"]
    lang: ReplyLanguage


def _view(available: bool, contact: Contact | None) -> dict[str, Any]:
    return {
        "available": available,
        "contact": None
        if contact is None
        else {
            "name": contact.name,
            "email": contact.email,
            "last_alert_at": contact.last_alert_at.isoformat() if contact.last_alert_at else None,
        },
    }


@router.get("/me/family-contact")
async def read_contact(
    device: DeviceDep, session: SessionDep, settings: SettingsDep, mailer: MailerDep
) -> Any:
    if mailer is None or not settings.family_alert_available:
        return _view(False, None)
    contact = await get_contact(session, IdentityCipher(settings.identity_key), device.user_id)
    return _view(True, contact)


@router.put("/me/family-contact")
async def set_contact(
    body: ContactIn,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    mailer: MailerDep,
    counters: CountersDep,
) -> Any:
    if mailer is None or not settings.family_alert_available:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "family alert is not set up")
    try:
        name, email = clean_name(body.name), clean_email(body.email)
    except ContactError as e:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"field": e.field}
        )
    day = int(time.time() // 86400)
    if await over_limit(counters, f"rl:family:set:{device.id}:{day}", CHANGES_PER_DAY, 86400):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"notice": build_notice("slow_down", body.lang)},
        )
    try:
        await mailer.send(to=email, mail=hello_mail(body.lang, name=name))
    except Exception as e:
        # The error's text can hold the address, so only its kind is logged.
        log.error("family contact not saved for device %s: %s", device.id, type(e).__name__)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "the email could not be sent") from None
    cipher = IdentityCipher(settings.identity_key)
    contact = await save_contact(session, cipher, device.user_id, name=name, email=email)
    await session.commit()
    log.info("family contact set for device %s", device.id)
    return _view(True, contact)


@router.delete("/me/family-contact", status_code=status.HTTP_204_NO_CONTENT)
async def remove_contact(device: DeviceDep, session: SessionDep) -> Response:
    await delete_contact(session, device.user_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/checks/{check_id}/family-alert", status_code=status.HTTP_202_ACCEPTED)
async def acted(
    check_id: int,
    body: ActedIn,
    device: DeviceDep,
    session: SessionDep,
    settings: SettingsDep,
    mailer: MailerDep,
    counters: CountersDep,
    background: BackgroundTasks,
    open_session: Annotated[SessionOpener, Depends(get_session_opener)],
) -> Any:
    """The user tapped "I clicked the link", "I shared a code" or "I paid money" on a verdict.

    Tells the family contact, if there is one. A message the check judged Low sends nothing:
    the email says the message looks like a scam, and that must be the check's own verdict.
    """
    stmt = (
        select(Analysis)
        .join(Message, Message.id == Analysis.message_id)
        .where(Message.id == check_id, Message.user_id == device.user_id)
        .order_by(Analysis.id.desc())
        .limit(1)
    )
    analysis = (await session.execute(stmt)).scalar_one_or_none()
    if analysis is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown check")
    if mailer is None or not settings.family_alert_available or analysis.risk == Risk.LOW:
        return {"sending": False}
    background.add_task(
        send_family_alert,
        device.user_id,
        body.acted,
        scam_type=analysis.scam_type,
        lang=body.lang,
        mailer=mailer,
        cipher=IdentityCipher(settings.identity_key),
        counters=counters,
        open_session=open_session,
        check_id=check_id,
    )
    return {"sending": True}
