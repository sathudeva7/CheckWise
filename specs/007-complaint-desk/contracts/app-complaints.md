# Contract: app complaint API (spec 007)

These routes extend `specs/002-app-check/contracts/app-api.md`. Every route requires
`Authorization: Bearer <device_token>`; an unknown token gets 401.

Request bodies use `extra="forbid"`. Every user-facing string in a response comes from the
templates, in the complaint's `lang`.

**Masking on the phone (research R4b):** the app runs `mask()` on every `text` answer and every
`text` field value before sending. The server masks again with `redact.py`. Identity values
(`PUT …/identity`) are never masked and never reach Gemini.

## `GET /app/departments?lang=si`

Returns `[{ "code": "BANK", "name": "…" }, …]`: the active departments with names from the
templates. Used by the department picker when the user reports a Low or "not a scam" check
(FR-022).

## Change to `POST /app/check` (existing)

`wording` gains two fields. Existing fields are unchanged.

```json
{
  "todo": "Do not open the link. If you entered your card number, call your bank now…",
  "followups": [
    { "key": "opened_link",    "text": "Did you open the link?" },
    { "key": "shared_code",    "text": "Did you enter a card number, password or code?" },
    { "key": "sent_money",     "text": "Did you send or lose money?" }
  ],
  "report_to": [ { "code": "BANK", "name": "Banking Fraud Desk" }, { "code": "CYBER", "name": "Cyber Incident Desk" } ]
}
```

- `todo`: `null` for OK and off-topic checks.
- `followups`: only for High verdicts; otherwise `[]`.
- `report_to`: the routing for "no follow-up answers yet". It is `[]` for Low, OK and off-topic
  checks.

### `wording.playbook` (added 2026-12-06)

What to do once the user says they acted, by scam type and by what they did. The steps are
reviewed content (`backend/app/data/playbooks.json`, wording in the templates); code picks them
(`backend/app/pipeline/playbooks.py`), never the model.

```json
{
  "playbook": {
    "open": "See what to do now",
    "plans": [
      {
        "when": ["shared_code"],
        "urgent": true,
        "title": "Act now",
        "sub": "You may already be affected. Do these in order.",
        "steps": [
          { "key": "block_card", "title": "Call your bank now", "body": "Ask them to block…", "action": "call_bank" },
          { "key": "report", "title": "Report it", "body": "We prepare the complaint…", "action": "report" }
        ]
      }
    ]
  }
}
```

- One plan for every combination of the scam type's "acted" follow-up keys. The app shows the
  plan whose `when` equals the user's "yes" answers; it never joins or reorders steps.
- `action`: `call_bank` (opens the dialer; no number is sent), `report` (starts the complaint)
  or `null`.
- When `when` holds `sent_money` or `shared_code`, the first step is a `call_bank` step
  (constitution IV).
- `null` for Low and off-topic checks, for a scam type without a playbook (covered now: OTP, BNK,
  IMP, APK), and for a language whose own template file lacks the step wording. The app then
  shows its general emergency screen.

## `POST /app/complaints`: start or resume a complaint

Request:

```json
{ "check_id": 1234,
  "followups": { "opened_link": true, "shared_code": true, "sent_money": true },
  "departments": null }
```

- `check_id` must be a check of this device's user, or the response is 404.
- `followups` keys must belong to the check's scam type, or the response is 422.
- `departments` is only allowed (and then required, 1 to 4 codes) when the check was Low or OK
  (FR-022). Otherwise it must be `null`.

Response `201` (new) or `200` (resumed). This is the **Complaint view** that every complaint
route returns:

```json
{
  "complaint_id": 77,
  "status": "collecting",
  "mode": "helper",
  "mode_label": null,
  "risk": "Critical",
  "bank_first": true,
  "departments": [ { "code": "BANK", "name": "Banking Fraud Desk", "lead": true },
                   { "code": "CYBER", "name": "Cyber Incident Desk", "lead": false },
                   { "code": "POLICE", "name": "Police Cyber Crime Desk", "lead": false } ],
  "fields": [
    { "key": "scam_type", "label": "Scam type", "kind": "text", "required": true,
      "value": "Bank phishing link", "state": "confirmed", "by": "prefill" },
    { "key": "amount_lost", "label": "Amount lost (LKR)", "kind": "amount", "required": true,
      "value": null, "state": "empty", "by": null },
    { "key": "bank", "label": "Bank", "kind": "bank", "required": true,
      "value": "BOC", "display": "Bank of Ceylon", "state": "pending", "by": "helper" }
  ],
  "question": { "field": "amount_lost", "text": "How much money was taken? Write the amount in rupees." },
  "questions_asked": 2,
  "notice": null
}
```

- `mode` is `"helper"` or `"form"`. In form mode, `mode_label` is "Basic form (AI unavailable)"
  and `question` is null.
- `state` is one of `confirmed`, `pending` (waiting for Yes / Change / Skip), `skipped` or
  `empty`.
- `question` is null when the next step is review.
- `risk` is Critical only when the check was High and a follow-up marked as "acted" is true.
  Code sets it.
