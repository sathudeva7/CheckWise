"""Score the complaint helper on 20 scripted conversations (spec 007 SC-002, SC-003; T045, T077).

    uv run --project backend python eval/complaints/score.py              (real Gemini)
    uv run --project backend python eval/complaints/score.py --gemini-off (the basic form)

Each case in cases.jsonl plays a user:
- it answers the helper's question with the scripted text for that field, or taps Skip;
- it taps Yes on every value the helper proposes.

Then it compares the confirmed values with the facts the user really gave. Measured:
- facts captured: expected facts that ended up correct (target: at least 90%);
- wrong or invented facts: a value the user did not give, or a wrong one (target: 0);
- invented numbers in the statement: a number not among the confirmed values (target: 0);
- questions asked per complaint, median (target: 6 or fewer).

Free-text fields the user types directly (what happened, references, the agent's contact)
are the user's own words and are not scored. "Today" is fixed at 2026-12-01 so the relative
dates ("yesterday", "two days ago") have one right answer.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.complaints import intake  # noqa: E402
from app.complaints.data import load_complaint_fields  # noqa: E402
from app.complaints.draft import build_statement  # noqa: E402
from app.complaints.gemini import GeminiComplaints  # noqa: E402
from app.complaints.intake import Form  # noqa: E402
from app.complaints.routing import route  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.schemas import ScamType  # noqa: E402

TODAY = date(2026, 12, 1)
CASES = Path(__file__).with_name("cases.jsonl")
SKIP = "<skip>"
_NUMBER = re.compile(r"\d[\d,]*")


@dataclass
class Result:
    id: str
    lang: str
    expected: int = 0
    captured: int = 0
    wrong: list[str] = field(default_factory=list)  # wrong or invented values
    missed: list[str] = field(default_factory=list)
    questions: int = 0
    mode: str = "helper"
    statement_source: str = ""
    statement_invented: list[str] = field(default_factory=list)
    seconds: float = 0.0


def load_cases() -> list[dict[str, Any]]:
    return [json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines() if line]


async def run_case(case: dict[str, Any], ai: GeminiComplaints | None, timeout_s: float) -> Result:
    scam = ScamType(case["scam_type"])
    form = Form(
        scam_type=scam,
        lang=case["lang"].split("-")[0],
        departments=route(scam, case["followups"]),
        followups=case["followups"],
        fields={
            "scam_type": {"value": scam.value, "by": "prefill"},
            "received_at": {"value": "01 Dec 2026, 09:00", "by": "prefill"},
        },
    )
    answers: dict[str, str] = case["answers"]
    spec = load_complaint_fields().fields
    r = Result(id=case["id"], lang=case["lang"])
    started = time.perf_counter()
    asked = 0
    while (question := intake.next_question(form)) is not None and asked < intake.MAX_QUESTIONS:
        asked += 1
        text = answers.get(question, SKIP)
        if text == SKIP:
            intake.skip(form, question)
            form.questions_asked += 1
        else:
            form = await intake.answer(form, text, ai, timeout_s=timeout_s, today=TODAY)
        for key in list(form.pending):  # the user taps Yes on every proposal
            intake.confirm(form, key)
        if form.mode == "form":
            break
    r.questions = asked
    r.mode = form.mode

    statement = await build_statement(form, ai, timeout_s=timeout_s)
    r.statement_source = statement.source
    values = intake.confirmed_values(form)
    allowed = (
        " ".join(str(v) for v in values.values())
        + " "
        + " ".join(f"{v:,}" for v in values.values() if isinstance(v, int))
    )
    allowed_digits = re.sub(r"\D", " ", allowed).split()
    for number in _NUMBER.findall(statement.statement_en):
        digits = number.replace(",", "")
        if digits and not any(digits in a or a in digits for a in allowed_digits):
            r.statement_invented.append(number)

    expect: dict[str, Any] = case["expect"]
    r.expected = len(expect)
    for key, want in expect.items():
        got = values.get(key)
        if got == want:
            r.captured += 1
        elif got is None:
            r.missed.append(key)
        else:
            r.wrong.append(f"{key}={got!r} (expected {want!r})")
    for key, got in values.items():
        if key in expect or key not in spec or spec[key].kind == "text":
            continue
        if form.fields[key].get("by") == "helper":
            r.wrong.append(f"{key}={got!r} (not said)")
    r.seconds = time.perf_counter() - started
    return r


class PacedAI(GeminiComplaints):
    """Keeps under the free tier's requests-per-minute limit (15/min at the time of writing).

    Without it, a burst of calls is refused with 429 and the helper rightly falls back to the
    basic form, which would measure the quota instead of the helper.
    """

    def __init__(self, gap_s: float) -> None:
        super().__init__(get_settings())
        self._gap = gap_s
        self._last = 0.0

    async def _wait(self) -> None:
        delay = self._last + self._gap - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        self._last = time.monotonic()

    async def extract(self, inp):  # type: ignore[no-untyped-def, override]
        await self._wait()
        return await super().extract(inp)

    async def draft(self, inp):  # type: ignore[no-untyped-def, override]
        await self._wait()
        return await super().draft(inp)


async def run(gemini_off: bool, timeout_s: float, gap_s: float) -> list[Result]:
    ai = None if gemini_off else PacedAI(gap_s)
    return [await run_case(c, ai, timeout_s) for c in load_cases()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gemini-off", action="store_true", help="the basic form (no AI)")
    ap.add_argument("--timeout", type=float, default=None, help="seconds per Gemini call")
    ap.add_argument("--min-captured", type=float, default=0.9, help="SC-002")
    ap.add_argument("--max-questions", type=float, default=6, help="SC-003 (median)")
    ap.add_argument("--gap", type=float, default=5.0, help="seconds between Gemini calls")
    args = ap.parse_args()
    timeout = args.timeout if args.timeout is not None else get_settings().gemini_timeout_s

    results = asyncio.run(run(args.gemini_off, timeout, args.gap))
    failures: list[str] = []

    if args.gemini_off:
        for r in results:
            print(f"{r.id:16} mode={r.mode} statement={r.statement_source}")
            if r.mode != "form" or r.statement_source != "template":
                failures.append(f"{r.id}: not the labelled basic form")
            if r.statement_invented:
                failures.append(f"{r.id}: invented numbers {r.statement_invented}")
        print(f"\nBasic form: {sum(r.mode == 'form' for r in results)}/{len(results)} cases")
    else:
        expected = sum(r.expected for r in results)
        captured = sum(r.captured for r in results)
        wrong = sum(len(r.wrong) for r in results)
        invented = sum(len(r.statement_invented) for r in results)
        fallbacks = [r.id for r in results if r.mode == "form"]
        median_q = statistics.median(r.questions for r in results)
        by_lang: dict[str, list[Result]] = {}
        for r in results:
            by_lang.setdefault(r.lang, []).append(r)
        for r in results:
            flag = "" if not (r.missed or r.wrong or r.statement_invented) else "  <-"
            print(
                f"{r.id:16} facts {r.captured}/{r.expected}  questions {r.questions}"
                f"  {r.mode:6} {r.statement_source:8} {r.seconds:4.1f}s{flag}"
            )
            for m in r.missed:
                print(f"{'':18}missed {m}")
            for w in r.wrong:
                print(f"{'':18}WRONG {w}")
            for n in r.statement_invented:
                print(f"{'':18}STATEMENT INVENTED {n}")
        print()
        for lang, rs in by_lang.items():
            e, c = sum(r.expected for r in rs), sum(r.captured for r in rs)
            print(f"  {lang:8} facts {c}/{e} ({c / e:.0%})")
        rate = captured / expected if expected else 0.0
        target = f"target >= {args.min_captured:.0%}"
        print(f"\nFacts captured:          {rate:.0%}  ({captured}/{expected})   {target}")
        print(f"Wrong or invented facts: {wrong}   target 0")
        print(f"Invented in statements:  {invented}   target 0")
        print(f"Questions (median):      {median_q}   target <= {args.max_questions:g}")
        if fallbacks:
            print(f"AI unavailable (basic form) in: {', '.join(fallbacks)}")
        if rate < args.min_captured:
            failures.append(f"facts captured {rate:.0%} < {args.min_captured:.0%}")
        if wrong:
            failures.append(f"{wrong} wrong or invented facts")
        if invented:
            failures.append(f"{invented} invented numbers in statements")
        if median_q > args.max_questions:
            failures.append(f"median questions {median_q} > {args.max_questions:g}")

    out = ROOT / "eval" / "results" / f"complaints-{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps([r.__dict__ for r in results], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nWrote {out.relative_to(ROOT)}")
    for f in failures:
        print(f"FAIL: {f}")
    print("FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
