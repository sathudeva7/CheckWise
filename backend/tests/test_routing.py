"""Routing a complaint to departments (spec 007 FR-004, SC-004; research R3).

Exhaustive: every scam type x every combination of the answers that change the routing.
"""

from __future__ import annotations

import itertools

import pytest

from app.complaints.data import load_departments
from app.complaints.routing import route
from app.schemas import ScamType

SCAM_TYPES = [t for t in ScamType if t is not ScamType.OK]
COMBOS = list(itertools.product([False, True], repeat=3))


def _expected(
    scam: ScamType, sent_money: bool, used_bank_card: bool, shared_code: bool
) -> list[str]:
    depts = load_departments()
    r = depts.routing[scam.value]
    out = list(r.always)
    if sent_money:
        out += r.money_lost
    if used_bank_card or shared_code:
        out += r.bank_used
    seen: list[str] = []
    for code in out:
        if code not in seen and code in depts.active_codes:
            seen.append(code)
    return seen


@pytest.mark.parametrize("scam", SCAM_TYPES)
@pytest.mark.parametrize(("sent_money", "used_bank_card", "shared_code"), COMBOS)
def test_every_type_and_answer_combination(
    scam: ScamType, sent_money: bool, used_bank_card: bool, shared_code: bool
) -> None:
    answers = {
        "sent_money": sent_money,
        "used_bank_card": used_bank_card,
        "shared_code": shared_code,
    }
    got = route(scam, answers)
    assert got == _expected(scam, sent_money, used_bank_card, shared_code)
    assert got, "a complaint always has at least one department"
    assert len(got) == len(set(got)), "no duplicates"


def test_examples_from_the_spec() -> None:
    # Nimal: bank phishing, entered his card, lost money.
    assert route(ScamType.BNK, {"opened_link": True, "shared_code": True, "sent_money": True}) == [
        "BANK",
        "CYBER",
        "POLICE",
    ]
    assert route(ScamType.INS, {}) == ["INS"]
    assert route(ScamType.IMP, {"sent_money": True, "used_bank_card": True}) == ["POLICE", "BANK"]


def test_same_inputs_same_departments() -> None:
    a = {"sent_money": True, "shared_code": False}
    assert route(ScamType.OTP, a) == route(ScamType.OTP, dict(a))


def test_answers_that_do_not_change_routing_are_ignored() -> None:
    assert route(ScamType.BNK, {"opened_link": True}) == route(ScamType.BNK, {})


def test_inactive_departments_are_never_routed() -> None:
    for scam in SCAM_TYPES:
        for combo in COMBOS:
            answers = dict(zip(["sent_money", "used_bank_card", "shared_code"], combo, strict=True))
            assert "TELCO" not in route(scam, answers)


def test_ok_has_no_routing() -> None:
    with pytest.raises(ValueError):
        route(ScamType.OK, {})
