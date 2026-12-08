"""A "busy" answer from Google is tried again (app/gemini_client.py). No real calls."""

import asyncio
from typing import Any

import httpx
import pytest
from google.genai import errors

from app import gemini_client
from app.config import Settings
from app.gemini_client import generate, make_client

BUSY = {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}}
ANSWER = {"candidates": [{"content": {"role": "model", "parts": [{"text": "hello"}]}}]}


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """The same number of tries, without the pauses between them."""
    quick = gemini_client.RETRY.model_copy(
        update={"initial_delay": 0.0, "max_delay": 0.0, "jitter": 0.0}
    )
    monkeypatch.setattr(gemini_client, "RETRY", quick)


class Google:
    """Answers each request with the next status in the list (the last one repeats)."""

    def __init__(self, *statuses: int) -> None:
        self.statuses = list(statuses)
        self.requests = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        status = self.statuses[min(self.requests, len(self.statuses) - 1)]
        self.requests += 1
        return httpx.Response(status, json=ANSWER if status == 200 else BUSY)


async def ask(google: Google) -> Any:
    settings = Settings(gemini_api_key="k", gemini_flash_model="flash-model")
    async with httpx.AsyncClient(transport=httpx.MockTransport(google)) as http:
        client = make_client(settings, http_client=http)
        return await client.aio.models.generate_content(model="flash-model", contents="hi")


@pytest.mark.parametrize("status", [500, 502, 503, 504])
async def test_a_busy_answer_is_tried_again(status: int) -> None:
    google = Google(status, status, 200)
    response = await ask(google)
    assert response.text == "hello"
    assert google.requests == 3


async def test_it_gives_up_after_four_tries() -> None:
    google = Google(503)
    with pytest.raises(errors.ServerError):
        await ask(google)
    assert google.requests == 4


@pytest.mark.parametrize("status", [400, 403, 429])
async def test_other_errors_are_not_tried_again(status: int) -> None:
    # A bad request or a used-up quota gives the same answer the next second.
    google = Google(status)
    with pytest.raises(errors.ClientError):
        await ask(google)
    assert google.requests == 1


async def test_the_callers_time_limit_still_ends_the_tries(monkeypatch: pytest.MonkeyPatch) -> None:
    slow = gemini_client.RETRY.model_copy(update={"initial_delay": 5.0, "max_delay": 5.0})
    monkeypatch.setattr(gemini_client, "RETRY", slow)
    google = Google(503)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(ask(google), timeout=0.5)
    assert google.requests == 1


@pytest.mark.parametrize("module", ["app.pipeline.analyse", "app.complaints.gemini"])
def test_the_check_and_the_helper_both_use_it(module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    made: list[Settings] = []
    target = importlib.import_module(module)
    monkeypatch.setattr(target, "make_client", lambda s: made.append(s))
    cls = getattr(target, "GeminiAnalyser", None) or target.GeminiComplaints
    settings = Settings(gemini_api_key="k", gemini_flash_model="flash-model")
    cls(settings)
    assert made == [settings]


class Slow:
    """A fake client: each request follows the next (seconds, answer or error) in the list."""

    def __init__(self, *plan: tuple[float, str | Exception]) -> None:
        self.plan = plan
        self.sent = 0
        self.cancelled = 0
        self.aio = self
        self.models = self

    async def generate_content(self, **_: Any) -> str | Exception:
        seconds, outcome = self.plan[self.sent]
        self.sent += 1
        try:
            await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture
def quick_backup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_client, "BACKUP_AFTER_S", 0.05)


@pytest.mark.usefixtures("quick_backup")
async def test_a_quick_answer_needs_one_request() -> None:
    client = Slow((0, "first"))
    assert await generate(client, model="m") == "first"
    assert client.sent == 1


@pytest.mark.usefixtures("quick_backup")
async def test_a_slow_request_gets_a_backup_and_the_first_answer_wins() -> None:
    client = Slow((30, "first"), (0, "second"))
    assert await generate(client, model="m") == "second"
    await asyncio.sleep(0)
    assert (client.sent, client.cancelled) == (2, 1)


@pytest.mark.usefixtures("quick_backup")
async def test_a_failed_backup_does_not_lose_the_first_answer() -> None:
    client = Slow((0.2, "first"), (0, RuntimeError("busy")))
    assert await generate(client, model="m") == "first"


@pytest.mark.usefixtures("quick_backup")
async def test_a_quick_failure_is_raised_without_a_backup() -> None:
    client = Slow((0, RuntimeError("bad request")))
    with pytest.raises(RuntimeError, match="bad request"):
        await generate(client, model="m")
    assert client.sent == 1


@pytest.mark.usefixtures("quick_backup")
async def test_when_both_fail_the_error_is_raised() -> None:
    client = Slow((0.2, RuntimeError("first")), (0, RuntimeError("second")))
    with pytest.raises(RuntimeError, match="first"):
        await generate(client, model="m")


@pytest.mark.usefixtures("quick_backup")
async def test_the_time_limit_stops_both_requests() -> None:
    client = Slow((30, "first"), (30, "second"))
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(generate(client, model="m"), timeout=0.3)
    await asyncio.sleep(0)
    assert (client.sent, client.cancelled) == (2, 2)
