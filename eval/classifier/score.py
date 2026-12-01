"""Score the phone scam classifier honestly (spec 006 T018, T037; research R3).

    uv run --project backend python eval/classifier/score.py      (repo root)

Scores only real messages kept out of training (eval/messages/split.json). While none exist, it
scores the practice set held out by train.py and says loudly that this is NOT a real score.

Three rules keep the numbers honest:
- It scores the model the phone gets: the weights export.py keeps, rounded as exported, and the
  threshold rounded as exported. Not the full trained model.
- The threshold shipped is the lowest that keeps false alarms on genuine messages at or under
  10%, but no message is judged by a threshold it helped to choose: the scoring messages are cut
  into five groups, and each group is judged by the threshold picked on the other four.
- Every rate comes with its 95% range (Wilson), because 50 messages cannot prove "90%".

Two thresholds are shipped (T038): `threshold` (false alarms at or under 10%) decides which
messages are sent for checking, and the stricter `alert_threshold` (at or under 1%) decides which
get the phone's instant "looks like a scam" alert. Both are picked and scored the same way.

Also reports the character n-grams that push hardest towards "scam". Writes
eval/classifier/out/report.json, which export.py checks before it allows `decide` mode.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.classifier.export import MAX_BUCKETS, prune
from eval.classifier.features import BUCKETS, fnv1a32, ngrams, prepare, probability, vectorise
from eval.classifier.split import OUT as SPLIT_OUT
from eval.classifier.split import load_messages

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "classifier" / "out"
CROSSCHECK = ROOT / "eval" / "crosscheck"
MAX_FALSE_ALARM = 0.10
ALERT_FALSE_ALARM = 0.01
FOLDS = 5
_Z = 1.959964  # 95%, two-sided


def pick_threshold(genuine: list[float], max_false_alarm: float = MAX_FALSE_ALARM) -> float:
    """Lowest threshold, at the 6 decimals the export keeps, with at most `max_false_alarm`
    (10% unless given) of genuine messages at or above it."""
    if not genuine:
        return 0.5
    allowed = math.floor(max_false_alarm * len(genuine))
    # Flag strictly above the (allowed+1)-th highest genuine score.
    edge = sorted(genuine, reverse=True)[allowed]
    t = math.ceil(edge * 1e6) / 1e6
    while t <= edge:
        t = round(t + 1e-6, 6)
    return t


def wilson(hits: int, n: int) -> list[float]:
    """95% range for a rate of `hits` out of `n` (Wilson score interval)."""
    if n == 0:
        return [0.0, 1.0]
    p = hits / n
    denom = 1 + _Z**2 / n
    centre = (p + _Z**2 / (2 * n)) / denom
    half = _Z * math.sqrt(p * (1 - p) / n + _Z**2 / (4 * n * n)) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def fold_of(message_id: str) -> int:
    """A stable group (0 to FOLDS-1) for a message, from its id."""
    h = hashlib.sha256(("fold-" + message_id).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big") % FOLDS


def cross_fitted_flags(
    scored: list[tuple[str, float, bool]], max_false_alarm: float = MAX_FALSE_ALARM
) -> list[tuple[bool, bool]]:
    """(flagged, is scam) per (id, probability, is scam), each message judged by the threshold
    picked on the genuine messages of the other groups."""
    folds = [fold_of(i) for i, _, _ in scored]
    thresholds = [
        pick_threshold(
            [p for (_, p, scam), f in zip(scored, folds, strict=True) if not scam and f != k],
            max_false_alarm,
        )
        for k in range(FOLDS)
    ]
    return [(p >= thresholds[f], scam) for (_, p, scam), f in zip(scored, folds, strict=True)]


def rates(flags: list[tuple[bool, bool]]) -> dict[str, Any]:
    """Catch and false-alarm rates with their 95% ranges, from (flagged, is scam) pairs."""
    scams = [f for f, s in flags if s]
    genuine = [f for f, s in flags if not s]
    return {
        "catch": sum(scams) / len(scams) if scams else 0.0,
        "catch_range": wilson(sum(scams), len(scams)),
        "false_alarm": sum(genuine) / len(genuine) if genuine else 0.0,
        "false_alarm_range": wilson(sum(genuine), len(genuine)),
        "n": len(flags),
        "scams": len(scams),
        "genuine": len(genuine),
    }


def _by_lang(rows: list[tuple[dict[str, Any], tuple[bool, bool]]]) -> dict[str, Any]:
    per_lang: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    for m, flag in rows:
        per_lang[m["lang"]].append(flag)
    return {lang: rates(v) for lang, v in sorted(per_lang.items())}


def _crosscheck(
    rows: list[dict[str, Any]], prob: Any, threshold: float, *, details: bool = True
) -> dict[str, Any] | None:
    """Score messages written by a different model and never trained on, at a shipped
    threshold. Not real messages: it only shows whether the model learned scams rather than
    Gemini's writing style."""
    if not rows:
        return None
    scored = [(m, prob(m["text"])) for m in rows]
    flags = [(m, (p >= threshold, m["label"] == "scam")) for m, p in scored]
    out: dict[str, Any] = {"overall": rates([f for _, f in flags]), "langs": _by_lang(flags)}
    if details:
        out["missed"] = [
            f"{p:.2f} {m['text'][:70]}" for m, p in scored if m["label"] == "scam" and p < threshold
        ]
        out["false_alarms"] = [
            f"{p:.2f} {m['text'][:70]}"
            for m, p in scored
            if m["label"] == "genuine" and p >= threshold
        ]
    return out


