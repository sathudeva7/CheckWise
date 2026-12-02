# Research: Complaint desk (spec 007)

Each decision lists what was chosen, why, and what else was considered. "Existing" means already
in the repo on `main` (97bca49).

## R1. How the "AI agent" fills the form: Gemini extracts, code runs the conversation

- **Decision**: The helper is a deterministic dialogue manager in code
  (`complaints/intake.py`), with Gemini used only to read the user's answers.
  - Code picks the next empty required field, in a fixed order.
  - The question text comes from reviewed templates.
  - Each free-text answer is masked by `pipeline/redact.py`, then sent to Gemini Flash with the
    list of fields still open. Gemini returns candidate values in a fixed `responseSchema`
    (`ComplaintExtraction`, see `contracts/gemini-schemas.md`). Each value carries the exact
    quote from the answer it came from.
  - Code drops any value whose quote is not in the masked answer (the same rule as red-flag
    evidence in `guard.py`), then validates type and range.
  - The app shows each surviving value for Yes / Change / Skip.
- **Rationale**: Principle II (code decides) and III (never invent). Gemini never chooses
  questions, never sees identity fields, and cannot add a fact without quoting the user. One
  extraction call per answer keeps cost and latency low.
- **Alternatives considered**:
  - A free-running tool-calling agent that asks its own questions. Rejected: its questions
    could not be reviewed in Sinhala and Tamil, and it could drift or follow instructions found
    in the scam text.
  - A plain form with no AI. Rejected as the main path, because users are not form-literate.
    It is kept as the fallback (R6).

## R2. Follow-up questions after the verdict

- **Decision**:
  - The questions live in a reviewed data file, `data/followups.json`.
  - Each scam type lists the question keys it uses: `opened_link`, `shared_code`,
    `installed_app`, `sent_money`, `used_bank_card`, `paid_insurance`.
  - The texts are templates `followup.<key>` in en, si and ta.
  - `/app/check` returns them in a new `wording.followups` list for High verdicts.
  - The app sends the answers when the complaint starts (`POST /app/complaints`). The server
    sets Critical with the existing guard rule: High plus acted.
- **Rationale**: They extend the existing "I clicked / I shared the code / I paid" buttons
  (`mobile/src/screens/Verdict.tsx`) instead of adding a second mechanism. Critical stays set by
  code (principle II).
- **Alternatives considered**: Gemini generating the questions per message. Rejected: the
  questions must be reviewed, and they must be stable so the routing is testable (SC-004).

## R3. Routing to departments

- **Decision**:
  - A pure function `complaints/routing.route(scam_type, answers) -> list[DeptCode]`, using the
    table in `data/departments.json` (see `contracts/data-files.md`).
  - The lead department is first. The output is deterministic and covered by an exhaustive
    parametrised test over every scam type and every answer combination (SC-004).
  - A department Gemini suggests in the drafting call is stored separately
    (`cases.suggested_department`) and never changes the routed list.
- **Rationale**: Principle II; the spec's FR-004/FR-005.
- **Alternatives considered**: Gemini picks the departments. Rejected for the same reasons as R2.

## R4. Statement drafting with no room to invent facts: slot-filled drafts

- **Decision**:
  - Gemini writes **only the English statement** (for the Authority Desk), using **placeholders
    only** for facts, for example `{amount}`, `{date}`, `{bank}`, `{link}`.
  - The statement in the user's language (si or ta) is always the reviewed template
    `statement` filled with the confirmed fields. The constitution requires that Sinhala and
    Tamil text the user reads comes from reviewed templates (analysis finding C2). When the
    user's language is English, the user reads the English statement.
  - Code checks the raw draft, the draft guard (`complaints/draft.py`):
    - it contains no digits outside placeholders;
    - every placeholder names a confirmed, non-empty field;
    - it is under 1,200 characters.
  - Code then fills the placeholders from the confirmed fields.
  - If any check fails, or Gemini fails or exceeds 8 s, the reviewed template statement
    `statement.<lang>` is used.
  - The final text is hashed (SHA-256), and the hash is what the user approves.
- **Rationale**: FR-017 asks that no amount, date, number, account or name appear unless it was
  confirmed. With placeholders the model cannot write a number at all; names and banks enter only
  through slots. This is easier to test than comparing free text against facts.
