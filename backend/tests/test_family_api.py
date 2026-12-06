"""The family alert routes and the email a check sends (app/api/family.py, app/family/).

Runs the real app over ASGI with the rolled-back `db` session, FakeAnalyser for the check and
FakeMailer for the mail server. Needs PostgreSQL; skipped when it is not running.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_mailer, get_session_opener, settings_dep
from app.config import Settings
from app.main import app
from app.models import Device, FamilyContact
from app.storage.devices import token_hash
from tests.factories import gemini
from tests.fakes import FakeAnalyser, FakeMailer
from tests.test_app_api import MEETING, Env, check, env, high_otp, register  # noqa: F401

KEY = Fernet.generate_key().decode()
SON = "son.perera@example.com"
DINNER = "See you at 7 for dinner"
URL = "/app/me/family-contact"


def settings(**over: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_timeout_s": 0.5,
        "identity_key": KEY,
        "smtp_host": "smtp.test",
        "mail_from": "alerts@example.org",
    }
    return Settings(**{**base, **over})


class FEnv:
    def __init__(self, e: Env) -> None:
        self.e = e
        self.mailer = FakeMailer()

    @property
    def client(self) -> Any:
        return self.e.client

    def subjects(self) -> list[str]:
        return [mail.subject for _, mail in self.mailer.sent]


@pytest.fixture
async def fenv(env: Env) -> AsyncIterator[FEnv]:  # noqa: F811
    f = FEnv(env)

    @asynccontextmanager
    async def _open() -> AsyncIterator[AsyncSession]:
        yield env.db  # work after the response uses the test's rolled-back session

    app.dependency_overrides[settings_dep] = lambda: settings()
    app.dependency_overrides[get_mailer] = lambda: f.mailer
    app.dependency_overrides[get_session_opener] = lambda: _open
    yield f


def auth(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


async def add_contact(f: FEnv, token: str, **over: Any) -> Any:
    body = {"name": "Appa", "email": SON, "lang": "en", **over}
    return await f.client.put(URL, json=body, headers=auth(token))


async def high_check(f: FEnv, token: str, text: str = MEETING) -> int:
    f.e.analyser = high_otp()
    r = await check(f.e, token, text=text)
    assert r.status_code == 200 and r.json()["risk"] == "High", r.text
    return r.json()["check_id"]


async def low_check(f: FEnv, token: str) -> int:
    f.e.analyser = FakeAnalyser(gemini(transcript=DINNER, scam_type="OK", risk="Low"))
    r = await check(f.e, token, text=DINNER)
    assert r.status_code == 200 and r.json()["risk"] == "Low", r.text
    return r.json()["check_id"]


# --- Setting, reading and removing the contact ---


async def test_adding_a_contact_emails_them_and_stores_it_encrypted(fenv: FEnv) -> None:
    token = await register(fenv.e)
    r = await add_contact(fenv, token)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "available": True,
        "contact": {"name": "Appa", "email": SON, "last_alert_at": None},
    }
    assert [to for to, _ in fenv.mailer.sent] == [SON]
    assert "Appa added you" in fenv.subjects()[0]

    stmt = (
        select(FamilyContact)
        .join(Device, Device.user_id == FamilyContact.user_id)
        .where(Device.token_hash == token_hash(token))
    )
    row = (await fenv.e.db.execute(stmt)).scalars().one()
    assert SON.encode() not in row.email_enc and b"Appa" not in row.name_enc

    r = await fenv.client.get(URL, headers=auth(token))
    assert r.json()["contact"]["email"] == SON


async def test_another_install_cannot_see_the_contact(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    other = await register(fenv.e)
    r = await fenv.client.get(URL, headers=auth(other))
    assert r.json() == {"available": True, "contact": None}
    assert (await fenv.client.get(URL)).status_code == 401


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"name": "Call 0771234567"}, "name"),
        ({"name": "http://evil.example"}, "name"),
        ({"email": "not-an-address"}, "email"),
        ({"email": f"{SON}\nBcc: x@example.com"}, "email"),
    ],
)
async def test_a_bad_name_or_address_is_refused_and_nothing_is_sent(
    fenv: FEnv, over: dict[str, str], field: str
) -> None:
    token = await register(fenv.e)
    r = await add_contact(fenv, token, **over)
    assert r.status_code == 422 and r.json() == {"field": field}
    assert fenv.mailer.sent == []
    assert (await fenv.client.get(URL, headers=auth(token))).json()["contact"] is None


async def test_the_contact_is_not_saved_when_the_first_email_fails(fenv: FEnv) -> None:
    token = await register(fenv.e)
    fenv.mailer.fail = True
    r = await add_contact(fenv, token)
    assert r.status_code == 502
    assert SON not in r.text
    assert (await fenv.client.get(URL, headers=auth(token))).json()["contact"] is None


async def test_without_email_set_up_the_app_is_told_and_nothing_is_stored(fenv: FEnv) -> None:
    app.dependency_overrides[settings_dep] = lambda: settings(smtp_host="")
    app.dependency_overrides[get_mailer] = lambda: None
    token = await register(fenv.e)
    r = await fenv.client.get(URL, headers=auth(token))
    assert r.json() == {"available": False, "contact": None}
    assert (await add_contact(fenv, token)).status_code == 503


async def test_changing_the_contact_is_limited_per_day(fenv: FEnv) -> None:
    token = await register(fenv.e)
    for _ in range(5):
        assert (await add_contact(fenv, token)).status_code == 200
    r = await add_contact(fenv, token)
    assert r.status_code == 429 and r.json()["notice"]
    assert len(fenv.mailer.sent) == 5


async def test_removing_the_contact_stops_the_emails(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    r = await fenv.client.delete(URL, headers=auth(token))
    assert r.status_code == 204
    assert (await fenv.client.get(URL, headers=auth(token))).json()["contact"] is None
    await high_check(fenv, token)
    assert len(fenv.mailer.sent) == 1  # only the first email from adding the contact


async def test_delete_my_data_removes_the_contact(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    r = await fenv.client.delete("/app/me/details", headers=auth(token))
    assert r.status_code == 204
    assert (await fenv.client.get(URL, headers=auth(token))).json()["contact"] is None


# --- The email a check sends ---


async def test_a_high_verdict_emails_the_contact_without_the_message(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    await high_check(fenv, token)
    assert len(fenv.mailer.sent) == 2
    to, mail = fenv.mailer.sent[1]
    assert to == SON
    assert "a scam message reached Appa's phone" in mail.subject
    assert "Type: account takeover (OTP or code scam)" in mail.body
    assert "6-digit code" not in mail.body and "Zoom" not in mail.body  # no message text
    r = await fenv.client.get(URL, headers=auth(token))
    assert r.json()["contact"]["last_alert_at"] is not None


async def test_several_scam_messages_in_a_row_are_one_email(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    await high_check(fenv, token)
    await high_check(fenv, token, text=f"{MEETING} now")
    assert len(fenv.mailer.sent) == 2  # the first email and one alert


async def test_a_low_verdict_sends_nothing(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    await low_check(fenv, token)
    assert len(fenv.mailer.sent) == 1


async def test_a_user_without_a_contact_sends_nothing(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await high_check(fenv, token)
    assert fenv.mailer.sent == []


async def test_a_mail_failure_does_not_break_the_check(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    fenv.mailer.fail = True
    await high_check(fenv, token)  # asserts the 200 and the verdict
    r = await fenv.client.get(URL, headers=auth(token))
    assert r.json()["contact"]["last_alert_at"] is None  # never "sent" when it was not


async def test_the_contact_is_still_told_when_saving_the_check_fails(
    fenv: FEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.mobile as mobile

    async def boom(*a: Any, **k: Any) -> int:
        raise RuntimeError("db down")

    token = await register(fenv.e)
    await add_contact(fenv, token)
    monkeypatch.setattr(mobile, "save_app_check", boom)
    fenv.e.analyser = high_otp()
    r = await check(fenv.e, token)
    assert r.status_code == 200 and r.json()["risk"] == "High"
    assert r.json()["check_id"] is None
    assert len(fenv.mailer.sent) == 2  # the first email and the alert


# --- "I clicked / shared / paid" ---


async def test_saying_i_paid_emails_the_contact_once(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    check_id = await high_check(fenv, token)
    url = f"/app/checks/{check_id}/family-alert"
    body = {"acted": "paid", "lang": "en"}
    r = await fenv.client.post(url, json=body, headers=auth(token))
    assert r.status_code == 202 and r.json() == {"sending": True}
    await fenv.client.post(url, json=body, headers=auth(token))
    acted = [s for s in fenv.subjects() if s.startswith("Urgent")]
    assert len(acted) == 1
    assert "Appa told Suraksha-Pay that they sent money" in fenv.mailer.sent[-1][1].body


async def test_acting_on_a_low_message_or_someone_elses_check_sends_nothing(fenv: FEnv) -> None:
    token = await register(fenv.e)
    await add_contact(fenv, token)
    body = {"acted": "clicked", "lang": "en"}
    low = await low_check(fenv, token)
    r = await fenv.client.post(f"/app/checks/{low}/family-alert", json=body, headers=auth(token))
    assert r.json() == {"sending": False}

    other = await register(fenv.e)
    theirs = await high_check(fenv, other)
    r = await fenv.client.post(f"/app/checks/{theirs}/family-alert", json=body, headers=auth(token))
    assert r.status_code == 404
    assert len(fenv.mailer.sent) == 1  # only the first email from adding the contact
