"""The conversation state machine (docs/project-document.md, "Conversation agent").

Each chat has a session in PostgreSQL holding its state, so a later message can change
the verdict (e.g. "I already sent the code" after a High verdict -> Critical).

Transitions are data: TRANSITIONS below is the single source of truth, and
tests/test_states.py checks every allowed and forbidden move. Rows marked ASSUMPTION
are not in the project document; confirm them with /speckit-clarify.
"""

from __future__ import annotations

from enum import StrEnum


class State(StrEnum):
    IDLE = "IDLE"
    VERDICT_GIVEN = "VERDICT_GIVEN"
    EMERGENCY = "EMERGENCY"
    CONSENT = "CONSENT"
    DRAFTING = "DRAFTING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    FILED = "FILED"


class Event(StrEnum):
    MESSAGE_ANALYSED = "message_analysed"  # a new forwarded message was checked
    USER_ACTED = "user_acted"  # intent i_acted
    WANTS_REPORT = "wants_report"  # intent wants_report
    REPORT_OFFERED = "report_offered"  # bot asked "shall I file a report?" after emergency steps
    CONSENT_YES = "consent_yes"
    CONSENT_NO = "consent_no"
    DRAFT_READY = "draft_ready"  # filing agent finished the draft
    APPROVE = "approve"
    EDIT = "edit"
    FILED = "filed"  # referrals created, reference number sent
    RESET = "reset"  # NEW command


class InvalidTransition(Exception):
    def __init__(self, state: State, event: Event) -> None:
        super().__init__(f"no transition from {state} on {event}")
        self.state = state
        self.event = event


_ALL = tuple(State)

TRANSITIONS: dict[tuple[State, Event], State] = {
    # A newly forwarded message always starts a new analysis, from any state,
    # and is never merged into an open case.
    **{(s, Event.MESSAGE_ANALYSED): State.VERDICT_GIVEN for s in _ALL},
    # NEW resets from anywhere.
    **{(s, Event.RESET): State.IDLE for s in _ALL},
    (State.VERDICT_GIVEN, Event.USER_ACTED): State.EMERGENCY,
    (State.VERDICT_GIVEN, Event.WANTS_REPORT): State.CONSENT,
    (State.EMERGENCY, Event.REPORT_OFFERED): State.CONSENT,
    (State.CONSENT, Event.CONSENT_YES): State.DRAFTING,
    (State.DRAFTING, Event.DRAFT_READY): State.AWAITING_APPROVAL,
    (State.AWAITING_APPROVAL, Event.APPROVE): State.FILED,
    (State.AWAITING_APPROVAL, Event.EDIT): State.DRAFTING,
    # ASSUMPTION: declining a report returns to the last verdict.
    (State.CONSENT, Event.CONSENT_NO): State.VERDICT_GIVEN,
    # ASSUMPTION: "I already paid" with no earlier message still gets the bank-first steps.
    (State.IDLE, Event.USER_ACTED): State.EMERGENCY,
    # ASSUMPTION: acting after a report was filed reopens the emergency steps.
    (State.FILED, Event.USER_ACTED): State.EMERGENCY,
}


def next_state(state: State, event: Event) -> State:
    try:
        return TRANSITIONS[(state, event)]
    except KeyError:
        raise InvalidTransition(state, event) from None
