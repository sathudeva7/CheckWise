---
description: "Task list for spec 003: iPhone message checks"
---

# Tasks: iPhone message checks

**Input**: Design documents from `/specs/003-iphone-message-checks/`

**Prerequisites**: plan.md, spec.md, research.md (R1–R12), data-model.md, contracts/
(app-api-changes.md, device-patterns.md, check-message-action.md), quickstart.md

**Tests**: Required. Constitution VII: every safety rule has an automated test, and changes to
safety-critical code (`rules.py`) are written test-first with the owner's review. Write each test
task before its implementation task and see it fail. Stories 1, 2 and 4 also need a real-iPhone
check from quickstart.md; the simulator cannot receive SMS.

**Organization**: Tasks are grouped by user story. Setup starts with the device spike (R1): its
results decide the fallbacks before any feature work. The pattern export and the Swift core are in
US2 (their first user); US4 reuses them.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on unfinished tasks)
- **[Story]**: Which user story the task belongs to (US1–US4)
- Paths are from the repo root: `backend/…`, `mobile/…`, `eval/…`

---

## Phase 1: Setup

**Purpose**: Confirm iOS behaviour, then add the iPhone identity, libraries and build commands

- [ ] T001 Run the device spike (research R1) on a throwaway branch `spike/ios-targets` that is never merged: a minimal build with an `app-intent`, a `share` and a `message-filter` target; on a real iPhone check the six R1 items (space / "." wake-up word in en, si and ta; Run Immediately without a prompt; the action appears in Shortcuts, runs in the background, makes an HTTPS request and posts a notification; WhatsApp share passes text; a notification tap reaches the app; symlinked folders are included). Record the results and the chosen fallbacks under a new "R1 results" heading in `specs/003-iphone-message-checks/research.md`
- [ ] T002 Add the iPhone identity to `mobile/app.json`: `ios.bundleIdentifier` `lk.surakshapay.app`, `ios.appleTeamId`, and `ios.entitlements` with the App Group `group.lk.surakshapay.app` and the keychain group `$(AppIdentifierPrefix)lk.surakshapay.shared` (data-model.md Keychain item.Access group; data-model.md App Group)
- [ ] T003 Install `@bacons/apple-targets`, `expo-share-intent` (with its `expo-linking` and `expo-constants` peers), `expo-notifications` and `expo-clipboard` with `npx expo install` in `mobile/package.json`, and register the plugins in `mobile/app.json`: `@bacons/apple-targets`; `expo-share-intent` with `disableAndroid: true`, `iosAppGroupIdentifier: "group.lk.surakshapay.app"` and activation rules for text and web URLs; `expo-notifications` (research R2, R7)
- [ ] T004 Add `"ios": "expo run:ios"` and `"test:ios-core": "swift test --package-path targets"` scripts to `mobile/package.json`, and a note in `mobile/.env.example` that the iPhone needs an HTTPS `EXPO_PUBLIC_API_URL` (research R4)
- [ ] T005 [P] Create the SwiftPM package `mobile/targets/Package.swift`: library target `SurakshaCore` with sources in `check-message/Core/`, test target `CoreTests` in `Tests/CoreTests/` that loads `../assets/device-patterns.json` and `../assets/device-patterns.vectors.json` by path relative to the test file (research R10, R11)

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: The server accepts iPhone installs and automated checks; the app builds and runs on
iPhone with paste working. No story works without these.

- [ ] T006 [P] Write failing tests in `backend/tests/test_app_api.py`: `POST /app/devices` with `platform: "ios"` returns 201 and stores `"ios"` (data-model.md devices.platform); an unknown platform is a 422; `POST /app/check` with `origin: "automation"` stores that origin (data-model.md messages.origin); Android requests behave exactly as before
- [ ] T007 Accept `"ios"` in `RegisterRequest.platform` and add `"automation"` to `Origin` in `backend/app/api/mobile.py` until T006 passes (contracts/app-api-changes.md)
- [ ] T008 [P] Add the two new values to `specs/002-app-check/contracts/app-api.md`, linking to `specs/003-iphone-message-checks/contracts/app-api-changes.md`
- [ ] T009 [P] Make the Android module optional in `mobile/modules/notification-listener/src/NotificationListenerModule.ts` and `mobile/modules/notification-listener/index.ts`: use `requireOptionalNativeModule`; when the module is missing every function is a safe no-op (`isAccessGranted` false, getters empty, `addNotificationListener` returns a subscription that does nothing) (research R8)
- [ ] T010 Start the notification listener only when `Platform.OS === 'android'` in `mobile/src/state.tsx`
- [ ] T011 In `mobile/src/api.ts`: give `checkText` an `origin` argument (existing callers pass `'paste'`); register with `platform: Platform.OS`; on iPhone save and read the token with `keychainService: "suraksha"` and `accessGroup` set to the shared keychain group (data-model.md Keychain item.Service, Keychain item.Account, Keychain item.Access group); on Android keep the current options so existing installs keep their token
- [ ] T012 Build and install on a real iPhone with `pnpm ios --device` from `mobile/`; confirm the app opens, paste-and-check returns a real verdict over HTTPS, and `pnpm android` still works

