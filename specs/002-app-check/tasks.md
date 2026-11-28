---
description: "Task list for spec 002: app registration and real message checks"
---

# Tasks: App registration and real message checks

**Input**: Design documents from `/specs/002-app-check/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/app-api.md, quickstart.md

**Tests**: Required. Constitution VII: every safety rule has an automated test, and changes to
safety-critical code (`respond.py`, the prompt, migrations) are written test-first. Write each test
task before its implementation task and see it fail.

**Organization**: Tasks are grouped by user story. Registration (`POST /app/devices`) is in the
foundational phase because every check needs a token; US2 covers the app's side of it.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on unfinished tasks)
- **[Story]**: Which user story the task belongs to (US1–US4)
- Paths are from the repo root: `backend/…`, `mobile/…`

---

## Phase 1: Setup

**Purpose**: Dependencies and configuration

- [X] T001 Add `expo-secure-store` to the app with `npx expo install expo-secure-store` in `mobile/package.json` (research R9)
- [X] T002 [P] Add `EXPO_PUBLIC_API_URL` (default `http://localhost:8000`) to `mobile/.env.example` and read it in a new `mobile/src/config.ts` (research R9)
- [X] T003 [P] Add a `test` script (`node --test src/`) to `mobile/package.json` and `allowImportingTsExtensions` to `mobile/tsconfig.json`, so pure TypeScript modules are tested with Node 24's built-in runner (constitution VII)

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Schema, registration, token check, Redis access. No story works without these.

- [X] T004 Write failing tests for the new rows in `backend/tests/test_storage_devices.py`: `register_device` creates one `users` row with `channel="app"` and a 64-hex `channel_user_hash` unrelated to the token (data-model.md `users.channel`, `users.channel_user_hash`), one `devices` row whose `token_hash` is the SHA-256 of the returned token and never the token (data-model.md `devices.token_hash`), `device_for_token` finds it by hash and returns None for an unknown token, and `touch` updates `devices.last_seen_at` (data-model.md `devices.last_seen_at`) and `users.preferred_lang` (data-model.md `users.preferred_lang`)
- [X] T005 Add `Channel.APP = "app"`, the `Device` model (data-model.md `devices.id`, `devices.user_id`, `devices.token_hash`, `devices.platform`, `devices.created_at`, `devices.last_seen_at`) and `Message.origin` (data-model.md `messages.origin`) in `backend/app/models/tables.py`, and export `Device` from `backend/app/models/__init__.py`
- [X] T006 Generate and hand-check the Alembic migration in `backend/migrations/versions/` (replace the `channel` CHECK constraint to allow `app`, create `devices` with the unique `token_hash`, add nullable `messages.origin`; a working downgrade), then `uv run alembic upgrade head` and `downgrade -1` / `upgrade head` once
- [X] T007 Implement `register_device`, `device_for_token` and `touch` in `backend/app/storage/devices.py` (research R1, R2; data-model.md `users.preferred_lang` set at registration and on each check) so T004 passes
- [X] T008 [P] Add `get_redis` to `backend/app/api/deps.py`, reusing the arq pool on `app.state` like `get_queue` (research R5)
- [X] T009 Write failing API tests in `backend/tests/test_app_api.py` (TestClient, `FakeAnalyser`, `fakeredis` override of `get_redis`, database fixture from `test_storage_checks.py`): `POST /app/devices` returns 201 with a token; extra fields such as `phone` or `name` → 422; bad `platform` or `lang` → 422
- [X] T010 Create `backend/app/api/mobile.py` with the `/app` router, the `POST /app/devices` route (contracts/app-api.md) and a `current_device` dependency that reads `Authorization: Bearer`, looks the device up by hash and raises 401 `unknown device`; include the router in `backend/app/main.py` so T009 passes

**Checkpoint**: `uv run pytest` green; a token can be obtained with curl.

---

## Phase 3: User Story 1 — Check a pasted message and see a real verdict (P1) 🎯 MVP

**Goal**: `POST /app/check` returns the spec 001 verdict with wording in the app's language, and the
app shows it for pasted text.

**Independent Test**: quickstart.md rows "Real verdict" and "Language".

### Tests for User Story 1 (write first)

- [X] T011 [P] [US1] Failing tests in `backend/tests/test_respond.py`: `build_reply_parts` returns `ReplyParts` whose non-empty text parts, joined with blank lines in contract order, equal `build_reply` for High, Medium, Low, uncertain, Critical, bank-first, off-topic and rules-only verdicts; `offer_report` is a boolean, not the "Reply YES" text; contacts come only from the directory
- [X] T012 [P] [US1] Failing tests in `backend/tests/test_analyse.py`: `build_user_turn` adds `WRITE RED FLAGS IN: Sinhala` (and Tamil, English) when `AnalysisInput.flag_language` is set, and adds nothing when it is None
- [X] T013 [P] [US1] Failing tests in `backend/tests/test_check.py`: `check_text(..., reply_language="si")` passes `flag_language="si"` to the analyser and returns `verdict.reply_language == "si"` for an English message, on both the Gemini and the rules-only path; without the argument the spec 001 behaviour is unchanged
- [X] T014 [P] [US1] Failing tests in `backend/tests/test_storage_checks.py`: `save_app_check` stores `messages.origin` (data-model.md `messages.origin`) and only the redacted text in `messages.extracted_text` (data-model.md `messages.extracted_text`), and the Telegram `save_check` still stores `origin` as null
- [X] T015 [US1] Failing tests in `backend/tests/test_app_api.py`: check with a valid token returns 200 in the contract shape; `lang="si"` gives Sinhala headline and universal rule; text with an OTP, PIN and card number is masked in `redacted_text`, in what the analyser saw, and in the stored message; `sender` is not stored anywhere; `device_hits` cannot lower a risk; empty or 4,001-character text → 422 without calling the analyser; no response contains a contact outside `directory.json` or the word "safe" as a judgement

