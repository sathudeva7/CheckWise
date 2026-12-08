# Contract: Authority Desk API (spec 007)

These routes are used by `dashboard/`, are mounted under `/desk`, and replace the stubs in
`backend/app/api/cases.py`.

**Auth.** Every route requires `Authorization: Bearer <Firebase ID token>`. The backend verifies
it (research R9), then requires an active `officers` row with that `uid`.
- Missing or invalid token: `401`.
- Valid token, but not an active officer: `403`.
- In `desk_auth=dev` (never in production), the token is `dev:<officer-uid>`.

There is one role, `admin`, which may use every route.

## `GET /desk/me`

Returns `{ "email": "...", "role": "admin" }`. The dashboard uses it after sign-in.

## `GET /desk/tickets`

Query, every parameter optional:
- `department=BANK`
- `status=New`
- `risk=Critical`
- `type=BNK`
- `district=Colombo`
- `from=2026-11-01&to=2026-12-01`
- `sort=risk` (default) or `sort=newest`
- `cursor=<opaque>`, with a page size of 50

The default order is: Critical first, then High, Medium, Low; within each, oldest first. This is
so the longest-waiting serious ticket is on top. `sort=newest` lists the latest ticket first,
whatever its risk. The desk's inbox page asks for `sort=newest` unless the officer picks
"Critical first".

Response:

```json
{ "items": [ {
    "id": 142, "ref_no": "SP-2026-000142", "risk": "Critical", "scam_type": "BNK",
    "departments": ["BANK", "CYBER", "POLICE"], "status": "New", "district": "Colombo",
    "amount_lost": 25000, "created_at": "...", "age_hours": 2,
    "not_judged_scam": false, "has_ai_summary": true } ],
  "next_cursor": null }
```

## `GET /desk/tickets/{id}`

Response:

```json
{
  "id": 142, "ref_no": "SP-2026-000142", "risk": "Critical", "scam_type": "BNK",
  "status": "New", "outcome": null,
  "departments": [ { "code": "BANK", "name": "Banking Fraud Desk", "lead": true }, … ],
  "suggested_department": "INS",
  "not_judged_scam": false,
  "statement_en": "…", "statement_local": "…", "lang": "si",
  "statement_source": "gemini", "complaint_source": "helper",
  "fields": [ { "key": "amount_lost", "label": "Amount lost (LKR)", "value": "25,000", "by": "helper" }, … ],
  "followups": { "opened_link": true, "shared_code": true, "sent_money": true },
  "message_masked": "BOC: your account is suspended, verify at boc-verify-lk.top",
  "origin": "sms", "received_at": "...",
  "indicators": [ { "kind": "domain", "value": "boc-verify-lk.top", "other_tickets": 3 } ],
  "similar": [ { "id": 131, "ref_no": "SP-2026-000131", "shared": "boc-verify-lk.top" } ],
  "ai_summary": "…", "ai_summary_label": "AI summary",
  "identity_available": true, "identity_deleted": false,
  "district": "Colombo",
  "timeline": [ { "at": "...", "actor": "citizen", "action": "submitted", "note": null }, … ]
}
```

- Identity details are **not** included here.
- `suggested_department` is null when Gemini suggested nothing, or suggested a department that is
  already routed.

## `GET /desk/tickets/{id}/identity`

This route writes `case_events(action="identity_viewed")` first, then returns:

`{ "name": "…", "nic": "…", "phone": "+94…", "district": "…", "consent_at": "…" }`

It returns `410` when the citizen deleted their details.

## `PATCH /desk/tickets/{id}`

Request, any subset of:

```json
{ "status": "In review", "departments": ["BANK", "CYBER", "POLICE", "INS"],
  "outcome": "resolved" }
```

- `status` follows the transitions in data-model.md, and an invalid move gets `409`.
- `Closed` requires `outcome`.
- `departments` needs 1 to 5 known codes, with the first one as lead. An empty list gets `422`.

Each change writes its own `case_events` row. Response: the ticket detail.

## `POST /desk/tickets/{id}/notes`

Request: `{ "note": "Called the bank's fraud unit; dispute opened." }`, 1 to 2,000 characters.
It is stored as `case_events(action="note_added")`, is internal, and is never sent to the app.
Response `201`: the timeline entry.

## `GET /desk/stats`

Query `from` and `to` (default: the last 30 days). Response:

```json
{
  "by_status":     { "New": 7, "In review": 4, "Action taken": 3, "Closed": 19 },
  "by_department": { "BANK": 12, "INS": 3, "POLICE": 15, "CYBER": 9 },
  "by_type":       { "BNK": 10, "OTP": 6, … },
  "by_day":        [ { "day": "2026-11-30", "count": 5 }, … ],
  "by_district":   { "Colombo": 9, … },
  "top_indicators":[ { "kind": "domain", "value": "boc-verify-lk.top", "tickets": 4 }, … ]
}
```

There is no identity data in stats.

## `GET /desk/departments`

Returns the departments from `data/departments.json`: `[{ "code", "name" }]`. Used for filters
and labels.

## Demo notice

Every page of the dashboard, including the sign-in page, shows "Demo portal for DevFest AI
Kasthiram. Not a government system." The app shell renders it around every route. A test renders
every route and checks for it (SC-011).