**Checkpoint**: the app runs on iPhone and Android; the server knows iPhone installs and automated checks.

---

## Phase 3: User Story 1 - Share a message from any app and see the verdict (Priority: P1) 🎯 MVP

**Goal**: sharing a message's text to Suraksha-Pay from WhatsApp, Messages or any app opens the
Checking screen and shows the server's verdict.

**Independent Test**: quickstart.md §4: share the three spec 001 demo messages from WhatsApp and
Messages on a real iPhone; each verdict matches the server's, in the app language, within 10 s.

### Tests for User Story 1

- [ ] T013 [P] [US1] Write failing tests in `mobile/src/share.test.ts` for a pure `toCheckRequest(shared)`: shared text becomes `{ kind: 'check', text }` trimmed; text over `MAX_TEXT_LENGTH` is cut with `truncated: true`; a web URL with no text becomes the URL; images or files only, or empty text, become `{ kind: 'text_only' }` (FR-004, FR-005)

### Implementation for User Story 1

- [ ] T014 [US1] Implement `toCheckRequest` in `mobile/src/share.ts` until T013 passes
- [ ] T015 [US1] Wrap the app in `ShareIntentProvider` in `mobile/src/App.tsx`; when a share arrives, run `toCheckRequest`, then either open the Checking screen with the text and `origin: 'share'` or show the "text only for now" note with a button to paste; call `resetShareIntent` afterwards; text typed on another screen is not sent (spec US1 scenario 3)
- [ ] T016 [US1] Pass the origin held in state (`'paste'` or `'share'`) to `checkText` from the Checking screen in `mobile/src/screens/Verdict.tsx`, and show the existing length note when `truncated` is set
- [ ] T017 [P] [US1] Add `share_text_only` and its paste-button label in en, si and ta to `mobile/src/i18n/strings.json`; `strings.test.ts` must stay green
- [ ] T018 [US1] Run quickstart.md §4 on a real iPhone (share from WhatsApp and Messages, share a photo, share with the backend stopped) and record the results in the pull request

**Checkpoint**: Story 1 works on iPhone; paste and share both reach the real verdict.

---

## Phase 4: User Story 2 - Automatic warning for SMS through a Shortcuts automation (Priority: P1)

**Goal**: a one-time Shortcuts automation runs the app's "Check message" action on almost every
SMS and iMessage; only messages the on-device filter flags are masked and checked, and Medium+ or
uncertain verdicts appear as a notification that opens the full verdict.

**Independent Test**: quickstart.md §1, §2 and §5: tests and export are fresh; Swift core matches
the Python vectors; on a real iPhone the three demo scams raise notifications within 10 s, 20
ordinary messages send nothing, and an OTP arrives masked.

### Tests for User Story 2

- [ ] T019 [US2] Write failing tests in `backend/tests/test_rules.py` for `DEVICE_SIGNALS`: each signal (links and short links, `.apk`, OTP / PIN / CVV / password words in en, si and ta, money words and amounts, bank and authority names, prize and parcel words, urgency words) matches a real-looking example and not an ordinary chat message; adding the signals does not change any `run_rules` result (data-model.md Pattern export.signals)
- [ ] T020 [P] [US2] Write failing tests in `backend/tests/test_device_patterns.py`: the committed `mobile/assets/device-patterns.json` and `device-patterns.vectors.json` equal a fresh export; `(?P<name>` is written as `(?<name>`; a pattern using a feature outside the shared Python/ICU subset is refused; every vector's `flagged`, `rule_ids`, `signal_ids`, `junk` and `masked_text` equal what Python's `rules.py` and `redact()` produce; `version` is the content hash (data-model.md Pattern export.version, Pattern export.rules, Pattern export.do_not_share, Pattern export.signals, Pattern export.redaction; contracts/device-patterns.md)
- [ ] T021 [P] [US2] Write failing Swift tests in `mobile/targets/Tests/CoreTests/`: `VectorTests.swift` runs every vector through the Swift filter and masking and expects identical results; `NoticeTests.swift` checks the notification choice table in contracts/check-message-action.md (Low and `off_topic` → nothing; Medium/High/Critical/uncertain → title `basic_label` + `headline`, body `bank_step` ?? `advice` ?? first flag; failures and 429 → the could-not-check text); `GateTests.swift` checks that an unflagged message never reaches the API client and that a missing or unknown-format export sends nothing
- [ ] T022 [P] [US2] Write failing tests in `mobile/src/shared.test.ts` for `setSharedLang` and `takeSavedVerdict(id)` with an injected storage stub: the language is written under `lang`; a saved entry is parsed, validated like a spec 002 reply and removed; a missing or malformed entry returns null; on Android both are no-ops (data-model.md App Group.lang, App Group.verdict.<id>)

