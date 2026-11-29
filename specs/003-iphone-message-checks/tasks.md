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

- [X] T001 Run the device spike (research R1) on a throwaway branch `spike/ios-targets` that is never merged: a minimal build with an `app-intent`, a `share` and a `message-filter` target; on a real iPhone check the six R1 items (space / "." wake-up word in en, si and ta; Run Immediately without a prompt; the action appears in Shortcuts, runs in the background, makes an HTTPS request and posts a notification; WhatsApp share passes text; a notification tap reaches the app; symlinked folders are included), and note how many of 20 typical messages in each language contain the wake-up word. Record the results and the chosen fallbacks under a new "R1 results" heading in `specs/003-iphone-message-checks/research.md`
- [X] T002 Add the iPhone identity to `mobile/app.json`: `ios.bundleIdentifier` `lk.surakshapay.app`, `ios.appleTeamId`, and `ios.entitlements` with the App Group `group.lk.surakshapay.app` and the keychain group `$(AppIdentifierPrefix)lk.surakshapay.shared` (data-model.md Keychain item.Access group; data-model.md App Group)
- [X] T003 Install `@bacons/apple-targets`, `expo-share-intent` (with its `expo-linking` and `expo-constants` peers), `expo-notifications` and `expo-clipboard` with `npx expo install` in `mobile/package.json`, and register the plugins in `mobile/app.json`: `@bacons/apple-targets`; `expo-share-intent` with `disableAndroid: true`, `iosAppGroupIdentifier: "group.lk.surakshapay.app"` and activation rules for text and web URLs; `expo-notifications` (research R2, R7)
- [X] T004 Add `"ios": "node scripts/sync-ios-resources.mjs && expo run:ios"` and `"test:ios-core": "swift test --package-path targets"` scripts to `mobile/package.json`, and a note in `mobile/.env.example` that the iPhone needs an HTTPS `EXPO_PUBLIC_API_URL` (research R4)
- [X] T005 Create `mobile/scripts/sync-ios-resources.mjs` (also run on EAS through an `eas-build-post-install` script in `mobile/package.json`): copy the shared Swift core `mobile/targets/check-message/Core/` into `mobile/targets/message-filter/Core/` when that target exists (symlinks fail on EAS, research R1 results); copy `mobile/assets/device-patterns.json` into `mobile/targets/check-message/` and, when it exists, `mobile/targets/message-filter/`; write `notice-strings.json` next to each with `ios_could_not_check` and `v_rule` in en, si and ta from `mobile/src/i18n/strings.json`; list the generated files in `mobile/.gitignore` so they are never hand-edited (contracts/check-message-action.md)
- [ ] T006 [P] Create the SwiftPM package `mobile/targets/Package.swift`: library target `SurakshaCore` with sources in `check-message/Core/`, test target `CoreTests` in `Tests/CoreTests/` that loads `../assets/device-patterns.json` and `../assets/device-patterns.vectors.json` by path relative to the test file (research R10, R11) — *Deferred to US2 (29 Nov): an empty package does not build; create it with the first `Core/` file (T031).*

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: The server accepts iPhone installs and automated checks; the app builds and runs on
iPhone with paste working. No story works without these.

- [X] T007 [P] Write failing tests in `backend/tests/test_app_api.py`: `POST /app/devices` with `platform: "ios"` returns 201 and stores `"ios"` (data-model.md devices.platform); an unknown platform is a 422; `POST /app/check` with `origin: "automation"` stores that origin (data-model.md messages.origin); Android requests behave exactly as before
- [X] T008 Accept `"ios"` in `RegisterRequest.platform` and add `"automation"` to `Origin` in `backend/app/api/mobile.py` until T007 passes (contracts/app-api-changes.md)
- [X] T009 [P] Add the two new values to `specs/002-app-check/contracts/app-api.md`, linking to `specs/003-iphone-message-checks/contracts/app-api-changes.md`
- [X] T010 [P] Make the Android module optional in `mobile/modules/notification-listener/src/NotificationListenerModule.ts` and `mobile/modules/notification-listener/index.ts`: use `requireOptionalNativeModule`; when the module is missing every function is a safe no-op (`isAccessGranted` false, getters empty, `addNotificationListener` returns a subscription that does nothing) (research R8)
- [X] T011 Start the notification listener only when `Platform.OS === 'android'` in `mobile/src/state.tsx`
- [X] T012 In `mobile/src/api.ts`: give `checkText` an `origin` argument (existing callers pass `'paste'`); register with `platform: Platform.OS`; on iPhone save and read the token with `keychainService: "suraksha"` and `accessGroup` set to the shared keychain group (data-model.md Keychain item.Service, Keychain item.Account, Keychain item.Access group); on Android keep the current options so existing installs keep their token
- [ ] T013 Build and install on a real iPhone with `pnpm ios --device` from `mobile/`; confirm the app opens, paste-and-check returns a real verdict over HTTPS, and `pnpm android` still works

