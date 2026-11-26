"""The AI agent worker against contracts/telegram-bot.md, rows 1-6 (spec 001, US1).

Redis is fakeredis; Telegram, Gemini and storage are fakes. No network, no database.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from fakeredis import FakeAsyncRedis

from app.config import Settings
from app.data import load_directory
from app.pipeline.check import CheckResult
from app.pipeline.respond import build_notice
from app.workers import ai_worker
from app.workers.ai_worker import RATE_LIMIT_PER_MINUTE, process_update
from tests.factories import gemini
from tests.fakes import FakeAnalyser, FakeTelegramBot

MEETING = "Please send me the 6-digit code to join the Zoom meeting"
CHAT = 1001


@dataclass
class FakeSave:
    calls: list[tuple[int, CheckResult, int]] = field(default_factory=list)

    async def __call__(self, chat_id: int, result: CheckResult, latency_ms: int) -> None:
        self.calls.append((chat_id, result, latency_ms))


def update(
    text: str | None = MEETING,
    *,
    uid: int = 1,
    chat: int = CHAT,
    chat_type: str = "private",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    msg: dict[str, Any] = {
        "message_id": 10 + uid,
        "date": 0,
        "chat": {"id": chat, "type": chat_type},
    }
    if text is not None:
        msg["text"] = text
    msg.update(extra or {})
    return {"update_id": uid, "message": msg}


@pytest.fixture
def ctx(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(ai_worker, "_current_minute", lambda: 123)
    return {
        "bot": FakeTelegramBot(),
        "redis": FakeAsyncRedis(),
        "analyser": FakeAnalyser(gemini(transcript=MEETING, scam_type="OTP", risk="High")),
        "directory": load_directory(require_verified=False),
        "save": FakeSave(),
        "settings": Settings(user_id_secret="test-secret", gemini_timeout_s=1),
    }


def texts(ctx: dict[str, Any]) -> list[str]:
    return [m.text for m in ctx["bot"].sent]


# Row 6: a text message is checked, answered once, and stored.
async def test_text_gets_typing_one_reply_and_one_save(ctx: dict[str, Any]) -> None:
    await process_update(ctx, "tg", update())
    assert ctx["bot"].actions == [(CHAT, "typing")]
    assert len(ctx["bot"].sent) == 1
    assert "very likely a scam" in texts(ctx)[0]
    assert [c[0] for c in ctx["save"].calls] == [CHAT]
    assert ctx["save"].calls[0][2] >= 0


# Row 1: a redelivered update is not answered twice.
async def test_redelivered_update_is_answered_once(ctx: dict[str, Any]) -> None:
    await process_update(ctx, "tg", update(uid=5))
    await process_update(ctx, "tg", update(uid=5))
    assert len(ctx["bot"].sent) == 1
    assert len(ctx["save"].calls) == 1


async def test_failed_send_is_not_marked_replied(ctx: dict[str, Any]) -> None:
    ctx["bot"].fail_send = True
    with pytest.raises(RuntimeError):
        await process_update(ctx, "tg", update(uid=6))
    ctx["bot"].fail_send = False
    await process_update(ctx, "tg", update(uid=6))  # arq retry
    assert len(ctx["bot"].sent) == 1


async def test_storage_failure_after_reply_does_not_raise(ctx: dict[str, Any]) -> None:
    async def broken(*_: Any) -> None:
        raise RuntimeError("db down")

    ctx["save"] = broken
    await process_update(ctx, "tg", update(uid=7))
    assert len(ctx["bot"].sent) == 1


# Row 2: group chats get one redirect, then silence.
async def test_group_chat_redirect_once(ctx: dict[str, Any]) -> None:
    await process_update(ctx, "tg", update(uid=1, chat=-5, chat_type="supergroup"))
    await process_update(ctx, "tg", update(uid=2, chat=-5, chat_type="supergroup"))
    assert texts(ctx) == [build_notice("group_redirect", "en")]
    assert ctx["save"].calls == []
    assert ctx["analyser"].calls == 0


# Row 3: more than the per-minute limit.
async def test_rate_limit(ctx: dict[str, Any]) -> None:
    for uid in range(1, RATE_LIMIT_PER_MINUTE + 3):
        await process_update(ctx, "tg", update(uid=uid))
    sent = texts(ctx)
    assert len(sent) == RATE_LIMIT_PER_MINUTE + 1
    assert sent[-1] == build_notice("slow_down", "en")
    assert len(ctx["save"].calls) == RATE_LIMIT_PER_MINUTE
    assert ctx["analyser"].calls == RATE_LIMIT_PER_MINUTE


# Row 4: start, help, greetings and thanks get the welcome.
@pytest.mark.parametrize("text", ["/start", "/help", "hi", "Hello!", "thanks", "Thank you"])
async def test_welcome(ctx: dict[str, Any], text: str) -> None:
    await process_update(ctx, "tg", update(text))
    assert texts(ctx) == [build_notice("welcome", "en")]
    assert ctx["analyser"].calls == 0
    assert ctx["save"].calls == []


# Row 5: no text -> text only for now.
@pytest.mark.parametrize(
    "extra",
    [
        {"photo": [{"file_id": "p"}], "caption": "is this real?"},
        {"voice": {"file_id": "v"}},
        {"sticker": {"file_id": "s"}},
    ],
)
async def test_non_text_gets_text_only(ctx: dict[str, Any], extra: dict[str, Any]) -> None:
    await process_update(ctx, "tg", update(None, extra=extra))
    assert texts(ctx) == [build_notice("text_only", "en")]
    assert ctx["analyser"].calls == 0


async def test_ignored_update_kinds_get_no_reply(ctx: dict[str, Any]) -> None:
    await process_update(ctx, "tg", {"update_id": 9, "edited_message": update()["message"]})
    assert ctx["bot"].sent == []


async def test_missing_user_id_secret_refuses_to_run(ctx: dict[str, Any]) -> None:
    ctx["settings"] = Settings(user_id_secret="")
    with pytest.raises(ValueError):
        await process_update(ctx, "tg", update())
    assert ctx["bot"].sent == []


# --- US2: honest basic check when the AI is unavailable (T035) ---

BASIC = "Basic check (AI unavailable)"


@pytest.mark.parametrize("analyser", [FakeAnalyser(fail=True), FakeAnalyser(gemini(), delay=5)])
async def test_ai_failure_or_timeout_gives_one_labelled_reply(
    ctx: dict[str, Any], analyser: FakeAnalyser
) -> None:
    ctx["analyser"] = analyser
    ctx["settings"] = Settings(user_id_secret="test-secret", gemini_timeout_s=0.05)
    await process_update(ctx, "tg", update(uid=31))
    assert len(ctx["bot"].sent) == 1
    assert texts(ctx)[0].startswith("⚠️ " + BASIC)
    saved = ctx["save"].calls[0][1]
    assert saved.verdict.source == "rules_only"
    assert saved.model_version is None
    assert saved.verdict.risk == "High"  # the meeting-code rule still fires


async def test_ai_failure_with_no_signal_is_marked_for_review(ctx: dict[str, Any]) -> None:
    ctx["analyser"] = FakeAnalyser(fail=True)
    await process_update(ctx, "tg", update("Is this message from my bank real?", uid=32))
    saved = ctx["save"].calls[0][1]
    assert saved.verdict.uncertain  # stored as analyses.needs_review
    assert "not sure" in texts(ctx)[0]


# --- US3: "I already did it" in the same message (T040; spec US3 acceptance 1-3) ---


async def test_acted_on_high_risk_is_critical_with_bank_first(ctx: dict[str, Any]) -> None:
    text = f"I already sent the code. The message was: {MEETING}"
    ctx["analyser"] = FakeAnalyser(
        gemini(
            transcript=text,
            scam_type="OTP",
            risk="High",
            user_acted=True,
            requested_action="share_code",
        )
    )
    await process_update(ctx, "tg", update(text, uid=41))
    reply = texts(ctx)[0]
    saved = ctx["save"].calls[0][1].verdict
    assert saved.risk == "Critical"
    bank = reply.index("call your bank")
    assert bank < reply.index("Sri Lanka CERT")
    assert bank < reply.index("CID")


async def test_paid_on_medium_risk_puts_bank_first_without_critical(ctx: dict[str, Any]) -> None:
    text = "I paid the seller on Facebook but now he is not answering"
    ctx["analyser"] = FakeAnalyser(
        gemini(
            transcript=text,
            scam_type="SHOP",
            risk="Medium",
            user_acted=True,
            requested_action="pay",
        )
    )
    await process_update(ctx, "tg", update(text, uid=42))
    saved = ctx["save"].calls[0][1].verdict
    assert saved.risk == "Medium"
    assert saved.bank_first
    assert "call your bank" in texts(ctx)[0]


async def test_acted_on_low_risk_shows_no_emergency_steps(ctx: dict[str, Any]) -> None:
    text = "I replied to my cousin's birthday message, is that ok?"
    ctx["analyser"] = FakeAnalyser(gemini(transcript=text, scam_type="OK", user_acted=True))
    await process_update(ctx, "tg", update(text, uid=43))
    reply = texts(ctx)[0]
    assert "call your bank" not in reply
    assert "Sri Lanka CERT" not in reply
