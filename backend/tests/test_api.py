import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_analyser
from app.main import app


@pytest.fixture
def client():
    app.dependency_overrides[get_analyser] = lambda: None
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


def test_analyse_returns_new_verdict_fields(client: TestClient) -> None:
    body = client.post("/analyse", json={"text": "What's the weather?"}).json()
    assert body["verdict"]["reply_language"] == "en"
    assert body["verdict"]["off_topic"] is False  # rules-only checks never refuse
