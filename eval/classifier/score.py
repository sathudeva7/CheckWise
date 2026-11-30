"""Score the phone scam classifier honestly (spec 006 T018; research R3).

    uv run --project backend python eval/classifier/score.py      (repo root)

Scores only real messages kept out of training (eval/messages/split.json). While none exist, it
scores the practice set held out by train.py and says loudly that this is NOT a real score.

Picks the lowest threshold that keeps false alarms on genuine messages at or under 10%, then
reports how many scams are caught at that threshold, overall and per language, plus the
character n-grams that push hardest towards "scam". Writes eval/classifier/out/report.json,
which export.py checks before it allows `decide` mode.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.classifier.features import BUCKETS, fnv1a32, ngrams, prepare, vectorise
from eval.classifier.split import OUT as SPLIT_OUT
from eval.classifier.split import load_messages

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "classifier" / "out"
MAX_FALSE_ALARM = 0.10


def pick_threshold(genuine: list[float]) -> float:
    """Lowest threshold with at most 10% of genuine messages at or above it."""
    if not genuine:
        return 0.5
    allowed = math.floor(MAX_FALSE_ALARM * len(genuine))
    ordered = sorted(genuine, reverse=True)
    # Flag strictly above the (allowed+1)-th highest genuine score.
    return float(np.nextafter(ordered[allowed], 1.0)) if allowed < len(ordered) else 0.0


def rates(scores: list[tuple[float, bool]], threshold: float) -> dict[str, Any]:
    scams = [p for p, s in scores if s]
    genuine = [p for p, s in scores if not s]
    return {
        "catch": sum(p >= threshold for p in scams) / len(scams) if scams else 0.0,
        "false_alarm": sum(p >= threshold for p in genuine) / len(genuine) if genuine else 0.0,
        "n": len(scores),
        "scams": len(scams),
        "genuine": len(genuine),
    }


def main() -> int:
    model = np.load(OUT_DIR / "model.npz")
    kernel, bias = model["kernel"], float(model["bias"])
    by_id = {m["id"]: m for m in load_messages()}
    split = json.loads(SPLIT_OUT.read_text(encoding="utf-8"))
    info_path = OUT_DIR / "train_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    unreviewed = bool(info.get("include_unreviewed"))
    # A model trained on unreviewed messages is never a real score, even on real messages.
    practice = not split["test"] or unreviewed
    ids = split["test"] or json.loads((OUT_DIR / "practice_ids.json").read_text(encoding="utf-8"))

    def prob(text: str) -> float:
        z = bias + sum(x * float(kernel[b]) for b, x in vectorise(text).items())
        return 1.0 / (1.0 + math.exp(-z))

    scored = [(by_id[i], prob(by_id[i]["text"])) for i in ids]
    threshold = pick_threshold([p for m, p in scored if m["label"] == "genuine"])
    per_lang: dict[str, list[tuple[float, bool]]] = defaultdict(list)
    for m, p in scored:
        per_lang[m["lang"]].append((p, m["label"] == "scam"))

    # Which n-grams push hardest towards "scam" (one example n-gram per bucket).
    example: dict[int, str] = {}
    for m in by_id.values():
        for g in ngrams(prepare(m["text"])):
            example.setdefault(fnv1a32(g) % BUCKETS, g)
    top = [example.get(int(b), "?") for b in np.argsort(-kernel)[:20]]

    report = {
        "practice": practice,
        "trained_on_unreviewed": unreviewed,
        "threshold": threshold,
        "real_test_messages": 0 if practice else len(scored),
        "overall": rates([(p, m["label"] == "scam") for m, p in scored], threshold),
        "langs": {lang: rates(v, threshold) for lang, v in sorted(per_lang.items())},
        "top_ngrams": top,
    }
    (OUT_DIR / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    if practice:
        print("PRACTICE SCORE ONLY: generated messages held out from training, NOT real messages.")
        print("It shows the pipeline works; it says little about real scams.")
        if unreviewed:
            print("Trained on Sinhala/Tamil messages no native speaker has checked yet.")
        print()
    o = report["overall"]
    print(f"Threshold {threshold:.3f} (false alarms on genuine kept at or under 10%)")
    print(
        f"Overall: catches {o['catch']:.0%} of {o['scams']} scams, "
        f"flags {o['false_alarm']:.0%} of {o['genuine']} genuine"
    )
    for lang, r in report["langs"].items():
        print(
            f"  {lang:8} catch {r['catch']:.0%} ({r['scams']}), "
            f"false alarms {r['false_alarm']:.0%} ({r['genuine']})"
        )
    print("Strongest scam n-grams:", ", ".join(repr(t) for t in top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
