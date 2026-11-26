"""Regex-matched commands. These never go to the intent router."""

from __future__ import annotations

import re
from enum import StrEnum


class Command(StrEnum):
    MYDATA = "mydata"  # show what we store about you (PDPA access right)
    DELETE = "delete"  # delete your data (PDPA erasure right)
    NEW = "new"  # start over


_COMMANDS: tuple[tuple[re.Pattern[str], Command], ...] = (
    (re.compile(r"^\s*/mydata\s*$", re.IGNORECASE), Command.MYDATA),
    (re.compile(r"^\s*/delete\s*$", re.IGNORECASE), Command.DELETE),
    (re.compile(r"^\s*(?:/new|new)\s*$", re.IGNORECASE), Command.NEW),
)


def parse_command(text: str) -> Command | None:
    for pattern, command in _COMMANDS:
        if pattern.match(text):
            return command
    return None


# Messages that get the welcome instead of a check (contracts/telegram-bot.md row 4).
# English for now; the language team adds Sinhala and Tamil words (tasks T032, T033).
GREETINGS: frozenset[str] = frozenset(
    {
        "/start",
        "/help",
        "hi",
        "hii",
        "hello",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "thanks",
        "thank you",
        "thankyou",
        "thx",
        "ok thanks",
    }
)

_TRIM = " \t\n.!?,:;)(🙏😊👍"


def is_greeting(text: str) -> bool:
    normalised = " ".join(text.strip(_TRIM).casefold().split())
    return normalised in GREETINGS or normalised.split(" ")[0] in ("/start", "/help")
