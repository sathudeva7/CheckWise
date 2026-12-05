# Implementation Plan: iPhone message checks

**Branch**: `feat/ios-message-checks` | **Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-iphone-message-checks/spec.md`

## Summary

Bring the Suraksha-Pay app to iPhone without pretending iOS allows reading messages. The React
Native app runs on iPhone with paste and a share extension (`expo-share-intent`). A small Swift App
Intents extension, "Check message", is run by a Shortcuts automation on almost every SMS and
iMessage: it runs the on-device filter offline, and only for flagged messages masks secrets, calls
the existing `/app/check`, posts a local notification with the server's wording and hands the
reply to the app's Verdict screen. Filter and masking patterns come from one build-time export of
`rules.py` and `redact.py` shared with Android, with new broad "needs a check" signals so the
filter can pass ≥ 98% of scams. A Message Filter extension that files High-risk SMS under Junk is
the stretch goal. Day 1 is a device spike that confirms the iOS behaviour the design depends on.

## Revision 2026-12-05 (User Story 2)

The filter work in this plan predates Android's filter and the spec 006 phone classifier. User
Story 2 is now built this way (research R13; spec Clarifications 2026-12-05):

- **Filter**: no `device_patterns.py`, no `DEVICE_SIGNALS`, no Swift core. The action runs the
  Android filter code (`mobile/src/filter/`) packed into `targets/check-message/filter.js` by
  `mobile/scripts/build-ios-filter.mjs`, in JavaScriptCore (`PhoneFilter.swift`). `decide.ts` holds
  the decision both phones use. contracts/device-patterns.md is superseded.
- **Action**: `CheckMessageIntent.swift` (flow), `SurakshaApi.swift` (keychain token,
  `/app/check`), `Alerts.swift` (early warning, verdict, "could not check"), `SharedStore.swift`
  (App Group `lang`, `paused`, `found`, `waiting`). It never registers a device.
- **App**: `IphoneSetup.tsx` (disclosure, notification permission, token, steps); Home lists the
  action's `found` scams (`iphoneFound.ts`, `shared.ts`); an alert tap opens the verdict
  (`App.tsx`); the token is saved "after first unlock". The FR-027 inbox is removed.
- **Saved contacts**: not skipped on iPhone yet (constitution v1.5.0 exception).
- **Checks**: `pnpm test` (bundle in a bare JS context, `decide.ts`, `iphoneFound.ts`),
  `pnpm check:ios-filter` (the bundle in JavaScriptCore), `pnpm check:ios-swift` (type-checks
  the Swift against the iOS SDK with the local Xcode). The app build itself still needs Xcode 26,
  so iPhone builds use EAS.

Constitution Check for this revision: V passes with the v1.5.0 exception; VII: the filter's recall
gate is Android's (same code); VIII: no new dependency (the bundler uses `typescript`).

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript 6 strict with React Native 0.88 / Expo SDK
58 (app); Swift 6.2 with **Xcode 26 or later** for every iPhone build. Expo SDK 58's
`expo-modules-jsi` declares Swift tools 6.2, so Xcode 16.4 (Swift 6.1, on the build Mac on 29 Nov)
fails with "package 'apple' is using Swift tools version 6.2.0". Our own extensions compile on 16.4
(checked in the spike build), but the app as a whole does not

**Primary Dependencies**: existing FastAPI stack; app adds `@bacons/apple-targets` 5.0.0,
`expo-share-intent` 9.0.0 (+ `expo-linking`, `expo-constants` peers), `expo-notifications` 58.1;
Apple frameworks AppIntents, UserNotifications, Security (keychain), IdentityLookup (stretch)

**Storage**: no database change (`devices.platform` and `messages.origin` are `String(16)`). On the
phone: keychain item shared by app and extensions; App Group `group.lk.surakshapay.app` for the
language and flagged-message verdicts (newest 20, ≤ 7 days, deleted once shown)

**Testing**: pytest (API values, export freshness and dialect, signals, `score.py
--device-filter`); `swift test` on the shared Swift core against the exported vectors; `node
--test` on pure TypeScript modules; quickstart on a real iPhone

**Target Platform**: iPhone, iOS 17 or later (App Intents extension with App Shortcuts; confirmed
in the R1 spike); Android unchanged (10+); backend reachable over HTTPS

**Project Type**: mobile app + web API (existing `mobile/` and `backend/`), plus iPhone extension
targets generated at prebuild

**Performance Goals**: notification within 10 s of the SMS arriving (SC-002); on-device filter
under 50 ms per message so most runs end almost at once; shared-message verdict within 10 s of the
app opening (SC-001)

**Constraints**: nothing leaves the phone unless the filter flags it; secrets masked on the phone;
no push; HTTPS only (App Transport Security); extension memory and run-time limits; no
hand-copied patterns; Android behaviour unchanged (FR-003)

**Scale/Scope**: hackathon demo on one or two iPhones; 3 native targets (share, check-message,
stretch message-filter), 1 new screen, ~10 changed files on each side

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constitution v1.2.0 (amended 2026-11-29 for this spec).

| Principle | How this plan complies | Status |
| --- | --- | --- |
| I. Gemini at the core | Every check, shared or automated, goes through the existing `/app/check` and its single Gemini call | Pass |
| II. Code decides | Server guard unchanged; the phone never sets a risk. Signals only decide whether to send; the SMS filter acts only on rules.py High-risk rules (R12) | Pass |
| III. Never invent, never pretend | Filter finds nothing → the action stops silently; Low shows nothing; every notification ends with the OTP/PIN/CVV reminder; SMS filter returns `.none`, never `.allow`; failures show "could not check", never a risk; basic-check label carried into the notification (R7) | Pass |
| IV. Bank first; directory only | Notification body prefers `bank_step`; all wording from the server's templates; no contacts in Swift or the export | Pass |
| V. Untrusted input, minimal data | On-phone masking before sending (Swift, exported patterns); only flagged messages sent; flagged replies kept on the phone only until shown; token in the keychain; one build-time export for both platforms with a freshness test (R4, R5) | Pass |
| VI. User approves every filing | No filing in this spec | Pass |
| VII. Tested safety | `rules.py` signals test-first with CODEOWNERS review; Swift filter and masking tested against Python vectors; `--device-filter` gate ≥ 98%. The 7-sample eval set makes the gate weak until it grows (R6 risk) | Pass, review needed |
| VIII. Simple and on time | Two libraries, one native target for the must-haves, no new server endpoint or service; SMS filter only after Stories 1–3 | Pass |

Re-check after Phase 1 design: unchanged, all pass. CODEOWNERS paths touched:
`backend/app/pipeline/rules.py` (new `DEVICE_SIGNALS`). `redact.py` is read by the export, not
changed. No migration.

## Project Structure

### Documentation (this feature)

```text
specs/003-iphone-message-checks/
├── spec.md
├── plan.md                  # This file
├── research.md              # R1–R12
├── data-model.md            # server values, phone-side storage, the pattern export
├── quickstart.md            # backend, Swift core and real-iPhone validation
├── contracts/
│   ├── app-api-changes.md   # new platform and origin values for /app/*
│   ├── device-patterns.md   # export and vectors format
│   └── check-message-action.md  # the action's input, behaviour, notification, hand-off
├── checklists/requirements.md
└── tasks.md                 # /speckit-tasks
```

### Source Code (files this feature adds or changes)

```text
backend/
├── app/
│   ├── api/mobile.py              # platform "ios", origin "automation"
│   ├── device_patterns.py         # NEW: build the export + vectors; CLI writes mobile/assets/
│   └── pipeline/rules.py          # + DEVICE_SIGNALS                                  [CODEOWNERS]
└── tests/
    ├── test_app_api.py            # + iOS registration, automation origin
    ├── test_device_patterns.py    # NEW: committed export is fresh; dialect subset; vectors
    └── test_rules.py              # + signals (test-first)
