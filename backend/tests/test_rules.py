from app.pipeline.rules import run_rules
from app.schemas import ModelRisk, ScamType


def ids(text: str) -> set[str]:
    return {h.rule_id for h in run_rules(text)}


def test_meeting_code_is_high_otp() -> None:
    hits = run_rules("Please share the 6-digit code you got to join the Zoom meeting")
    hit = next(h for h in hits if h.rule_id == "meeting_code")
    assert hit.risk == ModelRisk.HIGH
    assert hit.scam_type == ScamType.OTP


def test_authority_demand() -> None:
    assert "authority_demand" in ids("This is CID. Transfer the money to a safe account today")


def test_apk() -> None:
    assert "apk_file" in ids("Your CEB bill: ceb_bill.apk")


def test_genuine_bank_otp_does_not_trip_credential_rule() -> None:
    text = "Your OTP for the transaction is [OTP REDACTED]. Do not share this OTP with anyone."
    assert "credential_request" not in ids(text)


def test_evidence_is_a_quote_from_the_text() -> None:
    text = "URGENT: your account is suspended. Share your OTP with our officer."
    for hit in run_rules(text):
        assert hit.red_flag.evidence in text


def test_genuine_message_has_no_hits() -> None:
    assert ids("Hi amma, I'll be home by 7. Buy bread please.") == set()
