---
description: "Tasks for spec 001: text scam check on Telegram (Dec 1 milestone)"
---

# Tasks: Text scam check on Telegram

**Input**: `specs/001-telegram-text-check/` — plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. The constitution (principle VII) requires an automated test for every safety
rule and test-first work on safety-critical code. Write each test task before the implementation
task it covers and confirm it fails first.

**Organization**: Grouped by user story so each story can be built and checked on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1, US2 or US3 from spec.md
- Paths are relative to the repo root; backend commands run from `backend/`

---

## Phase 1: Setup

**Purpose**: Configuration and test helpers every later task uses.

- [ ] T001 Add `user_id_secret: str = ""` and `gemini_thinking_budget: int | None = None` to `Settings` in backend/app/config.py, and add `USER_ID_SECRET=` and `GEMINI_THINKING_BUDGET=` with one-line comments to .env.example
- [ ] T002 [P] Add `fakeredis` to the backend dev dependency group with `uv add --group dev fakeredis` (updates backend/pyproject.toml and backend/uv.lock)
- [ ] T003 [P] Create backend/tests/fakes.py with `FakeAnalyser` (moved from backend/tests/test_check.py, which then imports it), `FakeTelegramBot` (records `send_message` and `send_chat_action` calls) and `FakeQueue` (moved from backend/tests/test_api.py)
- [ ] T004 [P] Create the empty package backend/app/channels/__init__.py

---

## Phase 2: Foundational (blocks all user stories)

**Purpose**: Schema, language, reply, storage and Telegram plumbing that every story's reply path runs through.

**⚠️ No user story work starts until this phase is done.**

### Tests first

- [ ] T005 [P] Add guard tests for the new fields in backend/tests/test_guard.py: `Verdict.off_topic` is true only when the model says `is_received_message=false` AND no rule hit AND no indicator, and always false for rules-only checks (data-model.md `GeminiAnalysis.is_received_message`, `Verdict.off_topic`); add `is_received_message=True` as the default in backend/tests/factories.py
- [ ] T006 [P] Create backend/tests/test_language.py covering research R6: mostly Sinhala script → `si`; mostly Tamil script → `ta`; Latin text with model language `si-Latn` → `si`, `ta-Latn` → `ta`, `en` → `en`; Latin text with no model answer → `en`; Sinhala script wins over a model that says `en` (data-model.md `Verdict.reply_language`)
- [ ] T007 [P] Extend backend/tests/test_respond.py: every reply has a type line (`type.<CODE>` or `type.unknown`) right after the verdict line; an off-topic verdict produces only the `off_topic` block plus `universal_rule`; templates are chosen by `Verdict.reply_language`; block order matches contracts/telegram-bot.md "Verdict reply structure"

### Implementation