**Checkpoint**: the app runs on iPhone and Android; the server knows iPhone installs and automated checks.


### Temporary inbox (owner decision 29 Nov; FR-027; constitution v1.3.0 exception to V)

Until the on-device filter exists, iPhone Home lists every message the automation passes, like
Android. IDs are appended after T058 because the list was added after numbering.

- [X] T059 Create the `mobile/targets/check-message/` App Intents extension: `expo-target.config.js` (type `app-intent`, deployment target 17.0, App Group entitlement) and `CheckMessageIntent.swift` with the "Check message" intent (`message` text, optional `sender` text, `openAppWhenRun = false`) and an `AppShortcutsProvider`; for now `perform()` only appends `{ id, text, sender, received_at }` to App Group UserDefaults `inbox`, keeps the newest 20 and drops entries older than 24 hours, and sends nothing (data-model.md App Group.inbox)
- [X] T060 [P] Write failing tests in `mobile/src/inbox.test.ts` for a pure `parseInbox(raw, now)`: valid entries become `CapturedNotification`-shaped rows (newest first, source "Messages"); malformed JSON or entries are ignored; entries older than 24 hours and beyond 20 are dropped (data-model.md App Group.inbox)
- [X] T061 Implement `mobile/src/inbox.ts` (`parseInbox`, `readInbox` with `ExtensionStorage`) until T060 passes; in `mobile/src/state.tsx` on iPhone read the inbox on start, when the app becomes active and every few seconds while it is open, and show it in the existing captured list
- [X] T062 In `mobile/src/screens/Main.tsx` on iPhone hide the Android watching card and show the 24-hour note under the list (`home_ios_kept` in en, si and ta in `mobile/src/i18n/strings.json`); let `scripts/sync-ios-resources.mjs` warn instead of fail while `device-patterns.json` and the notice strings do not exist yet

---

## Phase 3: User Story 1 - Share a message from any app and see the verdict (Priority: P1) 🎯 MVP

**Goal**: sharing a message's text to Suraksha-Pay from WhatsApp, Messages or any app opens the
Checking screen and shows the server's verdict.

**Independent Test**: quickstart.md §4: share the three spec 001 demo messages from WhatsApp and
Messages on a real iPhone; each verdict matches the server's, in the app language, within 10 s.

### Tests for User Story 1

- [ ] T014 [P] [US1] Write failing tests in `mobile/src/share.test.ts` for a pure `toCheckRequest(shared)`: shared text becomes `{ kind: 'check', text }` trimmed; text over `MAX_TEXT_LENGTH` is cut with `truncated: true`; a web URL with no text becomes the URL; images or files only, or empty text, become `{ kind: 'text_only' }` (FR-004, FR-005)

### Implementation for User Story 1

- [ ] T015 [US1] Implement `toCheckRequest` in `mobile/src/share.ts` until T014 passes
- [ ] T016 [US1] Wrap the app in `ShareIntentProvider` in `mobile/src/App.tsx`; when a share arrives, run `toCheckRequest`, then either open the Checking screen with the text and `origin: 'share'` or show the "text only for now" note with a button to paste; call `resetShareIntent` afterwards; text typed on another screen is not sent (spec US1 scenario 3)
- [ ] T017 [US1] Pass the origin held in state (`'paste'` or `'share'`) to `checkText` from the Checking screen in `mobile/src/screens/Verdict.tsx`, and show the existing length note when `truncated` is set
- [ ] T018 [P] [US1] Add `share_text_only` and its paste-button label in en, si and ta to `mobile/src/i18n/strings.json`; `strings.test.ts` must stay green
- [ ] T019 [US1] Run quickstart.md §4 on a real iPhone (share from WhatsApp and Messages, share a photo, share with the backend stopped) and record the results in the pull request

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

