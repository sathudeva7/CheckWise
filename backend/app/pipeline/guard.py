"""Step 5: check and override in code.

This is where the project's safety rules live. Each rule below is covered by a test in
tests/test_guard.py; do not change behaviour here without changing those tests and
getting a CODEOWNERS review.

1. Values outside the allowed lists never get here: pydantic rejects them when the
   Gemini output is parsed, and the pipeline falls back to a rules-only check.
2. A red flag whose evidence quote is not in the message is dropped.
3. An indicator the model reports that is not in the message is dropped (no invented values).
4. Rules, look-alike domains and frequently reported indicators can RAISE the risk,
   never lower it.
5. Critical is set here, and only here: risk High AND the user says they acted.
6. If Gemini is unavailable the verdict is rules-only, labelled as such, and anything
   short of High is marked uncertain.
"""

from __future__ import annotations

import re

from app.pipeline.enrich import Enrichment
from app.pipeline.extract import ExtractedFacts, extract
from app.pipeline.rules import RuleHit
from app.schemas import (
    GeminiAnalysis,
    Indicator,
    IndicatorKind,
    ModelRisk,
    RedFlag,
    RequestedAction,
    Risk,
    ScamType,
    Verdict,
    VerdictSource,
)

_WS = re.compile(r"\s+")
_QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


def _norm(s: str) -> str:
    return _WS.sub(" ", s.translate(_QUOTES)).strip().strip("\"'").casefold()


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def _in_message(indicator: Indicator, ground: str, regex_facts: ExtractedFacts) -> Indicator | None:
    """Return the indicator (normalised where possible) if it really appears in the message."""
    if indicator.kind == IndicatorKind.PHONE:
        found = extract(indicator.value).values(IndicatorKind.PHONE)
        if found and found[0] in regex_facts.values(IndicatorKind.PHONE):
            return Indicator(kind=IndicatorKind.PHONE, value=found[0])
        return None
    if indicator.kind in (IndicatorKind.ACCOUNT, IndicatorKind.AMOUNT):
        d = _digits(indicator.value)
        return indicator if d and d in _digits(ground) else None
    value = _norm(indicator.value)
    return indicator if value and value in _norm(ground) else None


def _dedupe_flags(flags: list[RedFlag]) -> list[RedFlag]:
    seen: set[str] = set()
    out: list[RedFlag] = []
    for f in flags:
        key = _norm(f.flag)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def _dedupe_indicators(items: list[Indicator]) -> list[Indicator]:
    seen: set[tuple[IndicatorKind, str]] = set()
    out: list[Indicator] = []
    for i in items:
        if (i.kind, i.value) not in seen:
            seen.add((i.kind, i.value))
            out.append(i)
    return out


def apply_guard(
    model: GeminiAnalysis | None,
    *,
    source_text: str | None,
    facts: ExtractedFacts,
    rule_hits: list[RuleHit],
    enrichment: Enrichment,
    prior_user_acted: bool = False,
) -> Verdict:
    """Combine the model's analysis (or None if Gemini failed) with the deterministic checks.

    `source_text` is the redacted message text for text input. For screenshots and voice
    notes it is None, and the model's transcript is the only ground truth available.
    """
    overrides: list[str] = []
    rule_flags = [h.red_flag for h in rule_hits]
    top_rule = max(rule_hits, key=lambda h: Risk.from_model(h.risk).rank, default=None)
    rule_risk = Risk.from_model(top_rule.risk) if top_rule else Risk.LOW
    rule_type = next(
        (
            h.scam_type
            for h in sorted(rule_hits, key=lambda h: -Risk.from_model(h.risk).rank)
            if h.scam_type is not None
        ),
        None,
    )

    if model is None:
        source = VerdictSource.RULES_ONLY
        transcript = source_text or ""
        risk = rule_risk
        scam_type: ScamType | None = rule_type
        red_flags = list(rule_flags)
        indicators = list(facts.indicators)
        requested_action = RequestedAction.NONE
        user_acted = prior_user_acted
        language = None
        summary_en = None
        uncertain = risk.rank < Risk.HIGH.rank
        overrides.append("gemini unavailable: rules-only verdict")
    else:
        source = VerdictSource.GEMINI
        transcript = model.transcript
        ground = source_text if source_text is not None else model.transcript
        ground_norm = _norm(ground)

        red_flags = []
        for flag in model.red_flags:
            if _norm(flag.evidence) and _norm(flag.evidence) in ground_norm:
                red_flags.append(flag)
            else:
                overrides.append(f"dropped red flag without matching evidence: {flag.flag!r}")
        red_flags.extend(rule_flags)

        indicators = list(facts.indicators)
        for ind in model.indicators:
            kept = _in_message(ind, ground, facts)
            if kept is None:
                overrides.append(
                    f"dropped indicator not found in message: {ind.kind}={ind.value!r}"
                )
            else:
                indicators.append(kept)

        risk = Risk.from_model(model.risk)
        scam_type = model.scam_type
        requested_action = model.requested_action
        user_acted = model.user_acted or prior_user_acted
        language = model.language
        summary_en = model.summary_en
        uncertain = rule_risk == Risk.HIGH and model.risk != ModelRisk.HIGH

        if rule_risk.rank > risk.rank:
            overrides.append(f"risk raised {risk} -> {rule_risk} by rule {top_rule.rule_id}")  # type: ignore[union-attr]
            risk = rule_risk
        if scam_type == ScamType.OK and rule_type is not None and rule_risk == Risk.HIGH:
            overrides.append(f"scam type OK -> {rule_type} by rules")
            scam_type = rule_type

    # Enrichment signals can only raise.
    raise_reasons: list[tuple[str, RedFlag, ScamType | None]] = []
    for domain, official in enrichment.lookalike_domains.items():
        raise_reasons.append(
            (
                f"look-alike domain {domain}",
                RedFlag(flag=f"The link imitates the official site {official}", evidence=domain),
                ScamType.BNK,
            )
        )
    for url in enrichment.unsafe_urls:
        raise_reasons.append(
            (
                f"unsafe url {url}",
                RedFlag(flag="The link is listed as dangerous by a safety service", evidence=url),
                None,
            )
        )
    for value in enrichment.frequently_reported():
        raise_reasons.append(
            (
                f"frequently reported indicator {value}",
                RedFlag(
                    flag="Other people have already reported this to Suraksha-Pay", evidence=value
                ),
                None,
            )
        )
    for reason, flag, implied_type in raise_reasons:
        red_flags.append(flag)
        if risk.rank < Risk.HIGH.rank:
            overrides.append(f"risk raised {risk} -> High by {reason}")
            risk = Risk.HIGH
        if implied_type is not None and scam_type in (None, ScamType.OK):
            overrides.append(f"scam type {scam_type} -> {implied_type} by {reason}")
            scam_type = implied_type
        if source == VerdictSource.RULES_ONLY:
            uncertain = False

    if risk == Risk.HIGH and user_acted:
        overrides.append("risk High and user acted: Critical")
        risk = Risk.CRITICAL

    bank_first = user_acted and (
        risk.rank >= Risk.HIGH.rank
        or requested_action in (RequestedAction.SHARE_CODE, RequestedAction.PAY)
    )

    return Verdict(
        risk=risk,
        scam_type=scam_type,
        red_flags=_dedupe_flags(red_flags),
        indicators=_dedupe_indicators(indicators),
        requested_action=requested_action,
        user_acted=user_acted,
        language=language,
        transcript=transcript,
        summary_en=summary_en,
        source=source,
        uncertain=uncertain,
        bank_first=bank_first,
        overrides=overrides,
    )
