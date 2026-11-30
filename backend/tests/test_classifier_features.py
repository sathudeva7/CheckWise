"""How a message becomes numbers for the phone classifier (spec 006 T014).

The app repeats these steps in TypeScript (mobile/src/filter/model.ts); the parity test there uses
samples exported from here, so these definitions are the contract (contracts/phone-model.md).
"""

import math

from eval.classifier.features import BUCKETS, NGRAMS, fnv1a32, ngrams, normalise, prepare, vectorise


def test_fnv1a32_known_values() -> None:
    assert fnv1a32("") == 0x811C9DC5
    assert fnv1a32("a") == 0xE40C292C
    assert fnv1a32("foobar") == 0xBF9CF968


def test_constants_match_the_contract() -> None:
    assert BUCKETS == 2**18
    assert NGRAMS == (2, 5)


def test_normalise_only_folds_ascii_digits_and_known_spaces() -> None:
    assert normalise("Pay Rs\t5,000") == " pay rs 0,000 "
    assert normalise("෨෩") == " ෨෩ "  # Sinhala digits are kept as written


def test_ngrams_of_a_short_text() -> None:
    assert ngrams(" ab ") == [" a", "ab", "b ", " ab", "ab ", " ab "]


def test_prepare_masks_secrets_before_normalising() -> None:
    assert "482913" not in prepare("Your OTP is 482913")
    assert "otp redacted" in prepare("Your OTP is 482913")


def test_vectorise_is_l2_normalised() -> None:
    for text in ("Your BOC account is suspended", "ඔබගේ ගිණුම අත්හිටුවා ඇත", "உங்கள் கணக்கு", "ok"):
        v = vectorise(text)
        assert v
        assert all(0 <= b < BUCKETS for b in v)
        assert math.isclose(sum(x * x for x in v.values()), 1.0, rel_tol=1e-9)


def test_vectorise_counts_repeats() -> None:
    v = vectorise("aaaa")  # " aaaa " has repeated n-grams
    assert max(v.values()) > min(v.values())


def test_digits_do_not_change_the_vector() -> None:
    assert vectorise("call 0771234567") == vectorise("call 0779999999")
