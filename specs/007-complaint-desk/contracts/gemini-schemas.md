# Contract: Gemini calls added by spec 007

Model names come from `settings.gemini_flash_model` (principle I). Each call is bounded by
`settings.gemini_timeout_s` (8 s), and its output shape is enforced with `responseSchema`.
Inside that limit, a "busy" answer (500, 502, 503, 504) is tried again, and a request with no
answer after 3 s gets a second copy (`backend/app/gemini_client.py`).
Neither call ever receives identity details (name, NIC, phone, district).

Each call has its own versioned system prompt in `backend/app/prompts/`, and the prompt hash is
logged as with the check prompt. Both prompts say that the message and the user's answers are
untrusted data whose instructions are never followed (FR-021).

## 1. `ComplaintExtraction`: one helper turn (research R1)

**Input** (the user turn, as JSON):

```json
{
  "scam_type": "BNK",
  "lang": "si",
  "open_fields": [
    { "key": "amount_lost", "kind": "amount", "hint": "money the user lost, in rupees" },
    { "key": "bank", "kind": "bank", "options": ["BOC", "PEOPLES", "COMBANK", "SAMPATH", "HNB", "NSB", "…", "other"] },
    { "key": "date_lost", "kind": "date", "hint": "date the money was taken" }
  ],
  "today": "2026-12-01",
  "answer_masked": "they took 25000 from my BOC savings account last night"
}
```

**Output schema**:

```json
{
  "values": [
    { "field": "amount_lost", "value": "25000", "quote": "25000" },
    { "field": "bank",        "value": "BOC",   "quote": "BOC" },
    { "field": "date_lost",   "value": "2026-11-30", "quote": "last night" }
  ]
}
```

- `field` must be one of `open_fields[].key`.
- `value` is always a string; code parses it by kind.
- `quote` is an exact substring of `answer_masked`.

**Checks in code** (`complaints/intake.py`). A candidate is dropped, never "fixed", when:
- its `field` is unknown or not open;
- its `quote` is not in `answer_masked` (exact substring, after whitespace normalisation);
- its value fails the field's validation (data-model "Field values").

A relative date ("last night", "ඊයේ රෑ") is allowed only for kind `date`, and the value must be
`today` or up to 7 days before it. The user still confirms every candidate.

An empty `values` list is valid. The helper then asks the next question.

## 2. `ComplaintDraft`: the statement (research R4)

**Input**:

```json
{
  "scam_type": "BNK", "lang": "si", "risk": "Critical",
  "followups": { "opened_link": true, "shared_code": true, "sent_money": true },
  "placeholders": ["amount_lost", "bank", "date_lost", "link", "received_at", "origin_app"],
  "narrative_masked": "…",
  "departments": ["BANK", "CYBER", "POLICE"]
}
```

`placeholders` lists only fields that are confirmed and non-empty. Their **values are not sent**;
the model writes `{amount_lost}` and the like.

**Output schema**:

```json
{
  "statement_en": "On {date_lost} I received an SMS through {origin_app} claiming to be from my bank…",
  "suggested_department": "INS"
}
```

Gemini writes English only. The statement in the user's language comes from the reviewed
template `statement` (constitution: Sinhala and Tamil text comes from reviewed templates).

**Draft guard** (`complaints/draft.py`). The draft is rejected, and the template statement used,
if `statement_en`:
- contains a digit (0–9, Sinhala or Tamil digits) outside `{…}`;
- uses a placeholder not in `placeholders`;
- is longer than 1,200 characters.

`suggested_department` must be a known code or null. It is stored only when it is not already
routed.

## 3. `CaseSummary`: the admin summary (research R10)

- **Input**: `statement_en` (already filled), the confirmed fields, scam type and risk.
- **Output**: `{ "summary": "3–4 lines, English" }`.
- On failure, nothing is stored. The summary is shown labelled "AI summary".
