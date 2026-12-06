""" "Delete my data" on the server: DELETE /app/me (project document, "Identity and sign-in").

The install, its checks and its unfinished complaints are deleted. A complaint already sent
stays with the Authority Desk, without the complainant's details and with no way back to the
phone that sent it.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.models import (
    Analysis,
    Case,
    CaseEvent,
    Complainant,
    Complaint,
    Device,
    FamilyContact,
    Message,
    User,
)
from app.storage.devices import token_hash
from tests.test_app_api import env  # noqa: F401  (fixture)
from tests.test_complaints_api import (
    CEnv,
    a_check,
    auth,
    cenv,  # noqa: F401  (fixture)
    file_complaint,
    high_bnk,
    register,
    start,
)

OTHER_TEXT = "Your parcel is held. Pay the fee at http://slpost-fee-lk.top today"


async def _count(c: CEnv, model: Any, *where: Any) -> int:
    n = await c.e.db.scalar(select(func.count()).select_from(model).where(*where))
    return int(n or 0)


async def _user_id(c: CEnv, token: str) -> int:
    uid = await c.e.db.scalar(select(Device.user_id).where(Device.token_hash == token_hash(token)))
    assert uid is not None
    return uid


async def test_delete_my_data_removes_the_install_and_its_checks(cenv: CEnv) -> None:  # noqa: F811
    token = await register(cenv.e)
    other = await register(cenv.e)
    mine = [
        await a_check(cenv, token, high_bnk()),
        await a_check(cenv, token, high_bnk(), text=OTHER_TEXT),
    ]
    theirs = await a_check(cenv, other, high_bnk())
    uid = await _user_id(cenv, token)

    r = await cenv.client.delete("/app/me", headers=auth(token))

    assert r.status_code == 204, r.text
    assert await _count(cenv, User, User.id == uid) == 0
    assert await _count(cenv, Device, Device.user_id == uid) == 0
    assert await _count(cenv, Message, Message.user_id == uid) == 0
    assert await _count(cenv, Analysis, Analysis.message_id.in_(mine)) == 0, "results go too"
    assert await _count(cenv, Analysis, Analysis.message_id == theirs) == 1, "only mine"
    assert await _count(cenv, Device, Device.token_hash == token_hash(other)) == 1


async def test_the_token_stops_working_after_delete(cenv: CEnv) -> None:  # noqa: F811
    token = await register(cenv.e)
    assert (await cenv.client.delete("/app/me", headers=auth(token))).status_code == 204

    assert (await cenv.client.get("/app/reports", headers=auth(token))).status_code == 401
    assert (await cenv.client.delete("/app/me", headers=auth(token))).status_code == 401
    assert (await cenv.client.delete("/app/me")).status_code == 401


async def test_a_sent_complaint_stays_without_the_complainant(cenv: CEnv) -> None:  # noqa: F811
    token = await register(cenv.e)
    uid = await _user_id(cenv, token)
    filed = await file_complaint(cenv, token)
    extra = await a_check(cenv, token, high_bnk(), text=OTHER_TEXT)
    unfinished = (await start(cenv, token, extra)).json()["complaint_id"]
    cenv.e.db.add(FamilyContact(user_id=uid, name_enc=b"n", email_enc=b"e"))
    await cenv.e.db.commit()

    r = await cenv.client.delete("/app/me", headers=auth(token))

    assert r.status_code == 204, r.text
    # The ticket, with the complaint, message and result it shows, is still there.
    case = (
        await cenv.e.db.execute(
            select(Case.id, Case.analysis_id).where(Case.ref_no == filed["ref_no"])
        )
    ).one()
    assert await _count(cenv, Complaint, Complaint.id == filed["complaint_id"]) == 1
    assert await _count(cenv, Analysis, Analysis.id == case.analysis_id) == 1
    # The complainant's details are gone, and the ticket says why.
    assert await _count(cenv, Complainant, Complainant.complaint_id == filed["complaint_id"]) == 0
    assert (
        await _count(
            cenv,
            CaseEvent,
            CaseEvent.case_id == case.id,
            CaseEvent.action == "identity_deleted_by_user",
        )
        == 1
    )
    # Everything else of this install is deleted.
    assert await _count(cenv, Complaint, Complaint.id == unfinished) == 0
    assert await _count(cenv, Message, Message.id == extra) == 0
    assert await _count(cenv, Message, Message.user_id == uid) == 1
    assert await _count(cenv, FamilyContact, FamilyContact.user_id == uid) == 0
    # No device is left, so no phone can reach the ticket again.
    assert await _count(cenv, Device, Device.user_id == uid) == 0
    assert (await cenv.client.get("/app/reports", headers=auth(token))).status_code == 401
