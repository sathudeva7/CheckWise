# Data model: Complaint desk (spec 007)

One Alembic migration. Existing tables are in `backend/app/models/tables.py`; research decisions
are referenced as R-numbers (`research.md`).

## New table: `complaints`

One citizen's complaint, linked to one check. It is created by `POST /app/complaints`.

| Field | Type | Rules |
| --- | --- | --- |
| id | bigint PK | |
| user_id | FK users, cascade | The device's user |
| message_id | FK messages, cascade | The check (`check_id` from `/app/check`). Unique together with user_id while the status is `collecting` or `review` (R12) |
| status | enum `collecting`, `review`, `submitted`, `abandoned` | See the state machine below |
| source | enum `helper`, `form` | Becomes `form` when Gemini fails or times out, and never changes back (R6) |
| lang | `en`, `si` or `ta` | The user's language for questions and the local statement |
| followups | jsonb `{key: bool}` | Answers to the follow-up questions (R2); keys come from `data/followups.json` |
| departments | jsonb list of codes | From `routing.route` at creation; picked by the user for Low or OK checks (FR-022) |
| fields | jsonb `{field_key: {value, by}}` | `by` is `prefill`, `user` or `helper`. Only confirmed values are stored. A skipped field is stored as `{"skipped": true}`. A field with no entry is empty |
| pending | jsonb | Helper candidates waiting for Yes, Change or Skip; never used in a statement |
| questions_asked | int | The helper stops at 10 (FR-013) |
| narrative_masked | text | The user's free-text answers, masked, joined in order |
| statement_en | text, null | Filled final text (R4) |
| statement_local | text, null | The reviewed `statement` template in `lang`, filled with the confirmed fields (never written by Gemini); null when lang is `en` |
| statement_source | enum `gemini`, `template`, null | |
| suggested_department | varchar(16), null | From the drafting call (English statement); copied to `cases.suggested_department` at submit when not already routed |
| draft_hash | char(64), null | SHA-256 of `statement_en + "\n" + statement_local`; set at each draft |
| approved_at | timestamptz, null | Set at submit, and only when the submitted hash equals `draft_hash` (FR-018) |
| submitted_at | timestamptz, null | Used by the 3-per-day limit (R12) |
| created_at, updated_at | timestamptz | Unfinished complaints are deleted 7 days after `updated_at` |

**State machine**

```
collecting --(all required fields filled or skipped, or 10 questions)--> review
collecting --(user opens the whole form and taps Continue)-------------> review
review     --(user changes a field)------------------------------------> review (draft rebuilt, new hash)
review     --(submit with matching draft_hash, consent on)-------------> submitted
collecting | review --(7 days with no change)-------------------------> deleted
```

`abandoned` is set when the user discards the complaint in the app. The row is deleted by the
same cleanup.

**Field values (validated in code, `complaints/fields.py`)**

| Kind | Rule |
| --- | --- |
| `amount` | Number > 0 and ≤ 100,000,000, in LKR; stored as an integer number of rupees |
| `date` | ISO date, not after today (Asia/Colombo), and not more than 2 years ago |
| `bank` / `insurer` | One code from `data/institutions.json` (reviewed list), or `other` with text up to 60 characters |
| `last4` | Exactly 4 digits |
| `text` | Up to 1,000 characters, masked (an answer is limited to 1,000 too) |
| `choice` | One of the options listed for that field in `data/complaint_fields.json` |
| `yesno` | Boolean |

## New table: `complainants`

Identity details for one complaint (FR-015, FR-016, R8).

| Field | Type | Rules |
| --- | --- | --- |
| complaint_id | PK, FK complaints, cascade | One row per complaint |
| name_enc | bytea | Fernet-encrypted; plain name 2–100 characters |
| nic_enc | bytea | Plain value must match `^\d{9}[VvXx]$` or `^\d{12}$` |
| phone_enc | bytea | Plain value must be a Sri Lankan mobile or landline in `+94` or `0` form; stored as `+94…` |
| district | varchar(32) | One of Sri Lanka's 25 districts (not encrypted: needed for filters and trends) |
| consent_at | timestamptz | Required. The row cannot exist without it |

