# Implementation Plan: Complaint desk

**Branch**: `feat/007-complaint-desk` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-complaint-desk/spec.md`

## Summary

After phase 1's verdict, the app:
- says what to do for each scam type;
- asks reviewed follow-up questions (did you open the link, share a code, send money);
- shows the departments a deterministic routing table picks.

"Report this" opens a complaint form already filled from the check. An AI helper fills the
remaining fields from the user's own words: Gemini extracts each value with an exact quote, code
validates it, and the user confirms it. Identity details are typed separately, encrypted, and
never sent to Gemini.

Gemini drafts the statement with placeholders only, so it cannot invent a number or name. The
user approves the exact text, and one ticket (`cases` row, SP-<year>-<seq>) is created with
department labels.

Admin officers work tickets in the Authority Desk (React, in `dashboard/`, Firebase sign-in):
- an inbox with filters;
- ticket detail with similar tickets and a labelled AI summary;
- status changes, notes and department labels;
- an overview of trends.

The citizen sees the reference and a read-only status in "My reports". There is no messaging.

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript strict (dashboard: React 19 + Vite;
mobile: React Native / Expo dev build)

**Primary Dependencies**:
- Existing: FastAPI, SQLAlchemy async + Alembic, pydantic, `google-genai` (Gemini Flash).
- Newly explicit: `cryptography` (Fernet, R8) and `google-auth` (Firebase token check, R9). Both
  are already installed as transitive dependencies.
- Dashboard: `react-router-dom` and `firebase` (R15), plus `vitest` and `@testing-library/react`
  as dev dependencies for the demo-notice test.
- Mobile: none new.

**Storage**:
- PostgreSQL:
  - new tables `complaints` and `complainants`;
  - `cases` and `officers` extended;
  - `case_events` reused (data-model.md).
- Reviewed JSON data files in `backend/app/data/`.

**Testing**: pytest (backend, Gemini mocked with fakes as in `tests/test_check.py`); node --test
(mobile); vitest (dashboard); `eval/complaints/score.py` against real Gemini for SC-002 and SC-003.

**Target Platform**: Linux server (Cloud Run demo deploy); Android 8+ app (iPhone uses the same
screens through paste and share); desktop browser for the Authority Desk.

**Project Type**: Mobile app + API + web dashboard (existing monorepo).

**Performance Goals**:
- each helper turn answers in under 8 s (Gemini timeout), otherwise form mode;
- a new ticket is visible in the inbox in under 10 s (SC-005);
- a complaint is filed in under 4 minutes median (SC-001).

**Constraints**:
- no identity data to Gemini (SC-009);
- no digit written by the model reaches a statement (R4);
- works without Redis (R10, R12);
- no real government endpoints.

**Scale/Scope**: Demo scale (hundreds of tickets, a handful of admins). The work is:
- 6 backend modules, about 9 app routes and 8 desk routes;
- 4 dashboard pages;
- 5 mobile screens to wire up or add.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | How this plan complies |
| --- | --- |
| **I. Gemini at the core** | Gemini does the new AI work: extraction (R1), drafting (R4) and the summary (R10). Model names come from config. ⚠️ Principle I lists Gemini's uses explicitly. Complaint extraction and drafting fit "core AI work" but should be named in the amendment (see Complexity Tracking). |
| **II. Code decides, the model advises** | <ul><li>Every Gemini output has a `responseSchema`.</li><li>Routing is a code table, and a model suggestion never changes it (R3).</li><li>Critical is set by code from the follow-up answers (R2).</li><li>Every extracted value needs an exact quote (R1), like red-flag evidence.</li></ul> |
| **III. Never invent, never pretend** | <ul><li>Empty fields stay empty.</li><li>Skipped fields are recorded as skipped.</li><li>Placeholder-only drafts make invented numbers impossible (R4).</li><li>The basic form is labelled (R6).</li><li>The AI summary is labelled.</li><li>The app shows "Received" only after the ticket exists.</li><li>No status or text says "safe" (FR-037).</li></ul> |
| **IV. Bank first; contacts only from the directory** | <ul><li>"Call your bank first" stays above "Report to" when money or credentials are involved (FR-006).</li><li>No data file or template holds a phone number, email or link (`contracts/data-files.md`).</li><li>Departments are generic, with no contacts.</li></ul> |
| **V. Untrusted input, minimal data** | <ul><li>Answers are masked by `redact.py` before Gemini and storage (FR-010).</li><li>The prompts treat the message and answers as data (FR-021).</li><li>Identity is collected only per complaint, with consent, encrypted (R8), viewed with an audit entry, and deletable (R16).</li></ul>⚠️ Storing NIC and phone is new for the project and needs wording in V (amendment). |
| **VI. The user approves every filing** | Submission needs the approved `draft_hash` and `approve: true` (FR-018). Nothing is sent to any real authority. ⚠️ VI's text "a team-hosted copy of the CERT form" must become "the team-hosted Authority Desk" (amendment). |
| **VII. Tested safety, measured accuracy** | <ul><li>Each rule above has a named test (quickstart §1).</li><li>The routing test is exhaustive.</li><li>The helper eval measures fact accuracy and invented facts (SC-002).</li><li>Safety modules (`complaints/intake.py`, `complaints/draft.py`, `complaints/identity.py`, `complaints/routing.py`) are written test-first and should be added to CODEOWNERS.</li><li>The INS type gets eval messages (R14).</li></ul> |
| **VIII. Simple and on time** | <ul><li>`cases` is reused as the ticket.</li><li>Departments are a JSON file, not a table.</li><li>No messaging, no assignment, no worker or Redis dependency (R7, R10).</li><li>Voice uses keyboard dictation (R5).</li><li>Charts are plain SVG.</li></ul>⚠️ VIII lists "referral tracking" as a pilot feature. The Authority Desk's ticket statuses are the demo's stand-in for the authorities, a user decision (2026-12-01); real referral tracking stays pilot. |

**Gate result**: PASS with three items that need the owner's amendment before merge (I, V, VI
wording). This is the same path as spec 006's amendment. Nothing violates a principle's intent.
The amendment draft is a task in `tasks.md`.

**Re-check after Phase 1 design**: still PASS.
- The contracts keep identity out of every Gemini input (`contracts/gemini-schemas.md`).
- Every user-facing string is a template key.
- The draft guard and quote rule are specified as code checks with tests.

## Project Structure

### Documentation (this feature)

```text
specs/007-complaint-desk/
├── plan.md              # This file
├── research.md          # Phase 0: decisions R1–R16
├── data-model.md        # Phase 1: tables, states, validation
├── quickstart.md        # Phase 1: how to validate end to end
├── contracts/
│   ├── app-complaints.md   # app routes (+ /app/check additions)
│   ├── desk-api.md         # Authority Desk routes
│   ├── gemini-schemas.md   # extraction, draft, summary calls and their guards
│   └── data-files.md       # departments, follow-ups, fields, institutions
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── complaints/                 # NEW: the complaint domain
│   │   ├── routing.py              #   scam type + follow-ups -> departments (R3)
│   │   ├── fields.py               #   field kinds and validation (data-model "Field values")
│   │   ├── intake.py               #   the helper: next question, Gemini extraction, quote check (R1, R6)
│   │   ├── draft.py                #   placeholder drafting, draft guard, template fallback, hash (R4)
│   │   ├── identity.py             #   Fernet encrypt/decrypt, formats, delete (R8, R16)
│   │   ├── summary.py              #   admin AI summary background task (R10)
│   │   └── similar.py              #   shared-indicator queries and counts (R11)
│   ├── api/
│   │   ├── complaints.py           # NEW: /app/complaints*, /app/reports, /app/me/details
│   │   ├── desk.py                 # NEW: /desk/* (replaces the stubs in cases.py)
│   │   ├── desk_auth.py            # NEW: Firebase token check + officer allow-list (R9)
│   │   └── mobile.py               # CHANGED: wording.todo / followups / report_to
│   ├── pipeline/respond.py         # CHANGED: todo and follow-up wording
│   ├── schemas/analysis.py         # CHANGED: ScamType.INS
│   ├── models/tables.py            # CHANGED: complaints, complainants, cases, officers
│   ├── data/                       # NEW: departments.json, followups.json, complaint_fields.json,
│   │                               #      institutions.json; CHANGED: scam_types.json, templates/*
│   ├── prompts/                    # NEW: complaint_extract.md, complaint_draft.md, case_summary.md
│   └── config.py                   # CHANGED: identity_key, desk_auth, firebase_project_id
├── migrations/versions/            # NEW: one migration
├── scripts/seed_desk.py            # NEW: demo admins and sample tickets
└── tests/                          # NEW: test_routing, test_complaint_fields, test_intake, test_draft,
                                    #      test_complaints_api, test_identity_privacy, test_desk_api

