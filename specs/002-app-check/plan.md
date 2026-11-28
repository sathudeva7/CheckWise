# Implementation Plan: App registration and real message checks

**Branch**: `feat/mobile-app-scaffold` | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-app-check/spec.md`

## Summary

Give the Android app a real backend. `POST /app/devices` registers an install with no sign-in and
returns a random device token (the server keeps its SHA-256). `POST /app/check` runs the spec 001
pipeline on pasted text within the 8-second budget and returns the verdict plus its wording,
taken from the reviewed templates in the app's language, as structured parts. AI-written warning
signs follow the app language through one prompt rule. The app keeps the token in secure storage,
calls the API from the Checking screen, and shows the server's verdict for pasted messages; demo
alerts and the report flow stay samples, clearly labelled.

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript 5 strict with React Native 0.88 / Expo SDK 58
(app)

**Primary Dependencies**: FastAPI, SQLAlchemy 2 (async), Alembic, redis/arq, google-genai (existing);
`expo-secure-store` (new, app)

**Storage**: PostgreSQL 17 (one migration: `devices` table, `messages.origin`, `app` channel); Redis
for rate-limit counters

**Testing**: pytest with `FakeAnalyser`, `fakeredis` and the rolled-back database fixture; for the app,
Node 24's built-in `node --test` on pure TypeScript modules, `pnpm typecheck`, and the quickstart run
on the emulator

**Target Platform**: Linux/Windows server for the API; Android 10+ (emulator Android 16) for the app

**Project Type**: mobile app + web API (existing `backend/` and `mobile/`)

**Performance Goals**: verdict on screen within 10 s for 95% of checks with AI on (spec SC-001);
the server's own work outside the Gemini call under 500 ms

**Constraints**: Gemini budget 8 s then labelled basic check; app gives up after 15 s; text ≤ 4,000
characters; no personal data on registration; token stored only as a hash

**Scale/Scope**: hackathon demo (a few devices); limits 10 checks per device per minute and 10
registrations per address per hour

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
| --- | --- | --- |
| I. Gemini at the core | Same single Flash call; the flag-language line is part of that call, no second call (research R3) | Pass |
| II. Code decides | Guard unchanged; Critical only from the guard; device hits never read, so they cannot lower risk (R6) | Pass |
| III. Never invent, never pretend | Rules-only verdict carries `basic_label`; app shows "could not check" instead of a verdict on failure; report flow labelled "Demo: nothing is sent yet" (FR-021) | Pass |
| IV. Bank first; directory only | Wording comes from `build_reply_parts`, the same code as the bot; contacts only from `directory.json` (R4) | Pass |
| V. Untrusted input, minimal data | Server redacts again; only redacted text, origin and analysis stored; token hashed; no sender, IP or device hits stored (data-model.md) | Pass |
| VI. User approves every filing | Nothing is filed in this slice | Pass |
| VII. Tested safety | Backend safety changes (`respond.py`, prompt, migration) are test-first with CODEOWNERS review (research R10). The app's honesty rules (no risk on a failed check, no Critical from the app, demo note on reports) live in pure modules tested with `node --test` (`verdictView.test.ts`, `strings.test.ts`) | Pass, review needed |
| VIII. Simple and on time | Two endpoints, one table, one native library; no new services | Pass |

Re-check after Phase 1 design: unchanged, all pass. CODEOWNERS paths touched:
`backend/app/pipeline/respond.py`, `backend/app/prompts/analyse_system.md`, `backend/migrations/`,
`backend/app/data/templates/` only if a new template is needed (none planned).

## Project Structure

### Documentation (this feature)

```text
specs/002-app-check/
├── spec.md
├── plan.md              # This file
├── research.md          # R1–R10
├── data-model.md        # users / devices / messages changes, Redis keys
├── quickstart.md        # Backend and emulator validation
├── contracts/app-api.md # POST /app/devices, POST /app/check
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (files this feature adds or changes)

```text
backend/
├── app/
│   ├── api/
│   │   ├── mobile.py           # NEW: /app/devices, /app/check, bearer-token dependency, limits
│   │   └── deps.py             # + get_redis (reuses the arq pool on app.state)
│   ├── main.py                 # + include the app router
│   ├── models/tables.py        # + Channel.APP, Device, Message.origin
│   ├── pipeline/
│   │   ├── analyse.py          # + AnalysisInput.flag_language, line in build_user_turn
│   │   ├── check.py            # + reply_language argument
│   │   └── respond.py          # build_reply_parts + ReplyParts; build_reply joins them   [CODEOWNERS]
│   ├── prompts/analyse_system.md  # + flag-language rule                                   [CODEOWNERS]
│   └── storage/
│       ├── checks.py           # + save_app_check, shared insert helper
│       └── devices.py          # NEW: register_device, device_for_token, touch
├── migrations/versions/        # NEW migration                                             [CODEOWNERS]
└── tests/
    ├── test_app_api.py         # NEW
    ├── test_respond.py         # + parts tests
    ├── test_analyse.py         # + flag-language line
    ├── test_check.py           # + reply_language override
    └── test_storage_checks.py  # + origin stored for app checks

mobile/
├── package.json                # + expo-secure-store
├── src/
│   ├── api.ts                  # NEW: ensureDevice, checkText, timeout, re-register on 401
│   ├── verdictView.ts (+ .test.ts)  # NEW: pure mapping of the response and of failures to what the screen shows
│   ├── i18n/strings.test.ts    # NEW: all keys in en/si/ta, demo note, no "sent" claims
│   ├── state.tsx               # + lastCheck, checkError, recentChecks
│   ├── screens/Verdict.tsx     # Checking calls the API; Verdict renders the server response
│   ├── screens/Report.tsx      # + "Demo: nothing is sent yet" note
│   ├── screens/Main.tsx        # + demo note on My reports; real recent checks on Home
│   └── i18n/strings.json       # + could-not-check, try again, demo note, length note
└── README.md                   # + API address, adb reverse, what is real now

AI_TOOLS.md                     # extend the Claude row (spec 002)
AGENTS.md                       # mobile commands in the table (spec 002 adds them)
```

**Structure Decision**: extend the existing `backend/` and `mobile/` projects; no new project. The
app API gets its own router module so the Telegram webhook and the internal `/analyse` stay
untouched.

## Delivery order (for /speckit-tasks)

1. Migration and models (Channel.APP, Device, Message.origin). Test: upgrade/downgrade, storage.
2. `respond.build_reply_parts` (test-first; existing reply tests must stay green).
3. Flag language: prompt rule, `AnalysisInput.flag_language`, `check_text(reply_language=...)`.
4. `storage/devices.py`, `save_app_check`; `/app/devices`; `/app/check`; limits. Tests in
   `test_app_api.py`.
5. App: `expo-secure-store`, `src/api.ts`, state, Checking and Verdict screens, error state.
6. App: demo labels on the report flow (FR-021), strings, README; AGENTS.md mobile commands.
7. Full checks, quickstart on the emulator, AI_TOOLS.md.

Each step is one commit on `feat/mobile-app-scaffold`. The pull request (when the user asks for one)
needs Sathursan's review for the CODEOWNERS paths above.

## Complexity Tracking

No constitution violations to justify.
