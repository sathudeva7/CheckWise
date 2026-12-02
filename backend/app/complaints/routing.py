"""Which departments a complaint goes to (spec 007 FR-004; research R3).

Code decides from the reviewed table in data/departments.json (constitution II). The same scam
type and answers always give the same departments, lead first. The model may only suggest an
extra department, which is stored separately and never changes this list.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.complaints.data import load_departments
from app.schemas import ScamType


def route(scam_type: ScamType, answers: Mapping[str, bool]) -> list[str]:
    """Departments for a scam type and the follow-up answers, lead first, no duplicates."""
    if scam_type is ScamType.OK:
        raise ValueError("a 'not a scam' check has no routing; the user picks departments")
    depts = load_departments()
    r = depts.routing[scam_type.value]
    codes = list(r.always)
    if answers.get("sent_money"):
        codes += r.money_lost
    if answers.get("used_bank_card") or answers.get("shared_code"):
        codes += r.bank_used
    active = set(depts.active_codes)
    out: list[str] = []
    for code in codes:
        if code in active and code not in out:
            out.append(code)
    return out
