"""Saving a check (spec FR-019, SC-005; data-model.md users / messages / analyses).

Needs PostgreSQL with migrations applied (CI provides it; locally: docker compose up -d and
uv run alembic upgrade head). Skipped with a clear reason when the database is unreachable.
Each test runs inside a transaction that is rolled back.
"""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import get_settings
from app.models import Analysis, Message, User
from app.pipeline.check import check_text
from app.storage.checks import save_check, user_hash
from tests.factories import gemini
from tests.fakes import FakeAnalyser

SECRET = "test-user-id-secret"
CHAT_ID = 987654321
OTP, PIN, CARD = "582913", "7364", "4111 1111 1111 1111"
WITH_SECRETS = (
    f"Send me the 6-digit code to join the Zoom meeting. My OTP is {OTP}, "
    f"PIN {PIN}, card {CARD}. Call 077 123 4567."
)


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(get_settings().database_url)
    try:
        conn = await engine.connect()
    except Exception as e:  # pragma: no cover - depends on the environment
        await engine.dispose()
        pytest.skip(f"PostgreSQL not reachable ({type(e).__name__}); start it with docker compose")
    trans = await conn.begin()
    s = AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield s
    finally:
        await s.close()
        await trans.rollback()
        await conn.close()
        await engine.dispose()


async def _rows(session: AsyncSession, message_id: int) -> list[str]:
    """Every stored value for this check, as text (users row without its hash column)."""
    out: list[str] = []
    for sql in (
        "select row_to_json(m)::text from messages m where m.id = :id",
        "select row_to_json(a)::text from analyses a where a.message_id = :id",
        "select (row_to_json(u)::jsonb - 'channel_user_hash')::text from users u "
        "join messages m on m.user_id = u.id where m.id = :id",
    ):
        out.extend((await session.execute(text(sql), {"id": message_id})).scalars())
    return out


def test_user_hash_is_keyed_and_never_the_chat_id() -> None:
    h = user_hash(CHAT_ID, SECRET)
    assert h != user_hash(CHAT_ID, "another-secret")
    assert str(CHAT_ID) not in h
    with pytest.raises(ValueError):
        user_hash(CHAT_ID, "")


async def test_save_check_writes_one_row_each(session: AsyncSession) -> None:
    result = await check_text(WITH_SECRETS, analyser=None, timeout_s=1)
    message_id = await save_check(
        session, chat_id=CHAT_ID, result=result, latency_ms=1234, secret=SECRET
    )
    msg = (await session.execute(select(Message).where(Message.id == message_id))).scalar_one()
    analysis = (
        await session.execute(select(Analysis).where(Analysis.message_id == message_id))
    ).scalar_one()
    user = (await session.execute(select(User).where(User.id == msg.user_id))).scalar_one()

    assert user.channel_user_hash == user_hash(CHAT_ID, SECRET)
    assert user.preferred_lang == result.verdict.reply_language
    assert msg.type == "text"
    assert msg.extracted_text == result.redacted_text
    assert msg.raw_ref is None
    assert analysis.indicators == [i.model_dump(mode="json") for i in result.verdict.indicators]
    assert analysis.latency_ms == 1234
    assert analysis.source == "rules_only"
    assert analysis.needs_review == result.verdict.uncertain
    assert analysis.bank_first == result.verdict.bank_first


async def test_no_secret_or_chat_id_is_stored(session: AsyncSession) -> None:
    model = gemini(transcript=WITH_SECRETS, scam_type="OTP", risk="High")
    result = await check_text(WITH_SECRETS, analyser=FakeAnalyser(model), timeout_s=1)
    message_id = await save_check(
        session, chat_id=CHAT_ID, result=result, latency_ms=10, secret=SECRET
    )
    stored = " ".join(await _rows(session, message_id))
    for secret in (OTP, PIN, CARD, CARD.replace(" ", ""), str(CHAT_ID)):
        assert secret not in stored, f"{secret!r} was stored"


async def test_same_user_is_upserted_not_duplicated(session: AsyncSession) -> None:
    for _ in range(2):
        result = await check_text("hello there", analyser=None, timeout_s=1)
        await save_check(session, chat_id=CHAT_ID, result=result, latency_ms=1, secret=SECRET)
    count = await session.scalar(
        select(text("count(*)"))
        .select_from(User)
        .where(User.channel_user_hash == user_hash(CHAT_ID, SECRET))
    )
    assert count == 1


async def test_messages_lang_keeps_singlish(session: AsyncSession) -> None:
    text_ = "machan oyata awa code eka mata ewanna"
    result = await check_text(
        text_, analyser=FakeAnalyser(gemini(transcript=text_, language="si-Latn")), timeout_s=1
    )
    message_id = await save_check(
        session, chat_id=CHAT_ID, result=result, latency_ms=1, secret=SECRET
    )
    msg = (await session.execute(select(Message).where(Message.id == message_id))).scalar_one()
    assert msg.lang == "si-Latn"
    assert result.verdict.reply_language == "si"


# --- US2: invented values never reach storage or the reply (T036) ---


async def test_invented_values_are_not_stored(session: AsyncSession) -> None:
    from app.data import load_directory
    from app.pipeline.respond import build_reply

    message = "Your parcel is held. Pay the customs fee to release it."
    model = gemini(
        transcript=message,
        scam_type="LOT",
        risk="High",
        indicators=[
            {"kind": "amount", "value": "LKR 45000"},
            {"kind": "phone", "value": "0771234567"},
        ],
        red_flags=[{"flag": "Asks for LKR 45,000", "evidence": "pay LKR 45,000 now"}],
    )
    result = await check_text(message, analyser=FakeAnalyser(model), timeout_s=1)
    message_id = await save_check(
        session, chat_id=CHAT_ID, result=result, latency_ms=1, secret=SECRET
    )
    stored = " ".join(await _rows(session, message_id))
    reply = build_reply(result.verdict, directory=load_directory(require_verified=False))
    for invented in ("45000", "45,000", "0771234567", "+94771234567"):
        assert invented not in stored, f"{invented} stored"
        assert invented not in reply, f"{invented} in reply"


# --- spec 002: app checks (data-model.md messages.origin, messages.extracted_text) ---


async def test_app_check_stores_origin_and_only_redacted_text(session: AsyncSession) -> None:
    from app.storage.checks import save_app_check
    from app.storage.devices import register_device

    reg = await register_device(session, platform="android", lang="en")
    result = await check_text(WITH_SECRETS, analyser=None, timeout_s=1)
    message_id = await save_app_check(
        session, user_id=reg.user_id, origin="paste", result=result, latency_ms=5
    )
    msg = (await session.execute(select(Message).where(Message.id == message_id))).scalar_one()
    assert msg.origin == "paste"
    assert msg.user_id == reg.user_id
    assert msg.extracted_text == result.redacted_text
    analysis = (
        await session.execute(select(Analysis).where(Analysis.message_id == message_id))
    ).scalar_one()
    assert analysis.latency_ms == 5
    stored = " ".join(await _rows(session, message_id))
    for secret in (OTP, PIN, CARD, CARD.replace(" ", ""), reg.token):
        assert secret not in stored, f"{secret!r} was stored"


async def test_telegram_check_has_no_origin(session: AsyncSession) -> None:
    result = await check_text("hello there", analyser=None, timeout_s=1)
    message_id = await save_check(
        session, chat_id=CHAT_ID, result=result, latency_ms=1, secret=SECRET
    )
    msg = (await session.execute(select(Message).where(Message.id == message_id))).scalar_one()
    assert msg.origin is None
