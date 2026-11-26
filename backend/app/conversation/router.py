"""Gemini Flash intent router.

STUB: the contract is fixed; the Gemini call is not built yet.

Every chat message that is not a command goes here and gets exactly one label.
Open questions for /speckit-clarify before building this:
- Should forwarded messages and media skip the router (saving one Gemini call)?
- Who sets user_acted when one message both forwards a scam and says "I already paid":
  this router, or the analysis call?
- There is no label for "no" (declining a report); see Event.CONSENT_NO in states.py.
"""

from __future__ import annotations

from enum import StrEnum

from app.conversation.states import State


class Intent(StrEnum):
    CHECK_MESSAGE = "check_message"
    I_ACTED = "i_acted"
    WANTS_REPORT = "wants_report"
    APPROVE = "approve"
    EDIT = "edit"
    STATUS = "status"
    OFF_TOPIC = "off_topic"


async def route_intent(text: str, state: State) -> Intent:
    """Return one intent label for this message. Must fail soft to CHECK_MESSAGE."""
    raise NotImplementedError("intent router not built yet")