- [ ] T008 Add `is_received_message: bool` (with a Field description) to `GeminiAnalysis`, and `off_topic: bool` and `reply_language: Literal["si", "ta", "en"]` to `Verdict`, in backend/app/schemas/analysis.py (data-model.md `GeminiAnalysis.is_received_message`, `Verdict.off_topic`, `Verdict.reply_language`)
- [ ] T009 Create backend/app/pipeline/language.py with `pick_reply_language(text: str, model_language: Language | None) -> Literal["si", "ta", "en"]` per research R6 (data-model.md `Verdict.reply_language`); make T006 pass
- [ ] T010 Set `off_topic` and `reply_language` in `apply_guard` in backend/app/pipeline/guard.py using T009 on `source_text` (or the transcript for media) (data-model.md `Verdict.off_topic`, `Verdict.reply_language`); make T005 pass with all existing guard tests still green
- [ ] T011 [P] Add English template keys `welcome` (one message with Sinhala, Tamil and English sections; the si/ta parts may be English placeholders until T030/T031), `text_only`, `off_topic`, `slow_down`, `group_redirect`, and `type.OTP` … `type.OK` plus `type.unknown` in backend/app/data/templates/en.json; no digits (backend/tests/test_data.py enforces)
- [ ] T012 Update backend/app/pipeline/respond.py: choose templates by `verdict.reply_language` (removing the old Singlish/Tanglish→English map), add the type line, add the off-topic reply path, and add `build_notice(key, lang)` for the `welcome` / `text_only` / `slow_down` / `group_redirect` notices; make T007 pass
- [ ] T013 Add `needs_review: bool` (default false), `bank_first: bool` (default false), `indicators: jsonb` (default `[]`) and `prompt_version: varchar(32) | None` to the `Analysis` model in backend/app/models/tables.py (data-model.md `analyses.needs_review`, `analyses.bank_first`, `analyses.indicators`, `analyses.prompt_version`)
- [ ] T014 Generate migration 002 with `uv run alembic revision --autogenerate -m "check fields"` in backend/migrations/versions/, read it, give the boolean columns `server_default=sa.false()` and `indicators` `server_default='[]'`, and verify `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head` and `alembic check`
- [ ] T015 In .github/workflows/ci.yml, move the "Migrations apply" step before "Tests" and set `DATABASE_URL` at job level so database-backed tests run against the migrated Postgres service
- [ ] T016 [P] Create backend/tests/test_storage_checks.py (skip with a clear reason when Postgres is unreachable): saving a check writes one `users` row keyed by an HMAC hash, one `messages` row and one `analyses` row; `messages.extracted_text` is the masked text; no column anywhere contains the chat id, a name or a username; `analyses.indicators` equals the verdict's indicators (data-model.md `users.channel_user_hash`, `messages.extracted_text`, `analyses.indicators`)
- [ ] T017 Create backend/app/storage/checks.py with `user_hash(chat_id: int) -> str` (HMAC-SHA256 of `"tg:" + chat_id` with `USER_ID_SECRET`; raise if the secret is empty) and `async save_check(session, *, chat_id, result: CheckResult, latency_ms) -> None` that upserts `users` and inserts `messages` and `analyses` (data-model.md `users.channel_user_hash`, `users.preferred_lang`, `messages.type`, `messages.extracted_text`, `messages.lang`, `messages.raw_ref`, `analyses.needs_review`, `analyses.bank_first`, `analyses.indicators`, `analyses.prompt_version`, `analyses.latency_ms`); make T016 pass
- [ ] T018 [P] Create backend/tests/test_telegram_channel.py: `parse_update` turns sample update dicts (private text, forwarded text, photo with caption, voice, sticker, group text, edited message, channel post) into an `InboundMessage` or `None`; `send_reply` calls `send_message` with no `parse_mode` and replies to the user's message
- [ ] T019 Create backend/app/channels/telegram.py with an `InboundMessage` dataclass (`update_id`, `chat_id`, `chat_type`, `message_id`, `text`, `has_media`) plus `parse_update(update: dict) -> InboundMessage | None`, `async send_reply(bot, msg, text)` and `async send_typing(bot, msg)`; make T018 pass
- [ ] T020 Add `job_id_for(channel: str, update_id: int) -> str` (returns `tg-<update_id>`) to backend/app/workers/queue.py; enqueue with `_job_id` in backend/app/api/webhooks.py; update the expected job call in backend/tests/test_api.py (contracts/jobs-and-http.md)

**Checkpoint**: `uv run pytest`, `ruff` and `pyright` pass; replies render in the chosen language with a type line; checks can be stored.

---

## Phase 3: User Story 1 — Check a suspicious text message (P1) 🎯 MVP

**Goal**: Send a text to the bot in a private chat and get one correct reply in its language within 10 s.

**Independent test**: quickstart.md scenarios A, B, D, E, F, G and H with a real Gemini key; `eval/score.py` passes its gates.

### Tests first

- [ ] T021 [P] [US1] Create backend/tests/test_analyse.py with a fake `google-genai` client: the request uses `GEMINI_FLASH_MODEL`, the system instruction is backend/app/prompts/analyse_system.md, `response_schema` is `GeminiAnalysis`, temperature 0, JSON MIME type; the user turn contains the hints block and the masked text inside the `<<<` `>>>` delimiters from contracts/gemini-analysis.md; `response.parsed` is used when present, `response.text` is validated otherwise; invalid output raises; `prompt_version` is a stable hash of the prompt file
- [ ] T022 [P] [US1] Create backend/tests/test_ai_worker.py covering every row of contracts/telegram-bot.md with fakeredis, `FakeTelegramBot`, `FakeAnalyser` and an injected fake `save_check`: a redelivered update gets no second reply (`tg:replied:<update_id>`); a group chat gets `group_redirect` once and then nothing (`tg:group:<chat_id>`); the 11th message in a minute gets `slow_down` once and the 12th nothing (`rl:<user_hash>:<minute>`); `/start` and greetings get `welcome`; photo, voice and sticker get `text_only`; a text gets a typing action, exactly one verdict reply and one `save_check` call (data-model.md "Redis keys")

### Implementation

