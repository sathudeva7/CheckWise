import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_analyser, get_queue, settings_dep
from app.config import Settings
from app.main import app
from tests.fakes import FakeQueue


@pytest.fixture
def queue() -> FakeQueue:
    return FakeQueue()


@pytest.fixture
def client(queue: FakeQueue):
    app.dependency_overrides[get_queue] = lambda: queue
    app.dependency_overrides[get_analyser] = lambda: None
    app.dependency_overrides[settings_dep] = lambda: Settings(telegram_webhook_secret="s3cret")
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_analyse_without_gemini_gives_labelled_basic_check(client: TestClient) -> None:
    r = client.post("/analyse", json={"text": "Share the code to join the Zoom meeting"})
    body = r.json()
    assert r.status_code == 200
    assert body["verdict"]["source"] == "rules_only"
    assert body["verdict"]["risk"] == "High"
    assert "Basic check (AI unavailable)" in body["reply"]


def test_telegram_webhook_rejects_bad_secret(client: TestClient, queue: FakeQueue) -> None:
    r = client.post(
        "/webhooks/telegram",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )
    assert r.status_code == 401
    assert queue.jobs == []


def test_telegram_webhook_enqueues_with_good_secret(client: TestClient, queue: FakeQueue) -> None:
    r = client.post(
        "/webhooks/telegram",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret"},
    )
    assert r.status_code == 200
    assert queue.jobs == [("process_update", ("tg", {"update_id": 1}), {"_job_id": "tg-1"})]


def test_telegram_webhook_rejects_update_without_id(client: TestClient, queue: FakeQueue) -> None:
    r = client.post(
        "/webhooks/telegram", json={"x": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret"}
    )
    assert r.status_code == 400
    assert queue.jobs == []


def test_telegram_webhook_fails_closed_without_configured_secret(queue: FakeQueue) -> None:
    app.dependency_overrides[get_queue] = lambda: queue
    app.dependency_overrides[settings_dep] = lambda: Settings(telegram_webhook_secret="")
    try:
        r = TestClient(app).post("/webhooks/telegram", json={"update_id": 1})
        assert r.status_code == 503
    finally:
        app.dependency_overrides.clear()


def test_analyse_returns_new_verdict_fields(client: TestClient) -> None:
    body = client.post("/analyse", json={"text": "What's the weather?"}).json()
    assert body["verdict"]["reply_language"] == "en"
    assert body["verdict"]["off_topic"] is False  # rules-only checks never refuse
