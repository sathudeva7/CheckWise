"""The app API: /app/devices and /app/check (spec 002, contracts/app-api.md).

Runs the real app over ASGI in the test's event loop, with the `db` session (rolled back after
each test), fakeredis for the limits and FakeAnalyser for Gemini. Needs PostgreSQL; skipped
when it is not running.
"""

import re
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from fakeredis import FakeAsyncRedis
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_analyser, get_mailer, get_redis, settings_dep
from app.config import Settings
from app.data import load_directory, load_templates
from app.db import db_session
from app.main import app
from app.models import Device, Message
from app.pipeline.respond import build_notice
from app.storage.devices import token_hash
from tests.factories import gemini
from tests.fakes import FakeAnalyser

MEETING = "Please send me the 6-digit code to join the Zoom meeting"
OTP, PIN, CARD = "582913", "7364", "4111 1111 1111 1111"
WITH_SECRETS = f"{MEETING}. My OTP is {OTP}, PIN {PIN}, card {CARD}."
UNIVERSAL_EN = "no bank, police officer or CBSL will ever ask for your OTP, PIN or CVV"

DIRECTORY = load_directory(require_verified=False)
_PHONE_LIKE = re.compile(r"\+?\d[\d\s-]{6,}\d")


class Env:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.redis = FakeAsyncRedis()
        self.analyser: FakeAnalyser | None = None
        self.client: AsyncClient
        self.baseline: dict[Any, int] = {}  # rows already in the local database before the test


@pytest.fixture
async def env(db: AsyncSession) -> AsyncIterator[Env]:
    e = Env(db)

    async def _db() -> AsyncIterator[AsyncSession]:
        yield db

    app.dependency_overrides[db_session] = _db
    app.dependency_overrides[get_redis] = lambda: e.redis
    app.dependency_overrides[get_analyser] = lambda: e.analyser
    app.dependency_overrides[settings_dep] = lambda: Settings(gemini_timeout_s=0.5)
    # No test reaches a mail server, whatever the developer's .env holds (family alert).
    app.dependency_overrides[get_mailer] = lambda: None
    for model in (Device, Message):
        e.baseline[model] = int(await db.scalar(select(func.count()).select_from(model)) or 0)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        e.client = c
        yield e
    app.dependency_overrides.clear()


async def register(e: Env, lang: str = "en") -> str:
    r = await e.client.post("/app/devices", json={"platform": "android", "lang": lang})
    assert r.status_code == 201, r.text
    return r.json()["device_token"]


async def check(e: Env, token: str | None, **body: Any) -> Any:
    payload: dict[str, Any] = {"text": MEETING, "origin": "paste", "lang": "en", **body}
    headers = {"authorization": f"Bearer {token}"} if token is not None else {}
    return await e.client.post("/app/check", json=payload, headers=headers)


async def count(e: Env, model: Any) -> int:
    """Rows this test added (the local database may already hold rows from manual runs)."""
    total = int(await e.db.scalar(select(func.count()).select_from(model)) or 0)
    return total - e.baseline[model]


def high_otp() -> FakeAnalyser:
    return FakeAnalyser(
        gemini(
            transcript=MEETING,
            scam_type="OTP",
            risk="High",
            requested_action="share_code",
            red_flags=[{"flag": "Asks for your code", "evidence": "send me the 6-digit code"}],
        )
    )


# --- Registration (foundational, US2) ---


async def test_register_returns_a_token(env: Env) -> None:
    token = await register(env)
    assert len(token) >= 43
    assert await count(env, Device) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"platform": "android", "lang": "en", "phone": "0771234567"},
        {"platform": "android", "lang": "en", "name": "Kamala"},
        {"platform": "windows", "lang": "en"},
        {"platform": "android", "lang": "fr"},
    ],
)
async def test_register_refuses_personal_data_and_bad_values(
    env: Env, body: dict[str, str]
) -> None:
    r = await env.client.post("/app/devices", json=body)
    assert r.status_code == 422
    assert await count(env, Device) == 0


