# Quickstart: validate the complaint desk (spec 007)

These are the run steps to prove the feature works end to end. API shapes are in
`contracts/`, and the tables are in `data-model.md`.

## Prerequisites

- Docker Desktop running: `docker compose up -d` from the repo root (Postgres, and Redis on port
  6380).
- `.env` at the repo root with the existing `GEMINI_API_KEY`, `GEMINI_FLASH_MODEL` and
  `USER_ID_SECRET`, plus the new settings:
  - `IDENTITY_KEY`: a Fernet key, made with
    `uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`;
  - `DESK_AUTH=dev` for local runs, or `firebase` together with `FIREBASE_PROJECT_ID`.
- Dashboard `.env.local`: `VITE_DESK_AUTH=dev`, or the `VITE_FIREBASE_*` values.
- The Android emulator or a phone with the dev build (`pnpm android` from `mobile/`), with
  `adb reverse tcp:8000 tcp:8000` and `adb reverse tcp:8081 tcp:8081`.

## 1. Backend

From `backend/`:

```
uv run alembic upgrade head
uv run python scripts/seed_desk.py          # demo admin officers (prints their dev uids)
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run uvicorn app.main:app --reload
```

Expected: all tests pass, with no database tests skipped (Docker is running). The key test
files are:

| Test file | Proves |
| --- | --- |
| `tests/test_routing.py` | SC-004: every scam type × every follow-up combination gives the table's departments |
| `tests/test_complaint_fields.py` | Field validation (amount, date, NIC, phone, last4) |
| `tests/test_intake.py` | A candidate without an exact quote is dropped; skipped fields stay empty; the helper stops at 10 questions; a timeout switches to form mode |
| `tests/test_draft.py` | A draft with a digit outside a placeholder, or with an unknown placeholder, is rejected and the template is used |
| `tests/test_complaints_api.py` | Prefill from the check; the draft_hash mismatch gets 409; consent is required; the 3-per-day limit; resume; Low or OK reports need chosen departments |
| `tests/test_identity_privacy.py` | SC-009: the recorded Gemini requests never contain the test name, NIC, phone or district; identity is stored encrypted; delete removes it |
| `tests/test_desk_api.py` | 401 without a token, 403 for an unknown or inactive officer; filters and order; status transitions; `identity_viewed` is written before the details are returned; stats |

## 2. Helper accuracy (SC-002, SC-003)

From the repo root:

```
uv run --project backend python eval/complaints/score.py
```

It runs the 20 scripted conversations in `eval/complaints/cases.jsonl` (en, si, ta, Singlish and
Tanglish) against the real Gemini model. Expected:
- 0 statements containing a fact that is not in the confirmed fields;
- at least 90% of stated facts land in the right field;
- a median of 6 helper questions or fewer.

`--gemini-off` checks that every case completes in form mode with the label.

On the free Gemini plan (15 requests per minute), the script waits `--gap 5` seconds between
calls, so the run takes about 5 minutes. A call refused with 429 shows as "AI unavailable"
for that case; rerun after a minute. Use `--timeout 20` when Gemini is slow, to measure
understanding rather than speed (the app itself keeps the 8 s limit).

## 3. Authority Desk

From `dashboard/`:

```
pnpm install
pnpm lint && pnpm format:check && pnpm test && pnpm build
pnpm dev
```

Open the dev URL and sign in as a seeded admin. Expected:
- the demo notice is on every page, including sign-in;
- the seeded tickets are listed with Critical first, and the filters work.

## 4. End to end on the emulator (the demo script)

1. Send a scam SMS:
   `adb emu sms send 0771234567 "BOC: your account is suspended, verify at http://boc-verify-lk.top"`.
2. The alert appears. Open it. The verdict shows the scam type, the "what to do" text, three
   follow-up questions and "Report to".
3. Answer yes to "opened the link", "entered a card number or code" and "sent or lost money".
   The verdict becomes Critical with "Call your bank first" on top.
4. Tap "Report this". The form shows the scam type, the message, the link and the time already
   filled in.
5. Type "they took 25000 from my BOC account last night". Confirm the bank, the amount and the
   date. Type the last 4 digits and skip the transaction reference.
6. Fill in the identity screen and turn on consent. On review, read both statements, then tap
   "Approve and send". A reference SP-2026-… is shown.
7. In the Authority Desk, the ticket appears at the top within 10 seconds (SC-005), labelled
   Banking, Cyber and Police. Open it:
   - the AI summary appears;
   - "View details" adds an "identity viewed" entry to the timeline.
8. Set the status to In review, add a note, then set Action taken.
9. Reopen the app → "My reports" shows "Action taken" in the app's language. The note is not
   shown.
10. Settings → "Delete my details". In the Authority Desk, the ticket now says "The complainant
    deleted their details".

**AI-down variant**: set `GEMINI_API_KEY` to an invalid value, restart the API and repeat steps
4–6. The form shows "Basic form (AI unavailable)", and the statement is the template statement.

## 5. Mobile checks

From `mobile/`:

```
pnpm typecheck && pnpm test
```

These cover the follow-up answers, the complaint screens' state, the citizen status mapping, and
that the strings exist in en, si and ta with no "safe".