Deleted by `DELETE /app/me/details` and by the 180-day retention rule after closure (R13). When
it is deleted, the ticket shows "The complainant deleted their details".

## Changed table: `cases` (the ticket)

| Field | Change | Rules |
| --- | --- | --- |
| complaint_id | **new**, FK complaints, unique | |
| departments | **new**, jsonb list of department codes | At least one; the first is the lead (FR-019, FR-028) |
| suggested_department | **new**, varchar(16), null | From the drafting call; shown only as a suggestion (FR-005) |
| not_judged_scam | **new**, bool | True when the check was Low or OK (FR-022) |
| outcome | **new**, enum `resolved`, `not_actionable`, `duplicate`, null | Required when status becomes Closed |
| closed_at | **new**, timestamptz, null | |
| risk | **new**, enum Risk | Copied from the analysis at submit; Critical when the analysis was High and any "acted" follow-up was yes. Set by code (principle II) |
| status | **changed** enum | `New`, `In review`, `Action taken`, `Closed`. Old values `Triaged` and `Referred` are mapped to `In review` in the migration (no production data exists) |
| ref_no, user_id, analysis_id, priority, district, ai_summary, created_at | unchanged | `ref_no` from `app/ref_no.py`; `district` copied from the complainant at submit; `analysis_id` is the analysis of `message_id` |
| assigned_to, campaign_id | unchanged, unused | No assignment in this spec |

**Ticket status transitions (FR-029)**

```
New --> In review --> Action taken --> Closed
New --> Closed            (outcome duplicate or not_actionable)
In review --> Closed      (outcome duplicate or not_actionable)
```

There are no backward moves. Every change writes a `case_events` row.

**Citizen status mapping (FR-035)**: New → `received`; In review → `looking`; Action taken →
`action`; Closed → `closed`.

## Changed table: `officers`

| Field | Change |
| --- | --- |
| role | Enum reduced to `admin` (R7) |
| email | **new**, varchar(200): shown in the timeline |
| active | **new**, bool, default true: an inactive officer's token gets 403 |
| org | unchanged, set to "Authority Desk (demo)" |

## Reused table: `case_events` (timeline and audit trail)

The table is unchanged. The `action` values used by this spec:

| action | actor | note |
| --- | --- | --- |
| `submitted` | `citizen` | none |
| `status_changed` | officer email | `"New -> In review"` |
| `note_added` | officer email | The note text (internal; never shown to the citizen) |
| `departments_changed` | officer email | `"BANK,CYBER -> BANK,CYBER,POLICE"` |
| `closed` | officer email | The outcome |
| `identity_viewed` | officer email | none; written **before** the details are returned (FR-030) |
| `identity_deleted_by_user` | `citizen` | none |
| `ai_summary_added` | `system` | none |

## Reference data (reviewed files in `backend/app/data/`, formats in `contracts/data-files.md`)

| File | Holds |
| --- | --- |
| `departments.json` | The 4 departments (plus optional TELCO): code, generic names in en, si, ta, real counterpart (documentation only), and the routing table |
| `followups.json` | Follow-up question keys per scam type, and which ones mean "acted" |
| `complaint_fields.json` | The fields each department needs: key, kind, required, order, options |
| `institutions.json` | Banks and insurers for `bank` and `insurer` fields (names only; no contacts) |
| `templates/{en,si,ta}.json` | New keys: `todo.<TYPE>`, `followup.<key>`, `question.<field>`, `basic_form_label`, `statement` template, `report_status.*`, `type.INS`, `dept.<CODE>` |

## Unchanged and unused

`referrals` and `campaigns` are kept for the pilot. `message_indicators` is not used (R11).
