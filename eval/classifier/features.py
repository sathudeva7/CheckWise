"""Text features for the phone scam classifier (spec 006, contracts/phone-model.md).

The app does exactly the same in TypeScript (`mobile/src/filter/model.ts`); a parity test on
exported samples keeps them equal. Change both together, then retrain and re-export.

A message becomes numbers like this:
0. mask secrets with the server's redaction (the phone runs the same exported steps);
1. normalise: NFC, lowercase, ASCII digits -> 0, runs of whitespace -> one space, padded;
2. take every character 2- to 5-gram, counting UTF-16 code units (as JavaScript strings do);
3. hash each n-gram with FNV-1a (32 bit, one step per UTF-16 code unit) into 2^18 buckets;
4. count per bucket and divide by the L2 norm.

Only ASCII digits and an explicit list of spaces are folded, because Python's `\\d` and `\\s` and
JavaScript's differ outside ASCII.
"""

from __future__ import annotations

import math
import re
import sys
import unicodedata
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[2] / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.pipeline.redact import redact  # noqa: E402

BUCKETS = 2**18
NGRAMS = (2, 5)

_DIGIT = re.compile(r"[0-9]")
# The same list as mobile/src/filter/model.ts.
_SPACES = re.compile(r"[ \t\n\r\f\v\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+")
_FNV_OFFSET = 0x811C9DC5
_FNV_PRIME = 0x01000193


def normalise(text: str) -> str:
    """NFC, lowercase, ASCII digits -> 0, whitespace runs -> one space, one space at each end."""
    t = unicodedata.normalize("NFC", text).lower()
    t = _DIGIT.sub("0", t)
    t = _SPACES.sub(" ", t).strip(" ")
    return f" {t} "


def prepare(text: str) -> str:
    """Mask secrets the way the server and the phone do, then normalise."""
    return normalise(redact(text).text)


def _units(s: str) -> list[int]:
    data = s.encode("utf-16-le", "surrogatepass")
    return [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data), 2)]


def fnv1a32(s: str) -> int:
    """FNV-1a over UTF-16 code units (one XOR and multiply per unit), like `charCodeAt` in JS."""
    h = _FNV_OFFSET
    for u in _units(s):
        h ^= u
        h = (h * _FNV_PRIME) & 0xFFFFFFFF
    return h


def ngrams(t: str) -> list[str]:
    """Every 2- to 5-gram of `t`, counted in UTF-16 code units, shorter n first."""
    data = t.encode("utf-16-le", "surrogatepass")
    units = [data[i : i + 2] for i in range(0, len(data), 2)]
    out: list[str] = []
    for n in range(NGRAMS[0], NGRAMS[1] + 1):
        for i in range(len(units) - n + 1):
            out.append(b"".join(units[i : i + n]).decode("utf-16-le", "surrogatepass"))
    return out


def probability(vec: dict[int, float], weights: dict[int, float], bias: float) -> float:
    """The model's scam probability for one vectorised message (logistic regression)."""
    z = bias + sum(x * weights.get(b, 0.0) for b, x in vec.items())
    return 1.0 / (1.0 + math.exp(-z))


def vectorise(text: str) -> dict[int, float]:
    """Bucket -> L2-normalised count for one message (empty when the text has no n-grams)."""
    counts: dict[int, int] = {}
    for g in ngrams(prepare(text)):
        b = fnv1a32(g) % BUCKETS
        counts[b] = counts.get(b, 0) + 1
    norm = math.sqrt(sum(c * c for c in counts.values()))
    return {b: c / norm for b, c in counts.items()} if norm else {}
