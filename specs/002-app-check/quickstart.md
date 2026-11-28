# Quickstart: validate spec 002

## Prerequisites

- `docker compose up -d` (PostgreSQL 5432, Redis 6380), from the repo root.
- `.env` with `GEMINI_API_KEY` and `GEMINI_FLASH_MODEL` (for the AI-on runs).
- Android emulator `suraksha_pixel` running, or a phone over USB.

## 1. Backend

From `backend/`:

```sh
uv run alembic upgrade head     # adds devices, messages.origin, the "app" channel
uv run pytest                   # all tests, including tests/test_app_api.py
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run uvicorn app.main:app --reload
```

Manual API check (another terminal):

```sh
curl -s -X POST localhost:8000/app/devices -H "content-type: application/json" \
  -d '{"platform":"android","lang":"en"}'
# → 201 {"device_token": "..."}

curl -s -X POST localhost:8000/app/check -H "content-type: application/json" \
  -H "authorization: Bearer <token>" \
  -d '{"text":"Share the 6-digit code to join the Zoom meeting","origin":"paste","lang":"en"}'
# → 200, risk "High", wording.headline "This is very likely a scam…"

curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8000/app/check \
  -H "content-type: application/json" -d '{"text":"hi","origin":"paste","lang":"en"}'
# → 401
```

Database check (SC-005): `devices.token_hash` is 64 hex characters and differs from the token;
`messages.extracted_text` shows masked secrets; no column holds the sender or the token.

## 2. App

From `mobile/` (once, because `expo-secure-store` is a native module):

```sh
pnpm install
pnpm android        # or Gradle installDebug, see mobile/README.md
adb reverse tcp:8000 tcp:8000
adb reverse tcp:8081 tcp:8081
pnpm start
```

| Scenario | Steps | Expected |
| --- | --- | --- |
| Real verdict (US1, SC-001) | Finish setup → Check a message → paste the English meeting-code text → Check | Within 10 s: High, OTP type, a quoted warning sign, the universal rule; no "Sample" note |
| Language (US1 #2, FR-010) | Settings → සිංහල, then check the same English text | Headline, type, warning signs and advice in Sinhala; quote stays English |
| Registration (US2, SC-002) | Fresh install, first check | No sign-in or code screen; one `devices` row appears |
| Re-register (US2 #3) | Delete the device row in the database, check again | Check succeeds; a new `devices` row exists |
| AI off (US3, SC-003) | Restart the API with `GEMINI_API_KEY=` empty, check | "Basic check (AI unavailable)" label, still High |
| Server down (US3 #3, SC-004) | Stop uvicorn, check | "Could not check" with Try again; text kept; no risk shown |
| Rate limit (US4) | Check 11 times within a minute | The 11th shows the "please wait" notice |
| Demo labels (FR-021) | From a real High verdict → Prepare my report → Approve | Draft and My reports show "Demo: nothing is sent yet" |