### Implementation for User Story 1

- [X] T016 [US1] Split `backend/app/pipeline/respond.py` into `ReplyParts` + `build_reply_parts(verdict, directory)` and make `build_reply` join the parts (research R4) so T011 passes and every existing `test_respond.py` test stays green
- [X] T017 [US1] Add `flag_language: ReplyLanguage | None = None` to `AnalysisInput` and the `WRITE RED FLAGS IN:` line in `build_user_turn` in `backend/app/pipeline/analyse.py`; add the matching rule to `backend/app/prompts/analyse_system.md` (research R3) so T012 passes
- [X] T018 [US1] Add the `reply_language` argument to `check_text` in `backend/app/pipeline/check.py` (sets `flag_language`, then overrides `verdict.reply_language` after the guard) so T013 passes
- [X] T019 [US1] Add `save_app_check` and a shared message-and-analysis insert helper in `backend/app/storage/checks.py` (research R7) so T014 passes
- [X] T020 [US1] Add `POST /app/check` to `backend/app/api/mobile.py`: request model with `extra=forbid` and the field rules in contracts/app-api.md; run `check_text` with `reply_language=lang`; build the response from `build_reply_parts`; `touch` the device; save with `save_app_check`, returning `check_id: null` and logging if saving fails; log the count of `device_hits` confirmed by server rules (research R6) so T015 passes
- [X] T021 [P] [US1] Create `mobile/src/api.ts` with response types mirroring contracts/app-api.md, `checkText(text, lang)` using `fetch` with a 15 s `AbortController` timeout (research R8, R9)
- [X] T022 [US1] Add `lastCheck`, `checkError` and an in-memory `recentChecks` list to `mobile/src/state.tsx`
- [X] T023 [US1] Failing tests in `mobile/src/verdictView.test.ts` for `toVerdictView(response)`: the basic-check label appears exactly when `source` is `rules_only`; the risk shown is the server's, never raised to Critical by the app; at most 3 flags, each with its quote; off-topic responses show only the notice and the universal rule (spec FR-017, FR-020)
- [X] T024 [US1] Create the pure module `mobile/src/verdictView.ts` (no React Native imports) with `toVerdictView` so T023 passes
- [X] T025 [US1] In `mobile/src/screens/Verdict.tsx`: the Checking screen calls `checkText` instead of the 1.4 s timer and goes to the verdict on success; `VerdictScreen` renders `lastCheck` (basic label, headline, type, bank step, flags with quotes, contacts, advice, universal rule, off-topic notice) when the check came from the server, and the samples otherwise; the dev "sample" note shows only on samples; render through `toVerdictView`; "I clicked the link" / "I shared the code" still opens the local emergency screen without telling the server, and the app never marks the verdict Critical itself (spec FR-020)
- [X] T026 [US1] Show real checks in Home's recent checks from `recentChecks` in `mobile/src/screens/Main.tsx`, falling back to the sample list only in dev when there are none
- [X] T027 [US1] Cap the paste box at 4,000 characters with a visible note in `mobile/src/screens/Verdict.tsx` and add the note string to `mobile/src/i18n/strings.json` (en final; si and ta drafts)

**Checkpoint**: pasted text gets a real verdict on the emulator (quickstart "Real verdict", "Language").

---

## Phase 4: User Story 2 — Registration without sign-in (P1)

**Goal**: the app registers silently, keeps the token in secure storage, and recovers from an
unknown token.

**Independent Test**: quickstart.md rows "Registration" and "Re-register".

- [X] T028 [US2] Failing tests in `backend/tests/test_app_api.py`: check without a token, with a malformed header, or with an unknown token → 401 and no `messages` row; a check updates `devices.last_seen_at` (data-model.md `devices.last_seen_at`); the database never contains the plain token
- [X] T029 [US2] Run T028; fix `backend/app/api/mobile.py` until it passes
- [X] T030 [US2] Add `ensureDevice()` to `mobile/src/api.ts`: read the token from `expo-secure-store`, register with `POST /app/devices` (`platform`, app `lang`) when there is none, save it; on a 401 from a check, register once more and retry the check once (contracts/app-api.md, "App behaviour")

**Checkpoint**: fresh install → first check works with no extra screen; deleting the device row on
the server → the next check still works.

