"""Data shapes for the analysis pipeline.

`GeminiAnalysis` is exactly what Gemini may return (sent as `responseSchema`).
`Verdict` is what our own code produces after the guard step. Only code can set
Critical, the source, and the reference number; the model never can.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScamType(StrEnum):
    OTP = "OTP"  # OTP / account takeover
    IMP = "IMP"  # Authority impersonation
    BNK = "BNK"  # Bank phishing link
    APK = "APK"  # Malicious app / file
    JOB = "JOB"  # Job / task scam
    INV = "INV"  # Investment / crypto / pyramid
    LOT = "LOT"  # Lottery / prize / gift
    LOAN = "LOAN"  # Instant-loan app
    ROM = "ROM"  # Romance / sextortion
    SHOP = "SHOP"  # Online shopping / marketplace
    FAM = "FAM"  # Friend-in-need
    INS = "INS"  # Insurance scam (spec 007)
    OK = "OK"  # Not a scam / genuine


class ModelRisk(StrEnum):
    """Risk levels the model is allowed to output. There is deliberately no Critical."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Risk(StrEnum):
    """Final risk level, set by code."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"

    @property
    def rank(self) -> int:
        return _RISK_RANK[self]

    @classmethod
    def from_model(cls, risk: ModelRisk) -> Risk:
        return cls(risk.value)


_RISK_RANK = {Risk.LOW: 0, Risk.MEDIUM: 1, Risk.HIGH: 2, Risk.CRITICAL: 3}


class Language(StrEnum):
    SI = "si"
    TA = "ta"
    EN = "en"
    SI_LATN = "si-Latn"  # Singlish
    TA_LATN = "ta-Latn"  # Tanglish


class IndicatorKind(StrEnum):
    URL = "url"
    PHONE = "phone"
    ACCOUNT = "account"
    AMOUNT = "amount"
    APP = "app"


class RequestedAction(StrEnum):
    SHARE_CODE = "share_code"
    CLICK_LINK = "click_link"
    INSTALL_APP = "install_app"
    PAY = "pay"
    NONE = "none"


class Indicator(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: IndicatorKind
    value: str


class RedFlag(BaseModel):
    model_config = ConfigDict(frozen=True)

    flag: str
    evidence: str = Field(description="Exact quote from the message that shows this red flag")


class GeminiAnalysis(BaseModel):
    """The one multimodal Gemini call's output. Enforced with `responseSchema`."""

    transcript: str = Field(description="What was read or heard, shown back as 'I heard: ...'")
    language: Language
    is_received_message: bool = Field(
        description=(
            "True if the user is sharing or describing a message, call or offer they received; "
            "false if they are chatting with the bot or asking it something unrelated"
        )
    )
    indicators: list[Indicator]
    requested_action: RequestedAction
    scam_type: ScamType
    red_flags: list[RedFlag]
    risk: ModelRisk
    user_acted: bool
    summary_en: str


ReplyLanguage = Literal["si", "ta", "en"]


class VerdictFlag(RedFlag):
    """A red flag in the final verdict, with where it came from.

    Rule and enrichment flags carry a template `key` so the reply can show them in the user's
    language (`flag.<key>` in app/data/templates). Model flags have no key: Gemini writes them in
    the message's language. `flag` always holds readable text (English for rule/enrichment flags)
    for storage and the officer dashboard.
    """

    origin: Literal["model", "rule", "enrichment"]
    key: str | None = None
    params: dict[str, str] = Field(
        default_factory=dict
    )  # values for {placeholders} in the template


class VerdictSource(StrEnum):
    GEMINI = "gemini"
    RULES_ONLY = "rules_only"


class Verdict(BaseModel):
    """Final, code-checked result. This is what replies, cases and the dashboard use."""

    risk: Risk
    scam_type: ScamType | None = Field(
        description="None when unknown (e.g. Gemini unavailable and no rule matched)"
    )
    red_flags: list[VerdictFlag]
    indicators: list[Indicator]
    requested_action: RequestedAction
    user_acted: bool
    language: Language | None
    transcript: str
    summary_en: str | None
    source: VerdictSource
    uncertain: bool = Field(
        description=(
            "Rules and Gemini disagree, or there is no signal at all: "
            "say 'not sure' and flag for officer review"
        )
    )
    bank_first: bool = Field(description="Money or credentials involved: the bank call comes first")
    off_topic: bool = Field(
        default=False,
        description="Model says this is chat with the bot and no rule or indicator fired",
    )
    reply_language: ReplyLanguage = Field(
        default="en", description="Language the reply is written in (research R6)"
    )
    overrides: list[str] = Field(
        default_factory=list, description="Audit trail of every change the guard made"
    )
