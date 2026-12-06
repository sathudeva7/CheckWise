# Contract: app API (`/app/*`)

JSON over HTTPS (HTTP on the developer's laptop in the hackathon). All text fields are UTF-8.
Spec 002 builds `POST /app/devices` and `POST /app/check`. `POST /app/checks/{id}/events` and
`GET /app/reports` (project document, "API endpoints") are later slices.

## `POST /app/devices` — register an install

No authentication. Rate limit: 10 per caller address per hour.

Request:

```json
{ "platform": "android", "lang": "si" }
```

| Field | Rules |
| --- | --- |
| `platform` | `"android"`, or `"ios"` since spec 003 ([changes](../../003-iphone-message-checks/contracts/app-api-changes.md)) |
| `lang` | `"si"`, `"ta"` or `"en"`; stored as the user's preferred language |

No other fields are accepted (`extra = forbid`), so no personal data can be sent by mistake.

Responses:

| Status | Body |
| --- | --- |
| 201 | `{ "device_token": "<43 url-safe chars>" }` — shown once; the server keeps only its SHA-256 |
| 422 | Validation error |
| 429 | `{ "notice": "<slow_down template in lang>" }` |

## `POST /app/check` — check one message

Header: `Authorization: Bearer <device_token>`. Rate limit: 10 per device per minute.

Request:

```json
{
  "text": "Your BOC account will be suspended. Verify at http://boc-verify.example",
  "origin": "paste",
  "lang": "si",
  "sender": null,
  "device_hits": []
}
```

| Field | Rules |
| --- | --- |
| `text` | 1–4,000 characters after trimming. Redacted on the phone where possible; the server redacts again before anything else |
| `origin` | `"paste"`, `"sms"`, `"whatsapp"`, `"viber"` (added by spec 003 automatic alerts), `"share"`, or `"automation"` (iPhone "Check message" action, spec 003 [changes](../../003-iphone-message-checks/contracts/app-api-changes.md)); stored |
| `lang` | `"si"`, `"ta"` or `"en"`: the language of all wording in the response, including AI-written warning signs |
| `sender` | Optional, ≤ 100 characters. Not stored, not sent to the AI in spec 002 |
| `device_hits` | Optional, ≤ 20 rule ids of ≤ 64 characters. Never lowers a risk; not stored in spec 002 |

Response 200:

```json
{
  "check_id": 42,
  "risk": "High",
  "source": "gemini",
  "uncertain": false,
  "off_topic": false,
  "scam_type": "BNK",
  "bank_first": false,
  "user_acted": false,
  "redacted_text": "Your BOC account will be suspended. Verify at http://boc-verify.example",
  "lang": "si",
  "wording": {
    "basic_label": null,
    "headline": "<verdict_high in si>",
    "type_label": "<type.BNK in si>",
    "bank_step": null,
    "flags_heading": "<red_flags_heading in si>",
    "flags": [
      { "text": "<warning sign in si>", "evidence": "Verify at http://boc-verify.example" }
    ],
    "report_heading": null,
    "contacts": [],
    "advice": null,
    "offer_report": true,
    "universal_rule": "<universal_rule in si>",
    "notice": null
  }
}
```

| Field | Meaning |
| --- | --- |
| `check_id` | Id of the stored check; `null` if storing failed (the verdict is still valid) |
| `risk` | `Low`, `Medium`, `High` or `Critical` (Critical only when code set it: the text itself says the user acted on a High-risk message) |
| `source` | `gemini` or `rules_only`; `rules_only` always comes with `wording.basic_label` |
| `uncertain` | The server is not sure; the headline says so and `advice` explains how to verify |
| `off_topic` | The text is not a received message; only `wording.notice` and `universal_rule` are set |
| `wording.flags` | At most 3. `text` in `lang`; `evidence` is an exact quote from `redacted_text`. Empty for Low |
| `wording.bank_step` | Set when money or credentials are involved; the app shows it before anything else |
| `wording.contacts` | Reporting contacts from the reviewed directory only: `{ "org", "phones", "url", "email", "note" }` |
| `wording.offer_report` | The app shows its own "Prepare my report" button (no text: the bot's "Reply YES" does not apply) |

Every `wording` string comes from `backend/app/data/templates/<lang>.json`, except flag `text`
written by Gemini (in `lang`, research R3) and contact details from `directory.json`.

Errors:

| Status | When | Body |
| --- | --- | --- |
| 401 | Missing, malformed or unknown token | `{ "detail": "unknown device" }`; nothing checked or stored |
| 422 | Empty or too-long text, bad `origin` or `lang` | Validation error; the analyser is not called |
| 429 | Over the device's limit | `{ "notice": "<slow_down template in lang>" }`; the analyser is not called |

## App behaviour (spec FR-004, FR-018)

- No stored token → `POST /app/devices`, store the token in secure storage, then check.
- 401 on a check → register once more, store the new token, retry the check once.
- Any other error, a 429, or no response within 15 s → "could not check" screen with Try again
  (429 shows the `notice` text instead of the generic message). Never a risk level.

## Family alert (added 2026-12-06; `backend/app/api/family.py`)

All four need the device token. The contact belongs to the install; no other install can read it.

| Route | Body | Answer |
| --- | --- | --- |
| `GET /app/me/family-contact` | none | `{ "available", "contact": { "name", "email", "last_alert_at" } or null }`. `available` is false when the server cannot send email |
| `PUT /app/me/family-contact` | `{ "name", "email", "lang" }` | The same shape. The server sends the contact a first email and saves only if that worked |
| `DELETE /app/me/family-contact` | none | 204 |
| `POST /app/checks/{check_id}/family-alert` | `{ "acted": "clicked", "shared" or "paid", "lang" }` | 202 `{ "sending" }`; false for a Low check or when email is not set up. 404 for a check of another install |

`PUT` errors: 422 `{ "field": "name" or "email" }` (name: letters only, up to 40; one email
address); 429 `{ "notice" }` after 5 changes in a day; 502 when the first email could not be sent
(nothing saved); 503 when email is not set up.

`POST /app/check` also emails the contact, after the answer, when the verdict is High or Critical
and not `uncertain` or `off_topic`: at most one such email in 10 minutes and 10 emails a day per
install. An email holds the scam type and the time, never the message, a link or a number.
`DELETE /app/me` ("Delete my data") removes the contact too.

## `DELETE /app/me` — "Delete my data" (added 2026-12-07; `backend/app/storage/erase.py`)

Header `Authorization: Bearer <device token>`, no body. 204 on success; 401 for an unknown token.

Deletes the install's `devices` row, its family contact, its checked messages with their results,
its unfinished complaints, and the name, NIC, phone and district on every complaint. With nothing
sent, the `users` row goes too. The token stops working, so the app forgets it and registers
again as a new install when it is next used.

A complaint already sent stays as an Authority Desk ticket, with its masked message and result
and the event `identity_deleted_by_user`. The `users` row then stays as the tickets' owner; it
holds no name, number or token.

The app treats 401 as done (the server does not know the install). `DELETE /app/me/details`
(spec 007) still removes only the complainant's details and the family contact.