- [ ] T023 [US1] Implement `GeminiAnalyser.analyse` and a module-level `PROMPT_VERSION` in backend/app/pipeline/analyse.py per contracts/gemini-analysis.md and research R1 (async client, optional `ThinkingConfig` from `gemini_thinking_budget`, no timeout or try/except: `check.py` owns both); make T021 pass
- [ ] T024 [US1] Update backend/app/prompts/analyse_system.md: describe `is_received_message` in part 1 and add a tie-break rule in part 3 ("a question to the bot is not a received message; a forwarded or pasted message, or a description of a call or offer, is")
- [ ] T025 [US1] Add `model_version` and `prompt_version` to `CheckResult` in backend/app/pipeline/check.py (`None` for rules-only), and return the verdict's new fields from `POST /analyse` in backend/app/api/analyse.py (contracts/jobs-and-http.md)
- [ ] T026 [US1] Implement `process_update` and `WorkerSettings` in backend/app/workers/ai_worker.py following contracts/telegram-bot.md rows 1–6 in order: worker `on_startup` creates the Telegram `Bot`, Redis client, analyser, directory and DB sessionmaker in `ctx`; uses the Redis keys in data-model.md (`tg:replied:<update_id>` set right after sending, `rl:<user_hash>:<minute>`, `tg:group:<chat_id>`); calls `check_text` then `build_reply` then `send_reply`, then `save_check` with `latency_ms` measured from job start (data-model.md `analyses.latency_ms`); never raises after the reply is sent; `max_tries = 3`; make T022 pass
- [ ] T027 [US1] Create the polling runner backend/app/channels/telegram_poll.py (`python -m app.channels.telegram_poll`): delete any webhook, long-poll `getUpdates` with `allowed_updates=["message"]`, enqueue each update with `job_id_for`, track the offset, stop cleanly on Ctrl-C (research R4)
- [ ] T028 [P] [US1] Add the reply-language check to eval/score.py: compare each sample's `lang` (`si`/`si-Latn` → `si`, `ta`/`ta-Latn` → `ta`, `en` → `en`) with `verdict.reply_language`, print the rate, and fail below 95% when Gemini was used (SC-004)
- [ ] T029 [P] [US1] Grow eval/samples/ to at least 30 samples per research R12 (8+ each Sinhala, Tamil, English; 4+ Singlish; 6+ genuine messages), with made-up details and a `source` for each (owner: AI lead)
- [ ] T030 [P] [US1] Write the Sinhala reply wording for every key in backend/app/data/templates/si.json, reviewed by a native speaker; set `_status` to `reviewed` (owner: Product, language and pitch)
- [ ] T031 [P] [US1] Write the Tamil reply wording for every key in backend/app/data/templates/ta.json, reviewed by a native speaker; set `_status` to `reviewed` (owner: Product, language and pitch)
- [ ] T032 [US1] Live smoke test with a real key: run quickstart.md scenarios A, B, D, E, F, G and H; time each reply; choose `GEMINI_THINKING_BUDGET` so the median stays under 10 s; note the Flash model name and timings in specs/001-telegram-text-check/quickstart.md under a new "Results" heading

**Checkpoint**: US1 works end to end on Telegram; MVP demo-ready.

---

## Phase 4: User Story 2 — Honest basic check when the AI is unavailable (P2)

**Goal**: With Gemini down, slow or wrong, the user still gets one labelled, honest reply.

**Independent test**: quickstart.md section 4 (AI-outage check) and `eval/score.py --gemini-off`.

- [ ] T033 [P] [US2] In backend/tests/test_ai_worker.py, add: a `FakeAnalyser` that raises, and one that sleeps past the timeout, each produce exactly one reply starting with the basic-check label within the time limit, and the stored analysis has `source = rules_only` (data-model.md `analyses.source`, `analyses.needs_review`)
- [ ] T034 [P] [US2] In backend/tests/test_storage_checks.py, add: a fake Gemini answer containing an amount and a phone number that are not in the message leaves neither in `analyses.indicators`, `analyses.red_flags` or the reply (data-model.md `analyses.indicators`)
- [ ] T035 [P] [US2] In backend/tests/test_check.py, add: when the analyser exceeds the timeout, its task is cancelled and its late result is never used (spec FR-008)
- [ ] T036 [P] [US2] In backend/tests/test_respond.py, add: a rules-only check of a Sinhala-script message replies with the Sinhala templates, and a Tamil-script one with the Tamil templates (research R6)
- [ ] T037 [US2] Fix any failures from T033–T036 in backend/app/workers/ai_worker.py, backend/app/pipeline/check.py or backend/app/pipeline/respond.py, then run quickstart.md section 4 by hand and `uv run --project backend python eval/score.py --gemini-off`