### Implementation for User Story 2: patterns

- [ ] T023 [US2] Add `DEVICE_SIGNALS` (id + `any_of` patterns, no risk) to `backend/app/pipeline/rules.py` until T019 passes; update the module docstring to say how signals differ from rules (CODEOWNERS: owner review)
- [ ] T024 [US2] Implement `backend/app/device_patterns.py` (contracts/device-patterns.md): build the export from `rules.RULES`, `rules._DO_NOT_SHARE`, `rules.DEVICE_SIGNALS` and the `redact.py` patterns; convert and check the dialect; build vectors from the eval samples, the rules and redaction test inputs and hand-picked edge cases (Sinhala and Tamil script, genuine "do not share" OTP SMS, non-Luhn card numbers); `python -m app.device_patterns` writes both files under `mobile/assets/`
- [ ] T025 [US2] Generate and commit `mobile/assets/device-patterns.json` and `mobile/assets/device-patterns.vectors.json` with `uv run python -m app.device_patterns` from `backend/`; T020 passes
- [ ] T026 [P] [US2] Add `--device-filter` to `eval/score.py`: apply the export's flagging in Python to every sample, print the share of scams flagged (exit non-zero below `--min-device-recall`, default 0.98) and the share of genuine messages flagged; document it in `eval/README.md` (research R6)

### Implementation for User Story 2: Swift core and the action

- [ ] T027 [P] [US2] Implement `mobile/targets/check-message/Core/Patterns.swift`: load the bundled export, refuse an unknown `format`, compile every pattern with `NSRegularExpression` using the export's flags (data-model.md Pattern export.version, Pattern export.rules, Pattern export.signals, Pattern export.do_not_share)
- [ ] T028 [P] [US2] Implement `mobile/targets/check-message/Core/Masking.swift`: apply the export's redaction in the order card → secret_before → secret_after → password with the Luhn check and labels, matching `redact()` (data-model.md Pattern export.redaction)
- [ ] T029 [US2] Implement `mobile/targets/check-message/Core/Filter.swift`: `flagged` (any rule after the do-not-share exception, or any signal), matched rule and signal ids, and `junk` (any High rule) (depends on T027)
- [ ] T030 [P] [US2] Implement `mobile/targets/check-message/Core/ApiClient.swift`: read and write the token in the shared keychain item (data-model.md Keychain item.Service, Keychain item.Account, Keychain item.Access group); register with `platform: "ios"` when there is none (data-model.md devices.platform); `POST /app/check` with `origin: "automation"` (data-model.md messages.origin), `lang` and `device_hits`; 15 s timeout; on 401 register once and retry once; API address from the target's Info.plist
- [ ] T031 [US2] Implement `mobile/targets/check-message/Core/Notice.swift`: the notification choice table from contracts/check-message-action.md; save Medium+ or uncertain replies as `verdict.<id>` JSON strings in the App Group and prune to the newest 20 and the last 7 days (data-model.md App Group.verdict.<id>); read `lang` (data-model.md App Group.lang, default `en`) for the bundled could-not-check text; T021 passes with `pnpm test:ios-core`
- [ ] T032 [US2] Create `mobile/targets/check-message/expo-target.config.js`: type `app-intent`, deployment target 17.0, the App Group and keychain group entitlements, Info.plist key `SurakshaApiUrl` from `EXPO_PUBLIC_API_URL`, and resources `device-patterns.json` plus the `ios_could_not_check` text in en, si and ta taken from `mobile/src/i18n/strings.json` at prebuild
- [ ] T033 [US2] Implement `mobile/targets/check-message/CheckMessageIntent.swift`: an `AppIntent` titled "Check message" with a `message` text parameter and `openAppWhenRun = false`, plus an `AppShortcutsProvider`; `perform()` runs export → filter (stop silently when not flagged) → mask → cut to 4,000 characters → API client → notice, posts the local notification with `userInfo = { "verdict": id }` through `UNUserNotificationCenter`, and returns an empty result; nothing logs the message text (contracts/check-message-action.md)

