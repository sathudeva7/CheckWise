"""The app's complaint routes (spec 007 contracts/app-complaints.md; US1, FR-007..FR-022).

Runs the real app over ASGI with the rolled-back `db` session, FakeAnalyser for the check and
FakeComplaints for the complaint helper. Needs PostgreSQL; skipped when it is not running.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.api.deps import get_complaint_ai, settings_dep
from app.config import Settings
from app.main import app
from app.models import Case, Complaint
from tests.factories import gemini
from tests.fakes import FakeAnalyser
from tests.fakes_complaints import FakeComplaints, values
from tests.test_app_api import Env, check, env, register  # noqa: F401  (env is a fixture)

KEY = Fernet.generate_key().decode()
BNK_TEXT = "BOC: your account is suspended, verify at http://boc-verify-lk.top"
NIMAL = {
    "name": "Nimal Perera",
    "nic": "199175012345",
    "phone": "0771234567",
    "district": "Gampaha",
    "consent": True,
}


class CEnv:
    def __init__(self, e: Env) -> None:
        self.e = e
        self.ai = FakeComplaints()
        self.key = KEY

    @property
    def client(self) -> Any:
        return self.e.client


@pytest.fixture
async def cenv(env: Env) -> AsyncIterator[CEnv]:  # noqa: F811
    c = CEnv(env)
    app.dependency_overrides[settings_dep] = lambda: Settings(
        gemini_timeout_s=0.5, identity_key=c.key
    )
    app.dependency_overrides[get_complaint_ai] = lambda: c.ai
    yield c


def high_bnk() -> FakeAnalyser:
    return FakeAnalyser(
        gemini(
            transcript=BNK_TEXT,
            scam_type="BNK",
            risk="High",
            requested_action="click_link",
            red_flags=[
                {"flag": "Fake bank link", "evidence": "verify at http://boc-verify-lk.top"}
            ],
        )
    )


def low_ok() -> FakeAnalyser:
    return FakeAnalyser(gemini(transcript="See you at 7 for dinner", scam_type="OK", risk="Low"))


def auth(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


async def a_check(c: CEnv, token: str, analyser: FakeAnalyser, text: str = BNK_TEXT) -> int:
    c.e.analyser = analyser
    r = await check(c.e, token, text=text, origin="sms")
    assert r.status_code == 200, r.text
    check_id = r.json()["check_id"]
    assert check_id is not None
    return check_id


ACTED = {"opened_link": True, "shared_code": True, "sent_money": True}


async def start(c: CEnv, token: str, check_id: int, **body: Any) -> Any:
    payload: dict[str, Any] = {"check_id": check_id, "followups": ACTED, "departments": None}
    payload.update(body)
    return await c.client.post("/app/complaints", json=payload, headers=auth(token))


async def post(c: CEnv, token: str, path: str, body: Any = None) -> Any:
    return await c.client.post(path, json=body, headers=auth(token))


async def put(c: CEnv, token: str, path: str, body: Any) -> Any:
    return await c.client.put(path, json=body, headers=auth(token))


def field(view: dict[str, Any], key: str) -> dict[str, Any]:
    return next(f for f in view["fields"] if f["key"] == key)


async def file_complaint(c: CEnv, token: str) -> dict[str, Any]:
    """Start, fill every required field through the form, add identity, review and submit."""
    cid = await a_check(c, token, high_bnk())
    view = (await start(c, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    r = await put(
        c,
        token,
        f"{path}/fields",
        {
            "values": {
                "what_happened": "I opened the link and typed my card number",
                "amount_lost": "25000",
                "date_lost": "2026-11-30",
                "payment_method": "card",
                "bank": "BOC",
                "card_last4": "1234",
                "account_hijacked": "other",
            }
        },
    )
    assert r.status_code == 200, r.text
    await post(c, token, f"{path}/answer", {"skip": {"field": "transaction_ref"}})
    assert (await put(c, token, f"{path}/identity", NIMAL)).status_code == 204
    review = (await post(c, token, f"{path}/review")).json()
    r = await post(
        c, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    assert r.status_code == 201, r.text
    return {"complaint_id": view["complaint_id"], "check_id": cid, **r.json()}


# --- Start ------------------------------------------------------------------------------------


async def test_start_prefills_from_the_check_and_sets_critical_by_code(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    r = await start(cenv, token, cid)
    assert r.status_code == 201, r.text
    view = r.json()
    assert view["status"] == "collecting"
    assert view["mode"] == "helper"
    assert view["risk"] == "Critical", "High + the user acted"
    assert view["bank_first"] is True
    assert [d["code"] for d in view["departments"]] == ["BANK", "CYBER", "POLICE"]
    assert view["departments"][0]["lead"] is True
    assert field(view, "scam_type")["state"] == "confirmed"
    assert field(view, "scam_type")["by"] == "prefill"
    assert "boc-verify-lk.top" in field(view, "message")["value"]
    assert field(view, "amount_lost")["state"] == "empty"
    assert view["question"]["field"] == "what_happened"


async def test_without_an_acted_answer_the_risk_stays_high(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid, followups={"opened_link": False})).json()
    assert view["risk"] == "High"
    assert [d["code"] for d in view["departments"]] == ["BANK", "CYBER"]


async def test_unknown_or_someone_elses_check_is_404(cenv: CEnv) -> None:
    mine = await register(cenv.e)
    theirs = await register(cenv.e)
    cid = await a_check(cenv, theirs, high_bnk())
    assert (await start(cenv, mine, cid)).status_code == 404
    assert (await start(cenv, mine, 999_999_999)).status_code == 404


async def test_followup_keys_must_belong_to_the_scam_type(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    r = await start(cenv, token, cid, followups={"installed_app": True})
    assert r.status_code == 422


async def test_a_second_start_resumes_the_same_complaint(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    first = await start(cenv, token, cid)
    second = await start(cenv, token, cid)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["complaint_id"] == first.json()["complaint_id"]


# --- Helper turns -----------------------------------------------------------------------------


async def test_answer_confirm_change_skip(cenv: CEnv) -> None:
    cenv.ai = FakeComplaints(
        extract=values(("amount_lost", "25000", "25000"), ("bank", "BOC", "BOC"))
    )
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"

    r = await post(cenv, token, f"{path}/answer", {"text": "they took 25000 from my BOC account"})
    assert r.status_code == 200, r.text
    view = r.json()
    assert field(view, "what_happened")["state"] == "confirmed"
    assert field(view, "amount_lost")["state"] == "pending"
    assert field(view, "bank")["display"] == "Bank of Ceylon"

    view = (await post(cenv, token, f"{path}/answer", {"confirm": {"field": "amount_lost"}})).json()
    assert field(view, "amount_lost") | {"state": "confirmed", "by": "helper"} == field(
        view, "amount_lost"
    )
    view = (
        await post(cenv, token, f"{path}/answer", {"change": {"field": "bank", "value": "PEOPLES"}})
    ).json()
    assert field(view, "bank")["value"] == "PEOPLES"
    view = (
        await post(cenv, token, f"{path}/answer", {"skip": {"field": "transaction_ref"}})
    ).json()
    assert field(view, "transaction_ref")["state"] == "skipped"
    assert field(view, "transaction_ref")["value"] is None


async def test_an_invalid_change_is_422_with_a_notice(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    r = await post(
        cenv,
        token,
        f"/app/complaints/{view['complaint_id']}/answer",
        {"change": {"field": "amount_lost", "value": "lots"}},
    )
    assert r.status_code == 422
    assert "rupees" in r.json()["notice"]


async def test_the_answer_body_takes_exactly_one_shape(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    r = await post(
        cenv,
        token,
        f"/app/complaints/{view['complaint_id']}/answer",
        {"text": "hi", "skip": {"field": "bank"}},
    )
    assert r.status_code == 422


# --- Review, identity, submit -----------------------------------------------------------------


async def test_submit_creates_one_ticket_with_the_routed_departments(cenv: CEnv) -> None:
    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    assert filed["ref_no"].startswith("SP-")
    assert filed["status"] == "received"
    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == filed["ref_no"]))
    assert case is not None
    assert case.departments == ["BANK", "CYBER", "POLICE"]
    assert case.risk == "Critical"
    assert case.district == "Gampaha"
    assert case.not_judged_scam is False
    complaint = await cenv.e.db.get(Complaint, filed["complaint_id"])
    assert complaint is not None
    assert complaint.status == "submitted"
    assert complaint.approved_at is not None and complaint.submitted_at is not None


async def test_submit_needs_identity_and_consent(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    no_consent = {**NIMAL, "consent": False}
    assert (await put(cenv, token, f"{path}/identity", no_consent)).status_code == 422
    review = (await post(cenv, token, f"{path}/review")).json()
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    assert r.status_code == 422


async def test_a_stale_draft_hash_is_refused_with_the_new_text(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/identity", NIMAL)
    old = (await post(cenv, token, f"{path}/review")).json()
    # Changing a field during review rebuilds the statement: a new hash.
    r = await put(cenv, token, f"{path}/fields", {"values": {"amount_lost": "30000"}})
    assert r.status_code == 200
    new = (await post(cenv, token, f"{path}/review")).json()
    assert new["draft_hash"] != old["draft_hash"]
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": old["draft_hash"], "approve": True}
    )
    assert r.status_code == 409
    assert r.json()["draft_hash"] == new["draft_hash"]
    assert "LKR 30,000" in r.json()["statement_en"]


async def test_submit_requires_approve_true(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/identity", NIMAL)
    review = (await post(cenv, token, f"{path}/review")).json()
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": False}
    )
    assert r.status_code == 422


async def test_starting_again_on_a_submitted_check_is_409_with_its_reference(cenv: CEnv) -> None:
    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    r = await start(cenv, token, filed["check_id"])
    assert r.status_code == 409
    assert r.json()["ref_no"] == filed["ref_no"]


async def test_the_fourth_complaint_in_a_day_is_refused(cenv: CEnv) -> None:
    token = await register(cenv.e)
    for _ in range(3):
        await file_complaint(cenv, token)
    cid = await a_check(cenv, token, high_bnk())
    r = await start(cenv, token, cid)
    assert r.status_code == 429
    assert "tomorrow" in r.json()["notice"]


async def test_discarding_an_unfinished_complaint(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    r = await cenv.client.delete(f"/app/complaints/{view['complaint_id']}", headers=auth(token))
    assert r.status_code == 204
    again = await start(cenv, token, cid)
    assert again.status_code == 201, "a new complaint can be started"


# --- Low or "not a scam" checks (FR-022) -----------------------------------------------------


async def test_a_low_check_needs_chosen_departments(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, low_ok(), text="See you at 7 for dinner")
    assert (await start(cenv, token, cid, followups={})).status_code == 422
    r = await start(cenv, token, cid, followups={}, departments=["POLICE"])
    assert r.status_code == 201, r.text
    assert [d["code"] for d in r.json()["departments"]] == ["POLICE"]


async def test_a_high_check_cannot_choose_departments(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    assert (await start(cenv, token, cid, departments=["INS"])).status_code == 422


async def test_a_low_check_ticket_is_marked_not_judged_a_scam(cenv: CEnv) -> None:
    token = await register(cenv.e)
    cid = await a_check(cenv, token, low_ok(), text="See you at 7 for dinner")
    view = (await start(cenv, token, cid, followups={}, departments=["POLICE"])).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/fields", {"values": {"what_happened": "I think it is a scam"}})
    await put(cenv, token, f"{path}/identity", NIMAL)
    review = (await post(cenv, token, f"{path}/review")).json()
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    assert r.status_code == 201, r.text
    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == r.json()["ref_no"]))
    assert case is not None and case.not_judged_scam is True


async def test_departments_list_for_the_picker(cenv: CEnv) -> None:
    token = await register(cenv.e)
    r = await cenv.client.get("/app/departments?lang=en", headers=auth(token))
    assert r.status_code == 200
    assert r.json() == [
        {"code": "BANK", "name": "Banking Fraud Desk"},
        {"code": "INS", "name": "Insurance Fraud Desk"},
        {"code": "POLICE", "name": "Police Cyber Crime Desk"},
        {"code": "CYBER", "name": "Cyber Incident Desk"},
    ]


# --- Cleanup (FR-020) -------------------------------------------------------------------------


async def test_unfinished_complaints_are_deleted_after_seven_days(cenv: CEnv) -> None:
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    from app.storage.complaints import cleanup_unfinished

    token = await register(cenv.e)
    old = (await start(cenv, token, await a_check(cenv, token, high_bnk()))).json()["complaint_id"]
    fresh = (await start(cenv, token, await a_check(cenv, token, high_bnk()))).json()[
        "complaint_id"
    ]
    filed = await file_complaint(cenv, token)
    week_ago = datetime.now(UTC) - timedelta(days=8)
    await cenv.e.db.execute(
        update(Complaint)
        .where(Complaint.id.in_([old, filed["complaint_id"]]))
        .values(updated_at=week_ago)
    )
    await cleanup_unfinished(cenv.e.db)
    cenv.e.db.expire_all()
    assert await cenv.e.db.get(Complaint, old) is None
    assert await cenv.e.db.get(Complaint, fresh) is not None
    assert await cenv.e.db.get(Complaint, filed["complaint_id"]) is not None, "submitted stays"


# --- Basic form when the AI is unavailable (US6, FR-014) ----------------------------------------


async def test_a_gemini_failure_switches_to_the_labelled_basic_form(cenv: CEnv) -> None:
    cenv.ai = FakeComplaints(fail={"extract"})
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    r = await post(cenv, token, f"{path}/answer", {"text": "they took 25000 from me"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "form"
    assert body["mode_label"] == "Basic form (AI unavailable)"
    assert body["question"] is None
    assert field(body, "what_happened")["state"] == "confirmed", "the answer is kept"
    # It stays in form mode, and the statement is the template.
    again = (await start(cenv, token, cid)).json()
    assert again["mode"] == "form"
    review = (await post(cenv, token, f"{path}/review")).json()
    assert review["statement_source"] == "template"


# --- AI-suggested department (US3, FR-005) ----------------------------------------------------


@pytest.mark.parametrize(("suggested", "stored"), [("INS", "INS"), ("BANK", None)])
async def test_a_suggested_department_never_changes_the_routing(
    cenv: CEnv, suggested: str, stored: str | None
) -> None:
    cenv.ai = FakeComplaints(statement_en="I lost money.", suggested_department=suggested)
    token = await register(cenv.e)
    cid = await a_check(cenv, token, high_bnk())
    view = (await start(cenv, token, cid)).json()
    path = f"/app/complaints/{view['complaint_id']}"
    await put(cenv, token, f"{path}/identity", NIMAL)
    review = (await post(cenv, token, f"{path}/review")).json()
    r = await post(
        cenv, token, f"{path}/submit", {"draft_hash": review["draft_hash"], "approve": True}
    )
    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == r.json()["ref_no"]))
    assert case is not None
    assert case.suggested_department == stored
    assert case.departments == ["BANK", "CYBER", "POLICE"]


# --- My reports (US4, FR-035) -------------------------------------------------------------------


async def test_my_reports_lists_own_complaints_with_citizen_status(cenv: CEnv) -> None:
    from sqlalchemy import update

    from app.models import CaseEvent, CaseStatus

    token = await register(cenv.e)
    other = await register(cenv.e)
    first = await file_complaint(cenv, token)
    second = await file_complaint(cenv, token)
    theirs = await file_complaint(cenv, other)
    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == first["ref_no"]))
    assert case is not None
    await cenv.e.db.execute(
        update(Case).where(Case.id == case.id).values(status=CaseStatus.IN_REVIEW)
    )
    cenv.e.db.add(
        CaseEvent(case_id=case.id, actor="admin", action="note_added", note="SECRET NOTE")
    )
    await cenv.e.db.flush()

    r = await cenv.client.get("/app/reports", headers=auth(token))
    assert r.status_code == 200
    reports = r.json()
    refs = [x["ref_no"] for x in reports]
    assert refs == [second["ref_no"], first["ref_no"]], "own complaints, newest first"
    assert theirs["ref_no"] not in refs
    mine = next(x for x in reports if x["ref_no"] == first["ref_no"])
    assert mine["status"] == "looking"
    assert mine["status_text"] == "Being looked at"
    assert mine["departments"] == [
        "Banking Fraud Desk",
        "Cyber Incident Desk",
        "Police Cyber Crime Desk",
    ]
    assert mine["details_deleted"] is False
    assert "SECRET NOTE" not in r.text
    assert "summary" not in r.text.lower()


@pytest.mark.parametrize(
    ("status", "citizen"),
    [
        ("New", "received"),
        ("In review", "looking"),
        ("Action taken", "action"),
        ("Closed", "closed"),
    ],
)
async def test_every_ticket_status_maps_to_a_citizen_status(
    cenv: CEnv, status: str, citizen: str
) -> None:
    from sqlalchemy import update

    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    await cenv.e.db.execute(
        update(Case).where(Case.ref_no == filed["ref_no"]).values(status=status)
    )
    reports = (await cenv.client.get("/app/reports", headers=auth(token))).json()
    assert reports[0]["status"] == citizen


async def _move(cenv: CEnv, ref_no: str, *moves: str) -> None:
    """Move a ticket the way the desk does: a `status_changed` event per step."""
    from sqlalchemy import update

    from app.models import CaseEvent

    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == ref_no))
    assert case is not None
    current = case.status.value
    for target in moves:
        cenv.e.db.add(
            CaseEvent(
                case_id=case.id,
                actor="admin",
                action="status_changed",
                note=f"{current} -> {target}",
            )
        )
        current = target
    await cenv.e.db.execute(update(Case).where(Case.id == case.id).values(status=current))
    await cenv.e.db.flush()


async def test_report_detail_shows_steps_statement_and_advice_but_no_notes(cenv: CEnv) -> None:
    from app.models import CaseEvent

    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    await _move(cenv, filed["ref_no"], "In review")
    case = await cenv.e.db.scalar(select(Case).where(Case.ref_no == filed["ref_no"]))
    assert case is not None
    cenv.e.db.add(
        CaseEvent(case_id=case.id, actor="admin", action="note_added", note="SECRET NOTE")
    )
    await cenv.e.db.flush()

    r = await cenv.client.get(f"/app/reports/{filed['ref_no']}", headers=auth(token))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ref_no"] == filed["ref_no"]
    assert d["status"] == "looking"
    assert [(s["status"], s["done"], s["current"]) for s in d["steps"]] == [
        ("received", True, False),
        ("looking", True, True),
        ("action", False, False),
        ("closed", False, False),
    ]
    assert d["steps"][0]["at"] is not None and d["steps"][1]["at"] is not None
    assert d["steps"][2]["at"] is None
    assert d["statement_en"]
    assert d["advice"], "the scam type's advice from the templates"
    assert "bank" in d["wait_advice"]
    assert "SECRET NOTE" not in r.text
    assert "summary" not in r.text.lower()
    assert "Nimal" not in r.text and "199175012345" not in r.text


async def test_a_step_skipped_on_the_way_to_closed_is_left_out(cenv: CEnv) -> None:
    token = await register(cenv.e)
    filed = await file_complaint(cenv, token)
    await _move(cenv, filed["ref_no"], "Closed")
    d = (await cenv.client.get(f"/app/reports/{filed['ref_no']}", headers=auth(token))).json()
    assert [(s["status"], s["current"]) for s in d["steps"]] == [
        ("received", False),
        ("closed", True),
    ]
    assert all(s["done"] and s["at"] for s in d["steps"])


async def test_reports_follow_the_language_the_app_asks_for(cenv: CEnv) -> None:
    """Switching language in Settings changes "My reports" at once, not after the next check."""
    from app.data import load_templates

    token = await register(cenv.e)  # the server last saw English
    filed = await file_complaint(cenv, token)
    ref = filed["ref_no"]
    si, en = load_templates("si"), load_templates("en")

    listed = (await cenv.client.get("/app/reports?lang=si", headers=auth(token))).json()
    assert listed[0]["status_text"] == si["report_status.received"]
    d = (await cenv.client.get(f"/app/reports/{ref}?lang=si", headers=auth(token))).json()
    assert d["status_text"] == si["report_status.received"]
    assert d["steps"][0]["text"] == si["report_status.received"]
    assert d["wait_advice"] == si["report_wait"].format(bank_note=si["bank_note"])

    # Without ?lang the saved language is still used.
    d = (await cenv.client.get(f"/app/reports/{ref}", headers=auth(token))).json()
    assert d["status_text"] == en["report_status.received"]
    r = await cenv.client.get(f"/app/reports/{ref}?lang=fr", headers=auth(token))
    assert r.status_code == 422


async def test_someone_elses_report_is_404(cenv: CEnv) -> None:
    token = await register(cenv.e)
    other = await register(cenv.e)
    theirs = await file_complaint(cenv, other)
    r = await cenv.client.get(f"/app/reports/{theirs['ref_no']}", headers=auth(token))
    assert r.status_code == 404
    r = await cenv.client.get("/app/reports/SP-2026-999999", headers=auth(token))
    assert r.status_code == 404