async def test_iphone_install_registers_and_records_its_platform(env: Env) -> None:
    """Spec 003 FR-002: iPhone installs register like Android ones.

    data-model.md devices.platform.
    """
    r = await env.client.post("/app/devices", json={"platform": "ios", "lang": "ta"})
    assert r.status_code == 201, r.text
    assert await count(env, Device) == 1
    assert await env.db.scalar(select(Device.platform).order_by(Device.id.desc())) == "ios"
    checked = await check(env, r.json()["device_token"])
    assert checked.status_code == 200


async def test_android_install_still_records_android(env: Env) -> None:
    await register(env)
    assert await env.db.scalar(select(Device.platform).order_by(Device.id.desc())) == "android"


async def test_plain_token_is_never_stored(env: Env) -> None:
    token = await register(env)
    r = await check(env, token)
    assert r.status_code == 200
    dump = await env.db.scalar(
        text(
            "select string_agg(t, ' ') from ("
            " select row_to_json(d)::text t from devices d union all"
            " select row_to_json(u)::text from users u union all"
            " select row_to_json(m)::text from messages m) x"
        )
    )
    assert token not in (dump or "")


# --- US1: check a pasted message ---


async def test_check_returns_contract_shape(env: Env) -> None:
    env.analyser = high_otp()
    token = await register(env)
    r = await check(env, token)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["risk"] == "High"
    assert body["source"] == "gemini"
    assert body["scam_type"] == "OTP"
    assert body["lang"] == "en"
    assert isinstance(body["check_id"], int)
    w = body["wording"]
    assert w["basic_label"] is None
    assert w["headline"].startswith("This is very likely a scam")
    assert w["offer_report"] is True
    assert w["universal_rule"].endswith(UNIVERSAL_EN + ".")
    assert 1 <= len(w["flags"]) <= 3
    for f in w["flags"]:
        assert f["evidence"] in body["redacted_text"]
    assert set(body) >= {
        "check_id", "risk", "source", "uncertain", "off_topic", "scam_type", "bank_first",
        "user_acted", "redacted_text", "lang", "wording",
    }  # fmt: skip


async def test_check_wording_follows_requested_language(env: Env) -> None:
    env.analyser = high_otp()
    token = await register(env)
    body = (await check(env, token, lang="si")).json()
    assert body["lang"] == "si"
    assert env.analyser.seen is not None and env.analyser.seen.flag_language == "si"
    t = load_templates("si")
    w = body["wording"]
    assert re.search(r"[඀-෿]", w["headline"]), "the headline is in Sinhala script"
    assert w["headline"] == t["verdict_high"]
    assert w["type_label"] == t["type.OTP"]
    assert w["universal_rule"] == t["universal_rule"]


async def test_secrets_are_masked_everywhere(env: Env) -> None:
    env.analyser = high_otp()
    token = await register(env)
    body = (await check(env, token, text=WITH_SECRETS)).json()
    seen = env.analyser.seen
    assert seen is not None and seen.text is not None
    stored = await env.db.scalar(select(Message.extracted_text).order_by(Message.id.desc()))
    for secret in (OTP, PIN, CARD, CARD.replace(" ", "")):
        assert secret not in body["redacted_text"]
        assert secret not in seen.text
        assert secret not in (stored or "")


async def test_sender_and_device_hits_are_not_stored(env: Env) -> None:
    token = await register(env)
    r = await check(env, token, sender="Amma Kandy", device_hits=["meeting_code", "urgency"])
    assert r.status_code == 200
    dump = await env.db.scalar(
        text(
            "select string_agg(t, ' ') from ("
            " select row_to_json(m)::text t from messages m union all"
            " select row_to_json(a)::text from analyses a) x"
        )
    )
    assert "Amma" not in (dump or "")


async def test_device_hits_cannot_lower_a_risk(env: Env) -> None:
    token = await register(env)
    plain = (await check(env, token)).json()
    hinted = (await check(env, token, device_hits=["genuine_bank_alert", "ok"])).json()
    assert hinted["risk"] == plain["risk"] == "High"


