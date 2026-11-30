"""Check the labelled message set (spec 006; contracts/message-set.md).

    uv run --project backend python eval/classifier/check_messages.py      (repo root)

Exits 1 and lists every problem when a file in eval/messages/ breaks the format, or when a
message still contains a personal number that is not masked with zeros.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MESSAGES = ROOT / "eval" / "messages"

FIELDS = ("id", "text", "label", "scam_type", "lang", "origin", "source", "licence", "reviewed_by")
LABELS = {"scam", "genuine"}
LANGS = {"si", "ta", "en", "si-Latn", "ta-Latn"}
ORIGINS = {"real", "generated"}
# The scam codes of backend/app/schemas/analysis.py, without OK (genuine messages use null).
SCAM_TYPES = {"OTP", "IMP", "BNK", "APK", "JOB", "INV", "LOT", "LOAN", "ROM", "SHOP", "FAM"}

# 7 or more digits, optionally separated by single spaces or dashes, with a leading +.
_NUMBER = re.compile(r"\+?\d(?:[ -]?\d){6,}")


def unmasked_numbers(text: str) -> list[str]:
    """Numbers long enough to identify someone whose digits after the first three are not zero."""
    out: list[str] = []
    for m in _NUMBER.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if digits[3:].strip("0"):
            out.append(m.group(0))
    return out


def check_record(rec: dict[str, Any]) -> list[str]:
    problems = [f"missing field '{f}'" for f in FIELDS if f not in rec and f != "reviewed_by"]
    if problems:
        return problems
    text = rec["text"]
    if not isinstance(text, str) or not text.strip():
        problems.append("empty 'text'")
    if rec["label"] not in LABELS:
        problems.append(f"'label' must be one of {sorted(LABELS)}")
    if rec["lang"] not in LANGS:
        problems.append(f"'lang' must be one of {sorted(LANGS)}")
    if rec["origin"] not in ORIGINS:
        problems.append(f"'origin' must be one of {sorted(ORIGINS)}")
    if rec["label"] == "scam" and rec["scam_type"] not in SCAM_TYPES:
        problems.append(f"a scam needs 'scam_type' from {sorted(SCAM_TYPES)}")
    if rec["label"] == "genuine" and rec["scam_type"] is not None:
        problems.append("a genuine message has 'scam_type': null")
    for field in ("id", "source", "licence"):
        if not isinstance(rec[field], str) or not rec[field].strip():
            problems.append(f"empty '{field}'")
    if isinstance(text, str) and (numbers := unmasked_numbers(text)):
        problems.append(f"mask these numbers with zeros: {numbers}")
    return problems


def check_files(paths: Iterable[Path]) -> list[str]:
    problems: list[str] = []
    seen: dict[str, str] = {}
    for path in paths:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            where = f"{path.name}:{n}"
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                problems.append(f"{where}: invalid JSON ({e.msg})")
                continue
            if not isinstance(rec, dict):
                problems.append(f"{where}: not a JSON object")
                continue
            problems.extend(f"{where}: {p}" for p in check_record(rec))
            rid = rec.get("id")
            if isinstance(rid, str):
                if rid in seen:
                    problems.append(f"{where}: duplicate id '{rid}' (also in {seen[rid]})")
                else:
                    seen[rid] = where
    return problems


def main() -> int:
    paths = sorted(MESSAGES.glob("*.jsonl"))
    if not paths:
        print("No message files yet in eval/messages/.")
        return 0
    problems = check_files(paths)
    for p in problems:
        print(p)
    count = sum(
        1 for p in paths for line in p.read_text(encoding="utf-8").splitlines() if line.strip()
    )
    print(f"{len(paths)} files, {count} messages, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
