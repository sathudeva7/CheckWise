"""The classifier's score report (spec 006 T018, T037; research R3)."""

import math
from typing import Any

import numpy as np
import pytest

from eval.classifier.features import BUCKETS, fnv1a32, ngrams, prepare
from eval.classifier.score import (
    build_report,
    cross_fitted_flags,
    fold_of,
    pick_threshold,
    rates,
    wilson,
)


def test_threshold_is_the_rounded_number_the_phone_gets() -> None:
    genuine = [0.3969240074, 0.1234567891, 0.05, 0.31, 0.2, 0.11, 0.07, 0.02, 0.6543219, 0.4]
    t = pick_threshold(genuine)
    assert round(t, 6) == t
    # One false alarm in ten is allowed, with the threshold the phone will really use.
    assert sum(p >= t for p in genuine) == 1
    assert sum(p >= t - 0.000002 for p in genuine) == 2


def test_threshold_never_flags_the_boundary_message() -> None:
    assert pick_threshold([0.396924]) > 0.396924
    assert pick_threshold([]) == 0.5


def test_alert_threshold_allows_one_false_alarm_in_a_hundred() -> None:
    genuine = [i / 1000 for i in range(200)]  # 0.000 .. 0.199
    send, alert = pick_threshold(genuine), pick_threshold(genuine, 0.01)
    assert sum(p >= send for p in genuine) == 20
    assert sum(p >= alert for p in genuine) == 2
    assert alert > send
    # With fewer than 100 genuine messages no false alarm at all is allowed.
    assert sum(p >= pick_threshold(genuine[:50], 0.01) for p in genuine[:50]) == 0


def test_wilson_range() -> None:
    assert wilson(50, 50) == pytest.approx([0.9287, 1.0], abs=1e-4)
    assert wilson(45, 50) == pytest.approx([0.7864, 0.9565], abs=1e-4)
    assert wilson(0, 0) == [0.0, 1.0]


def test_each_message_is_judged_by_a_threshold_chosen_without_it() -> None:
    # Nine genuine messages, one of them scoring high. A threshold picked on all nine sits just
    # above the high one and reports no false alarm; chosen without it, that message is flagged.
    scored = [(f"g{i}", 0.1, False) for i in range(8)] + [("odd", 0.9, False)]
    flags = dict(zip([i for i, _, _ in scored], cross_fitted_flags(scored), strict=True))
    # At the stricter alert level, chosen without it, it is still flagged.
    assert cross_fitted_flags(scored, 0.01)[-1] == (True, False)
    assert flags["odd"] == (True, False)
    assert rates(list(flags.values()))["false_alarm"] == pytest.approx(1 / 9)
    assert 0 <= fold_of("odd") < 5
    assert fold_of("odd") == fold_of("odd")


def test_rates_carry_their_range() -> None:
    flags = [(True, True)] * 45 + [(False, True)] * 5 + [(True, False)] * 2 + [(False, False)] * 18
    r = rates(flags)
    assert r["catch"] == pytest.approx(0.9)
    assert r["catch_range"] == pytest.approx([0.7864, 0.9565], abs=1e-4)
    assert r["false_alarm"] == pytest.approx(0.1)
    assert r["false_alarm_range"] == pytest.approx(wilson(2, 20))
    assert (r["n"], r["scams"], r["genuine"]) == (70, 50, 20)


def _buckets(text: str) -> set[int]:
    return {fnv1a32(g) % BUCKETS for g in ngrams(prepare(text))}


def _message(i: str, text: str, label: str) -> dict[str, Any]:
    return {"id": i, "text": text, "label": label, "lang": "en"}


def test_report_scores_the_weights_the_phone_gets() -> None:
    genuine_text, scam_text = "see you at home tonight", "you won a prize, pay the fee now"
    g, s = _buckets(genuine_text), _buckets(scam_text)
    kernel = np.zeros(BUCKETS, dtype=np.float32)
    for b in s - g:
        kernel[b] = 3.0
    only_genuine = sorted(g - s)
    for b in only_genuine:
        kernel[b] = -3.0
    kernel[only_genuine[0]] = 10.0  # the single strongest weight sits in the genuine message

    scoring = [_message(f"g{i}", genuine_text, "genuine") for i in range(5)]
    cross = [_message("c1", scam_text, "scam")]

    full = build_report(kernel, 0.0, scoring, crosscheck_rows=cross)
    assert full["weights_scored"] == len(s - g) + len(only_genuine)
    assert full["crosscheck"]["overall"]["catch"] == 1.0

    # Keeping one weight (as a smaller export would) turns the picture around: the report must
    # show it, because that is the model the phone would run.
    pruned = build_report(kernel, 0.0, scoring, crosscheck_rows=cross, keep=1)
    assert pruned["weights_scored"] == 1
    assert pruned["crosscheck"]["overall"]["catch"] == 0.0
    assert pruned["threshold"] > full["threshold"]
    assert full["alert"]["crosscheck"]["overall"]["catch"] == 1.0


def test_report_marks_practice_and_counts_real_messages() -> None:
    kernel = np.zeros(BUCKETS, dtype=np.float32)
    scoring = [_message(f"m{i}", "hello there", "genuine") for i in range(4)]
    real = build_report(kernel, 0.0, scoring)
    assert (real["practice"], real["real_test_messages"]) == (False, 4)
    practice = build_report(kernel, 0.0, scoring, practice=True)
    assert (practice["practice"], practice["real_test_messages"]) == (True, 0)
    assert real["crosscheck"] is None
    assert real["alert_threshold"] >= real["threshold"]
    assert set(real["alert"]) == {"overall", "langs", "crosscheck"}
    assert real["alert"]["overall"]["n"] == 4
    assert math.isclose(real["overall"]["catch"], 0.0)