- [ ] T020 [US2] Write failing tests in `backend/tests/test_rules.py` for `DEVICE_SIGNALS`: each signal (links and short links, `.apk`, OTP / PIN / CVV / password words in en, si and ta, money words and amounts, bank and authority names, prize and parcel words, urgency words) matches a real-looking example and not an ordinary chat message; adding the signals does not change any `run_rules` result (data-model.md Pattern export.signals)
- [ ] T021 [P] [US2] Write failing tests in `backend/tests/test_device_patterns.py`: the committed `mobile/assets/device-patterns.json` and `device-patterns.vectors.json` equal a fresh export; `(?P<name>` is written as `(?<name>`; a pattern using a feature outside the shared Python/ICU subset is refused; every vector's `flagged`, `rule_ids`, `signal_ids`, `junk` and `masked_text` equal what Python's `rules.py` and `redact()` produce; `version` is the content hash (data-model.md Pattern export.version, Pattern export.rules, Pattern export.do_not_share, Pattern export.signals, Pattern export.redaction; contracts/device-patterns.md)
- [ ] T022 [P] [US2] Write failing Swift tests in `mobile/targets/Tests/CoreTests/`: `VectorTests.swift` runs every vector through the Swift filter and masking and expects identical results; `NoticeTests.swift` checks the notification choice table in contracts/check-message-action.md (Low and `off_topic` → nothing; Medium/High/Critical/uncertain → title `basic_label` + `headline`, body `bank_step` ?? `advice` ?? first flag; failures and 429 → the could-not-check text; every notification body ends with the reminder: `universal_rule` from the reply, or the bundled `v_rule`); `GateTests.swift` uses fake `ApiClient`, `VerdictStore` and `Notifier` implementations and checks that an unflagged message never reaches the API client, that a missing or unknown-format export sends nothing, and that a cancellation before the reply is handled saves and shows nothing; `VectorTests.swift` also asserts all vectors run in under 50 ms on average per message
- [ ] T023 [P] [US2] Write failing tests in `mobile/src/shared.test.ts` for `setSharedLang` and `takeSavedVerdict(id)` with an injected storage stub: the language is written under `lang`; a saved entry is parsed, validated like a spec 002 reply and removed; a missing or malformed entry returns null; on Android both are no-ops (data-model.md App Group.lang, App Group.verdict.<id>)
- [ ] T024 [P] [US2] Extend `mobile/src/i18n/strings.test.ts` (failing first): `ios_could_not_check`, the setup page text and the disclosure exist in en, si and ta and contain no digits, links or email addresses; the English versions never use the word "safe" as a judgement (SC-006)

### Implementation for User Story 2: patterns

- [ ] T025 [US2] Add `DEVICE_SIGNALS` (id + `any_of` patterns, no risk) to `backend/app/pipeline/rules.py` until T020 passes; update the module docstring to say how signals differ from rules (CODEOWNERS: owner review)
- [ ] T026 [US2] Implement `backend/app/device_patterns.py` (contracts/device-patterns.md): build the export from `rules.RULES`, `rules._DO_NOT_SHARE`, `rules.DEVICE_SIGNALS` and the `redact.py` patterns; convert and check the dialect; build vectors from the eval samples, the rules and redaction test inputs and hand-picked edge cases (Sinhala and Tamil script, genuine "do not share" OTP SMS, non-Luhn card numbers); expose `flag(text)` and `junk(text)` (used for the vectors and by `eval/score.py`); `python -m app.device_patterns` writes both files under `mobile/assets/`
- [ ] T027 [US2] Generate and commit `mobile/assets/device-patterns.json` and `mobile/assets/device-patterns.vectors.json` with `uv run python -m app.device_patterns` from `backend/`; T021 passes
- [ ] T028 [P] [US2] Add `--device-filter` to `eval/score.py`: run `app.device_patterns.flag` on every sample, print the share of scams flagged (exit non-zero below `--min-device-recall`, default 0.98) and the share of genuine messages flagged; document it in `eval/README.md` (research R6)
- [X] T029 [US2] Only if the spike (T001) found that iOS refuses a space and "." as the wake-up word: add `wake_up_words()` to `backend/app/device_patterns.py` (a few words taken from `DEVICE_SIGNALS`, written into the export), show them on the setup page instead of the single word, and add a ≥ 80% gate for "scam contains a wake-up word" to `eval/score.py --device-filter` (spec Assumptions fallback); otherwise mark this task skipped — **Skipped 29 Nov: the space was accepted (research R1 results).**