**Checkpoint**: US1 and US2 both work; the demo survives an AI outage.

---

## Phase 5: User Story 3 — "I already did it" in the same message (P3)

**Goal**: A message that both shows a scam and says the user acted gets Critical and the bank step first.

**Independent test**: quickstart.md scenario C, plus the acted samples in the eval.

- [ ] T038 [P] [US3] In backend/tests/test_ai_worker.py, add the three spec acceptance scenarios with a `FakeAnalyser`: High + `user_acted` → Critical reply whose bank step comes before the CERT and CID lines; Medium + `requested_action=pay` + `user_acted` → bank step first, not Critical; Low + `user_acted` → no emergency steps
- [ ] T039 [US3] Add to part 3 of backend/app/prompts/analyse_system.md: set `user_acted` true only when the user says they themselves already clicked, shared a code, installed something or paid, in this message; a scam that merely asks them to act is false; give one English and one Singlish example
- [ ] T040 [P] [US3] Add at least 3 single-message "already acted" samples (English, Sinhala, Singlish) with `expect.final_risk` and `expect.bank_first` to eval/samples/, and make eval/score.py check `final_risk` and `bank_first` for single-message samples when present
- [ ] T041 [US3] Run quickstart.md scenario C on Telegram with a real key and confirm Critical, bank first, then CERT and CID from the directory

**Checkpoint**: all three stories work independently.

---

## Phase 6: Polish & cross-cutting

- [ ] T042 [P] Update AGENTS.md (commands table: polling runner and worker; remove `analyse.py` and `ai_worker.py` from "Stubs"; mention `USER_ID_SECRET`) and the "Run" and "Status" sections of README.md
- [ ] T043 [P] Verify the CERT and CID entries in backend/app/data/directory.json on their official sites and set `verified_on` (owner review; CODEOWNERS path)
- [ ] T044 [P] Add any new AI tool used during this feature to AI_TOOLS.md
- [ ] T045 Run all checks: `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest` in backend/, `uv run alembic check`, and both eval modes from the repo root
- [ ] T046 Run the full quickstart.md on Telegram; record median and p95 latency (SC-001) and a 5-person hallway test (SC-006) under "Results" in specs/001-telegram-text-check/quickstart.md

---

## Dependencies & execution order

### Phases

- **Setup (T001–T004)**: none; all can start at once.
- **Foundational (T005–T020)**: after Setup; blocks every story.
- **US1 (T021–T032)**: after Foundational.
- **US2 (T033–T037)** and **US3 (T038–T041)**: after Foundational and T026 (the worker), since both are tested through it. US2 and US3 are independent of each other.
- **Polish (T042–T046)**: after the stories you are shipping.

### Within phases

- T008 → T009 → T010 (schema, then language, then guard); T011 → T012 (templates before respond).
- T013 → T014 → T015; T014 → T016 → T017.
- T018 → T019 → T020.
- T021 → T023; T023 → T024; T022 needs T017, T019, T020 → T026; T026 → T027; T025 before T026.
- T030, T031 and T029 have no code dependencies and can start on day one.

### Parallel opportunities

- Setup: T002, T003, T004 together.
- Foundational tests: T005, T006, T007, T016, T018 together.
- US1: T021 and T022 together; T028, T029, T030, T031 alongside all US1 code (different people).
- US2: T033–T036 together. US3: T038 and T040 together.
- US2 and US3 can be built in parallel by two people once T026 is done.

## Parallel example: User Story 1

```text
Developer A: T021 test_analyse.py  → T023 analyse.py → T024 prompt
Developer B: T022 test_ai_worker.py → T025 check.py/analyse API → T026 ai_worker.py → T027 telegram_poll.py
AI lead:     T029 eval samples → T028 language metric
Language:    T030 si.json, T031 ta.json
```

## Implementation strategy

1. **MVP first (target Dec 1)**: Setup → Foundational → US1. Stop and run quickstart A–H. That is
   the Dec 1 milestone.
2. **Then US2** (same day if possible): it is mostly tests over code that already exists, and it
   protects the live demo.
3. **Then US3**: small prompt and eval work; the guard already produces Critical.
4. Each story ends with green CI and a short manual check, so the demo never depends on unfinished work.