eval/score.py                      # + --device-filter

mobile/
├── app.json                       # ios.bundleIdentifier, appleTeamId, App Group, keychain
│                                  #   group, privacy manifest, plugins (apple-targets,
│                                  #   share-intent, notifications)
├── package.json                   # + libraries; + "ios", "test:ios-core" scripts
├── assets/
│   ├── device-patterns.json       # NEW (generated, committed)
│   └── device-patterns.vectors.json  # NEW (generated, committed)
├── modules/notification-listener/ # optional native module; no-ops off Android
├── scripts/sync-ios-resources.mjs # NEW: copies the export and notice strings into targets/
├── targets/
│   ├── Package.swift              # NEW: SwiftPM package for `swift test`
│   ├── check-message/             # NEW: App Intents extension (expo-target.config.js,
│   │   ├── CheckMessageIntent.swift   # intent + App Shortcut, notification, hand-off)
│   │   └── Core/                  # NEW: Patterns, Filter, Masking (Luhn), ApiClient, Notice
│   ├── message-filter/            # NEW (stretch): Core -> ../check-message/Core
│   └── Tests/CoreTests/           # NEW: vectors, notification choice, send-nothing rule
└── src/
    ├── App.tsx                    # + ShareIntentProvider, notification-tap handling
    ├── api.ts                     # origin argument, platform, keychain options on iPhone
    ├── shared.ts (+ .test.ts)     # NEW: App Group writes (lang), stored verdict read/delete
    ├── share.ts (+ .test.ts)      # NEW: shared item → text to check or "text only" note
    ├── state.tsx                  # listener only on Android
    ├── screens/IphoneSetup.tsx    # NEW: wake-up word, steps, Open Shortcuts, permission
    ├── screens/Onboarding.tsx     # iPhone page instead of notification access
    ├── screens/Main.tsx           # hide Android-only controls on iPhone
    └── i18n/strings.json          # + iPhone setup, share note, could-not-check notice