async def test_phone_classifier_flag_raises_low_to_uncertain(env: Env) -> None:
    """Spec 006: `model.scam` in device_hits means the phone's classifier flagged the message."""
    dinner = "See you at 7 for dinner, bring the cake"
    env.analyser = FakeAnalyser(gemini(transcript=dinner, risk="Low"))
    token = await register(env)
    plain = (await check(env, token, text=dinner)).json()
    flagged = (await check(env, token, text=dinner, device_hits=["model.scam"])).json()
    assert plain["risk"] == "Low" and not plain["uncertain"]
    assert flagged["risk"] == "Medium" and flagged["uncertain"]
    t = load_templates("en")
    assert flagged["wording"]["headline"] == t["verdict_uncertain"]
    assert flagged["wording"]["advice"] == t["verify_steps"]
    assert "safe" not in flagged["wording"]["headline"].lower().replace("safely", "")


async def test_phone_classifier_weak_flag_does_not_raise(env: Env) -> None:
    """Spec 006 T038: `model.check` means "worth checking", not "the phone says scam"."""
    dinner = "See you at 7 for dinner, bring the cake"
    env.analyser = FakeAnalyser(gemini(transcript=dinner, risk="Low"))
    token = await register(env)
    weak = (await check(env, token, text=dinner, device_hits=["model.check"])).json()
    assert weak["risk"] == "Low" and not weak["uncertain"]


async def test_origin_is_stored(env: Env) -> None:
    token = await register(env)
    await check(env, token, origin="whatsapp")
    assert await env.db.scalar(select(Message.origin).order_by(Message.id.desc())) == "whatsapp"


@pytest.mark.parametrize("origin", ["share", "automation"])
async def test_iphone_origins_are_stored(env: Env, origin: str) -> None:
    """Spec 003: share and the iPhone automation are stored as their origin (data-model.md
    messages.origin)."""
    token = await register(env)
    r = await check(env, token, origin=origin)
    assert r.status_code == 200, r.text
    assert await env.db.scalar(select(Message.origin).order_by(Message.id.desc())) == origin


@pytest.mark.parametrize(
    "body",
    [
        {"text": ""},
        {"text": "   "},
        {"text": "x" * 4001},
        {"origin": "email"},
        {"lang": "fr"},
        {"extra": 1},
    ],
)
async def test_bad_check_is_refused_without_calling_the_ai(env: Env, body: dict[str, Any]) -> None:
    env.analyser = high_otp()
    token = await register(env)
    r = await check(env, token, **body)
    assert r.status_code == 422
    assert env.analyser.calls == 0
    assert await count(env, Message) == 0


async def test_4000_characters_is_accepted(env: Env) -> None:
    token = await register(env)
    r = await check(env, token, text=(MEETING + " ") * 70 + "x" * (4000 - 70 * (len(MEETING) + 1)))
    assert r.status_code == 200


async def test_off_topic_text_gets_only_the_notice(env: Env) -> None:
    env.analyser = FakeAnalyser(gemini(transcript="hello", is_received_message=False))
    token = await register(env)
    body = (await check(env, token, text="hello")).json()
    assert body["off_topic"] is True
    w = body["wording"]
    assert w["notice"] and w["headline"] is None and w["flags"] == []


@pytest.mark.parametrize("lang", ["en", "si", "ta"])
async def test_no_invented_contact_and_never_safe(env: Env, lang: str) -> None:
    allowed = {re.sub(r"\D", "", p) for c in DIRECTORY for p in c.phones}
    token = await register(env)
    texts = [MEETING, "See you at 7", "I already sent the code. " + MEETING, "Is this real?"]
    for t in texts:
        body = (await check(env, token, text=t, lang=lang)).json()
        w = body["wording"]
        strings = [v for v in w.values() if isinstance(v, str)] + [f["text"] for f in w["flags"]]
        joined = " ".join(strings)
        for number in _PHONE_LIKE.findall(joined):
            assert re.sub(r"\D", "", number) in allowed, f"number not from directory: {number}"
        for c in w["contacts"]:
            assert any(c["org"] == d.org for d in DIRECTORY)
        # "check it safely" / "unsafe" are fine; calling the message safe is not.
        assert not re.search(r"\b(is|looks|it's|100%) safe\b", joined.lower())


