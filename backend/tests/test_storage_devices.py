"""App installs: registration and token lookup.

Spec 002 FR-001–FR-005; data-model.md users, devices.

Needs PostgreSQL (see the `db` fixture in conftest.py); skipped when it is not running.
"""

import hashlib

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Channel, Device, User
from app.storage.devices import device_for_token, register_device, token_hash, touch


async def test_register_creates_one_app_user_and_one_device(db: AsyncSession) -> None:
    reg = await register_device(db, platform="android", lang="si")

    device = (await db.execute(select(Device).where(Device.id == reg.device_id))).scalar_one()
    user = (await db.execute(select(User).where(User.id == device.user_id))).scalar_one()
    assert user.channel == Channel.APP
    assert user.preferred_lang == "si"
    assert len(user.channel_user_hash) == 64
    int(user.channel_user_hash, 16)  # hex
    assert device.platform == "android"
    count = await db.execute(select(Device).where(Device.user_id == user.id))
    assert len(count.scalars().all()) == 1


async def test_only_the_token_hash_is_stored(db: AsyncSession) -> None:
    reg = await register_device(db, platform="android", lang="en")

    device = (await db.execute(select(Device).where(Device.id == reg.device_id))).scalar_one()
    assert device.token_hash == hashlib.sha256(reg.token.encode()).hexdigest()
    assert device.token_hash == token_hash(reg.token)
    user = (await db.execute(select(User).where(User.id == device.user_id))).scalar_one()
    assert user.channel_user_hash not in (reg.token, device.token_hash)
    dump = (
        await db.execute(
            text(
                "select row_to_json(d)::text || row_to_json(u)::text from devices d "
                "join users u on u.id = d.user_id where d.id = :id"
            ),
            {"id": reg.device_id},
        )
    ).scalar_one()
    assert reg.token not in dump


async def test_tokens_are_random_and_long(db: AsyncSession) -> None:
    a = await register_device(db, platform="android", lang="en")
    b = await register_device(db, platform="android", lang="en")
    assert a.token != b.token
    assert len(a.token) >= 43  # 256 bits, url-safe base64


async def test_device_for_token_finds_by_hash(db: AsyncSession) -> None:
    reg = await register_device(db, platform="android", lang="ta")
    found = await device_for_token(db, reg.token)
    assert found is not None and found.id == reg.device_id
    assert await device_for_token(db, reg.token + "x") is None
    assert await device_for_token(db, "") is None


async def test_touch_updates_last_seen_and_language(db: AsyncSession) -> None:
    reg = await register_device(db, platform="android", lang="en")
    await db.execute(
        text("update devices set last_seen_at = now() - interval '1 day' where id = :id"),
        {"id": reg.device_id},
    )
    device = await device_for_token(db, reg.token)
    assert device is not None
    before = device.last_seen_at

    await touch(db, device, lang="si")

    device = (await db.execute(select(Device).where(Device.id == reg.device_id))).scalar_one()
    await db.refresh(device)
    assert device.last_seen_at > before
    user = (await db.execute(select(User).where(User.id == device.user_id))).scalar_one()
    await db.refresh(user)
    assert user.preferred_lang == "si"
