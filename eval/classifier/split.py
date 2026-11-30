"""Choose which real messages score the classifier and which messages train it (spec 006 R4).

    uv run --project backend python eval/classifier/split.py      (repo root)

- Generated messages always train; only real messages are scored.
- A real message is in the scoring set when a stable hash of its id falls under `test_pct`
  (60% until there are 300 real messages, then 40%).
- A training message whose character 4-grams overlap a scoring message by 80% or more
  (Jaccard) is removed, so near-copies cannot inflate the score.
- Sinhala and Tamil generated messages are skipped until a native speaker set `reviewed_by`.

Writes eval/messages/split.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.classifier.features import normalise

ROOT = Path(__file__).resolve().parents[2]
MESSAGES = ROOT / "eval" / "messages"
OUT = MESSAGES / "split.json"

REVIEW_NEEDED = {"si", "ta", "si-Latn", "ta-Latn"}
NEAR_DUPLICATE = 0.8
REAL_FOR_SMALLER_TEST = 300


@dataclass
class SplitResult:
    test_pct: int
    test: list[str] = field(default_factory=list)
    train: list[str] = field(default_factory=list)
    removed_near_duplicate: list[str] = field(default_factory=list)
    skipped_unreviewed: list[str] = field(default_factory=list)


def is_test(message_id: str, test_pct: int) -> bool:
    h = int.from_bytes(hashlib.sha256(message_id.encode("utf-8")).digest()[:4], "big")
    return h % 100 < test_pct


def _grams(text: str) -> set[str]:
    t = normalise(text)
    return {t[i : i + 4] for i in range(len(t) - 3)}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def split(
    messages: list[dict[str, Any]],
    test_pct: int | None = None,
    *,
    include_unreviewed: bool = False,
) -> SplitResult:
    """`include_unreviewed` is for practice runs only: it also trains on Sinhala and Tamil
    generated messages no native speaker has checked yet."""
    real = [m for m in messages if m["origin"] == "real"]
    if test_pct is None:
        test_pct = 60 if len(real) < REAL_FOR_SMALLER_TEST else 40
    result = SplitResult(test_pct=test_pct)

    candidates: list[dict[str, Any]] = []
    for m in messages:
        if m["origin"] == "real" and is_test(m["id"], test_pct):
            result.test.append(m["id"])
        elif (
            m["origin"] == "generated"
            and m["lang"] in REVIEW_NEEDED
            and not m.get("reviewed_by")
            and not include_unreviewed
        ):
            result.skipped_unreviewed.append(m["id"])
        else:
            candidates.append(m)

    test_grams = [_grams(m["text"]) for m in messages if m["id"] in set(result.test)]
    for m in candidates:
        g = _grams(m["text"])
        if any(_jaccard(g, t) >= NEAR_DUPLICATE for t in test_grams):
            result.removed_near_duplicate.append(m["id"])
        else:
            result.train.append(m["id"])
    return result


def load_messages() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for path in sorted(MESSAGES.glob("*.jsonl")):
        out.extend(
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    return out


def main() -> int:
    messages = load_messages()
    if not messages:
        print("No message files yet in eval/messages/.")
        return 0
    result = split(messages)
    OUT.write_text(json.dumps(asdict(result), indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        f"scoring {len(result.test)} real messages ({result.test_pct}%), training on "
        f"{len(result.train)}, removed {len(result.removed_near_duplicate)} near-copies, "
        f"skipped {len(result.skipped_unreviewed)} unreviewed"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
