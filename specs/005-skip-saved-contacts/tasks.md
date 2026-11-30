---
description: "Task list for spec 005: skip messages from saved contacts"
---

# Tasks: Skip messages from saved contacts

**Input**: `specs/005-skip-saved-contacts/` (spec, plan, research, data-model, contracts, quickstart)

**Tests**: Required (constitution VII). Write each test task first and see it fail.

**Paths**: `…/` below stands for
`mobile/modules/notification-listener/android/src/main/java/lk/surakshapay/notificationlistener/`,
and `…test/` for
`mobile/modules/notification-listener/android/src/test/java/lk/surakshapay/notificationlistener/`.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Amend `.specify/memory/constitution.md` in its own pull request (owner review, CODEOWNERS): principle V and the Platform policy constraint gain the contact lookup, its disclosure and the Contacts permission; MINOR version bump and Sync Impact Report (research R9)
- [X] T002 [P] Add the contact rule to the safety summary in `AGENTS.md` (never copy, store or send contacts; a saved contact's message is not read further)
- [X] T003 [P] Add `testImplementation 'junit:junit:4.13.2'` to `mobile/modules/notification-listener/android/build.gradle` and confirm `./gradlew :notification-listener:testDebugUnitTest` runs from `mobile/android` with an empty test

---

## Phase 2: Foundational (blocks every story)

- [ ] T004 Spike S1 on a real phone, on a throwaway branch `spike/contact-notification-extras` that is never merged: add a temporary `Log.d` to `extractMessage` in `…/SurakshaNotificationListenerService.kt` (debug build, test messages, read with `adb logcat`, nothing stored) and, for one saved and one unsaved sender, note the title, `sender_person` name and link, and `EXTRA_PEOPLE_LIST` of notifications from Google Messages, Samsung Messages, WhatsApp (chat and group) and Viber; bring only the results table back into `specs/005-skip-saved-contacts/research.md` R3
- [ ] T005 From T004, settle research R3 for every app in `specs/005-skip-saved-contacts/research.md`: which apps carry a contact link, which go on the name-rule list (only apps that never show a sender-chosen name for an unsaved sender; never an SMS app), and which cannot tell contacts apart. If SMS cannot, stop and ask the owner to choose (R3 "What S1 decides"), then record the choice in `specs/005-skip-saved-contacts/spec.md` Edge Cases, FR-012 and Assumptions
- [X] T006 Failing tests in `…test/ContactCheckTest.kt` for the pure part: `classify` (number with spaces, dashes and `+`; fewer than 7 digits is a name; `~Name` is a chosen name; null and blank are none) and `normalise` (the four formats of spec SC-003 give one value)
- [X] T007 Create `…/ContactCheck.kt` with `classify` and `normalise` so T006 passes (contracts §1)
- [X] T008 Failing tests in `…test/ContactCheckTest.kt` for `decide` with a fake `ContactLookup`: order of research R3 (permission, contact link, number, name rule, unknown); a name from an app that is not on the name-rule list is `UNKNOWN` even when a contact has that name; an SMS sender name equal to a contact's name is `UNKNOWN`; `~Name` is `UNKNOWN` for every app; a lookup error gives `UNKNOWN`; a contact with no phone number is `UNKNOWN` for a number sender; the three results of data-model.md "Contact decision"
- [X] T009 Create `…/ContactLookup.kt` (the interface of contracts §1 and `AndroidContactLookup`, which asks the contacts provider for the id column only) and implement `ContactCheck.allowed`, `ContactCheck.decide` and `ContactCheck.NAME_RULE_APPS` (from T005) in `…/ContactCheck.kt`, with no logging, so T008 passes (research R2, R3)
- [X] T010 Failing tests in `…test/ContactPrivacyTest.kt`, then make them pass: `AndroidContactLookup.PROJECTION` is exactly the id column; every `ContactLookup` function returns a Boolean; `ContactCheck.decide` returns only a `Decision` (FR-007, SC-005)
- [X] T011 Failing tests in `…test/MessageGateTest.kt`: `NOT_ALLOWED` calls neither callback; `SAVED_CONTACT` calls only `countSkip`, with no arguments; `UNKNOWN` calls only `startTask`; then create `…/MessageGate.kt` so they pass (contracts §1, SC-004)
- [X] T012 Add `<uses-permission android:name="android.permission.READ_CONTACTS" />` with a comment naming this spec and "lookup only" to `mobile/modules/notification-listener/android/src/main/AndroidManifest.xml` (contracts §4)

---

## Phase 3: User Story 1 - Messages from people I know stay private (P1)

**Goal**: a saved contact's message is dropped in Kotlin and nothing of it is kept.

**Independent test**: quickstart "Contact skipped" and "Number formats" rows; no request in the API log.

- [X] T013 [US1] In `…/SurakshaNotificationListenerService.kt` call `ContactCheck.decide` and `MessageGate.handle` after the existing skips; pass the sender's contact link from `sender_person` or `EXTRA_PEOPLE_LIST`; build the task bundle only inside the `startTask` callback; the `countSkip` callback adds 1 to data-model.md "Module preferences.contact_skips" (contracts §1)
- [X] T014 [US1] Add `isSavedContact(packageName, sender)`, `getContactSkips` and `resetContactSkips` to `…/NotificationListenerModule.kt` and their wrappers to `mobile/modules/notification-listener/index.ts` and `mobile/modules/notification-listener/src/NotificationListenerModule.ts` (contracts §2)
- [X] T015 [US1] Failing tests in `mobile/src/alerts/process.test.ts`: a waiting message whose sender is now saved is removed, its `wait-<id>` notice is cancelled and the check is never called; `contacts.isSaved` is called with the message's `app` and `sender`; a waiting message from an unsaved sender is retried as before; a check request carries only the masked text, origin, sender and hits of its own message; no string produced contains "safe"
- [X] T016 [US1] Add `contacts: { allowed(); isSaved(app, sender) }` to `Deps` and the saved-sender drop to `retryWaiting` in `mobile/src/alerts/process.ts` so T015 passes (contracts §3, research R6)
- [X] T017 [US1] Wire `Deps.contacts` to the module functions in `mobile/src/alerts/task.ts`
- [ ] T018 [US1] Rebuild (`pnpm android`) and verify on the emulator: quickstart rows "Contact skipped", "Contact scam skipped", "Paste still works", "Number formats", "Contact saved while waiting" (SC-001, SC-003, SC-004); record results in this file

---

## Phase 4: User Story 2 - Messages from unknown senders are still checked (P1)

**Goal**: spec 003 behaves exactly as before for senders who are not contacts.

**Independent test**: spec 003's demo messages from unsaved numbers and sender names give the same alerts in the same time.

- [X] T019 [US2] Failing tests in `…test/ContactCheckTest.kt`: an unsaved number, a network sender name with no matching contact ("BOC"), no sender, and a sender the lookup fails on all give `UNKNOWN`; fix `…/ContactCheck.kt` if any fails
- [ ] T020 [US2] Verify on the emulator: quickstart rows "Unknown number checked", "Sender name checked", "Unknown, ordinary", then every row of `specs/003-auto-alerts/quickstart.md` from an unsaved number (SC-002, FR-016); record alert times in this file

---

## Phase 5: User Story 3 - The app explains the contact check and asks once (P2)

**Goal**: disclosure before the prompt; without the permission, no automatic checks and a clear notice.

**Independent test**: fresh install shows the explanation first in all three languages; with the permission revoked, no message reaches the API and Home says automatic alerts are off.

- [X] T021 [US3] Failing test in `mobile/src/i18n/strings.test.ts`: the keys of contracts §5 exist in en, si and ta, and none contains "safe" as a judgement or calls a skipped message "checked"
- [X] T022 [US3] Add the keys of contracts §5 to `mobile/src/i18n/strings.json` (en final; si and ta drafted and marked for native-speaker review), including the known limit and the paste advice (FR-008, FR-012), so T021 passes
- [X] T023 [US3] Add `isContactLookupAllowed` to `…/NotificationListenerModule.kt` and its wrappers in `mobile/modules/notification-listener/index.ts` and `mobile/modules/notification-listener/src/NotificationListenerModule.ts`
- [X] T024 [US3] Add `ContactsScreen` to `mobile/src/screens/Onboarding.tsx` (explanation, then `PermissionsAndroid.request(READ_CONTACTS)`) and place it after the Notification access screen in the setup order in `mobile/src/state.tsx` (research R4)
- [X] T025 [US3] In `…/SurakshaNotificationListenerService.kt` start the `retry` task from the network callback only when `ContactCheck.allowed` is true (research R5; `NOT_ALLOWED` for messages is already handled by `MessageGate`)
- [X] T026 [US3] Failing test in `mobile/src/alerts/process.test.ts`: `retryWaiting` makes no check and changes nothing while `contacts.allowed()` is false; then implement it in `mobile/src/alerts/process.ts`
- [X] T027 [US3] Home banner and Settings rows in `mobile/src/screens/Main.tsx`: when the lookup is not allowed, show `contacts_off_*` with an "Allow" button (re-ask, or open the app's system settings) and do not show the "protection is on" wording; when allowed, show `contacts_on_row`; read the state when the app comes to the foreground (FR-009, FR-010)
- [ ] T028 [US3] Verify on the emulator: quickstart rows "Setup explains first", "Permission refused", "Permission back" in en, si and ta (SC-006 first half, SC-007); record results in this file

---

## Phase 6: User Story 4 - WhatsApp and Viber messages from saved contacts are skipped (P2)

**Goal**: the same rule for chat apps, judged by the person who sent the message.

**Independent test**: on a phone with WhatsApp, only messages from unsaved senders reach the API.

- [ ] T029 [US4] Failing tests in `…test/ContactCheckTest.kt` built from the T004 table: a WhatsApp and a Viber message from a saved contact, from an unsaved number, from a `~Name` sender, from an unsaved sender whose chosen name equals a contact's name, and a group message from each kind of sender (the sender is judged, not the group title)
- [ ] T030 [US4] Adjust `…/ContactCheck.kt` and the sender passed from `…/SurakshaNotificationListenerService.kt` (message `sender_person` before the notification title for groups) so T029 passes (FR-005)
- [ ] T031 [US4] Verify on a phone with WhatsApp: 10 messages from saved contacts and 10 from unsaved numbers, chat and group (SC-008); if the two cannot be told apart reliably, remove WhatsApp and Viber from `ContactCheck.NAME_RULE_APPS` in `…/ContactCheck.kt` so their senders are always `UNKNOWN`, and note it in `specs/005-skip-saved-contacts/spec.md` Assumptions

---

## Phase 7: User Story 5 - The same rule on iPhone (P3, after `feat/ios-app` is merged)

**Goal**: the "Check message" action drops saved senders before any check.

**Independent test**: with the automation set up, only the message from an unsaved number is checked.

- [ ] T032 [US5] Spike S2 on an iPhone: confirm the "When I get a message" automation passes the sender to the action in a form that can be looked up; record the result in `specs/005-skip-saved-contacts/research.md` R8. If it does not, mark T033 and T034 as dropped and say so in `specs/005-skip-saved-contacts/spec.md` Assumptions
- [ ] T033 [US5] In `mobile/targets/check-message/CheckMessageIntent.swift` ask `CNContactStore` whether the sender is saved before any check; saved means return without checking or storing; no contact access means no automatic check (FR-006, FR-009)
- [ ] T034 [US5] Add `NSContactsUsageDescription` (same explanation as the Android screen, three languages) to `mobile/targets/check-message/Info.plist` and `mobile/app.json`; verify on an iPhone with one saved and one unsaved sender

---

## Phase 8: Polish

- [X] T035 [P] Show the contacts counter (`contacts_dev_skips`, from `getContactSkips`) on `mobile/src/screens/Developer.tsx` (FR-014; data-model.md "Module preferences.contact_skips")
- [X] T036 "Delete my data" in `mobile/src/screens/Main.tsx` also calls `resetContactSkips` (data-model.md "Module preferences.contact_skips")
- [X] T037 [P] Update `mobile/README.md`: what changed, how to save a test contact on the emulator, the known limits, and the Google Play notes (Data safety entry and privacy-policy line for Contacts, research R4)
- [X] T038 [P] Extend the Claude row in `AI_TOOLS.md` with spec 005
- [ ] T039 Native-speaker review of the si and ta strings added in T022; remove the draft marks in `mobile/src/i18n/strings.json`
- [X] T040 Run `pnpm typecheck && pnpm test` in `mobile/`, `./gradlew :notification-listener:testDebugUnitTest` in `mobile/android`, and `uv run pytest` in `backend/`; record the output in this file
- [ ] T041 Walk through `specs/005-skip-saved-contacts/quickstart.md` on the emulator and record the results in this file

---

## Dependencies

- T001 merges before any code task merges. T004 → T005 before T008, T009 and Phase 6. The spike
  branch of T004 is deleted after T005.
- T003 → T006 → T007 → T008 → T009 → T010. T011 needs T003. T012 before any emulator task.
- US1 (T013–T018) needs Phase 2. T014 before T017. T015 → T016 → T017.
- US2 (T019–T020) needs T013.
- US3 (T021–T028): T021 → T022; T023 before T027; T025 needs T013; T026 needs T016.
- US4 (T029–T031) needs T005 and T013.
- US5 (T032–T034) needs `feat/ios-app` merged; independent of the Android tasks after T001.
- Polish: T035 and T036 need T014; T039 needs T022; T040 and T041 last.

## Parallel work

- T002 and T003 beside T001.
- Kotlin (T006–T014) and the strings (T021–T022) can be done by two people at once.
- T035, T037 and T038 beside each other.

## Implementation strategy

MVP = Phases 1 to 5: SMS on Android, with the disclosure and the "no permission" state. User
Story 3 is P2 in the spec but ships with the MVP, because without the permission screen nothing in
User Story 1 can work on a real phone. Then WhatsApp and Viber (Phase 6), polish, and the iPhone
part once that branch is merged.

Rebase on `main` after `feat/003-auto-alerts` and `feat/ios-app` merge (plan.md "Dependencies on
other branches").

## Verification notes (2026-11-30, emulator Android 16, Google Messages)

Checks: `pnpm typecheck` clean; `pnpm test` 111 passed; Kotlin
`:notification-listener:testDebugUnitTest` 24 passed (ContactCheckTest 18, ContactPrivacyTest 3,
MessageGateTest 3); backend `uv run pytest` 225 passed, 49 skipped.

The emulator runs used a stand-in server on port 8000 that logs each request and always answers
High, because Docker was not running. So they prove which messages leave the phone, not the real
verdicts.

- Setup: the contact explanation is shown as step 3 of 5, before Android's permission prompt (en).
- Permission refused: a scam SMS and a contact's SMS gave 0 requests; Home showed "Automatic alerts
  are off" with "Allow contact lookup"; allowing it brought back "Watching for scams".
- Saved contact (`0771234567`, and the same number as `+94771234567`): three messages that match
  the filter, one of them the BOC scam text, gave 0 requests and no alert; the skip counter read 3;
  the app's stored file held none of their text, the contact's name or number.
- Unsaved number: the BOC scam reached the server within about 1 s with only its own masked text,
  origin, sender, hits and language; a pop-up alert was posted; an ordinary message was kept back
  by the filter as in spec 003.
- Contact saved while waiting: a message waiting for a retry was dropped with no request once its
  sender was saved, and its notice disappeared.
- Settings shows the contact row with the known limit; the Developer screen shows the counter;
  "Delete my data" reset the counter and the stored data.

Not done, so their tasks stay open:

- (Done 2026-11-30 during the merge to main: T001 and T002. The constitution is at v1.4.0 and
  lands in the same pull request as this code, not in its own one, because every branch was
  merged together that day.)
- T004, T005: only Google Messages on the emulator was tested. Samsung Messages, WhatsApp and
  Viber need a real phone. T008 and T009 were built on the emulator result; their rule for other
  apps is "a name counts as unknown".
- T018: the "Paste still works" row and the spaced number form were not run on the emulator (the
  spaced form is unit-tested).
- T020: spec 003's quickstart was not rerun in full, and the 20-attempt timing of SC-002 was not
  measured against the real server.
- T028: the setup and Home screens were looked at in English only.
- T029 to T034: WhatsApp, Viber and iPhone.
- T039: native-speaker review of the new Sinhala and Tamil strings (the `contacts_*` keys).
- T041: the full quickstart walk.