### Implementation for User Story 2: app side

- [ ] T034 [US2] Implement `setSharedLang` and `takeSavedVerdict` in `mobile/src/shared.ts` with `ExtensionStorage` from `@bacons/apple-targets` until T022 passes
- [ ] T035 [US2] Call `setSharedLang` on start and whenever the language changes in `mobile/src/state.tsx`
- [ ] T036 [US2] Handle notification taps in `mobile/src/App.tsx` with `expo-notifications` (`getLastNotificationResponseAsync` and `addNotificationResponseReceivedListener`): read `verdict` from `userInfo`, `takeSavedVerdict`, show the reply on the existing Verdict screen; a missing entry goes to Home with no error (contracts/check-message-action.md "App side")
- [ ] T037 [US2] Create `mobile/src/screens/IphoneSetup.tsx` (iPhone only, opened from Settings in `mobile/src/screens/Main.tsx`): the wake-up word with a copy button (`expo-clipboard`), the setup steps, an "Open Shortcuts" button (`Linking.openURL('shortcuts://')`), the notification permission request, and the notes that only the Messages app is covered and that an unchecked message is not a safe one (FR-007, FR-017)
- [ ] T038 [P] [US2] Add the setup page text, the wake-up-word label and `ios_could_not_check` in en, si and ta to `mobile/src/i18n/strings.json` (si and ta marked as drafts for native review)
- [ ] T039 [US2] Run quickstart.md §1, §2 and §5 (export fresh, `--device-filter` figure, Swift tests, automation setup time, three demo scams, 20 ordinary messages, masked OTP, backend stopped) and record the results in the pull request

**Checkpoint**: Stories 1 and 2 work on a real iPhone; the iPhone demo is complete.

---

## Phase 5: User Story 3 - iPhone first-run setup (Priority: P2)

**Goal**: first run on iPhone never asks for what iOS cannot give; Android first run is unchanged.

**Independent Test**: quickstart.md §3 and §7: a clean iPhone install shows the iPhone page and no
Android-only control; every iPhone step can be skipped; Android first run is unchanged.

### Implementation for User Story 3

- [ ] T040 [P] [US3] In `mobile/src/screens/Onboarding.tsx`, on iPhone replace the notification-access and battery steps with one iPhone page: the share tip, an optional "Set up automatic SMS warnings" button that opens `IphoneSetup`, and (once US4 is built) an optional SMS filter step; all skippable (FR-018)
- [ ] T041 [P] [US3] In `mobile/src/screens/Main.tsx`, hide the watched-apps list, the notification-access status and the Android sample alerts on iPhone (FR-019)
- [ ] T042 [P] [US3] Add the iPhone first-run page text in en, si and ta to `mobile/src/i18n/strings.json` (si and ta marked as drafts for native review)
- [ ] T043 [US3] Run quickstart.md §3 and §7 on a clean iPhone install and on the Android emulator; record the results in the pull request

**Checkpoint**: Stories 1–3 work; the iPhone app is consistent from first run.

---

## Phase 6: User Story 4 - SMS filter moves scam SMS to Junk (Priority: P3, stretch)

**Goal**: an offline Message Filter extension files SMS that match a High-risk rule under Junk and
gives no verdict otherwise. Start only if Phases 1–5 are done by 6 Dec.

**Independent Test**: quickstart.md §6: the meeting-code scam from an unknown number lands in Junk;
a genuine "do not share this OTP" SMS stays in the inbox; same with data and Wi-Fi off.

### Tests for User Story 4

- [ ] T044 [US4] Write failing Swift tests in `mobile/targets/Tests/CoreTests/JunkDecisionTests.swift`: a pure `junkDecision(text)` returns `.junk` exactly when the vector's `junk` is true and `.none` otherwise, never an "allow" value; the genuine "do not share" OTP vectors are `.none` (FR-022, FR-024)

### Implementation for User Story 4