async def test_critical_only_from_code_with_bank_step(env: Env) -> None:
    acted = "I already sent the code. " + MEETING
    env.analyser = FakeAnalyser(
        gemini(transcript=acted, scam_type="OTP", risk="High", user_acted=True)
    )
    token = await register(env)
    body = (await check(env, token, text=acted)).json()
    assert body["risk"] == "Critical"
    assert body["bank_first"] is True
    assert body["wording"]["bank_step"]


# --- US2: tokens ---


@pytest.mark.parametrize("header", [None, "", "Bearer", "Bearer nope", "Basic abc"])
async def test_missing_or_unknown_token_is_refused(env: Env, header: str | None) -> None:
    await register(env)
    headers = {"authorization": header} if header is not None else {}
    r = await env.client.post(
        "/app/check", json={"text": MEETING, "origin": "paste", "lang": "en"}, headers=headers
    )
    assert r.status_code == 401
    assert r.json() == {"detail": "unknown device"}
    assert await count(env, Message) == 0


async def test_check_updates_last_seen(env: Env) -> None:
    token = await register(env)
    mine = {"h": token_hash(token)}
    await env.db.execute(
        text("update devices set last_seen_at = now() - interval '1 day' where token_hash = :h"),
        mine,
    )
    await check(env, token)
    age = await env.db.scalar(
        text("select now() - last_seen_at from devices where token_hash = :h"), mine
    )
    assert age is not None and age.total_seconds() < 60


# --- US3: the AI is unavailable ---


@pytest.mark.parametrize(
    "make",
    [lambda: None, lambda: FakeAnalyser(fail=True), lambda: FakeAnalyser(gemini(), delay=2)],
)
async def test_ai_unavailable_gives_labelled_basic_check(
    env: Env, make: Callable[[], FakeAnalyser | None]
) -> None:
    env.analyser = make()
    token = await register(env)
    body = (await check(env, token)).json()
    assert body["source"] == "rules_only"
    assert body["wording"]["basic_label"].startswith("⚠️ Basic check (AI unavailable)")
    assert body["risk"] == "High"


