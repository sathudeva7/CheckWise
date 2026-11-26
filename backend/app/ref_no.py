"""Public case reference numbers, generated on the server (never by the model)."""

from __future__ import annotations


def make_ref_no(year: int, seq: int) -> str:
    """SP-2026-000123: the year plus the next value of the case_ref_seq database sequence."""
    if seq < 1:
        raise ValueError("sequence values start at 1")
    return f"SP-{year}-{seq:06d}"
