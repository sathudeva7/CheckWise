"""App installs: register, find by token, mark as used (spec 002; data-model.md users, devices).

The device token is random (256 bits) and returned to the phone once. Only its SHA-256 is
stored, so a copy of the database does not hold usable tokens (research R1). An app user has
no name, phone number or email; its `channel_user_hash` is random and unrelated to the token
(research R2).
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Channel, Device, User
from app.schemas import ReplyLanguage


@dataclass(frozen=True)
class RegisteredDevice:
    device_id: int
    user_id: int
    token: str  # give to the phone once; never store or log it


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def register_device(
    session: AsyncSession, *, platform: str, lang: ReplyLanguage
) -> RegisteredDevice:
    """Create one app user and one device. The caller commits."""
    token = secrets.token_urlsafe(32)
    user = User(channel=Channel.APP, channel_user_hash=secrets.token_hex(32), preferred_lang=lang)
    session.add(user)
    await session.flush()
    device = Device(user_id=user.id, token_hash=token_hash(token), platform=platform)
    session.add(device)
    await session.flush()
    return RegisteredDevice(device_id=device.id, user_id=user.id, token=token)


async def device_for_token(session: AsyncSession, token: str) -> Device | None:
    if not token:
        return None
    stmt = select(Device).where(Device.token_hash == token_hash(token))
    return (await session.execute(stmt)).scalar_one_or_none()


async def touch(session: AsyncSession, device: Device, *, lang: ReplyLanguage) -> None:
    """Record that the device was used now, in this language. The caller commits."""
    await session.execute(
        update(Device).where(Device.id == device.id).values(last_seen_at=func.now())
    )
    await session.execute(update(User).where(User.id == device.user_id).values(preferred_lang=lang))