dashboard/src/
├── App.tsx                         # CHANGED: router + shell with the demo notice
├── lib/{api,auth,types}.ts         # CHANGED: desk API client, Firebase/dev sign-in, mirrored types
├── components/{DemoNotice,RiskTag,Filters,Timeline,Bars}.tsx   # NEW
└── pages/{SignIn,Inbox,Ticket,Overview}.tsx                    # NEW (InboxPage.tsx replaced)

mobile/src/
├── api.ts                          # CHANGED: complaint routes
├── screens/Verdict.tsx             # CHANGED: todo, follow-up questions, "Report to" card
├── screens/Complaint.tsx           # NEW: helper (one question at a time) + whole-form view
├── screens/Report.tsx              # CHANGED: identity + consent, review + approve, My reports (real data)
└── i18n/strings.json               # CHANGED: screen labels in en/si/ta

eval/complaints/                    # NEW: cases.jsonl (20 scripted conversations) + score.py
eval/messages/                      # CHANGED: INS examples (R14)
```

**Structure Decision**: Use the existing three-part monorepo. The complaint logic gets its own
`backend/app/complaints/` package beside `pipeline/`, so the safety-critical pieces (routing,
intake, draft guard, identity) are small, separately testable modules. The Authority Desk grows
inside `dashboard/` (decision D3), and the mobile work wires the existing sample screens to the
API.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
| --- | --- | --- |
| Constitution amendment (I, V, VI wording) | <ul><li>Spec 007 stores NIC and phone with consent.</li><li>It replaces the "copy of the CERT form" demo with the Authority Desk.</li><li>It adds Gemini extraction and drafting uses.</li></ul> | Skipping the identity details would make complaints useless to authorities. Keeping the CERT form copy contradicts the user's phase 2 decision. Only the owner can change the text. |
| Field-level encryption for identity | PDPA; NIC and phone are high-risk data | Plain columns protected only by access control: one database leak would expose every complainant |
| `desk_auth=dev` mode | The team can build and test before the Firebase project exists | Waiting for Firebase blocks the dashboard work; the mode refuses to run in production |
