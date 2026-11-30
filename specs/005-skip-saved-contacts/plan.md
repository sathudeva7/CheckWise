# Implementation Plan: Skip messages from saved contacts

**Branch**: `feat/skip-saved-contacts` | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-skip-saved-contacts/spec.md`

## Summary

Before spec 003's pipeline starts, the Android notification listener asks the phone whether the
message's sender is a saved contact. A contact's message is dropped in Kotlin: the JavaScript task
never starts, so the text never reaches the filter, storage or the network. Messages from unknown
senders go through spec 003 unchanged. The lookup needs the Contacts permission, asked for after a
new setup screen that explains it. Without the permission the app checks nothing automatically and
says so on Home and in Settings; pasting and sharing still work. The server is not touched. The
iPhone part is designed here and built after the iPhone branch merges.

## Technical Context

**Language/Version**: Kotlin (the one notification-listener module); TypeScript 6 strict, React
Native 0.88 / Expo SDK 58

**Primary Dependencies**: existing only. Android's contacts provider (`ContactsContract`) and
React Native's `PermissionsAndroid`; JUnit 4 as a test dependency of the module

**Storage**: one integer in the module's private preferences (how many messages were skipped);
`suraksha.json` unchanged; server unchanged

**Testing**: JVM unit tests for `ContactCheck` (new for this module); Node `node --test` for
`alerts/process.test.ts` and `strings.test.ts`; emulator quickstart; one phone test with WhatsApp

**Target Platform**: Android 10+ (emulator Android 16). iPhone later (research R8)

**Project Type**: mobile app + existing API

**Performance Goals**: the contact decision adds under 50 ms per message; spec 003's 10 s alert
time for unknown senders still holds (SC-002)

**Constraints**: a contact's message never leaves Kotlin; nothing from the contact list is copied,
stored, sent or logged; no "safe" or "checked" wording for skipped messages; no SMS permission

**Scale/Scope**: one phone; three small new Kotlin files, one new setup screen, about 12 new
strings per language

**Open device facts** (spikes, first tasks): S1, what Messages, WhatsApp and Viber notifications
carry about the sender (decides the name rule, research R3); S2, whether the iPhone automation
passes the sender (research R8).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
| --- | --- | --- |
| I. Gemini at the core | Checks for unknown senders still go through `/app/check` | Pass |
| II. Code decides | No change to verdicts; the contact check only decides whether a message is looked at | Pass |
| III. Never invent, never pretend | A skipped message gets no verdict and no "safe" or "checked" label; "automatic alerts are off" is shown when the lookup is refused, never hidden | Pass |
| IV. Bank first; directory only | Untouched | Pass |
| V. Untrusted input, minimal data | Fewer messages are read than before; contacts are only looked up, never copied. **But** V lists what the app reads only after an in-app disclosure, and does not cover a contact lookup | **Needs amendment** (R9) |
| VI. User approves every filing | No filing in this slice | Pass |
| VII. Tested safety | Kotlin and Node tests in research R10; the eval and its 98% filter gate are unchanged because they judge text, not senders | Pass |
| VIII. Simple and on time | Three small Kotlin files, one screen, no new library, no server change | Pass |
| Constraint: Platform policy | "The app requests no SMS permissions" still holds, but a new sensitive permission (Contacts) is added and must be named there with its disclosure | **Needs amendment** (R9) |

**Gate result**: passes on the condition recorded under Complexity Tracking: the constitution
amendment merges before any code of this spec. Re-check after Phase 1 design: unchanged.

CODEOWNERS paths touched: `.specify/memory/constitution.md` (the amendment, owner review). No
backend path.

## Project Structure

### Documentation (this feature)

```text
specs/005-skip-saved-contacts/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/contact-check.md
├── checklists/requirements.md
└── tasks.md                             # created by /speckit-tasks
```

### Source Code (files this feature adds or changes)

```text
.specify/memory/constitution.md          # amendment, separate PR (R9)
AGENTS.md                                # safety summary gains the contact rule

mobile/
├── modules/notification-listener/
│   ├── android/build.gradle                               # + JUnit test dependency
│   ├── android/src/main/AndroidManifest.xml               # + READ_CONTACTS
│   ├── android/…/ContactCheck.kt                          # NEW: allowed, decide, classify, normalise
│   ├── android/…/ContactLookup.kt                         # NEW: yes/no interface to the contacts
│   ├── android/…/MessageGate.kt                           # NEW: start the task, count a skip, or neither
│   ├── android/…/SurakshaNotificationListenerService.kt   # decide, then MessageGate
│   ├── android/…/NotificationListenerModule.kt            # + 4 functions (contracts §2)
│   ├── android/src/test/…/ContactCheckTest.kt, ContactPrivacyTest.kt, MessageGateTest.kt   # NEW
│   └── index.ts, src/NotificationListenerModule.ts        # + 4 functions
├── src/alerts/process.ts (+ .test.ts)   # Deps.contacts; retryWaiting drops saved senders
├── src/alerts/task.ts                   # wire Deps.contacts to the module
├── src/screens/Onboarding.tsx           # NEW screen: contact explanation, then the prompt
├── src/screens/Main.tsx                 # Home banner; Settings row; reset counter on delete
├── src/screens/Developer.tsx            # contacts counter
├── src/state.tsx                        # setup step order; lookup state on foreground
├── src/i18n/strings.json                # new keys (en final; si and ta reviewed)
└── README.md                            # what changed, how to test with a saved contact
```

**Structure Decision**: extend the one Kotlin module and `mobile/src`; no backend, eval or
dashboard change.

## Delivery order (for /speckit-tasks)

1. Constitution amendment and AGENTS.md (own pull request, owner review).
2. Spike S1 on a phone: what the notifications carry. Update research R3 and, if needed, the spec's
   known limits.
3. Kotlin: `ContactCheck` pure part, tests first; then the lookup, the listener call, the manifest
   and the module functions. Rebuild.
4. JavaScript: `Deps.contacts`, tests first; `retryWaiting`; task wiring.
5. Screens and strings: setup screen, Home banner, Settings row, Developer counter, delete.
6. README, AI_TOOLS, checks, emulator quickstart, the WhatsApp phone test.
7. Later, after `feat/ios-app` merges: spike S2 and the iPhone action (User Story 5).

## Dependencies on other branches

- Built on `feat/003-auto-alerts`, which is not merged. This branch must be rebased once it is.
- `feat/ios-app` changes `Main.tsx`, `state.tsx`, `strings.json` and the module's TypeScript file
  too, and already amends the constitution to 1.2.0. Merge order: 003 auto-alerts, then the iPhone
  branch, then this one, so the amendment here is written once against the final text.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Principle V and the Platform policy constraint do not cover a contact lookup or a Contacts permission | The feature cannot tell a saved sender from an unknown one without asking the phone | Guessing from the sender text alone (a number means unknown, a name means contact) needs no permission, but a scammer's SMS sender name would then be skipped as if it were a contact |