- **Alternatives considered**:
  - Free text plus a "facts present" checker. Rejected: names and dates in Sinhala and Tamil are
    hard to match reliably.
  - The template only. This is kept as the fallback; it reads stiffly, but it is always correct.

## R4b. Masking answers on the phone, and NIC numbers (analysis findings C3, I1)

- **Decision**:
  - The app runs its existing `mask()` (`mobile/src/filter/redact.ts`, exported from
    `redact.py`) on every free-text answer and every `text` field value before sending. The
    server masks again.
  - Identity fields are never masked: they are the one place where the user deliberately gives
    their NIC and phone, and they never reach Gemini.
  - `redact.py` gains NIC masking: old NIC (9 digits + V/X) and new NIC (12 digits starting with
    19 or 20), kept as `[NIC ••••1234]`. The patterns are re-exported to the phone with
    `scripts/export_mobile_patterns.py`.
- **Rationale**:
  - Constitution V: "The app masks them on the phone before sending".
  - Without NIC masking, a user typing their NIC into an answer would send it to Gemini
    (SC-009).

## R5. Voice answers

- **Decision**: For the MVP, rely on the phone keyboard's voice typing: Gboard supports Sinhala,
  Tamil and English dictation. The app's text box gets a hint: "Tap the microphone on your
  keyboard to speak". No audio leaves the app.
- **Rationale**: Zero new code, no audio storage, and no new privacy surface (principle VIII).
  The bot's voice path is not built yet.
- **Alternatives considered**:
  - Recording audio and sending it to Gemini for transcription. Deferred: it needs media
    storage, retention and a consent text.

## R6. Fallback when Gemini is down

- **Decision**:
  - The fallback triggers when the extraction call fails, returns an invalid schema, or exceeds
    `settings.gemini_timeout_s` (8 s).
  - The complaint switches to `source = form`, and the API returns `mode: "form"`.
  - The app then shows every field with the label template `basic_form_label` ("Basic form (AI
    unavailable)"). Fields already confirmed are kept.
  - Drafting falls back to the template (R4). Once a complaint is in form mode it stays there.
- **Rationale**: FR-014, principle III (no silent fallback).

## R7. Ticket storage: reuse `cases`; departments are labels

- **Decision**:
  - The ticket is the existing `cases` row, which already has `ref_no`, `status`, `priority`,
    `district`, `ai_summary` and `analysis_id`.
  - New columns on `cases`:
    - `complaint_id`;
    - `departments` (jsonb list of codes, lead first);
    - `suggested_department`;
    - `outcome`;
    - `closed_at`;
    - `not_judged_scam`.
  - `CaseStatus` becomes New, In review, Action taken, Closed.
  - Departments are not a database table: their names and labels come from
    `data/departments.json`.
  - `OfficerRole` is reduced to `admin`.
  - `referrals` stays unused (pilot).
- **Rationale**: The clarifications made departments labels and gave one admin role, so per-
  department tickets and a `departments` table (decision D6) are no longer needed. Fewer tables
  follows principle VIII. The existing `ref_no.py` and `case_events` work as is.
- **Alternatives considered**: The D6 tables `desk_tickets`, `ticket_messages` and
  `departments`. Dropped after the 2026-12-01 clarifications: no per-department tickets and no
  messaging.

## R8. Protecting identity details

- **Decision**:
  - The fields live in a separate `complainants` table, encrypted in the application with
    Fernet from `cryptography`, which is already installed and becomes an explicit dependency.
  - The key comes from `settings.identity_key`. With no key, the identity endpoints return 503:
    they fail closed and never store plain text.
  - The server decrypts only for `GET /desk/tickets/{id}/identity`, which writes a
    `case_events` row (`action = "identity_viewed"`) before returning.
  - The identity request schema has `extra="forbid"`. The Gemini call functions take no identity
    parameter, and a test asserts that captured Gemini requests never contain the test NIC or
    phone (SC-009).
- **Rationale**: FR-015, FR-016, FR-030, SC-009; PDPA.
- **Alternatives considered**: Postgres `pgcrypto`. Rejected: the key would travel in SQL and
  could appear in logs.

## R9. Admin sign-in in the Authority Desk

