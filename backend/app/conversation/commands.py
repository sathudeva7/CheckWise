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