### Implementation for User Story 2: Swift core and the action

- [ ] T030 [P] [US2] Implement `mobile/targets/check-message/Core/Patterns.swift`: load the bundled export, refuse an unknown `format`, compile every pattern with `NSRegularExpression` using the export's flags (data-model.md Pattern export.version, Pattern export.rules, Pattern export.signals, Pattern export.do_not_share)
- [ ] T031 [P] [US2] Implement `mobile/targets/check-message/Core/Masking.swift`: apply the export's redaction in the order card → secret_before → secret_after → password with the Luhn check and labels, matching `redact()` (data-model.md Pattern export.redaction)
- [ ] T032 [US2] Implement `mobile/targets/check-message/Core/Filter.swift`: `flagged` (any rule after the do-not-share exception, or any signal), matched rule and signal ids, and `junk` (any High rule) (depends on T030)
- [ ] T033 [P] [US2] Implement `mobile/targets/check-message/Core/ApiClient.swift` behind an `ApiClient` protocol (the tests use a fake): read and write the token in the shared keychain item (data-model.md Keychain item.Service, Keychain item.Account, Keychain item.Access group); register with `platform: "ios"` when there is none (data-model.md devices.platform); `POST /app/check` with `origin: "automation"` (data-model.md messages.origin), `lang` and `device_hits`; 15 s timeout; on 401 register once and retry once; API address from the target's Info.plist
- [ ] T034 [US2] Implement `mobile/targets/check-message/Core/Notice.swift`, taking `ApiClient`, `VerdictStore` (App Group) and `Notifier` (notifications) protocols so the tests run with fakes on macOS: the notification choice table from contracts/check-message-action.md, each body ending with the reminder; save Medium+ or uncertain replies as `verdict.<id>` JSON strings in the App Group and prune to the newest 20 and the last 7 days (data-model.md App Group.verdict.<id>); read `lang` (data-model.md App Group.lang, default `en`) for the bundled `notice-strings.json`; T022 passes with `pnpm test:ios-core`
- [ ] T035 [US2] Create `mobile/targets/check-message/expo-target.config.js`: type `app-intent`, deployment target 17.0, the App Group and keychain group entitlements, Info.plist key `SurakshaApiUrl` from `EXPO_PUBLIC_API_URL`, and the resources `device-patterns.json` and `notice-strings.json` written by `scripts/sync-ios-resources.mjs`
- [ ] T036 [US2] Implement `mobile/targets/check-message/CheckMessageIntent.swift`: an `AppIntent` titled "Check message" with a `message` text parameter and `openAppWhenRun = false`, plus an `AppShortcutsProvider`; `perform()` runs export → filter (stop silently when not flagged) → mask → cut to 4,000 characters → API client → notice, posts the local notification with `userInfo = { "verdict": id }` through `UNUserNotificationCenter`, and returns an empty result; if the task is cancelled before the reply is handled, nothing is saved or shown; nothing logs the message text (contracts/check-message-action.md)

### Implementation for User Story 2: app side

