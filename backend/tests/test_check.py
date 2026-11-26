import asyncio

from app.pipeline.analyse import AnalysisInput
from app.pipeline.check import check_text
from app.schemas import GeminiAnalysis, Risk, VerdictSource
from tests.factories import gemini

MEETING = "Send me the 6-digit code to join the Zoom meeting. My OTP 482913"


class FakeAnalyser:
    def __init__(self, result: GeminiAnalysis | None = None, delay: float = 0, fail: bool = False):
        self.result, self.delay, self.fail = result, delay, fail
        self.seen: AnalysisInput | None = None

    async def analyse(self, inp: AnalysisInput) -> GeminiAnalysis:
        self.seen = inp
        await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("boom")
        assert self.result is not None
        return self.result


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
