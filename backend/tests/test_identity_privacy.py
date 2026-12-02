"""Complainant identity (spec 007 FR-015, FR-016, SC-009; research R8).

Name, NIC, phone and district never reach Gemini, are stored encrypted, and need consent.
"""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select

from app.complaints.identity import IdentityCipher, IdentityError, normalise_identity
from app.models import Complainant
from tests.fakes_complaints import FakeComplaints, values
from tests.test_app_api import env  # noqa: F401  (fixture)
from tests.test_complaints_api import (
    NIMAL,
    CEnv,
    a_check,
    auth,
    cenv,  # noqa: F401  (fixture)
    file_complaint,
    high_bnk,
    post,
    put,
    register,
    start,
)

SECRETS = ["Nimal Perera", "199175012345", "0771234567", "771234567", "Gampaha"]


async def test_no_gemini_request_contains_identity(cenv: CEnv) -> None:  # noqa: F811
    cenv.ai = FakeComplaints(
        extract=values(("amount_lost", "25000", "25000")),
        statement_en="I lost {amount_lost}.",
    )
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/identity", NIMAL)
    await post(cenv, token, f"{path}/answer", {"text": "they took 25000 from me"})
    review = (await post(cenv, token, f"{path}/review")).json()
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    assert r.status_code == 201, r.text
    assert cenv.ai.requests, "the helper was used"
    for request in cenv.ai.requests:
        for secret in SECRETS:
            assert secret not in request


async def test_identity_is_stored_encrypted(cenv: CEnv) -> None:  # noqa: F811
    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    row = await cenv.e.db.scalar(
        select(Complainant).where(Complainant.complaint_id == filed["complaint_id"])
    )
    assert row is not None
    for blob in (row.name_enc, row.nic_enc, row.phone_enc):
        for secret in SECRETS[:4]:
            assert secret.encode() not in blob
    cipher = IdentityCipher(cenv.key)
    assert cipher.decrypt(row.nic_enc) == "199175012345"
    assert cipher.decrypt(row.phone_enc) == "+94771234567"
    assert row.district == "Gampaha"
    assert row.consent_at is not None


async def test_identity_routes_fail_closed_without_a_key(cenv: CEnv) -> None:  # noqa: F811
    cenv.key = ""
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    r = await put(cenv, token, f"/app/complaints/{view['complaint_id']}/identity", NIMAL)
    assert r.status_code == 503


@pytest.mark.parametrize(
    "bad",
    [
        {"nic": "12345"},
        {"nic": "199199912345"},  # day 999 is not a NIC
        {"phone": "12345"},
        {"district": "Atlantis"},
        {"name": "N"},
        {"email": "x@y.lk"},
    ],
)
async def test_identity_formats_are_checked(cenv: CEnv, bad: dict[str, str]) -> None:  # noqa: F811
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    r = await put(cenv, token, f"/app/complaints/{view['complaint_id']}/identity", {**NIMAL, **bad})
    assert r.status_code == 422


def test_normalise_identity() -> None:
    clean = normalise_identity(
        name=" Nimal  Perera ", nic="912345678v", phone="077 123 4567", district="Colombo"
    )
    assert clean == {
        "name": "Nimal Perera",
        "nic": "912345678V",
        "phone": "+94771234567",
        "district": "Colombo",
    }
    assert (
        normalise_identity(
            name="Kamala", nic="199175012345", phone="+94112345678", district="Jaffna"
        )["phone"]
        == "+94112345678"
    )
    with pytest.raises(IdentityError):
        normalise_identity(name="Kamala", nic="199175012345", phone="0771234", district="Jaffna")


def test_cipher_round_trip_and_wrong_key() -> None:
    cipher = IdentityCipher(Fernet.generate_key().decode())
    blob = cipher.encrypt("199175012345")
    assert b"199175012345" not in blob
    assert cipher.decrypt(blob) == "199175012345"
    with pytest.raises(InvalidToken):
        IdentityCipher(Fernet.generate_key().decode()).decrypt(blob)


async def test_identity_is_never_returned_to_the_app(cenv: CEnv) -> None:  # noqa: F811
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/identity", NIMAL)
    again = (await start(cenv, token, cid)).json()
    review = (await post(cenv, token, f"{path}/review")).json()
    for body in (again, review):
        text = str(body)
        for secret in SECRETS[:3]:
            assert secret not in text
    assert auth(token)


# --- Delete my details and retention (US5, FR-036; research R13) -------------------------------


async def test_delete_my_details_removes_identity_from_every_complaint(cenv: CEnv) -> None:  # noqa: F811
    from sqlalchemy import func

    from app.models import Case, CaseEvent

    token = await register(cenv.e)
    other = await register(cenv.e)
    first = await file_complaint(cenv, token)
    second = await file_complaint(cenv, token)
    theirs = await file_complaint(cenv, other)

    r = await cenv.client.delete("/app/me/details", headers=auth(token))
    assert r.status_code == 204
    for filed in (first, second):
        assert await cenv.e.db.get(Complainant, filed["complaint_id"]) is None
        case_id = await cenv.e.db.scalar(select(Case.id).where(Case.ref_no == filed["ref_no"]))
        n = await cenv.e.db.scalar(
            select(func.count())
            .select_from(CaseEvent)
            .where(CaseEvent.case_id == case_id, CaseEvent.action == "identity_deleted_by_user")
        )
        assert n == 1
    assert await cenv.e.db.get(Complainant, theirs["complaint_id"]) is not None, "only mine"

    reports = (await cenv.client.get("/app/reports", headers=auth(token))).json()
    assert all(x["details_deleted"] for x in reports)
    again = await cenv.client.delete("/app/me/details", headers=auth(token))
    assert again.status_code == 204, "nothing left to delete is fine"


async def test_identity_is_deleted_180_days_after_the_ticket_closes(cenv: CEnv) -> None:  # noqa: F811
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    from app.complaints.identity import expire_closed
    from app.models import Case, CaseStatus

    token = await register(cenv.e)
    old = await file_complaint(cenv, token)
    recent = await file_complaint(cenv, token)
    now = datetime.now(UTC)
    for filed, days in ((old, 181), (recent, 10)):
        await cenv.e.db.execute(
            update(Case)
            .where(Case.ref_no == filed["ref_no"])
            .values(status=CaseStatus.CLOSED, closed_at=now - timedelta(days=days))
        )
    removed = await expire_closed(cenv.e.db, now=now)
    assert removed >= 1
    cenv.e.db.expire_all()
    assert await cenv.e.db.get(Complainant, old["complaint_id"]) is None
    assert await cenv.e.db.get(Complainant, recent["complaint_id"]) is not None
