"""Authority Desk ticket API (spec 007 contracts/desk-api.md; US2, FR-026..FR-033).

Tickets are created through the real app routes (tests/test_complaints_api.py helpers), then
handled through /desk with a dev-mode admin. Needs PostgreSQL; skipped when it is not running.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session_opener
from app.main import app
from app.models import CaseEvent, Complainant
from tests.fakes_complaints import FakeComplaints
from tests.test_app_api import Env, env, register  # noqa: F401  (env is a fixture)
from tests.test_complaints_api import (
    NIMAL,
    CEnv,
    a_check,
    high_bnk,
    post,
    put,
    start,
)
from tests.test_desk_auth import ADMIN_UID, DEnv, denv, dev  # noqa: F401  (denv is a fixture)

H = dev(ADMIN_UID)


@pytest.fixture
async def desk(denv: DEnv) -> AsyncIterator[DEnv]:  # noqa: F811
    """Background tasks (the AI summary) use the test's session instead of a new one."""

    @asynccontextmanager
    async def opener() -> AsyncIterator[AsyncSession]:
        yield denv.e.db

    app.dependency_overrides[get_session_opener] = lambda: opener
    yield denv


async def file(d: DEnv, *, acted: bool = True, text: str | None = None) -> dict[str, Any]:
    """File one complaint through the app; returns its reference and ids."""
    c = CEnv(d.e)
    c.ai = d.ai
    token = await register(d.e)
    cid = await a_check(c, token, high_bnk(), **({"text": text} if text else {}))
    followups = {"opened_link": True, "shared_code": True, "sent_money": True} if acted else {}
    view = (await start(c, token, cid, followups=followups)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(c, token, f"{path}/fields", {"values": {"what_happened": "I opened the link"}})
    assert (await put(c, token, f"{path}/identity", NIMAL)).status_code == 204
    review = (await post(c, token, f"{path}/review")).json()
    r = await post(
        c, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    assert r.status_code == 201, r.text
    return {"ref_no": r.json()["ref_no"], "complaint_id": view["complaint_id"], "token": token}


async def ticket_id(d: DEnv, ref_no: str) -> int:
    items = (await d.e.client.get("/desk/tickets", headers=H)).json()["items"]
    return next(t["id"] for t in items if t["ref_no"] == ref_no)


async def events(d: DEnv, case_id: int) -> list[str]:
    rows = await d.e.db.scalars(
        select(CaseEvent.action).where(CaseEvent.case_id == case_id).order_by(CaseEvent.id)
    )
    return list(rows)


# --- Inbox --------------------------------------------------------------------------------------


async def test_inbox_lists_critical_first_with_filters(desk: DEnv) -> None:
    high = await file(desk, acted=False)
    critical = await file(desk, acted=True)
    r = await desk.e.client.get("/desk/tickets", headers=H)
    assert r.status_code == 200
    refs = [t["ref_no"] for t in r.json()["items"]]
    assert refs.index(critical["ref_no"]) < refs.index(high["ref_no"])
    item = next(t for t in r.json()["items"] if t["ref_no"] == critical["ref_no"])
    assert item["risk"] == "Critical"
    assert item["departments"] == ["BANK", "CYBER", "POLICE"]
    assert item["status"] == "New"
    assert item["district"] == "Gampaha"
    assert isinstance(item["age_hours"], int)

    police = (await desk.e.client.get("/desk/tickets?department=POLICE", headers=H)).json()
    police_refs = {t["ref_no"] for t in police["items"]}
    assert critical["ref_no"] in police_refs and high["ref_no"] not in police_refs
    crit = (await desk.e.client.get("/desk/tickets?risk=Critical", headers=H)).json()
    assert all(t["risk"] == "Critical" for t in crit["items"])
    by_type = (await desk.e.client.get("/desk/tickets?type=OTP", headers=H)).json()
    assert critical["ref_no"] not in {t["ref_no"] for t in by_type["items"]}


async def test_inbox_can_list_the_newest_ticket_first(desk: DEnv) -> None:
    # Phase 2 test run (TC-111): a new ticket should be easy to find at the top.
    critical = await file(desk, acted=True)
    high = await file(desk, acted=False)  # filed later, lower risk
    r = await desk.e.client.get("/desk/tickets?sort=newest", headers=H)
    assert r.status_code == 200
    refs = [t["ref_no"] for t in r.json()["items"]]
    assert refs[0] == high["ref_no"]
    assert refs.index(high["ref_no"]) < refs.index(critical["ref_no"])
    r = await desk.e.client.get("/desk/tickets?sort=oldest", headers=H)
    assert r.status_code == 422, "only the two listed orders exist"


# --- Detail -------------------------------------------------------------------------------------


async def test_detail_has_the_statement_but_no_identity(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    r = await desk.e.client.get(f"/desk/tickets/{tid}", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["ref_no"] == filed["ref_no"]
    assert body["statement_en"]
    assert body["departments"][0] == {"code": "BANK", "name": "Banking Fraud Desk", "lead": True}
    assert "boc-verify-lk.top" in body["message_masked"]
    assert body["identity_available"] is True
    assert body["timeline"][0]["action"] == "submitted"
    text = str(body)
    for secret in ("Nimal Perera", "199175012345", "771234567"):
        assert secret not in text


async def test_unknown_ticket_is_404(desk: DEnv) -> None:
    assert (await desk.e.client.get("/desk/tickets/999999999", headers=H)).status_code == 404


async def test_the_ai_summary_is_added_and_labelled(desk: DEnv) -> None:
    desk.ai = FakeComplaints(summary="Bank phishing; LKR loss reported.")
    filed = await file(desk)
    body = (
        await desk.e.client.get(
            f"/desk/tickets/{await ticket_id(desk, filed['ref_no'])}", headers=H
        )
    ).json()
    assert body["ai_summary"] == "Bank phishing; LKR loss reported."
    assert body["ai_summary_label"] == "AI summary"
    for request in desk.ai.requests:
        assert "199175012345" not in request and "Nimal Perera" not in request


async def test_a_ticket_is_created_even_when_the_summary_fails(desk: DEnv) -> None:
    desk.ai = FakeComplaints(fail={"summary"})
    filed = await file(desk)
    body = (
        await desk.e.client.get(
            f"/desk/tickets/{await ticket_id(desk, filed['ref_no'])}", headers=H
        )
    ).json()
    assert body["ai_summary"] is None


async def test_similar_tickets_share_an_indicator(desk: DEnv) -> None:
    first = await file(desk)
    second = await file(desk)
    tid = await ticket_id(desk, second["ref_no"])
    body = (await desk.e.client.get(f"/desk/tickets/{tid}", headers=H)).json()
    assert first["ref_no"] in {s["ref_no"] for s in body["similar"]}
    domain = next(i for i in body["indicators"] if "boc-verify-lk.top" in i["value"])
    assert domain["other_tickets"] >= 1


# --- Identity -----------------------------------------------------------------------------------


async def test_viewing_identity_is_logged_first(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    r = await desk.e.client.get(f"/desk/tickets/{tid}/identity", headers=H)
    assert r.status_code == 200
    assert r.json()["nic"] == "199175012345"
    assert r.json()["phone"] == "+94771234567"
    assert "identity_viewed" in await events(desk, tid)


async def test_deleted_identity_is_410(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    await desk.e.db.execute(
        delete(Complainant).where(Complainant.complaint_id == filed["complaint_id"])
    )
    assert (await desk.e.client.get(f"/desk/tickets/{tid}/identity", headers=H)).status_code == 410
    body = (await desk.e.client.get(f"/desk/tickets/{tid}", headers=H)).json()
    assert body["identity_available"] is False
    assert body["identity_deleted"] is True


# --- Actions ------------------------------------------------------------------------------------


async def test_status_moves_forward_only_and_closing_needs_an_outcome(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    url = f"/desk/tickets/{tid}"
    assert (
        await desk.e.client.patch(url, json={"status": "In review"}, headers=H)
    ).status_code == 200
    assert (await desk.e.client.patch(url, json={"status": "New"}, headers=H)).status_code == 409
    assert (await desk.e.client.patch(url, json={"status": "Closed"}, headers=H)).status_code == 422
    r = await desk.e.client.patch(url, json={"status": "Action taken"}, headers=H)
    assert r.json()["status"] == "Action taken"
    r = await desk.e.client.patch(url, json={"status": "Closed", "outcome": "resolved"}, headers=H)
    assert r.status_code == 200
    assert r.json()["status"] == "Closed" and r.json()["outcome"] == "resolved"
    assert (await events(desk, tid)).count("status_changed") == 3
    assert "closed" in await events(desk, tid)


async def test_a_new_ticket_can_be_closed_as_a_duplicate(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    url = f"/desk/tickets/{tid}"
    bad = await desk.e.client.patch(
        url, json={"status": "Closed", "outcome": "resolved"}, headers=H
    )
    assert bad.status_code == 409, "resolved needs the ticket to have been worked"
    ok = await desk.e.client.patch(
        url, json={"status": "Closed", "outcome": "duplicate"}, headers=H
    )
    assert ok.status_code == 200


async def test_department_labels(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    url = f"/desk/tickets/{tid}"
    assert (await desk.e.client.patch(url, json={"departments": []}, headers=H)).status_code == 422
    assert (
        await desk.e.client.patch(url, json={"departments": ["NAVY"]}, headers=H)
    ).status_code == 422
    r = await desk.e.client.patch(url, json={"departments": ["POLICE", "BANK", "INS"]}, headers=H)
    assert r.status_code == 200
    assert [d["code"] for d in r.json()["departments"]] == ["POLICE", "BANK", "INS"]
    assert "departments_changed" in await events(desk, tid)


async def test_notes_are_internal_and_logged(desk: DEnv) -> None:
    filed = await file(desk)
    tid = await ticket_id(desk, filed["ref_no"])
    r = await desk.e.client.post(
        f"/desk/tickets/{tid}/notes", json={"note": "Called the bank's fraud unit."}, headers=H
    )
    assert r.status_code == 201
    assert r.json()["action"] == "note_added"
    assert (
        await desk.e.client.post(f"/desk/tickets/{tid}/notes", json={"note": ""}, headers=H)
    ).status_code == 422
    timeline = (await desk.e.client.get(f"/desk/tickets/{tid}", headers=H)).json()["timeline"]
    assert timeline[-1]["note"] == "Called the bank's fraud unit."
    assert timeline[-1]["actor"] == f"{ADMIN_UID}@desk.test"


async def test_departments_list(desk: DEnv) -> None:
    r = await desk.e.client.get("/desk/departments", headers=H)
    assert r.status_code == 200
    assert [d["code"] for d in r.json()] == ["BANK", "INS", "POLICE", "CYBER"]


# --- Overview (US7) -----------------------------------------------------------------------------


async def test_stats_count_tickets_without_identity(desk: DEnv) -> None:
    before = (await desk.e.client.get("/desk/stats", headers=H)).json()
    await file(desk)
    await file(desk, acted=False)
    r = await desk.e.client.get("/desk/stats", headers=H)
    assert r.status_code == 200
    s = r.json()
    assert s["total"] == before["total"] + 2
    assert s["by_status"]["New"] == before["by_status"]["New"] + 2
    assert s["by_department"]["BANK"] == before["by_department"]["BANK"] + 2
    assert s["by_department"]["POLICE"] == before["by_department"]["POLICE"] + 1
    assert s["by_type"]["BNK"] == before["by_type"].get("BNK", 0) + 2
    assert s["by_district"]["Gampaha"] == before["by_district"].get("Gampaha", 0) + 2
    assert sum(d["count"] for d in s["by_day"]) == s["total"]
    assert any("boc-verify-lk.top" in i["value"] for i in s["top_indicators"])
    for secret in ("Nimal Perera", "199175012345", "771234567"):
        assert secret not in str(s)


async def test_stats_respect_the_date_range(desk: DEnv) -> None:
    await file(desk)
    r = await desk.e.client.get("/desk/stats?from=2020-01-01&to=2020-01-31", headers=H)
    assert r.json()["by_type"].get("BNK", 0) == 0
    assert len(r.json()["by_day"]) == 31
