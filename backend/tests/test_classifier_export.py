"""The exported phone model (spec 006 T015; contracts/phone-model.md)."""

from typing import Any

import numpy as np
import pytest
from eval.classifier.export import HEADER, build_export, decide_blockers, render
from eval.classifier.features import BUCKETS, probability, vectorise

FIELDS = {
    "version", "buckets", "ngram", "weights", "bias", "threshold", "mode", "scores", "samples",
}  # fmt: skip


def passing_report(**over: Any) -> dict[str, Any]:
    report: dict[str, Any] = {
        "practice": False,
        "threshold": 0.4,
        "real_test_messages": 320,
        "overall": {"catch": 0.97, "false_alarm": 0.08, "n": 320},
        "langs": {
            "si": {"catch": 0.95, "false_alarm": 0.09, "n": 60},
            "ta": {"catch": 0.93, "false_alarm": 0.1, "n": 55},
            "en": {"catch": 0.98, "false_alarm": 0.05, "n": 120},
        },
    }
    report.update(over)
    return report


def kernel() -> np.ndarray:
    rng = np.random.default_rng(0)
    k = np.zeros(BUCKETS, dtype=np.float32)
    idx = rng.choice(BUCKETS, size=5000, replace=False)
    k[idx] = rng.normal(0, 1, size=5000)
    return k


TEXTS = ["Your BOC account is suspended, verify now", "See you at 7", "ඔබගේ ගිණුම අත්හිටුවා ඇත"]


def test_export_has_every_contract_field() -> None:
    e = build_export(kernel(), -0.5, passing_report(), mode="assist", sample_texts=TEXTS)
    assert set(e) == FIELDS
    assert e["buckets"] == BUCKETS
    assert e["ngram"] == [2, 5]
    assert e["mode"] == "assist"
    assert e["threshold"] == 0.4


def test_samples_use_the_exported_weights() -> None:
    e = build_export(kernel(), -0.5, passing_report(), mode="assist", sample_texts=TEXTS)
    weights = {int(b): w for b, w in e["weights"].items()}
    for s in e["samples"]:
        assert s["probability"] == pytest.approx(
            probability(vectorise(s["text"]), weights, e["bias"]), abs=1e-12
        )


def test_export_stays_small() -> None:
    big = np.random.default_rng(1).normal(0, 1, size=BUCKETS).astype(np.float32)
    e = build_export(big, 0.0, passing_report(), mode="assist", sample_texts=TEXTS)
    assert len(render(e).encode("utf-8")) <= 1_500_000
    assert render(e).startswith(HEADER)


@pytest.mark.parametrize(
    "report",
    [
        passing_report(practice=True),
        passing_report(real_test_messages=120),
        passing_report(overall={"catch": 0.9, "false_alarm": 0.05, "n": 320}),
        passing_report(overall={"catch": 0.97, "false_alarm": 0.2, "n": 320}),
        passing_report(langs={"si": {"catch": 0.8, "false_alarm": 0.05, "n": 60}}),
        passing_report(langs={"ta": {"catch": 0.95, "false_alarm": 0.05, "n": 20}}),
    ],
)
def test_decide_is_refused_without_a_passing_real_report(report: dict[str, Any]) -> None:
    assert decide_blockers(report)
    with pytest.raises(ValueError):
        build_export(kernel(), 0.0, report, mode="decide", sample_texts=TEXTS)


def test_decide_is_allowed_with_a_passing_report() -> None:
    assert decide_blockers(passing_report()) == []
    e = build_export(kernel(), 0.0, passing_report(), mode="decide", sample_texts=TEXTS)
    assert e["mode"] == "decide"