def build_report(
    kernel: np.ndarray,
    bias: float,
    scoring: list[dict[str, Any]],
    *,
    practice: bool = False,
    unreviewed: bool = False,
    crosscheck_rows: list[dict[str, Any]] | None = None,
    keep: int = MAX_BUCKETS,
) -> dict[str, Any]:
    """The score of the model as exported (`keep` strongest weights, rounded) on `scoring`."""
    weights = prune(kernel, keep)
    bias = round(float(bias), 6)

    def prob(text: str) -> float:
        return probability(vectorise(text), weights, bias)

    scored = [(m, prob(m["text"])) for m in scoring]
    genuine = [p for m, p in scored if m["label"] == "genuine"]
    threshold = pick_threshold(genuine)
    alert_threshold = max(threshold, pick_threshold(genuine, ALERT_FALSE_ALARM))
    triples = [(m["id"], p, m["label"] == "scam") for m, p in scored]
    messages = [m for m, _ in scored]
    flags = cross_fitted_flags(triples)
    alerts = cross_fitted_flags(triples, ALERT_FALSE_ALARM)
    cross = crosscheck_rows or []
    return {
        "practice": practice,
        "trained_on_unreviewed": unreviewed,
        "threshold": threshold,
        "alert_threshold": alert_threshold,
        "weights_scored": len(weights),
        "folds": FOLDS,
        "real_test_messages": 0 if practice else len(scored),
        "overall": rates(flags),
        "langs": _by_lang(list(zip(messages, flags, strict=True))),
        "crosscheck": _crosscheck(cross, prob, threshold),
        # The same messages at the stricter threshold of the phone's instant alert.
        "alert": {
            "overall": rates(alerts),
            "langs": _by_lang(list(zip(messages, alerts, strict=True))),
            "crosscheck": _crosscheck(cross, prob, alert_threshold, details=False),
        },
    }


def _line(r: dict[str, Any]) -> str:
    c, f = r["catch_range"], r["false_alarm_range"]
    return (
        f"catch {r['catch']:.0%} of {r['scams']} (could be {c[0]:.0%} to {c[1]:.0%}), "
        f"false alarms {r['false_alarm']:.0%} of {r['genuine']} "
        f"(could be {f[0]:.0%} to {f[1]:.0%})"
    )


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
    crosscheck_rows = [
        json.loads(line)
        for path in sorted(CROSSCHECK.glob("*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    report = build_report(
        kernel,
        bias,
        [by_id[i] for i in ids],
        practice=practice,
        unreviewed=unreviewed,
        crosscheck_rows=crosscheck_rows,
    )

    # Which n-grams push hardest towards "scam" (one example n-gram per bucket).
    example: dict[int, str] = {}
    for m in by_id.values():
        for g in ngrams(prepare(m["text"])):
            example.setdefault(fnv1a32(g) % BUCKETS, g)
    top = [example.get(int(b), "?") for b in np.argsort(-kernel)[:20]]
    report["top_ngrams"] = top

    (OUT_DIR / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    if practice:
        print("PRACTICE SCORE ONLY: generated messages held out from training, NOT real messages.")
        print("It shows the pipeline works; it says little about real scams.")
        if unreviewed:
            print("Trained on Sinhala/Tamil messages no native speaker has checked yet.")
        print()
    print(
        f"Threshold {report['threshold']:.6f} (false alarms on genuine kept at or under 10%), "
        f"scoring the {report['weights_scored']} weights the phone gets"
    )
    print(f"Sent for checking: {_line(report['overall'])}")
    for lang, r in report["langs"].items():
        print(f"  {lang:8} {_line(r)}")
    a = report["alert"]
    print(
        f"\nInstant alert, threshold {report['alert_threshold']:.6f} (false alarms up to 1%): "
        f"{_line(a['overall'])}"
    )
    for lang, r in a["langs"].items():
        print(f"  {lang:8} {_line(r)}")
    print("Strongest scam n-grams:", ", ".join(repr(t) for t in top))
    if c := report["crosscheck"]:
        print(
            "\nCROSS-CHECK (messages written by Claude, never trained on; not real either):\n"
            f"Sent for checking: {_line(c['overall'])}"
        )
        for lang, r in c["langs"].items():
            print(f"  {lang:8} {_line(r)}")
        print(f"Instant alert: {_line(a['crosscheck']['overall'])}")
        for lang, r in a["crosscheck"]["langs"].items():
            print(f"  {lang:8} {_line(r)}")
        for m in c["missed"]:
            print(f"  MISSED scam  {m}")
        for m in c["false_alarms"]:
            print(f"  FALSE ALARM  {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
