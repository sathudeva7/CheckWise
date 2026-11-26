# Implementation Plan: Text scam check on Telegram

**Branch**: `001-telegram-text-check` | **Date**: 2026-11-27 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-telegram-text-check/spec.md`

## Summary

A citizen sends a text message to the Telegram bot and gets one reply, within 10 seconds, in
Sinhala, Tamil or English: the risk level, the scam type in plain words, up to three quoted warning
signs and the next step, with bank-first steps when they say they already acted. Technically this
fills in the stubs the scaffold left: the Gemini analysis call (one call, schema-enforced, 8 s
limit), the AI agent worker that turns a Telegram update into a check and a reply, a polling runner
for the demo, reply-language selection, new reply templates, and storage of each check. The
deterministic pipeline (redact, extract, rules, guard, fallback) already exists and is reused
unchanged except for two small additions (`off_topic`, `reply_language`).

## Technical Context

**Language/Version**: Python 3.12 (backend). The dashboard is untouched.

**Primary Dependencies**: FastAPI, arq (Redis queue), `google-genai` 3.6 (Gemini), `python-telegram-bot`
22.8 (Bot API client only; no framework dispatcher), SQLAlchemy 2 async + Alembic, pydantic 2.

**Storage**: PostgreSQL (users, messages, analyses; migration 002 adds 4 columns to `analyses`);
Redis for the queue, de-duplication markers and rate-limit counters.

**Testing**: pytest with fakes for Gemini, Telegram and Redis (`fakeredis`); worker tests run the
real pipeline. Storage tests use the CI Postgres service and skip locally when it is down. Eval
scorer for accuracy and language.

**Target Platform**: Linux or macOS host (laptop for the recorded demo; Cloud Run optional).

**Project Type**: Web service + background worker + chat bot.

**Performance Goals**: median ≤ 10 s, p95 ≤ 15 s from message to reply (SC-001); latency budget in
[research.md R11](research.md).

**Constraints**: Gemini hard limit 8 s, one reply, no retry; free-tier Gemini quota; no personal
identifiers stored; replies in plain text only.

**Scale/Scope**: demo and test set: a few dozen users, ~100 test messages.

No NEEDS CLARIFICATION remain: both spec questions were answered on 2026-11-27, and all technical
unknowns are resolved in [research.md](research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | How this plan complies | Status |
| --- | --- | --- |
| I. Gemini at the core | Gemini does the analysis (R1); model name from config | Pass |
| II. Code decides, the model advises | Schema-enforced output; guard unchanged (Critical by code, rules raise only, evidence checks); new `off_topic` can never refuse when rules or indicators fire (R2) | Pass |
| III. Never invent, never pretend | Invalid / slow Gemini → labelled basic check, one reply (R1, spec FR-008); indicator filter unchanged; test that the database holds no invented values | Pass |
| IV. Bank first; contacts only from the directory | Reply order fixed in [contracts/telegram-bot.md](contracts/telegram-bot.md); new templates contain no numbers (existing test enforces) | Pass |
| V. Untrusted input, minimal data | Content delimited as untrusted (contract); redact before Gemini and DB; HMAC user id, no chat id or names stored (R7); webhook secret unchanged; plain-text replies | Pass |
| VI. The user approves every filing | No filing in this feature; `offer_report` only asks | Pass (n/a) |
| VII. Tested safety, measured accuracy | Worker tests for every contract row; eval adds language check; ≥ 30-sample set (R12) | Pass |
| VIII. Simple and on time | No intent router, no sessions, no Pro, polling instead of a tunnel; one schema field instead of an extra call | Pass |

**Post-design re-check (after Phase 1)**: all eight still pass. One deviation from the project
document, not from the constitution: the Gemini JSON gains `is_received_message` (R2). It is
recorded in the data model and the contract.

## Project Structure

### Documentation (this feature)

```text
specs/001-telegram-text-check/
├── spec.md
├── plan.md              # this file
├── research.md          # decisions R1–R12
├── data-model.md        # schema, table and Redis-key changes
├── quickstart.md        # end-to-end validation guide
├── contracts/
│   ├── telegram-bot.md      # update handling and reply structure
│   ├── gemini-analysis.md   # request / response of the one Gemini call
│   └── jobs-and-http.md     # queue job, webhook, /analyse, polling runner
├── checklists/requirements.md
└── tasks.md             # next: /speckit-tasks
```

### Source Code (files this feature adds or changes)

```text
backend/
├── app/
│   ├── config.py                    # + USER_ID_SECRET, GEMINI_THINKING_BUDGET
│   ├── schemas/analysis.py          # + is_received_message; Verdict + off_topic, reply_language; VerdictFlag
│   ├── pipeline/
│   │   ├── analyse.py               # build the real Gemini call (R1)
│   │   ├── rules.py                 # rule flags carry a template key instead of English text (R10)
│   │   ├── guard.py                 # set off_topic (R2); enrichment flags carry a template key
│   │   ├── language.py              # NEW: reply language from script + Gemini (R6)
│   │   ├── respond.py               # type line, off-topic reply, flag.* and bank_note templates, Singlish→si / Tanglish→ta
│   │   └── check.py                 # pass reply_language through
│   ├── channels/                    # NEW
│   │   ├── telegram.py              # parse update → inbound message; send reply; typing action
│   │   └── telegram_poll.py         # long-polling runner for dev / demo (R4)
│   ├── workers/ai_worker.py         # process_update: contract rows 1–6, store, reply once (R5, R8, R9)
│   ├── workers/queue.py             # job id rule tg-<update_id>
│   ├── api/webhooks.py              # enqueue with _job_id
│   ├── storage/checks.py            # NEW: save user / message / analysis (R9)
│   ├── models/tables.py             # analyses + needs_review, bank_first, indicators, prompt_version
│   └── data/templates/en.json       # + welcome, text_only, off_topic, slow_down, group_redirect, type.*, flag.*, bank_note
├── migrations/versions/…_002_check_fields.py
└── tests/
    ├── test_analyse.py              # Gemini request built correctly; parsed / text fallback (fake client)
    ├── test_language.py
    ├── test_ai_worker.py            # every row of contracts/telegram-bot.md
    └── test_storage_checks.py       # nothing unmasked or invented reaches the DB
eval/
├── score.py                         # + reply-language metric
└── samples/                         # ≥ 30 samples (content work, R12)
```

**Structure Decision**: keep the existing `backend/` service layout from the scaffold. New
Telegram-specific code goes in a new `app/channels/` package so WhatsApp can be added beside it in
the pilot without touching the pipeline.

## Delivery order (for /speckit-tasks)

1. Schema + guard + language + respond changes (pure code, test-first) — unblocks everything.
2. Gemini call (`analyse.py`) with a fake client in tests; then one live smoke test with a real key.
3. Storage (migration 002, `storage/checks.py`).
4. Telegram channel + worker + polling runner; worker tests against the contract.
5. Templates: English in code review; Sinhala and Tamil from the language teammate (parallel from day one).
6. Test set to ≥ 30 samples (parallel from day one) and the scorer's language metric.
7. Quickstart run-through, including the AI-outage check.

## Complexity Tracking

No constitution violations to justify.
