from app.pipeline.check import check_text
from app.schemas import Risk, VerdictSource
from tests.factories import gemini
from tests.fakes import FakeAnalyser

MEETING = "Send me the 6-digit code to join the Zoom meeting. My OTP 482913"


async def test_gemini_only_ever_sees_redacted_text() -> None:
    fake = FakeAnalyser(gemini(scam_type="OTP", risk="High"))
    await check_text(MEETING, analyser=fake, timeout_s=1)
    assert fake.seen is not None and fake.seen.text is not None
    assert "482913" not in fake.seen.text


async def test_gemini_result_used_when_it_works() -> None:
    fake = FakeAnalyser(gemini(transcript=MEETING, scam_type="OTP", risk="High"))
    result = await check_text(MEETING, analyser=fake, timeout_s=1)
    assert result.verdict.source == VerdictSource.GEMINI


async def test_timeout_falls_back_to_rules_only() -> None:
    fake = FakeAnalyser(gemini(), delay=0.5)
    result = await check_text(MEETING, analyser=fake, timeout_s=0.05)
    assert result.verdict.source == VerdictSource.RULES_ONLY
    assert result.verdict.risk == Risk.HIGH


async def test_error_falls_back_to_rules_only() -> None:
    result = await check_text(MEETING, analyser=FakeAnalyser(fail=True), timeout_s=1)
    assert result.verdict.source == VerdictSource.RULES_ONLY


async def test_no_analyser_configured() -> None:
    result = await check_text(MEETING, analyser=None, timeout_s=1)
    assert result.verdict.source == VerdictSource.RULES_ONLY


async def test_versions_recorded_only_when_gemini_answered() -> None:
    fake = FakeAnalyser(gemini(transcript=MEETING, scam_type="OTP", risk="High"))
    fake.model_name = "flash-x"  # type: ignore[attr-defined]
    fake.prompt_version = "abc123"  # type: ignore[attr-defined]
    ok = await check_text(MEETING, analyser=fake, timeout_s=1)
    assert (ok.model_version, ok.prompt_version) == ("flash-x", "abc123")
    failed = await check_text(MEETING, analyser=FakeAnalyser(fail=True), timeout_s=1)
    assert (failed.model_version, failed.prompt_version) == (None, None)


async def test_late_answer_is_cancelled_and_never_used() -> None:
    """Spec FR-008: one reply; an AI answer after the limit is discarded."""
    slow = FakeAnalyser(gemini(transcript=MEETING, scam_type="OK", risk="Low"), delay=1)
    result = await check_text(MEETING, analyser=slow, timeout_s=0.05)
    assert slow.cancelled
    assert result.verdict.source == VerdictSource.RULES_ONLY
    assert result.verdict.scam_type != "OK"


# --- spec 002: the app's chosen language (research R3) ---

ENGLISH_SCAM = "Please send me the 6-digit code to join the Zoom meeting"


async def test_reply_language_override_on_gemini_path() -> None:
    fake = FakeAnalyser(gemini(transcript=ENGLISH_SCAM, scam_type="OTP", risk="High"))
    result = await check_text(ENGLISH_SCAM, analyser=fake, timeout_s=1, reply_language="si")
    assert fake.seen is not None and fake.seen.flag_language == "si"
    assert result.verdict.reply_language == "si"


async def test_reply_language_override_on_rules_only_path() -> None:
    result = await check_text(ENGLISH_SCAM, analyser=None, timeout_s=1, reply_language="ta")
    assert result.verdict.source == VerdictSource.RULES_ONLY
    assert result.verdict.reply_language == "ta"


async def test_without_override_spec_001_language_rule_holds() -> None:
    fake = FakeAnalyser(gemini(transcript=ENGLISH_SCAM, scam_type="OTP", risk="High"))
    result = await check_text(ENGLISH_SCAM, analyser=fake, timeout_s=1)
    assert fake.seen is not None and fake.seen.flag_language is None
    assert result.verdict.reply_language == "en"