- **Decision**:
  - The dashboard uses the Firebase Auth web SDK (email and password).
  - The backend verifies the ID token with `google.oauth2.id_token.verify_firebase_token`.
    `google-auth` is already installed through `google-genai`, so no new backend dependency is
    needed.
  - The verified `uid` must match an `officers` row (an allow-list), otherwise 403.
  - Setting `desk_auth`:
    - `firebase` is the default, and the only value allowed when `env=production`;
    - `dev` accepts `Bearer dev:<officer-uid>`, for local runs and tests without a Firebase
      project. The app refuses to start with `desk_auth=dev` in production.
  - Demo admins are seeded by `scripts/seed_desk.py`.
- **Rationale**: The constitution's stack names Firebase Authentication for the dashboard, and
  the user confirmed it (D4). The dev mode lets the team build before the Firebase project
  exists.
- **Alternatives considered**: Backend-issued passwords and JWTs. Rejected: they would mean
  building password storage and reset ourselves.

## R10. AI summary for the admin

- **Decision**:
  - After submit, FastAPI `BackgroundTasks` calls Gemini Flash once to write a 3–4 line English
    summary from the masked statement and the confirmed fields. No identity data is sent.
  - The summary is stored in `cases.ai_summary` and shown labelled "AI summary".
  - On failure it stays empty (FR-033).
- **Rationale**: The demo deploy may run without Redis (`RATE_LIMIT_STORE=memory`, PR #16), so the
  arq worker may not be running. A background task needs nothing new. `workers/filing_worker.py`
  stays a stub for the pilot.
- **Alternatives considered**: An arq job. Rejected for the demo for the reason above.

## R11. Similar tickets and indicator counts

- **Decision**:
  - SQL over `analyses.indicators` (jsonb), joining `cases → analyses`.
  - Two tickets are similar when they share a normalised value of kind `url`, `domain`, `phone`
    or `account`.
  - The counts on the detail page use the same query.
- **Rationale**: The data already exists per analysis, and no new table is needed.
  `message_indicators` is not populated today.

## R12. Abuse limits and resumable complaints

- **Decision**:
  - One complaint per (user, check): `POST /app/complaints` returns the existing one if it is
    still collecting or in review (idempotent).
  - The 3-per-day limit counts `complaints.submitted_at` in the database for the device's user
    over the last 24 hours. It works without Redis.
  - Unfinished complaints older than 7 days are deleted when the app's API starts and once a day
    by the same cleanup function. There is no separate scheduler.
- **Rationale**: FR-020, simple and testable.

## R13. Retention of closed tickets and identity (default, open for /speckit-clarify)

- **Decision**: Identity details are deleted when the user asks, or 180 days after the ticket is
  closed, whichever comes first. The ticket keeps its masked content.
- **Rationale**: PDPA data minimisation. The 30-day media rule doesn't fit complaints, because
  authorities may need them longer. This is flagged for `/speckit-clarify`.

## R14. The new insurance scam type (INS)

- **Decision**: Add `ScamType.INS` to:
  - `schemas/analysis.py`;
  - `data/scam_types.json` (which feeds the prompt);
  - the type label templates `type.INS` (en, si, ta);
  - `dashboard/src/lib/types.ts`;
  - 6 or more labelled insurance messages in `eval/` (scam and genuine insurer SMS).

  Spec 006's on-phone classifier is binary (scam or not), so it needs no change.
- **Rationale**: FR-001.

## R15. Dashboard libraries

- **Decision**:
  - Add `react-router-dom` (pages) and `firebase` (auth) to `dashboard/`.
  - Data fetching uses small typed hooks over `fetch` in `src/lib/api.ts`.
  - Charts are simple SVG bars. No chart library.
- **Rationale**: Principle VIII. The overview needs only counts by category and day.
- **Alternatives considered**: TanStack Query and Recharts. They are not needed at demo scale.

## R16. Citizen statuses and "Delete my data"

- **Decision**:
  - `GET /app/reports` maps each case status to a citizen status key
    (`report_status.received`, `.looking`, `.action`, `.closed`), with the text from the app's
    templates.
  - `DELETE /app/me/details` deletes every `complainants` row of the device's user and writes a
    `case_events` row `identity_deleted_by_user` on each case.
- **Rationale**: FR-035, FR-036. Full account deletion stays out of scope; it isn't built for the
  app yet.
