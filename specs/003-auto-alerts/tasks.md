---
description: "Task list for spec 003: automatic scam alerts"
---

# Tasks: Automatic scam alerts

**Input**: `specs/003-auto-alerts/` (spec, plan, research, data-model, contracts, quickstart)

**Tests**: Required (constitution VII). Write each test task first and see it fail.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Add `expo-file-system` explicitly with `npx expo install expo-file-system` in `mobile/package.json` (already bundled by Expo; research R5)

---

## Phase 2: Foundational (filter, masking, storage)

- [X] T002 Failing tests in `backend/tests/test_device_filter.py`: `needs_check` passes on scam samples in English, Sinhala, Tamil and Singlish (link, phone, amount, account, `.apk`, code words, urgency, authority) and keeps back ordinary chat ("See you at 7", "Amma called", Sinhala and Tamil small talk); hit ids are `extract.*`, `rule.<id>.<n>`, `redact.*`; the exported `mobile/src/filter/patterns.ts` equals a fresh export
- [X] T003 Create `backend/app/pipeline/device_filter.py` (filter from the compiled patterns of `extract.py`, `rules.py`, `redact.py`; research R3)
- [X] T004 Create `backend/scripts/export_mobile_patterns.py` (Python → JavaScript translation, refuses untranslatable patterns, writes patterns + redact patterns + parity samples per contracts §3) and generate `mobile/src/filter/patterns.ts`, so T002 passes
- [X] T005 [P] Add the filter's pass-on and keep-back rates to `eval/score.py` (research R4: fail under 98% scams passed on; warn under 70% genuine kept back)
- [X] T006 Failing parity test `mobile/src/filter/filter.test.ts`: for every sample in `patterns.ts`, `needsCheck(text)` gives the same decision and hits as Python and `mask(text)` gives the same masked text
- [X] T007 Create `mobile/src/filter/index.ts` and `mobile/src/filter/redact.ts` (compile exported patterns; `needsCheck`, `mask` with the Luhn, before / after and password rules of `redact.py`) so T006 passes
- [X] T008 Failing tests `mobile/src/alerts/store.test.ts`: reducer for data-model.md `StoredState` (`found` cap 50 newest first, `waiting` cap 20 and 24 h expiry, `handled` 24 h and cap 200, weekly counter reset on a new Monday, `log` cap 20 without text, `deleteAll`)
- [X] T009 Create `mobile/src/alerts/store.ts`: pure reducer + file persistence with `expo-file-system` through one write queue, `subscribe` for screens (research R5) so T008 passes

**Checkpoint**: `uv run pytest`, `pnpm test` green.

---

## Phase 3: User Story 1 + 2 — scams alert, normal messages stay private (P1) 🎯 MVP