mobile/README.md                   # iPhone build, team ID, HTTPS backend, Shortcuts setup
AGENTS.md                          # + `pnpm ios`, `pnpm test:ios-core`, export command
AI_TOOLS.md                        # extend the Claude row (spec 003)
```

**Structure Decision**: extend `backend/` and `mobile/`; native iPhone code lives only under
`mobile/targets/` (generated into `mobile/ios` at prebuild, which stays gitignored). No new
backend service or endpoint.

## Delivery order (for /speckit-tasks)

0. **Device spike** (R1), 30 Nov: Xcode 26 installed on the build Mac (see Technical Context);
   Apple team ID, bundle id, App Group and keychain group; a
   throwaway build with the three targets; check the six R1 items on a real iPhone. Record the
   results in research.md and pick fallbacks before going on.
1. Backend: `ios` platform and `automation` origin (tests first; contract update).
2. Patterns: `DEVICE_SIGNALS` in rules.py (test-first, owner review), `device_patterns.py` export
   and vectors, freshness test, `score.py --device-filter`.
3. App on iPhone: optional Android module, iOS config, `pnpm ios`; paste check works (Story 1
   base).
4. Share extension and the "text only" path (Story 1).
5. Swift core with `swift test` against the vectors.
6. Check message action, notification, App Group hand-off, tap opens the Verdict (Story 2).
7. iPhone setup page, first-run iPhone page, Home changes, strings (Story 3).
8. Stretch: Message Filter extension (Story 4), only if 1–7 are done by 6 Dec.
9. Quickstart on a real iPhone, all checks, README, AGENTS.md, AI_TOOLS.md; privacy manifest and a
   TestFlight build for App Store review (FR-026).

Each step is one commit on `feat/ios-message-checks`. The pull request needs the owner's review
for `rules.py` and the constitution change already on this branch.

## Complexity Tracking

No constitution violations to justify.
