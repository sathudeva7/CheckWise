import re

import pytest

from app.data import load_directory
from app.pipeline.enrich import Enrichment
from app.pipeline.extract import extract
from app.pipeline.guard import apply_guard
from app.pipeline.respond import build_reply
from app.pipeline.rules import run_rules
from app.schemas import Verdict
from tests.factories import gemini

DIRECTORY = load_directory(require_verified=False)
UNIVERSAL = "no bank, police officer or CBSL will ever ask for your OTP, PIN or CVV"
MEETING = "Hi, please send me the 6-digit code to join the Zoom meeting."
_PHONE_LIKE = re.compile(r"\+?\d[\d\s-]{1,}\d")


def verdict(text: str, model=None, prior: bool = False) -> Verdict:
    return apply_guard(
        model,
        source_text=text,
        facts=extract(text),
        rule_hits=run_rules(text),
        enrichment=Enrichment(),
        prior_user_acted=prior,
    )


CASES = {
    "low": verdict("See you at 7", gemini(transcript="See you at 7")),
    "medium": verdict("Urgent: reply", gemini(transcript="Urgent: reply", risk="Medium")),
    "high": verdict(MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High")),
    "critical": verdict(
        MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High"), prior=True
    ),
    "rules_only": verdict(MEETING),
    "rules_only_nothing": verdict("Is this real?"),
}


@pytest.mark.parametrize("name", CASES)
def test_every_reply_ends_with_universal_rule(name: str) -> None:
    reply = build_reply(CASES[name], directory=DIRECTORY)
    assert reply.rstrip().endswith(UNIVERSAL + ".")


@pytest.mark.parametrize("name", CASES)
def test_never_claims_100_percent_safe(name: str) -> None:
    assert "100% safe" not in build_reply(CASES[name], directory=DIRECTORY).lower()


@pytest.mark.parametrize("name", CASES)
def test_phone_numbers_only_from_directory(name: str) -> None:
    allowed = {re.sub(r"\D", "", p) for c in DIRECTORY for p in c.phones}
    reply = build_reply(CASES[name], directory=DIRECTORY)
    for number in _PHONE_LIKE.findall(reply):
        assert re.sub(r"\D", "", number) in allowed, f"number not from directory: {number}"


def test_rules_only_reply_is_labelled() -> None:
    for name in ("rules_only", "rules_only_nothing"):
        assert "Basic check (AI unavailable)" in build_reply(CASES[name], directory=DIRECTORY)
    assert "Basic check" not in build_reply(CASES["high"], directory=DIRECTORY)


def test_critical_reply_puts_bank_before_other_contacts() -> None:
    reply = build_reply(CASES["critical"], directory=DIRECTORY)
    bank = reply.index("call your bank")
    assert bank < reply.index("Sri Lanka CERT")
    assert bank < reply.index("CID")
    assert "CBSL Financial Consumer" not in reply  # escalation only, not an emergency step


def test_uncertain_reply_says_not_sure() -> None:
    assert "not sure" in build_reply(CASES["rules_only_nothing"], directory=DIRECTORY)


def test_media_echoes_transcript() -> None:
    reply = build_reply(CASES["high"], directory=DIRECTORY, is_media=True)
    assert reply.count("I heard:") == 1