- [ ] T045 [US4] Add `junkDecision` to `mobile/targets/check-message/Core/Filter.swift` (no IdentityLookup import, so the core stays testable on macOS) until T044 passes
- [ ] T046 [US4] Create `mobile/targets/message-filter/` with `expo-target.config.js` (type `message-filter`, no `ILMessageFilterExtensionNetworkURL`), a `Core` symlink to `../check-message/Core` (or the R1 fallback copy step), the bundled export, and `MessageFilterExtension.swift` mapping `junkDecision` to `ILMessageFilterAction.junk` or `.none`; nothing is sent or stored (FR-021, FR-023, FR-025; research R12)
- [ ] T047 [US4] Show the optional "Turn on the SMS filter" step (Settings → Apps → Messages → Unknown & Spam) in `mobile/src/screens/Onboarding.tsx` and `mobile/src/screens/IphoneSetup.tsx`, with its text in en, si and ta in `mobile/src/i18n/strings.json`
- [ ] T048 [US4] Run quickstart.md §6 on a real iPhone and record the results in the pull request

**Checkpoint**: all four stories work.

---

## Phase 7: Polish & cross-cutting concerns

- [ ] T049 [P] Add an iPhone section to `mobile/README.md`: team ID, HTTPS backend, `pnpm ios --device`, Shortcuts setup, what the simulator cannot test
- [ ] T050 [P] Update `AGENTS.md`: commands `pnpm ios`, `pnpm test:ios-core`, `uv run python -m app.device_patterns`; `mobile/targets/` in the repo map
- [ ] T051 [P] Extend the Claude row in `AI_TOOLS.md` for spec 003
- [ ] T052 Add a macOS CI job in `.github/workflows/` that runs `pnpm test:ios-core`, and add `--device-filter` to the existing rules-only eval step (CODEOWNERS: owner review)
- [ ] T053 Get the new Sinhala and Tamil strings in `mobile/src/i18n/strings.json` reviewed by a native speaker and remove the draft marks (FR-020)
- [ ] T054 Run all checks (`uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest` in `backend/`; `uv run --project backend python eval/score.py --gemini-off --device-filter`; `pnpm typecheck && pnpm test && pnpm test:ios-core` in `mobile/`) and the full quickstart; report the output in the pull request

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (Phase 1)**: T001 first; its results may change later tasks (R1 fallbacks). T002 → T003
  → T004 touch the same files in order; T005 is independent.
- **Foundational (Phase 2)**: after Setup. Blocks every story.
- **US1 (Phase 3)**: after Foundational. Independent of US2–US4.
- **US2 (Phase 4)**: after Foundational. Independent of US1 (separate files except
  `mobile/src/App.tsx`: do T015 before T036 if both are in progress).
- **US3 (Phase 5)**: after Foundational; its "Set up automatic SMS warnings" button needs T037.
- **US4 (Phase 6)**: after US2's export and Swift core (T025, T027–T029).
- **Polish (Phase 7)**: after the stories that will ship.

### Within each story

- Tests before implementation, seen failing (T013→T014; T019→T023; T020→T024; T021→T027–T031;
  T022→T034; T044→T045).
- Backend export before Swift core (T025 before T027–T031 can pass their vector tests).
- Swift core before the action (T027–T031 before T033).
- Device check last in each story.

## Parallel Example: User Story 2

```bash
# Tests, all different files:
Task: "T020 test_device_patterns.py"
Task: "T021 Swift CoreTests"
Task: "T022 mobile/src/shared.test.ts"

# After T025 (export committed), Swift core pieces in parallel:
Task: "T027 Core/Patterns.swift"
Task: "T028 Core/Masking.swift"
Task: "T030 Core/ApiClient.swift"

# Independent of the Swift work:
Task: "T026 eval/score.py --device-filter"
Task: "T038 strings for the setup page"
```

## Implementation Strategy

### MVP first (Stories 1 and 2 are both P1)

1. Phase 1 with the spike (30 Nov), Phase 2 (1 Dec).
2. US1 (share): the smallest working iPhone demo (2 Dec). Stop and validate on the device.
3. US2 (automation): the iPhone "automatic warning" demo (3–5 Dec). The pattern export it builds
   is also the Android on-device filter's input (Dec 3), so coordinate with that work.
4. US3 (first run) next (6 Dec), then US4 only if time remains, then Polish before 10 Dec.

### Incremental delivery

Each task is one commit on `feat/ios-message-checks` (or a short branch off it, merged back by
pull request). Each story ends with its device check recorded in the pull request.
