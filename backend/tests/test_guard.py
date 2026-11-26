"""The safety rules from docs/project-document.md, "Check and override in code"."""

import pytest
from pydantic import ValidationError

from app.pipeline.enrich import Enrichment
from app.pipeline.extract import extract
from app.pipeline.guard import apply_guard
from app.pipeline.rules import run_rules
from app.schemas import IndicatorKind, Risk, ScamType, VerdictSource
from tests.factories import gemini

PHISH = "Dear customer, your BOC account is suspended. Verify at http://boc-lk-verify.top today."
MEETING = "Hi, please send me the 6-digit code to join the Zoom meeting."


def guard(text: str, model=None, enrichment: Enrichment | None = None, prior: bool = False):
    return apply_guard(
        model,
        source_text=text,
        facts=extract(text),
        rule_hits=run_rules(text),
        enrichment=enrichment or Enrichment(),
        prior_user_acted=prior,
    )


def test_model_cannot_output_critical() -> None:
    with pytest.raises(ValidationError):
        gemini(risk="Critical")


def test_model_cannot_output_unknown_scam_type() -> None:
    with pytest.raises(ValidationError):
        gemini(scam_type="PHISHING")


def test_red_flag_without_matching_evidence_is_dropped() -> None:
    model = gemini(
        transcript=PHISH,
        scam_type="BNK",
        risk="High",
        red_flags=[
            {"flag": "Threatens suspension", "evidence": "your BOC account is suspended"},
            {"flag": "Invented", "evidence": "pay Rs 45,000 now"},
        ],
    )
    v = guard(PHISH, model)
    flags = [f.flag for f in v.red_flags]
    assert "Threatens suspension" in flags
    assert "Invented" not in flags
    assert any("dropped red flag" in o for o in v.overrides)


def test_invented_indicator_is_dropped() -> None:
    """The Samarthan failure: an amount the user never gave must not appear."""
    model = gemini(
        transcript=PHISH,
        scam_type="BNK",
        risk="High",
        indicators=[
            {"kind": "amount", "value": "LKR 45000"},
            {"kind": "url", "value": "http://boc-lk-verify.top"},
        ],
    )
    v = guard(PHISH, model)
    assert ("amount", "LKR 45000") not in [(i.kind, i.value) for i in v.indicators]
    assert "http://boc-lk-verify.top" in [i.value for i in v.indicators]


def test_rules_raise_risk() -> None:
    model = gemini(transcript=MEETING, scam_type="FAM", risk="Low")
    v = guard(MEETING, model)
    assert v.risk == Risk.HIGH
    assert v.uncertain  # rules and Gemini disagree -> officer review


def test_rules_never_lower_risk() -> None:
    text = "Hello, how are you?"
    model = gemini(transcript=text, scam_type="ROM", risk="High")
    assert guard(text, model).risk == Risk.HIGH


def test_rules_override_ok_type_when_high() -> None:
    model = gemini(transcript=MEETING, scam_type="OK", risk="Low")
    assert guard(MEETING, model).scam_type == ScamType.OTP


def test_critical_only_when_high_and_user_acted() -> None:
    acted = gemini(transcript=MEETING, scam_type="OTP", risk="High", user_acted=True)
    assert guard(MEETING, acted).risk == Risk.CRITICAL

    medium_acted = gemini(transcript="Is this ok?", scam_type="OK", risk="Medium", user_acted=True)
    assert guard("Is this ok?", medium_acted).risk == Risk.MEDIUM


def test_follow_up_message_turns_high_into_critical() -> None:
    model = gemini(transcript=MEETING, scam_type="OTP", risk="High")
    assert guard(MEETING, model, prior=True).risk == Risk.CRITICAL


def test_bank_first_when_money_or_credentials_involved() -> None:
    v = guard(MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High", user_acted=True))
    assert v.bank_first
    paid = gemini(
        transcript="I paid",
        scam_type="SHOP",
        risk="Medium",
        requested_action="pay",
        user_acted=True,
    )
    assert guard("I paid", paid).bank_first
    assert not guard(MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High")).bank_first


def test_rules_only_fallback_is_labelled_and_honest() -> None:
    v = guard(MEETING, model=None)
    assert v.source == VerdictSource.RULES_ONLY
    assert v.risk == Risk.HIGH
    assert v.summary_en is None
    assert v.language is None


def test_rules_only_with_no_signal_is_uncertain_not_safe() -> None:
    v = guard("Please check this message", model=None)
    assert v.risk == Risk.LOW
    assert v.uncertain
    assert v.scam_type is None  # unknown, not "OK"


def test_lookalike_domain_raises_to_high_bank_phishing() -> None:
    model = gemini(transcript=PHISH, scam_type="OK", risk="Low")
    enrichment = Enrichment(lookalike_domains={"boc-lk-verify.top": "boc.lk"})
    v = guard(PHISH, model, enrichment)
    assert v.risk == Risk.HIGH
    assert v.scam_type == ScamType.BNK


def test_frequently_reported_indicator_is_high() -> None:
    enrichment = Enrichment(report_counts={"+94771234567": 5})
    v = guard("Call 077 123 4567", gemini(transcript="Call 077 123 4567"), enrichment)
    assert v.risk == Risk.HIGH


def test_regex_indicators_kept_even_if_model_misses_them() -> None:
    v = guard(PHISH, gemini(transcript=PHISH, scam_type="BNK", risk="High"))
    assert IndicatorKind.URL in [i.kind for i in v.indicators]