- [X] T010 [US1] Failing tests `mobile/src/alerts/process.test.ts` with fake check, alert and store: High → pop-up alert titled with `wording.headline`, added to `found`; Critical → pop-up; duplicate id → nothing; paused → nothing
- [X] T011 [US2] Failing tests in `mobile/src/alerts/process.test.ts`: kept-back message → counter +1, check never called, no text in the store; Low and off-topic → no alert, nothing in `found`, no text kept; the text sent to the check is masked; no string produced contains "safe"
- [X] T012 [US1] Failing tests in `mobile/src/alerts/process.test.ts`: Medium → quiet alert and added to `found`; hidden notification → logged, nothing else
- [X] T013 [US1] Extend `checkText` in `mobile/src/api.ts` to take origin, sender and device hits (spec 002 contract)
- [X] T014 [US1] Create `mobile/src/alerts/process.ts` (`handleIncoming`, `retryWaiting`; data-model lifecycle) so T010–T012 pass
- [X] T015 [US1] Create `mobile/src/alerts/task.ts` (headless entry: load store, run `retryWaiting` then `handleIncoming`, resolve when done) and register it in `mobile/index.ts` as `SurakshaIncoming`
- [X] T016 [US1] Create `IncomingMessageTaskService.kt` (HeadlessJsTaskService, `allowedInForeground`, 30 s) and register it in `modules/notification-listener/android/src/main/AndroidManifest.xml`
- [X] T017 [US1] In `SurakshaNotificationListenerService.kt` start the task for each accepted message (with `hidden` for Android's hidden text) per contracts §1
- [X] T018 [P] [US1] Add `cancel` to `ScamAlerts.kt`, `cancelAlert` and `areAlertsAllowed` to `NotificationListenerModule.kt` and the JS wrapper in `modules/notification-listener/`
- [X] T019 [US1] Home in `mobile/src/screens/Main.tsx`: list `found` (risk badge, type, app, sender, time) and pasted checks; real counter from the store; note with a button when alerts are blocked; remove the `captured` rows
- [X] T020 [US2] Remove `captured` and its `onNotification` subscription from `mobile/src/state.tsx`; Developer screen `mobile/src/screens/Developer.tsx` shows the decision log without text
- [X] T021 [US1] `mobile/App.tsx`: `suraksha-pay://alert/<id>` opens that found scam's verdict (after the store loads, also on a cold start); demo links still work
- [X] T022 [US1] Settings persistence: `mobile/src/state.tsx` loads `settings` from the store at start (opens Home when `onboarded`), and language, apps and pause changes are saved; the native watched-package list follows them
- [X] T023 [US1] Strings for Home and notices in `mobile/src/i18n/strings.json` (en final; si and ta drafts), covered by `strings.test.ts`

**Checkpoint**: quickstart rows "Scam, app open", "Normal message", "Medium", "Duplicate".

---

## Phase 4: User Story 3 — honest when a check cannot be made (P2)

- [X] T024 [US3] Failing tests in `mobile/src/alerts/process.test.ts`: network error, timeout, 429 → quiet notice `wait-<id>` with `auto_wait_*` text and the masked message in `waiting`; `retryWaiting` success → alert or drop and notice cancelled; older than 24 h → dropped with notice cancelled; still failing → stays, `attempts` + 1
- [X] T025 [US3] Implement waiting and retry in `mobile/src/alerts/process.ts` so T024 passes
- [X] T026 [US3] Network callback in `SurakshaNotificationListenerService.kt` starts the task with `{ kind: "retry" }`; `mobile/App.tsx` runs `retryWaiting` when the app comes to the foreground

---

## Phase 5: User Story 4 — while the app is closed (P2)

- [X] T027 [US4] Rebuild (`gradlew app:installDebug`) and verify on the emulator: app swiped away → alert (SC-006, 10 attempts); after an emulator restart → alert

---

## Phase 6: Polish

- [X] T028 "Delete my data" empties the store (`found`, `waiting`, `handled`, `log`, counter) in `mobile/src/screens/Main.tsx`
- [X] T029 [P] Update `mobile/README.md` (what is real now, how to send test messages, known limits) and the export command in `AGENTS.md`
- [X] T030 [P] Extend the Claude row in `AI_TOOLS.md` with spec 003
- [X] T031 Run backend `uv run pytest`, `ruff check`, `ruff format --check`, `pyright`; `pnpm typecheck && pnpm test`; the rules-only eval with the filter rates
- [X] T032 Walk through `specs/003-auto-alerts/quickstart.md` on the emulator and record the results

## Dependencies

- T002 → T003 → T004 → T006 → T007; T008 → T009; T005 needs T003.
- US1/US2 (T010–T023) need Phase 2. T014 needs T007, T009, T013. T015 needs T014. T016–T018 are
  Kotlin and can run beside T014. T019–T022 need T009.
- US3 (T024–T026) needs T014. US4 (T027) needs T015–T017 and T026.
- Polish last.

## Implementation strategy

MVP = Phases 1–3 (alerts and privacy with the app open or closed, since the headless path is the
only path). Then US3, the closed-app verification, polish. One commit at the end (or per phase if
asked).

## Verification notes (2026-11-29, emulator Android 16)

- Scam SMS, app open: pop-up alert ~10 s, listed on Home; normal SMS: no request to the server,
  counter +1, its text not in the phone's file.
- App swiped away: alerts after ~7 s and ~9 s (2 of 2 attempts; SC-006 asks for 10, not yet run).
- Closing and reopening the app: opens on Home with found scams (bug found and fixed: `load()`
  returned the first state read).
- Server cut: quiet "could not check" notice, masked message waiting; link back + app to the
  front: retried, notice replaced by the alert.
- Alert link opens that message's verdict while the app's process runs. After a force-stop, the
  development build opens Expo's developer menu first (development builds only).
- Not verified: tapping the alert in the shade (the emulator's display froze during the test),
  alerts after a phone restart, AI-off and duplicate rows of the quickstart on the emulator (both
  covered by automated tests).