- [ ] T037 [US2] Implement `setSharedLang` and `takeSavedVerdict` in `mobile/src/shared.ts` with `ExtensionStorage` from `@bacons/apple-targets` until T023 passes
- [ ] T038 [US2] Call `setSharedLang` on start and whenever the language changes in `mobile/src/state.tsx`
- [ ] T039 [US2] Handle notification taps in `mobile/src/App.tsx` with `expo-notifications` (`getLastNotificationResponseAsync` and `addNotificationResponseReceivedListener`): read `verdict` from `userInfo`, `takeSavedVerdict`, show the reply on the existing Verdict screen; a missing entry goes to Home with no error (contracts/check-message-action.md "App side")
- [ ] T040 [US2] Create `mobile/src/screens/IphoneSetup.tsx` (iPhone only, opened from Settings in `mobile/src/screens/Main.tsx`): the wake-up word with a copy button (`expo-clipboard`), a plain disclosure before the steps (every message the automation passes is looked at on the phone; only flagged messages are sent, with codes masked, to the Suraksha-Pay server), the setup steps, an "Open Shortcuts" button (`Linking.openURL('shortcuts://')`), the notification permission request, and the notes that only the Messages app is covered and that an unchecked message is not a safe one (FR-007, FR-017)
- [ ] T041 [P] [US2] Add the setup page text (including the disclosure), the wake-up-word label and `ios_could_not_check` in en, si and ta to `mobile/src/i18n/strings.json` (si and ta marked as drafts for native review)
- [ ] T042 [US2] Run quickstart.md §1, §2 and §5 (export fresh, `--device-filter` figure, Swift tests, automation setup time, three demo scams, 20 ordinary messages, masked OTP, backend stopped) and record the results in the pull request

**Checkpoint**: Stories 1 and 2 work on a real iPhone; the iPhone demo is complete.

---

## Phase 5: User Story 3 - iPhone first-run setup (Priority: P2)

**Goal**: first run on iPhone never asks for what iOS cannot give; Android first run is unchanged.

**Independent Test**: quickstart.md §3 and §7: a clean iPhone install shows the iPhone page and no
Android-only control; every iPhone step can be skipped; Android first run is unchanged.

### Implementation for User Story 3

- [ ] T043 [P] [US3] In `mobile/src/screens/Onboarding.tsx`, on iPhone replace the notification-access and battery steps with one iPhone page: the share tip, an optional "Set up automatic SMS warnings" button that opens `IphoneSetup`, and (once US4 is built) an optional SMS filter step; all skippable (FR-018)
- [ ] T044 [P] [US3] In `mobile/src/screens/Main.tsx`, hide the watched-apps list, the notification-access status and the Android sample alerts on iPhone (FR-019)
- [ ] T045 [P] [US3] Add the iPhone first-run page text in en, si and ta to `mobile/src/i18n/strings.json` (si and ta marked as drafts for native review)
- [ ] T046 [US3] Run quickstart.md §3 and §7 on a clean iPhone install and on the Android emulator; record the results in the pull request

**Checkpoint**: Stories 1–3 work; the iPhone app is consistent from first run.

---

## Phase 6: User Story 4 - SMS filter moves scam SMS to Junk (Priority: P3, stretch)

**Goal**: an offline Message Filter extension files SMS that match a High-risk rule under Junk and
gives no verdict otherwise. Start only if Phases 1–5 are done by 6 Dec.

**Independent Test**: quickstart.md §6: the meeting-code scam from an unknown number lands in Junk;
a genuine "do not share this OTP" SMS stays in the inbox; same with data and Wi-Fi off.

### Tests for User Story 4

- [ ] T047 [US4] Write failing Swift tests in `mobile/targets/Tests/CoreTests/JunkDecisionTests.swift`: a pure `junkDecision(text)` returns `.junk` exactly when the vector's `junk` is true and `.none` otherwise, never an "allow" value; the genuine "do not share" OTP vectors are `.none` (FR-022, FR-024)

### Implementation for User Story 4