async def test_check_still_answers_when_saving_fails(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.mobile as mobile

    async def boom(*a: Any, **k: Any) -> int:
        raise RuntimeError("db down")

    monkeypatch.setattr(mobile, "save_app_check", boom)
    token = await register(env)
    r = await check(env, token)
    assert r.status_code == 200
    assert r.json()["check_id"] is None
    assert r.json()["risk"] == "High"


# --- US4: limits ---


async def test_eleventh_check_in_a_minute_is_refused(env: Env) -> None:
    env.analyser = high_otp()
    token = await register(env)
    for _ in range(10):
        assert (await check(env, token)).status_code == 200
    r = await check(env, token, lang="ta")
    assert r.status_code == 429
    assert r.json()["notice"] == build_notice("slow_down", "ta")
    assert env.analyser.calls == 10


async def test_limit_is_per_device(env: Env) -> None:
    a, b = await register(env), await register(env)
    for _ in range(10):
        await check(env, a)
    assert (await check(env, a)).status_code == 429
    assert (await check(env, b)).status_code == 200


async def test_eleventh_registration_in_an_hour_is_refused(env: Env) -> None:
    for _ in range(10):
        await register(env)
    r = await env.client.post("/app/devices", json={"platform": "android", "lang": "si"})
    assert r.status_code == 429
    assert r.json()["notice"]
    assert await count(env, Device) == 10
    keys = [k.decode() for k in await env.redis.keys("*")]
    assert keys and all("127.0.0.1" not in k for k in keys)


# --- Spec 007: follow-up questions on a High verdict (FR-003) ---


async def test_a_high_verdict_asks_the_follow_up_questions_for_its_type(env: Env) -> None:
    from app.complaints.data import load_followups

    token = await register(env)
    env.analyser = high_otp()
    body = (await check(env, token)).json()
    assert body["risk"] == "High"
    keys = [f["key"] for f in body["wording"]["followups"]]
    assert keys == list(load_followups().by_type["OTP"])
    texts = [f["text"] for f in body["wording"]["followups"]]
    english = load_templates("en")
    assert texts == [english[f"followup.{k}"] for k in keys]


async def test_low_and_off_topic_verdicts_ask_no_follow_up_questions(env: Env) -> None:
    token = await register(env)
    env.analyser = FakeAnalyser(gemini(transcript="See you at 7", scam_type="OK", risk="Low"))
    body = (await check(env, token, text="See you at 7")).json()
    assert body["wording"]["followups"] == []


# --- Spec 007 US3: what to do, and who to report to (FR-002, FR-006) ---


def test_every_scam_type_has_reviewed_what_to_do_text() -> None:
    from app.schemas import ScamType

    for lang in ("en", "si", "ta"):
        t = load_templates(lang)
        for s in ScamType:
            if s is ScamType.OK:
                assert f"todo.{s.value}" not in t
            else:
                assert t.get(f"todo.{s.value}", "").strip(), f"{lang} todo.{s.value}"
                assert not re.search(r"\b(is|looks|it's) safe\b", t[f"todo.{s.value}"], re.I)


async def test_a_high_verdict_says_what_to_do_and_who_to_report_to(env: Env) -> None:
    from app.complaints.routing import route
    from app.schemas import ScamType

    token = await register(env)
    env.analyser = high_otp()
    w = (await check(env, token)).json()["wording"]
    english = load_templates("en")
    assert w["todo"] == english["todo.OTP"]
    assert [d["code"] for d in w["report_to"]] == route(ScamType.OTP, {})
    assert w["report_to"][0]["name"] == english[f"dept.{w['report_to'][0]['code']}"]


async def test_low_verdicts_have_no_report_to_card(env: Env) -> None:
    token = await register(env)
    env.analyser = FakeAnalyser(gemini(transcript="See you at 7", scam_type="OK", risk="Low"))
    w = (await check(env, token, text="See you at 7")).json()["wording"]
    assert w["report_to"] == []
    assert w["todo"] is None


# --- What to do after the user acted: the playbook in the check reply ---


async def test_a_covered_scam_type_gets_its_steps_with_the_check(env: Env) -> None:
    token = await register(env)
    env.analyser = high_otp()
    book = (await check(env, token)).json()["wording"]["playbook"]
    english = load_templates("en")
    assert book["open"] == english["playbook.open"]
    assert {frozenset(p["when"]) for p in book["plans"]} == {
        frozenset({"shared_code"}),
        frozenset({"sent_money"}),
        frozenset({"sent_money", "shared_code"}),
    }
    for plan in book["plans"]:
        assert plan["steps"][0]["action"] == "call_bank"  # constitution IV
        for step in plan["steps"]:
            assert step["title"] == english[f"step.{step['key']}.title"]
            assert not _PHONE_LIKE.search(step["title"] + " " + step["body"])
            assert not re.search(r"\bsafe\b", step["title"] + " " + step["body"], re.I)


async def test_the_steps_follow_the_message_the_user_checked(env: Env) -> None:
    token = await register(env)
    text = "Hi, please send me the WhatsApp code you got by SMS"
    env.analyser = FakeAnalyser(gemini(transcript=text, scam_type="OTP", risk="High"))
    book = (await check(env, token, text=text)).json()["wording"]["playbook"]
    shared = next(p for p in book["plans"] if p["when"] == ["shared_code"])
    assert "whatsapp_reregister" in [s["key"] for s in shared["steps"]]


async def test_no_playbook_for_low_checks_or_other_scam_types(env: Env) -> None:
    token = await register(env)
    env.analyser = FakeAnalyser(gemini(transcript="See you at 7", scam_type="OK", risk="Low"))
    assert (await check(env, token, text="See you at 7")).json()["wording"]["playbook"] is None
    job = "Earn money liking videos, pay a small fee to start"
    env.analyser = FakeAnalyser(gemini(transcript=job, scam_type="JOB", risk="High"))
    assert (await check(env, token, text=job)).json()["wording"]["playbook"] is None


@pytest.mark.parametrize("lang", ["si", "ta"])
async def test_no_english_steps_for_a_language_without_its_own(env: Env, lang: str) -> None:
    from app.data import template_keys

    token = await register(env)
    env.analyser = high_otp()
    book = (await check(env, token, lang=lang)).json()["wording"]["playbook"]
    translated = "step.report.title" in template_keys(lang)
    assert (book is not None) == translated
