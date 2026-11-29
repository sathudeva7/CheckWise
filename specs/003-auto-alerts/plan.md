# Implementation Plan: Automatic scam alerts

**Branch**: `feat/003-auto-alerts` | **Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-auto-alerts/spec.md`

## Summary

Every notification from a watched app starts a React Native headless task (also when the app is
closed). On the phone, a filter built from the server's own patterns decides whether the message
needs a check; if not, it is dropped and only counted. If it does, it is masked on the phone and
sent to `/app/check` (spec 002). High and Critical verdicts pop up, Medium ones arrive quietly, and
both are kept on the phone and listed on Home; Low verdicts leave nothing behind. When the check
fails, a quiet "could not check" notice is shown and the masked message waits for a retry. PR #9's
list of every captured message is removed.

## Technical Context

**Language/Version**: TypeScript 6 strict, React Native 0.88 / Expo SDK 58; Kotlin (one module);
Python 3.12 for the pattern export and the eval

**Primary Dependencies**: existing; `expo-file-system` (already part of Expo, no rebuild for it);
React Native `HeadlessJsTaskService` (no new library)

**Storage**: one JSON file in the app's private documents folder (research R5); server unchanged

**Testing**: pytest (device filter, exported JSON up to date); Node `node --test` for the filter's
parity with Python, the phone store and the orchestration (fakes for check, alerts and storage);
emulator quickstart

**Target Platform**: Android 10+ (emulator Android 16)

**Project Type**: mobile app + existing API

**Performance Goals**: alert within 10 s of the message's notification (SC-001, SC-006); the
filter decides in under 50 ms on the phone

**Constraints**: kept-back messages never leave the phone and are not stored (constitution V);
filter patterns only from the export; no "safe" wording; headless task timeout 30 s

**Scale/Scope**: one phone; found scams ≤ 50, waiting ≤ 20

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
| --- | --- | --- |
| I. Gemini at the core | Checks still go through `/app/check` (one Gemini call) | Pass |
| II. Code decides | The phone shows the server's risk as it is; filter hits are sent as `device_hits`, which cannot lower a risk (spec 002) | Pass |
| III. Never invent, never pretend | Kept-back and Low messages get no verdict and no "safe" label; failed checks get a "could not check" notice, never silence; basic checks stay labelled | Pass |
| IV. Bank first; directory only | Verdict wording and contacts come from the server | Pass |
| V. Untrusted input, minimal data | Filter and masking patterns exported from `rules.py` / `extract.py` / `redact.py` with a parity test; masking on the phone before sending; kept-back and Low messages leave no copy; only found scams and masked waiting messages are stored on the phone | Pass |
| VI. User approves every filing | No filing in this slice | Pass |
| VII. Tested safety | Python and Node tests listed in research R9; eval reports the filter's rates (≥ 98% of scams passed on) | Pass |
| VIII. Simple and on time | No new service, no new native library; one Kotlin service class added | Pass |

Re-check after Phase 1 design: unchanged. CODEOWNERS paths touched: none (the export only reads
`rules.py`, `extract.py`, `redact.py`; `device_filter.py` and the script are new files).

## Project Structure

### Documentation (this feature)

```text
specs/003-auto-alerts/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/background-and-patterns.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (files this feature adds or changes)

```text
backend/
├── app/pipeline/device_filter.py        # NEW: the filter, from the server's own patterns
├── scripts/export_mobile_patterns.py    # NEW: writes mobile/src/filter/patterns.ts
└── tests/test_device_filter.py          # NEW
eval/score.py                            # + filter pass-on / keep-back rates

mobile/
├── index.ts                             # + registerHeadlessTask('SurakshaIncoming')
├── modules/notification-listener/
│   ├── android/…/SurakshaNotificationListenerService.kt   # start the task; network callback
│   ├── android/…/IncomingMessageTaskService.kt            # NEW: HeadlessJsTaskService
│   ├── android/…/ScamAlerts.kt                            # + cancel
│   ├── android/…/NotificationListenerModule.kt            # + cancelAlert, areAlertsAllowed
│   ├── android/src/main/AndroidManifest.xml               # + the task service
│   └── index.ts, src/*.ts                                 # + cancelAlert, areAlertsAllowed
├── src/filter/patterns.ts             # NEW (generated)
├── src/filter/index.ts, redact.ts       # NEW: needsCheck, mask
├── src/filter/filter.test.ts            # NEW: parity with Python
├── src/alerts/store.ts (+ .test.ts)     # NEW: phone storage (pure reducer + file)
├── src/alerts/process.ts (+ .test.ts)   # NEW: one message → filter → mask → check → alert
├── src/alerts/task.ts                   # NEW: the headless task entry
├── src/api.ts                           # checkText gains origin, sender, device_hits
├── src/state.tsx                        # settings from storage; remove `captured`
├── src/screens/Main.tsx                 # Home: found scams, real counter, alerts-blocked note
├── src/screens/Developer.tsx            # decision log, no text
├── src/screens/Onboarding.tsx           # save settings
├── App.tsx                              # deep link to a found scam; retry on foreground
└── src/i18n/strings.json                # notice and Home strings (si/ta drafts)
```

**Structure Decision**: extend `backend/` and `mobile/`; no server API change.

## Delivery order (for /speckit-tasks)

1. Backend: `device_filter.py` + tests; exporter + JSON; eval rates.
2. Phone filter and masking (`src/filter`) with the parity test.
3. Phone store and orchestration (`src/alerts`) with tests.
4. Kotlin: headless task service, network callback, cancel / allowed; manifest; rebuild.
5. Screens: Home, deep link, Developer, settings persistence; remove `captured`.
6. Docs (README, AGENTS commands, AI_TOOLS), checks, emulator quickstart.

## Complexity Tracking

No constitution violations to justify.
