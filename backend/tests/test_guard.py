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


def guard(
    text: str,
    model=None,
    enrichment: Enrichment | None = None,
    prior: bool = False,
    device_flagged: bool = False,
):
    return apply_guard(
        model,
        source_text=text,
        facts=extract(text),
        rule_hits=run_rules(text),
        enrichment=enrichment or Enrichment(),
        prior_user_acted=prior,
        device_flagged=device_flagged,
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
    assert any("dropped a red flag" in o for o in v.overrides)
    assert not any("45,000" in o for o in v.overrides)  # audit trail never copies model text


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


# --- spec 001: off-topic and reply language (data-model.md Verdict.off_topic, reply_language) ---

WEATHER = "What's the weather tomorrow in Colombo?"


def test_off_topic_when_model_says_not_a_received_message_and_nothing_else_fires() -> None:
    v = guard(WEATHER, gemini(transcript=WEATHER, is_received_message=False))
    assert v.off_topic


def test_never_off_topic_when_a_rule_fires() -> None:
    v = guard(MEETING, gemini(transcript=MEETING, is_received_message=False))
    assert not v.off_topic


def test_never_off_topic_when_an_indicator_is_present() -> None:
    text = "is this real? http://boc-lk-verify.top"
    v = guard(text, gemini(transcript=text, is_received_message=False))
    assert not v.off_topic


def test_rules_only_check_is_never_off_topic() -> None:
    assert not guard(WEATHER, model=None).off_topic


def test_received_message_is_not_off_topic() -> None:
    assert not guard(WEATHER, gemini(transcript=WEATHER, is_received_message=True)).off_topic


def test_reply_language_follows_script() -> None:
    sinhala = "ඔබගේ ගිණුම අත්හිටුවා ඇත. වහාම සබැඳිය ඔබන්න."
    assert guard(sinhala, model=None).reply_language == "si"
    assert guard(sinhala, gemini(transcript=sinhala, language="en")).reply_language == "si"


def test_reply_language_for_singlish_comes_from_model() -> None:
    text = "machan oyata awa code eka mata ewanna"
    assert guard(text, gemini(transcript=text, language="si-Latn")).reply_language == "si"
    assert guard(text, model=None).reply_language == "en"


# Spec 006 (research R6): the phone's classifier flag counts as a rule that raises, never lowers.
DINNER = "See you at 7 for dinner, bring the cake"


def test_phone_flag_raises_a_low_model_verdict_to_medium_uncertain() -> None:
    v = guard(DINNER, gemini(transcript=DINNER, risk="Low"), device_flagged=True)
    assert v.risk == Risk.MEDIUM
    assert v.uncertain
    assert "phone classifier flagged: Low -> Medium, uncertain" in v.overrides


def test_phone_flag_raises_a_low_rules_only_verdict() -> None:
    v = guard(DINNER, model=None, device_flagged=True)
    assert v.risk == Risk.MEDIUM
    assert v.uncertain
    assert v.source == VerdictSource.RULES_ONLY


def test_phone_flag_keeps_high_and_changes_nothing_else() -> None:
    model = gemini(transcript=PHISH, scam_type="BNK", risk="High")
    flagged, plain = guard(PHISH, model, device_flagged=True), guard(PHISH, model)
    assert flagged.risk == plain.risk == Risk.HIGH
    assert flagged.uncertain == plain.uncertain
    assert flagged.overrides == plain.overrides


def test_without_the_phone_flag_low_stays_low() -> None:
    v = guard(DINNER, gemini(transcript=DINNER, risk="Low"))
    assert v.risk == Risk.LOW
    assert not v.uncertain


def test_a_phone_flagged_message_is_never_off_topic() -> None:
    model = gemini(transcript=DINNER, is_received_message=False)
    assert guard(DINNER, model).off_topic
    assert not guard(DINNER, model, device_flagged=True).off_topic