- `notice` holds a templated message for 429 and other refusals.

Errors:
- `429` with `{notice}` when the device submitted 3 complaints in the last 24 hours;
- `404` for an unknown check;
- `409` when the check already has a submitted complaint. The body then includes its `ref_no`.

## `POST /app/complaints/{id}/answer`: one helper turn

Request, exactly one of these shapes:

```json
{ "text": "they took 25000 from my BOC savings account last night" }
{ "confirm": { "field": "bank" } }
{ "change": { "field": "bank", "value": "PEOPLES" } }
{ "skip":   { "field": "transaction_ref" } }
```

- `text` is up to 1,000 characters. It is masked, added to `narrative_masked`, and sent to
  Gemini with the open fields (`contracts/gemini-schemas.md`). The candidates come back as
  `pending`.
- `confirm`, `change` and `skip` make no Gemini call. `change` values are validated by kind
  (data-model "Field values"), and a wrong value gets 422 with a templated `notice`.
- When Gemini fails or exceeds 8 s, the response comes back with `mode: "form"`. The text is
  kept in the narrative, and nothing is extracted from it.

Response `200`: the Complaint view.

## `PUT /app/complaints/{id}/fields`: the whole-form view

Request: `{ "values": { "amount_lost": 25000, "date_lost": "2026-11-30" } }`. Each value is
validated. Accepted values become `confirmed` with `by: "user"`.

This route is also the only input in form mode. Response: the Complaint view.

## `POST /app/complaints/{id}/review`: go to review and build the statement

Allowed from `collecting` once every required field is confirmed or skipped, or after 10
questions, or when the user chooses to go on. It moves the complaint to `review` and builds the
draft (research R4). Pending candidates are dropped.

Response `200`:

```json
{
  "complaint_id": 77,
  "status": "review",
  "statement_local": "…",
  "statement_en": "…",
  "statement_source": "gemini",
  "draft_hash": "9f2c…",
  "departments": [ … ],
  "identity_required": true
}
```

## `PUT /app/complaints/{id}/identity`

Request:

```json
{ "name": "N. Perera", "nic": "199012345678", "phone": "0771234567",
  "district": "Colombo", "consent": true }
```

- `consent` must be `true`, or the response is 422.
- Formats are as in the data model.
- The values are stored encrypted. The server returns 503 when the identity key is not
  configured.

Response `204`. Identity is never returned to the app after this.

## `POST /app/complaints/{id}/submit`

Request: `{ "draft_hash": "9f2c…", "approve": true }`.

- The complaint must be in `review`, with identity and consent present.
- `draft_hash` must equal the current hash, or the response is `409` with the new draft view
  (FR-018).
- The 3-per-day limit is checked again.

Response `201`:

```json
{ "ref_no": "SP-2026-000142", "status": "received", "status_text": "Received" }
```

Side effects:
- one `cases` row and a `case_events` `submitted` row;
- the AI summary background task (research R10).

## `GET /app/reports`: "My reports"

Optional `?lang=en|si|ta`: the app's current language, so a switch in Settings shows at once.
Without it, the language the server last saw from this install (`users.preferred_lang`). The same
parameter works on `GET /app/reports/{ref_no}`.

Response `200`, newest first, up to 50:

```json
[ { "ref_no": "SP-2026-000142", "submitted_at": "2026-12-01T09:20:00+05:30",
    "scam_type_label": "Bank phishing link",
    "departments": [ "Banking Fraud Desk", "Cyber Incident Desk", "Police Cyber Crime Desk" ],
    "status": "looking", "status_text": "Being looked at",
    "details_deleted": false } ]
```

Internal notes, the AI summary and outcomes other than "Closed" are never included (FR-035).

## `GET /app/reports/{ref_no}`: one report

The same fields as a "My reports" row, plus what the report page shows. `404` when the reference
is unknown or belongs to another device.

```json
{ "...": "the My reports row",
  "steps": [ { "status": "received", "text": "Received", "at": "2026-12-01T09:20:00+05:30",
               "done": true, "current": false },
             { "status": "looking", "text": "Being looked at", "at": "2026-12-02T10:05:00+05:30",
               "done": true, "current": true },
             { "status": "action", "text": "Action taken", "at": null, "done": false, "current": false },
             { "status": "closed", "text": "Closed", "at": null, "done": false, "current": false } ],
  "statement_local": null, "statement_en": "I received a message ...",
  "advice": "todo.<scam type> from the templates, or null",
  "wait_advice": "report_wait from the templates" }
```

Step dates come only from the desk's `status_changed` events; a step skipped on the way to
Closed is left out. Notes and other events are never read. Still no messaging (FR-034).

## `DELETE /app/me/details`

Deletes every `complainants` row of the device's user and writes `identity_deleted_by_user` on
each affected case. Response: `204`, also when there was nothing to delete.

## `DELETE /app/complaints/{id}`

Discards an unfinished complaint (status `abandoned`). A submitted complaint gets `409`.