---

## Phase 5: User Story 3 — Honest answer when the AI or the server is unavailable (P2)

**Goal**: labelled basic check when the AI fails; "could not check" when the server fails.

**Independent Test**: quickstart.md rows "AI off" and "Server down".

- [X] T031 [P] [US3] Failing tests in `backend/tests/test_app_api.py`: analyser `None`, failing, or slower than the timeout → 200 with `source="rules_only"` and `wording.basic_label` set, meeting-code text still High
- [X] T032 [US3] Run T031; fix `backend/app/api/mobile.py` until it passes
- [X] T033 [US3] Failing tests in `mobile/src/verdictView.test.ts` for `checkOutcome(status | error)`: network error, timeout and any status other than 200/401/429 give `could_not_check` with no risk; 429 gives `wait` with the server notice; 401 gives `register_again` (spec FR-004, FR-018), then add `checkOutcome` to `mobile/src/verdictView.ts` so they pass
- [X] T034 [US3] In `mobile/src/screens/Verdict.tsx` and `mobile/src/state.tsx`, using `checkOutcome`: on network error, timeout or a non-200/401/429 status, show the "could not check" message with Try again, keep the pasted text, never show a risk; add the strings to `mobile/src/i18n/strings.json` (en final; si and ta drafts)

**Checkpoint**: both failure paths behave as in the spec on the emulator.

---

## Phase 6: User Story 4 — Limits against abuse (P3)

**Goal**: 10 checks per device per minute, 10 registrations per address per hour.

**Independent Test**: quickstart.md row "Rate limit"; tests below.

- [X] T035 [P] [US4] Failing tests in `backend/tests/test_app_api.py` with `fakeredis`: the 11th check in a minute → 429 with the `slow_down` notice in the request's `lang` and the analyser not called; the 11th registration from one address in an hour → 429; Redis keys hold no plain IP address
- [X] T036 [US4] Implement both limits in `backend/app/api/mobile.py` (research R5) so T035 passes
- [X] T037 [US4] Show the server's `notice` text for a 429 in `mobile/src/screens/Verdict.tsx`

**Checkpoint**: limits work; the app shows "please wait" instead of a verdict.

---

## Phase 7: Polish & cross-cutting

- [X] T038 Failing test in `mobile/src/i18n/strings.test.ts`: every key exists and is non-empty in en, si and ta; the demo note key exists in all three; no report-status string says a complaint was sent or received (spec FR-021, constitution III)
- [X] T039 Add the "Demo: nothing is sent yet" note to the complaint draft in `mobile/src/screens/Report.tsx` and to My reports in `mobile/src/screens/Main.tsx`, with strings in `mobile/src/i18n/strings.json` (spec FR-021)
- [X] T040 [P] Update `mobile/README.md`: what is real now, API address, `adb reverse tcp:8000 tcp:8000`, rebuild after adding `expo-secure-store`
- [X] T041 [P] Add the mobile commands (install, `pnpm android`, `pnpm start`, `pnpm typecheck`, `adb reverse`) to the Commands table in `AGENTS.md`
- [X] T042 [P] Extend the Claude row in `AI_TOOLS.md` with spec 002 (spec, plan, endpoints, app wiring)
- [X] T043 Run `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` in `backend/`, and `pnpm typecheck` and `pnpm test` in `mobile/`; fix anything that fails
- [X] T044 Run the rules-only eval `uv run --project backend python eval/score.py --gemini-off` from the repo root and confirm it still passes
- [X] T045 Time 20 checks of each demo message against the running API (a throwaway script in the scratchpad; spec SC-001: 19 of 20 within 10 s), then walk through every row of `specs/002-app-check/quickstart.md` on the emulator; record both in the pull request description

---

## Dependencies & execution order

- **Setup (T001–T003)**: none.
- **Foundational (T004–T010)**: T005 before T006 and T007; T004 before T007; T009 before T010.
  Blocks all stories.
- **US1 (T011–T027)**: after Foundational. Tests T011–T014 in parallel; T016–T019 then T020.
  App tasks T021–T027 need T020 only for running end to end; T023 before T024 before T025.
- **US2 (T028–T030)**: after T010; T030 needs T021.
- **US3 (T031–T034)**: after T020; T033 before T034; T034 needs T025.
- **US4 (T035–T037)**: after T020 and T008.
- **Polish (T038–T045)**: T038 before T039; T039–T042 any time; T043–T045 last.

## Parallel examples

- Foundational: T008 alongside T004–T007.
- US1 tests: T011, T012, T013, T014 together (different test files).
- US1: T021 (app API client) alongside T016–T020 (backend).
- Polish: T039, T040, T041, T042 together.

## Implementation strategy

1. MVP = Setup + Foundational + US1 + T030 (silent registration): the Dec 1 demo of a real verdict
   on the phone.
2. Then US3 (honest failures, needed on stage), US4 (limits), Polish.
3. One commit per phase on `feat/mobile-app-scaffold`. CODEOWNERS paths touched (`respond.py`, the
   prompt, the migration) need Sathursan's review in the pull request.