- [ ] T048 [US4] Add `junkDecision` to `mobile/targets/check-message/Core/Filter.swift` (no IdentityLookup import, so the core stays testable on macOS) until T047 passes
- [ ] T049 [US4] Create `mobile/targets/message-filter/` with `expo-target.config.js` (type `message-filter`, no `ILMessageFilterExtensionNetworkURL`), the shared `Core/` copied in by `scripts/sync-ios-resources.mjs` (no symlink: research R1 results), the `device-patterns.json` copied by `scripts/sync-ios-resources.mjs`, and `MessageFilterExtension.swift` mapping `junkDecision` to `ILMessageFilterAction.junk` or `.none`; nothing is sent or stored (FR-021, FR-023, FR-025; research R12)
- [ ] T050 [US4] Show the optional "Turn on the SMS filter" step (Settings → Apps → Messages → Unknown & Spam) in `mobile/src/screens/Onboarding.tsx` and `mobile/src/screens/IphoneSetup.tsx`, with its text in en, si and ta in `mobile/src/i18n/strings.json`
- [ ] T051 [US4] Run quickstart.md §6 on a real iPhone and record the results in the pull request

**Checkpoint**: all four stories work.

---

## Phase 7: Polish & cross-cutting concerns

- [ ] T052 [P] Add an iPhone section to `mobile/README.md`: team ID, HTTPS backend, `pnpm ios --device`, Shortcuts setup, what the simulator cannot test
- [ ] T053 [P] Update `AGENTS.md`: commands `pnpm ios`, `pnpm test:ios-core`, `uv run python -m app.device_patterns`; `mobile/targets/` in the repo map
- [ ] T054 [P] Extend the Claude row in `AI_TOOLS.md` for spec 003
- [ ] T055 Prepare the iPhone build for App Store review (FR-026): declare the privacy manifest in `mobile/app.json` (`ios.privacyManifests`: no tracking; collected data = masked message text and a device identifier used only for app functionality), fill in App Privacy details in App Store Connect to match, upload a TestFlight build, and note the TestFlight link and review status in `mobile/README.md`
- [ ] T056 Add a macOS CI job in `.github/workflows/` that runs `pnpm test:ios-core`, and add `--device-filter` to the existing rules-only eval step (CODEOWNERS: owner review)
- [ ] T057 Get the new Sinhala and Tamil strings in `mobile/src/i18n/strings.json` reviewed by a native speaker and remove the draft marks (FR-020)
- [ ] T058 Run all checks (`uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest` in `backend/`; `uv run --project backend python eval/score.py --gemini-off --device-filter`; `pnpm typecheck && pnpm test && pnpm test:ios-core` in `mobile/`) and the full quickstart; report the output in the pull request

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (Phase 1)**: T001 first; its results may change later tasks (R1 fallbacks). T002 → T003
  → T004 touch the same files in order; T005 (the iOS resource sync script that T004's `ios`
  command runs) follows T004; T006 is independent.
- **Foundational (Phase 2)**: after Setup. Blocks every story.
- **US1 (Phase 3)**: after Foundational. Independent of US2–US4.
- **US2 (Phase 4)**: after Foundational. Independent of US1 (separate files except
  `mobile/src/App.tsx`: do T016 before T039 if both are in progress).
- **US3 (Phase 5)**: after Foundational; its "Set up automatic SMS warnings" button needs T040.
- **US4 (Phase 6)**: after US2's export and Swift core (T027, T030–T032).
- **Polish (Phase 7)**: after the stories that will ship.

### Within each story

- Tests before implementation, seen failing (T014→T015; T020→T025; T021→T026; T022→T030–T034;
  T023→T037; T024→T041; T047→T048).
- Backend export before Swift core (T027 before T030–T034 can pass their vector tests).
- Swift core before the action (T030–T034 before T036); T035 and T049 need T005's sync script.
- T029 runs only if the spike (T001) found the broad wake-up word refused.
- Device check last in each story.

## Parallel Example: User Story 2

```bash
# Tests, all different files:
Task: "T021 test_device_patterns.py"
Task: "T022 Swift CoreTests"
Task: "T023 mobile/src/shared.test.ts"

# After T027 (export committed), Swift core pieces in parallel:
Task: "T030 Core/Patterns.swift"
Task: "T031 Core/Masking.swift"
Task: "T033 Core/ApiClient.swift"

# Independent of the Swift work:
Task: "T028 eval/score.py --device-filter"
Task: "T041 strings for the setup page"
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
