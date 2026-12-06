"""Score the labelled test set. See eval/README.md.

uv run --project backend python eval/score.py [--gemini-off] [--min-recall 0.9] [--max-fpr 0.1]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings  # noqa: E402
from app.data import load_directory, load_templates  # noqa: E402
from app.pipeline.analyse import Analyser, GeminiAnalyser  # noqa: E402
from app.pipeline.check import check_text  # noqa: E402
from app.pipeline.device_filter import needs_check  # noqa: E402
from app.pipeline.respond import build_reply  # noqa: E402
from app.schemas import Risk, VerdictSource  # noqa: E402

CAUGHT = {Risk.HIGH, Risk.CRITICAL}
# Sample `lang` -> the language the reply must be in.
# Spec 001: Singlish and Tanglish get Sinhala and Tamil script.
REPLY_LANGUAGE = {"si": "si", "si-Latn": "si", "ta": "ta", "ta-Latn": "ta", "en": "en"}
_NUMBER = re.compile(r"\+?\d[\d\s-]{1,}\d")


@dataclass
class Row:
    id: str
    scam: bool
    expected_type: str
    risk: Risk
    scam_type: str | None
    source: VerdictSource
    reply: str
    latency_ms: int
    problems: list[str]
    expected_language: str
    reply_language: str


def load_samples() -> list[dict]:
    samples = []
    for path in sorted((ROOT / "eval" / "samples").glob("*.jsonl")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    samples.append(json.loads(line))
                except json.JSONDecodeError as e:
                    sys.exit(f"{path.name}:{n}: invalid JSON: {e}")
    ids = [s["id"] for s in samples]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate sample ids")
    return samples


def invented_numbers(reply: str, message: str, directory_digits: set[str]) -> list[str]:
    message_digits = re.sub(r"\D", "", message)
    out = []
    for n in _NUMBER.findall(reply):
        d = re.sub(r"\D", "", n)
        if d not in directory_digits and d not in message_digits:
            out.append(n)
    return out


async def run(gemini_off: bool) -> tuple[list[Row], int]:
    settings = get_settings()
    analyser: Analyser | None = None
    if not gemini_off and settings.gemini_api_key:
        analyser = GeminiAnalyser(settings)
    elif not gemini_off:
        print("GEMINI_API_KEY not set: running rules-only (same as --gemini-off)\n")

    directory = load_directory(require_verified=False)
    directory_digits = {re.sub(r"\D", "", p) for c in directory for p in c.phones}
    rows: list[Row] = []
    skipped = 0
    for s in load_samples():
        if len(s["turns"]) > 1:
            skipped += 1  # needs the conversation handler (intent router + session)
            continue
        text = s["turns"][0]
        started = time.perf_counter()
        result = await check_text(text, analyser=analyser, timeout_s=settings.gemini_timeout_s)
        latency = int((time.perf_counter() - started) * 1000)
        v = result.verdict
        reply = build_reply(v, directory=directory)
        problems: list[str] = []
        # The label is in the reply's own language (Sinhala and Tamil since spec 007's review).
        label = load_templates(v.reply_language)["basic_check_label"]
        if v.source == VerdictSource.RULES_ONLY and label not in reply:
            problems.append("rules-only reply is not labelled as a basic check")
        if bad := invented_numbers(reply, text, directory_digits):
            problems.append(f"numbers not from the message or directory: {bad}")
        # "Already acted" needs the model, so these expectations apply only to Gemini answers.
        expect = s["expect"]
        if v.source == VerdictSource.GEMINI:
            if "final_risk" in expect and v.risk != expect["final_risk"]:
                problems.append(f"final risk {v.risk}, expected {expect['final_risk']}")
            if "bank_first" in expect and v.bank_first != expect["bank_first"]:
                problems.append(f"bank_first {v.bank_first}, expected {expect['bank_first']}")
        rows.append(
            Row(
                id=s["id"],
                scam=s["expect"]["scam"],
                expected_type=s["expect"]["scam_type"],
                risk=v.risk,
                scam_type=v.scam_type.value if v.scam_type else None,
                source=v.source,
                reply=reply,
                latency_ms=latency,
                problems=problems,
                expected_language=REPLY_LANGUAGE[s["lang"]],
                reply_language=v.reply_language,
            )
        )
    return rows, skipped


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini-off", action="store_true", help="test the rules-only fallback")
    ap.add_argument("--min-recall", type=float, default=0.9)
    ap.add_argument("--max-fpr", type=float, default=0.1)
    ap.add_argument("--min-language", type=float, default=0.95, help="SC-004 reply-language rate")
    ap.add_argument("--min-filter-pass", type=float, default=0.98, help="spec 003 FR-003")
    ap.add_argument("--min-filter-keep", type=float, default=0.70, help="spec 003 FR-003 (warns)")
    ap.add_argument(
        "--require-gemini",
        action="store_true",
        help="fail unless Gemini actually answered (stops a silent rules-only pass in CI)",
    )
    args = ap.parse_args()

    rows, skipped = asyncio.run(run(args.gemini_off))
    scams = [r for r in rows if r.scam]
    genuine = [r for r in rows if not r.scam]
    caught = [r for r in scams if r.risk in CAUGHT]
    false_alarms = [r for r in genuine if r.risk in CAUGHT]
    recall = len(caught) / len(scams) if scams else 0.0
    fpr = len(false_alarms) / len(genuine) if genuine else 0.0
    problems = [(r.id, p) for r in rows for p in r.problems]
    gemini_used = any(r.source == VerdictSource.GEMINI for r in rows)

    per_class: dict[str, list[bool]] = defaultdict(list)
    for r in scams:
        per_class[r.expected_type].append(r.risk in CAUGHT)
    latencies = [r.latency_ms for r in rows]

    print(f"Samples scored: {len(rows)}  (skipped two-message: {skipped})")
    print(f"Mode: {'Gemini' if gemini_used else 'rules-only'}")
    print(f"Recall on scams:       {recall:.0%}  ({len(caught)}/{len(scams)})")
    print(f"False-alarm rate:      {fpr:.0%}  ({len(false_alarms)}/{len(genuine)})")
    lang_ok = [r for r in rows if r.reply_language == r.expected_language]
    lang_rate = len(lang_ok) / len(rows) if rows else 0.0
    print(f"Reply language right:  {lang_rate:.0%}  ({len(lang_ok)}/{len(rows)})")
    for t, hits in sorted(per_class.items()):
        print(f"  {t:<5} recall {sum(hits)}/{len(hits)}")
    if latencies:
        p95 = statistics.quantiles(latencies, n=20)[-1] if len(latencies) > 1 else latencies[0]
        print(f"Latency p50 / p95:     {statistics.median(latencies):.0f} / {p95:.0f} ms")
    for r in scams:
        if r.risk not in CAUGHT:
            print(f"  MISSED {r.id}: got {r.risk} {r.scam_type}")
    for r in false_alarms:
        print(f"  FALSE ALARM {r.id}: got {r.risk} {r.scam_type}")
    for sample_id, p in problems:
        print(f"  PROBLEM {sample_id}: {p}")

    # Spec 003: the on-device filter, on every sample's first message (no phone needed: the app
    # runs the same patterns, exported from device_filter.py).
    samples = load_samples()
    scam_texts = [s["turns"][0] for s in samples if s["expect"]["scam"]]
    genuine_texts = [s["turns"][0] for s in samples if not s["expect"]["scam"]]
    passed = [t for t in scam_texts if needs_check(t)]
    kept = [t for t in genuine_texts if not needs_check(t)]
    pass_rate = len(passed) / len(scam_texts) if scam_texts else 1.0
    keep_rate = len(kept) / len(genuine_texts) if genuine_texts else 1.0
    print(f"Filter passes on scams: {pass_rate:.0%}  ({len(passed)}/{len(scam_texts)})")
    print(f"Filter keeps genuine:   {keep_rate:.0%}  ({len(kept)}/{len(genuine_texts)})")
    for s in samples:
        if s["expect"]["scam"] and not needs_check(s["turns"][0]):
            print(f"  FILTER MISSED {s['id']}")

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(
        json.dumps(
            {"recall": recall, "fpr": fpr, "rows": [r.__dict__ for r in rows]},
            default=str,
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"\nWrote {out.relative_to(ROOT)}")

    failed = bool(problems)
    if pass_rate < args.min_filter_pass:
        print(f"FAIL: filter passes on {pass_rate:.0%} of scams < {args.min_filter_pass:.0%}")
        failed = True
    if keep_rate < args.min_filter_keep:
        # Warning only while the test set has very few genuine messages (research R4).
        print(f"WARNING: filter keeps back {keep_rate:.0%} of genuine < {args.min_filter_keep:.0%}")
    if args.require_gemini and not gemini_used:
        print("FAIL: --require-gemini set but no sample was analysed by Gemini")
        failed = True
    for r in rows:
        if r.reply_language != r.expected_language:
            print(
                f"  WRONG LANGUAGE {r.id}: replied {r.reply_language}, "
                f"expected {r.expected_language}"
            )
    if gemini_used and lang_rate < args.min_language:
        print(f"FAIL: reply language {lang_rate:.0%} < {args.min_language:.0%}")
        failed = True
    if gemini_used:
        if recall < args.min_recall:
            print(f"FAIL: recall {recall:.0%} < {args.min_recall:.0%}")
            failed = True
        if fpr > args.max_fpr:
            print(f"FAIL: false-alarm rate {fpr:.0%} > {args.max_fpr:.0%}")
            failed = True
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
