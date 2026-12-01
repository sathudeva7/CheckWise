"""Choosing the scoring messages (spec 006 T005; research R4)."""

from typing import Any

from eval.classifier.features import normalise
from eval.classifier.split import is_test, split


def msg(id_: str, text: str, origin: str = "real", lang: str = "en", **over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": id_,
        "text": text,
        "label": "scam",
        "scam_type": "BNK",
        "lang": lang,
        "origin": origin,
        "source": "test",
        "licence": "consent",
        "reviewed_by": None,
    }
    base.update(over)
    return base


def test_normalise_folds_case_digits_and_spaces() -> None:
    assert normalise("Pay  Rs 5,000\nNOW") == " pay rs 0,000 now "
    assert normalise("ඔබගේ   කේතය 4821") == " ඔබගේ කේතය 0000 "


def test_is_test_is_stable_and_near_the_share() -> None:
    assert is_test("team-0001", 60) == is_test("team-0001", 60)
    share = sum(is_test(f"id-{i}", 60) for i in range(2000)) / 2000
    assert 0.55 < share < 0.65


def test_generated_messages_never_score() -> None:
    messages = [
        msg(f"g-{i}", f"generated scam number {i} pay now", origin="generated") for i in range(50)
    ]
    result = split(messages)
    assert result.test == []
    assert len(result.train) == 50


WORDS = [
    "bank",
    "parcel",
    "lottery",
    "job",
    "loan",
    "police",
    "meeting",
    "invoice",
    "delivery",
    "salary",
    "pension",
    "prize",
    "account",
    "card",
    "refund",
    "tax",
    "visa",
    "ticket",
    "hotel",
    "school",
    "hospital",
    "market",
    "cricket",
    "weather",
]


def varied(i: int) -> str:
    """Texts that share few character 4-grams, so they are not near-duplicates."""
    return " ".join(WORDS[(i * k + k) % len(WORDS)] for k in (1, 3, 5, 7, 11))


def test_real_messages_are_split() -> None:
    result = split([msg(f"r-{i}", varied(i)) for i in range(100)])
    assert result.test and result.train
    assert set(result.test).isdisjoint(result.train)


def test_near_duplicates_of_test_messages_leave_training() -> None:
    base = "Dear BOC customer your account is suspended verify now at boc-verify-lk.top"
    real = [
        msg(f"r-{i}", f"unique real message number {i} about something else") for i in range(40)
    ]
    real.append(msg("r-target", base))
    copy = msg("g-copy", base + "!", origin="generated")
    other = msg("g-other", "Congratulations you won a car pay the customs fee", origin="generated")
    # Make sure the target lands in the test split for this check.
    result = split([*real, copy, other], test_pct=100)
    assert "r-target" in result.test
    assert "g-copy" in result.removed_near_duplicate
    assert "g-copy" not in result.train
    assert "g-other" in result.train


def test_unreviewed_sinhala_and_tamil_generated_messages_are_skipped() -> None:
    messages = [
        msg("g-si", "ඔබගේ ගිණුම අත්හිටුවා ඇත", origin="generated", lang="si"),
        msg("g-ta", "உங்கள் கணக்கு முடக்கப்பட்டுள்ளது", origin="generated", lang="ta-Latn"),
        msg("g-si-ok", "ඔබගේ ගිණුම අත්හිටුවා ඇත. වහාම", origin="generated", lang="si", reviewed_by="NP"),
        msg("g-en", "Your account is suspended", origin="generated", lang="en"),
    ]
    result = split(messages)
    assert set(result.skipped_unreviewed) == {"g-si", "g-ta"}
    assert set(result.train) == {"g-si-ok", "g-en"}


def test_scoring_share_drops_once_there_are_300_real_messages() -> None:
    few = split([msg(f"r-{i}", f"message {i} text {i * 3}") for i in range(100)])
    many = split([msg(f"r-{i}", f"message {i} text {i * 3}") for i in range(400)])
    assert few.test_pct == 60
    assert many.test_pct == 40


def test_practice_runs_can_include_unreviewed_messages() -> None:
    messages = [msg("g-si", "ඔබගේ ගිණුම අත්හිටුවා ඇත", origin="generated", lang="si")]
    assert split(messages).skipped_unreviewed == ["g-si"]
    assert split(messages, include_unreviewed=True).train == ["g-si"]
