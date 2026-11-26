"""Telegram update parsing and sending (contracts/telegram-bot.md)."""

from typing import Any

from app.channels.telegram import InboundMessage, parse_update, send_reply, send_typing
from tests.fakes import FakeTelegramBot


def update(message: dict[str, Any] | None = None, *, kind: str = "message", uid: int = 7) -> dict:
    msg = {"message_id": 42, "date": 0, "chat": {"id": 1001, "type": "private"}}
    msg.update(message or {})
    return {"update_id": uid, kind: msg}


def test_private_text() -> None:
    m = parse_update(update({"text": "Share the code"}))
    assert m == InboundMessage(
        update_id=7,
        chat_id=1001,
        chat_type="private",
        message_id=42,
        text="Share the code",
        has_media=False,
    )


def test_forwarded_text_is_just_text() -> None:
    m = parse_update(update({"text": "You won!", "forward_origin": {"type": "hidden_user"}}))
    assert m is not None and m.text == "You won!" and not m.has_media


def test_photo_with_caption_counts_as_media() -> None:
    m = parse_update(update({"photo": [{"file_id": "x"}], "caption": "is this real?"}))
    assert m is not None and m.text is None and m.has_media


def test_voice_and_sticker_are_media() -> None:
    for extra in ({"voice": {"file_id": "v"}}, {"sticker": {"file_id": "s"}}):
        m = parse_update(update(extra))
        assert m is not None and m.has_media and m.text is None


def test_group_text_keeps_chat_type() -> None:
    m = parse_update(update({"text": "hi", "chat": {"id": -5, "type": "supergroup"}}))
    assert m is not None and m.chat_type == "supergroup"


def test_ignored_update_kinds() -> None:
    assert parse_update(update({"text": "edit"}, kind="edited_message")) is None
    assert parse_update(update({"text": "post"}, kind="channel_post")) is None
    assert parse_update({"update_id": 9}) is None


async def test_send_reply_is_plain_text_replying_to_the_user() -> None:
    bot = FakeTelegramBot()
    m = parse_update(update({"text": "x"}))
    assert m is not None
    await send_reply(bot, m, "hello")
    sent = bot.sent[0]
    assert sent.chat_id == 1001 and sent.text == "hello"
    assert "parse_mode" not in sent.kwargs
    assert sent.kwargs["reply_parameters"].message_id == 42
    assert sent.kwargs["link_preview_options"].is_disabled


async def test_send_typing() -> None:
    bot = FakeTelegramBot()
    m = parse_update(update({"text": "x"}))
    assert m is not None
    await send_typing(bot, m)
    assert bot.actions == [(1001, "typing")]


# --- polling runner (research R4) ---

from dataclasses import dataclass  # noqa: E402

from app.channels.telegram_poll import poll_once  # noqa: E402
from tests.fakes import FakeQueue  # noqa: E402


@dataclass
class _Update:
    update_id: int

    def to_dict(self) -> dict:
        return {"update_id": self.update_id, "message": {"text": "x"}}


class _PollingBot:
    def __init__(self, batches: list[list[_Update]]) -> None:
        self.batches = batches
        self.calls: list[dict] = []

    async def get_updates(self, **kwargs):
        self.calls.append(kwargs)
        return self.batches.pop(0)


async def test_poll_once_enqueues_with_job_ids_and_advances_offset() -> None:
    bot = _PollingBot([[_Update(5), _Update(6)], []])
    queue = FakeQueue()
    offset = await poll_once(bot, queue, None)
    assert offset == 7
    assert [kw["_job_id"] for _, _, kw in queue.jobs] == ["tg-5", "tg-6"]
    assert bot.calls[0]["allowed_updates"] == ["message"]
    assert await poll_once(bot, queue, offset) == 7  # empty batch keeps the offset
