"""Authority Desk sign-in (spec 007 FR-025; research R9).

`Authorization: Bearer <Firebase ID token>`: the token is verified against Google's public keys
for settings.firebase_project_id. The token's uid must then be an active row in `officers` (an
allow-list): a valid Google account alone is not enough.

Competition demo: with DESK_OPEN_SIGNUP=true, a verified Firebase user who is not in the list yet
is added as an active admin on first use (anyone can create an account on the desk's sign-up
page). An officer an admin turned off stays off. Dev tokens never enrol anyone.

`DESK_AUTH=dev` accepts `Bearer dev:<officer uid>` so the team can work before the Firebase
project exists; settings.check_safe_to_start() refuses it in production.

The backend enforces this on every /desk route; the dashboard only shows the sign-in page.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import settings_dep
from app.config import Settings
from app.db import db_session
from app.models import Officer, OfficerRole

log = logging.getLogger(__name__)

DEV_PREFIX = "dev:"
SIGNUP_ORG = "Authority Desk (demo sign-up)"


@dataclass(frozen=True)
class FirebaseUser:
    uid: str
    email: str | None


def verify_firebase_uid(token: str, project_id: str) -> FirebaseUser:
    """The user of a valid Firebase ID token for this project; raises on anything else."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    claims = id_token.verify_firebase_token(  # type: ignore[no-untyped-call]
        token, google_requests.Request(), audience=project_id
    )
    if not isinstance(claims, dict):
        raise ValueError("no claims")
    uid = claims.get("user_id") or claims.get("sub")
    if not isinstance(uid, str) or not uid:
        raise ValueError("no uid in token")
    email = claims.get("email")
    return FirebaseUser(uid=uid, email=email if isinstance(email, str) and email else None)


def _unauthorised() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "sign in required",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def _enrol(session: AsyncSession, user: FirebaseUser) -> None:
    """Add a signed-up user as an active admin. Safe when several first requests race."""
    await session.execute(
        insert(Officer)
        .values(
            firebase_uid=user.uid,
            org=SIGNUP_ORG,
            role=OfficerRole.ADMIN,
            mfa_enabled=False,
            email=user.email,
            active=True,
        )
        .on_conflict_do_nothing(index_elements=[Officer.firebase_uid])
    )
    await session.commit()
    log.info("desk sign-up: new officer enrolled")


async def current_officer(
    session: Annotated[AsyncSession, Depends(db_session)],
    settings: Annotated[Settings, Depends(settings_dep)],
    authorization: Annotated[str | None, Header()] = None,
) -> Officer:
    scheme, _, token = (authorization or "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise _unauthorised()

    user: FirebaseUser | None = None
    if settings.desk_auth == "dev":
        if not token.startswith(DEV_PREFIX) or len(token) <= len(DEV_PREFIX):
            raise _unauthorised()
        uid = token[len(DEV_PREFIX) :]
    else:
        if not settings.firebase_project_id:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "sign-in is not configured")
        if token.startswith(DEV_PREFIX):
            raise _unauthorised()
        try:
            # Fetching Google's keys is blocking network I/O: keep it off the event loop.
            user = await asyncio.to_thread(verify_firebase_uid, token, settings.firebase_project_id)
        except Exception as e:
            log.info("desk sign-in refused: %s", type(e).__name__)
            raise _unauthorised() from None
        uid = user.uid

    officer = await session.scalar(select(Officer).where(Officer.firebase_uid == uid))
    if officer is None and user is not None and settings.desk_open_signup:
        await _enrol(session, user)
        officer = await session.scalar(select(Officer).where(Officer.firebase_uid == uid))
    if officer is None or not officer.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not an Authority Desk officer")
    return officer
