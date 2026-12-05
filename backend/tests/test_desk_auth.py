"""Authority Desk sign-in (spec 007 FR-025, SC-006; research R9).

Every /desk route needs a verified Firebase ID token (or `dev:<uid>` in dev mode) for an active
officer in the allow-list. The system refuses, not the web page.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import desk_auth
from app.api.deps import get_complaint_ai, settings_dep
from app.config import Settings
from app.main import app
from app.models import Officer, OfficerRole
from tests.fakes_complaints import FakeComplaints
from tests.test_app_api import Env, env  # noqa: F401  (env is a fixture)
from tests.test_complaints_api import KEY

ADMIN_UID = "test-admin-uid"
INACTIVE_UID = "test-inactive-uid"


async def add_officer(db: AsyncSession, uid: str, *, active: bool = True) -> Officer:
    officer = Officer(
        firebase_uid=uid,
        org="Authority Desk (demo)",
        role=OfficerRole.ADMIN,
        email=f"{uid}@desk.test",
        active=active,
    )
    db.add(officer)
    await db.flush()
    return officer


def dev(uid: str) -> dict[str, str]:
    return {"authorization": f"Bearer dev:{uid}"}


class DEnv:
    def __init__(self, e: Env) -> None:
        self.e = e
        self.ai = FakeComplaints()
        self.settings = Settings(gemini_timeout_s=0.5, identity_key=KEY, desk_auth="dev")


@pytest.fixture
async def denv(env: Env) -> AsyncIterator[DEnv]:  # noqa: F811
    d = DEnv(env)
    app.dependency_overrides[settings_dep] = lambda: d.settings
    app.dependency_overrides[get_complaint_ai] = lambda: d.ai
    await add_officer(env.db, ADMIN_UID)
    await add_officer(env.db, INACTIVE_UID, active=False)
    yield d


async def test_no_token_is_401(denv: DEnv) -> None:
    for path in ("/desk/me", "/desk/tickets", "/desk/tickets/1", "/desk/departments"):
        r = await denv.e.client.get(path)
        assert r.status_code == 401, path


async def test_a_malformed_token_is_401(denv: DEnv) -> None:
    r = await denv.e.client.get("/desk/me", headers={"authorization": "Bearer nonsense"})
    assert r.status_code == 401


async def test_unknown_or_inactive_officer_is_403(denv: DEnv) -> None:
    assert (await denv.e.client.get("/desk/me", headers=dev("nobody"))).status_code == 403
    assert (await denv.e.client.get("/desk/me", headers=dev(INACTIVE_UID))).status_code == 403


async def test_an_active_officer_is_let_in(denv: DEnv) -> None:
    r = await denv.e.client.get("/desk/me", headers=dev(ADMIN_UID))
    assert r.status_code == 200
    assert r.json() == {"email": f"{ADMIN_UID}@desk.test", "role": "admin"}


async def test_dev_tokens_are_refused_in_firebase_mode(denv: DEnv) -> None:
    denv.settings = Settings(desk_auth="firebase", firebase_project_id="demo-project")
    r = await denv.e.client.get("/desk/me", headers=dev(ADMIN_UID))
    assert r.status_code == 401


async def test_firebase_tokens_are_verified(denv: DEnv, monkeypatch: pytest.MonkeyPatch) -> None:
    denv.settings = Settings(desk_auth="firebase", firebase_project_id="demo-project")
    seen: list[tuple[str, str]] = []

    def fake_verify(token: str, project_id: str) -> desk_auth.FirebaseUser:
        seen.append((token, project_id))
        if token != "good-token":
            raise ValueError("bad signature")
        return desk_auth.FirebaseUser(uid=ADMIN_UID, email=None)

    monkeypatch.setattr(desk_auth, "verify_firebase_uid", fake_verify)
    ok = await denv.e.client.get("/desk/me", headers={"authorization": "Bearer good-token"})
    assert ok.status_code == 200
    bad = await denv.e.client.get("/desk/me", headers={"authorization": "Bearer forged"})
    assert bad.status_code == 401
    assert seen[0] == ("good-token", "demo-project")


async def test_firebase_mode_without_a_project_fails_closed(denv: DEnv) -> None:
    denv.settings = Settings(desk_auth="firebase", firebase_project_id="")
    r = await denv.e.client.get("/desk/me", headers={"authorization": "Bearer anything"})
    assert r.status_code == 503


# --- Open sign-up for the competition demo (DESK_OPEN_SIGNUP) ---

NEW_UID = "test-signup-uid"


def firebase(open_signup: bool) -> Settings:
    return Settings(
        desk_auth="firebase", firebase_project_id="demo-project", desk_open_signup=open_signup
    )


def accept_any(monkeypatch: pytest.MonkeyPatch, uid: str, email: str | None) -> None:
    def fake_verify(token: str, project_id: str) -> desk_auth.FirebaseUser:
        return desk_auth.FirebaseUser(uid=uid, email=email)

    monkeypatch.setattr(desk_auth, "verify_firebase_uid", fake_verify)


TOKEN = {"authorization": "Bearer firebase-token"}


async def test_open_sign_up_lets_a_new_firebase_user_in_once(
    denv: DEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    denv.settings = firebase(open_signup=True)
    accept_any(monkeypatch, NEW_UID, "new.officer@desk.test")
    first = await denv.e.client.get("/desk/me", headers=TOKEN)
    assert first.status_code == 200
    assert first.json() == {"email": "new.officer@desk.test", "role": "admin"}
    again = await denv.e.client.get("/desk/tickets", headers=TOKEN)
    assert again.status_code == 200
    rows = (await denv.e.db.scalars(select(Officer).where(Officer.firebase_uid == NEW_UID))).all()
    assert len(rows) == 1 and rows[0].active
    assert rows[0].org == desk_auth.SIGNUP_ORG


async def test_closed_sign_up_keeps_unknown_users_out(
    denv: DEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    denv.settings = firebase(open_signup=False)
    accept_any(monkeypatch, NEW_UID, "new.officer@desk.test")
    r = await denv.e.client.get("/desk/me", headers=TOKEN)
    assert r.status_code == 403


async def test_open_sign_up_never_turns_a_disabled_officer_back_on(
    denv: DEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    denv.settings = firebase(open_signup=True)
    accept_any(monkeypatch, INACTIVE_UID, "inactive@desk.test")
    r = await denv.e.client.get("/desk/me", headers=TOKEN)
    assert r.status_code == 403


async def test_open_sign_up_does_not_apply_to_dev_tokens(denv: DEnv) -> None:
    denv.settings = Settings(identity_key=KEY, desk_auth="dev", desk_open_signup=True)
    r = await denv.e.client.get("/desk/me", headers=dev("somebody-new"))
    assert r.status_code == 403


def test_dev_mode_never_starts_in_production() -> None:
    with pytest.raises(RuntimeError):
        Settings(env="production", desk_auth="dev").check_safe_to_start()
    Settings(env="production", desk_auth="firebase").check_safe_to_start()


async def test_the_complaint_ai_override_is_unused_here(denv: DEnv) -> None:
    assert denv.ai.calls["extract"] == 0
