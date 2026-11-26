"""Telegram adapter: turn an update into an InboundMessage, and send replies.

Only `message` updates are handled (contracts/telegram-bot.md). Replies are plain text (no
parse mode, so message content cannot inject formatting) with link previews off, so Telegram
never renders a preview of a scam link quoted in a warning sign.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from telegram import LinkPreviewOptions, ReplyParameters
from telegram.constants import ChatAction


@dataclass(frozen=True)
class InboundMessage:
    update_id: int
    chat_id: int
    chat_type: str  # private | group | supergroup | channel
    message_id: int
    text: str | None  # None for photos, voice notes, stickers, files (captions are ignored)
    has_media: bool


class BotLike(Protocol):
    async def send_message(self, chat_id: int, text: str, **kwargs: Any) -> Any: ...
    async def send_chat_action(self, chat_id: int, action: str, **kwargs: Any) -> Any: ...


def parse_update(update: dict[str, Any]) -> InboundMessage | None:
    message = update.get("message")
    if not isinstance(message, dict):
        return None  # edited messages, channel posts, callbacks, ...
    chat = message.get("chat") or {}
    text = message.get("text")
    if not isinstance(text, str) or not text.strip():
        text = None
    return InboundMessage(
        update_id=int(update["update_id"]),
        chat_id=int(chat["id"]),
        chat_type=str(chat.get("type", "private")),
        message_id=int(message["message_id"]),
        text=text,
        has_media=text is None,
    )


async def send_reply(bot: BotLike, msg: InboundMessage, text: str) -> None:
    await bot.send_message(
        chat_id=msg.chat_id,
        text=text,
        reply_parameters=ReplyParameters(
            message_id=msg.message_id, allow_sending_without_reply=True
        ),
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


async def send_typing(bot: BotLike, msg: InboundMessage) -> None:
    await bot.send_chat_action(chat_id=msg.chat_id, action=ChatAction.TYPING)
