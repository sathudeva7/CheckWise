import pytest

from app.conversation.states import TRANSITIONS, Event, InvalidTransition, State, next_state

# The happy paths from docs/project-document.md, "Conversation agent".
DOC_TABLE = [
    (State.IDLE, Event.MESSAGE_ANALYSED, State.VERDICT_GIVEN),
    (State.VERDICT_GIVEN, Event.USER_ACTED, State.EMERGENCY),
    (State.VERDICT_GIVEN, Event.WANTS_REPORT, State.CONSENT),
    (State.EMERGENCY, Event.REPORT_OFFERED, State.CONSENT),
    (State.CONSENT, Event.CONSENT_YES, State.DRAFTING),
    (State.DRAFTING, Event.DRAFT_READY, State.AWAITING_APPROVAL),
    (State.AWAITING_APPROVAL, Event.APPROVE, State.FILED),
    (State.AWAITING_APPROVAL, Event.EDIT, State.DRAFTING),
    (State.FILED, Event.MESSAGE_ANALYSED, State.VERDICT_GIVEN),
]


@pytest.mark.parametrize(("state", "event", "expected"), DOC_TABLE)
def test_documented_transitions(state: State, event: Event, expected: State) -> None:
    assert next_state(state, event) == expected


@pytest.mark.parametrize("state", list(State))
def test_new_message_always_starts_a_new_analysis(state: State) -> None:
    assert next_state(state, Event.MESSAGE_ANALYSED) == State.VERDICT_GIVEN


@pytest.mark.parametrize("state", list(State))
def test_reset_from_anywhere(state: State) -> None:
    assert next_state(state, Event.RESET) == State.IDLE


def test_nothing_is_filed_without_approval() -> None:
    """FILED is reachable only through APPROVE."""
    into_filed = {k for k, v in TRANSITIONS.items() if v == State.FILED}
    assert into_filed == {(State.AWAITING_APPROVAL, Event.APPROVE)}


def test_cannot_skip_consent() -> None:
    with pytest.raises(InvalidTransition):
        next_state(State.VERDICT_GIVEN, Event.CONSENT_YES)
    with pytest.raises(InvalidTransition):
        next_state(State.EMERGENCY, Event.APPROVE)
