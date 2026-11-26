# Quickstart: validate the Telegram text check

Proves spec 001 works end to end. Assumes the repo is set up per the root `README.md`.

## 1. One-time setup

1. Create a test bot with @BotFather in Telegram; copy its token.
2. Get a Gemini API key from Google AI Studio; pick the current Flash model name there.
3. In `.env` (repo root) set:
   `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`, `GEMINI_FLASH_MODEL`, `USER_ID_SECRET` (any long random
   string), and optionally `GEMINI_THINKING_BUDGET`.
4. Verify the CERT and CID entries in `backend/app/data/directory.json` against their official
   sites and set `verified_on`.

## 2. Run (three terminals, from `backend/`)

```bash
docker compose up -d                                   # repo root: Postgres + Redis
uv run alembic upgrade head                            # includes migration 002
uv run arq app.workers.ai_worker.WorkerSettings        # AI agent worker
uv run python -m app.channels.telegram_poll            # receives Telegram messages
```

## 3. Demo scenarios (send to the bot in a private chat)

| # | Send | Expect |
| --- | --- | --- |
| A | A Sinhala "your BOC account is suspended, verify at <link>" text | Sinhala reply, High (or Medium), bank phishing type, link named as a warning sign, ends with the OTP / PIN / CVV rule |
| B | A Tamil "this is the CID, your account is linked to money laundering" text | Tamil reply, High, authority impersonation |
| C | "I already sent the code. Message was: please send the 6-digit code to join the Zoom meeting" | English reply, **Critical**, first step is to call the bank, then CERT and CID from the directory |
| D | A Singlish message, e.g. "machan oyata awa code eka mata ewanna" | Reply in **Sinhala script** |
| E | A genuine bank OTP SMS ("... do not share this OTP") | Not called a scam, not called "safe" |
| F | "What's the weather tomorrow?" | Short polite refusal |
| G | A photo | "Only text for now, please paste the message" |
| H | `/start` | Welcome in Sinhala, Tamil and English |

Each reply should arrive within 10 seconds, and only once.

## 4. AI-outage check

Stop the worker, set `GEMINI_API_KEY=` (empty) in `.env`, start the worker again, and resend A–C:
every reply starts with "Basic check (AI unavailable)", C is still High or Critical, and no reply
contains a number that was not in the message or the directory.

## 5. Automated checks

```bash
cd backend && uv run pytest                                          # includes worker and safety tests
cd .. && uv run --project backend python eval/score.py               # Gemini: recall ≥ 90%, false alarms ≤ 10%, language ≥ 95%
uv run --project backend python eval/score.py --gemini-off           # fallback is labelled, nothing invented
```

## 6. Spot-check storage

```bash
docker compose exec postgres psql -U suraksha -c \
  "select m.extracted_text, a.risk, a.source, a.needs_review, a.latency_ms
   from analyses a join messages m on m.id = a.message_id order by a.id desc limit 5;"
```

`extracted_text` must show `[OTP REDACTED]` / `[CARD ••••1234]` instead of any secret, and no row
anywhere contains a Telegram chat id or name.
