# Contract: reviewed data files (spec 007)

All files live in `backend/app/data/`, are loaded and validated at startup by pydantic models,
and are covered by tests. None of them contains a phone number, email or link (constitution IV;
contacts stay in `directory.json`).

## `departments.json`

```json
{
  "_readme": "Demo Authority Desk departments and the routing table. Generic names only (FR-023).",
  "departments": [
    { "code": "BANK",   "counterpart": "The user's bank fraud line; CBSL FCRD", "active": true },
    { "code": "INS",    "counterpart": "Insurance Regulatory Commission of Sri Lanka", "active": true },
    { "code": "POLICE", "counterpart": "Police CID Computer Crime Investigation Division", "active": true },
    { "code": "CYBER",  "counterpart": "Sri Lanka CERT", "active": true },
    { "code": "TELCO",  "counterpart": "TRCSL and mobile operators", "active": false }
  ],
  "routing": {
    "OTP":  { "always": ["CYBER"],          "money_lost": ["POLICE"], "bank_used": ["BANK"] },
    "IMP":  { "always": ["POLICE"],         "money_lost": [],         "bank_used": ["BANK"] },
    "BNK":  { "always": ["BANK", "CYBER"],  "money_lost": ["POLICE"], "bank_used": [] },
    "APK":  { "always": ["CYBER"],          "money_lost": ["POLICE"], "bank_used": ["BANK"] },
    "JOB":  { "always": ["POLICE"],         "money_lost": [],         "bank_used": ["BANK"] },
    "INV":  { "always": ["BANK"],           "money_lost": ["POLICE"], "bank_used": [] },
    "LOT":  { "always": ["POLICE"],         "money_lost": [],         "bank_used": ["BANK"] },
    "LOAN": { "always": ["POLICE", "CYBER"],"money_lost": [],         "bank_used": [] },
    "ROM":  { "always": ["POLICE"],         "money_lost": [],         "bank_used": ["BANK"] },
    "SHOP": { "always": ["POLICE"],         "money_lost": [],         "bank_used": ["BANK"] },
    "FAM":  { "always": ["CYBER"],          "money_lost": ["POLICE"], "bank_used": ["BANK"] },
    "INS":  { "always": ["INS"],            "money_lost": ["POLICE"], "bank_used": ["BANK"] }
  }
}
```

**Rules**
- The result is `always`, then `money_lost` when `sent_money` is true, then `bank_used` when
  `used_bank_card` or `shared_code` is true. Duplicates are removed, keeping the first, and
  inactive departments are dropped.
- Every scam type except OK must have a routing entry.
- Department names are templates `dept.<CODE>` in en, si and ta.

## `followups.json`

```json
{
  "acted_keys": ["opened_link", "shared_code", "installed_app", "sent_money"],
  "by_type": {
    "OTP":  ["shared_code", "sent_money"],
    "BNK":  ["opened_link", "shared_code", "sent_money"],
    "APK":  ["installed_app", "shared_code", "sent_money"],
    "IMP":  ["shared_code", "sent_money", "used_bank_card"],
    "INS":  ["shared_code", "sent_money", "used_bank_card"],
    "…":    ["…"]
  }
}
```

- Any `true` answer to an `acted_keys` question makes a High check Critical (code, principle II).
- `used_bank_card` is not an "acted" key. It only adds the bank to the routing.
- Each key has the template `followup.<key>` in en, si and ta.

## `complaint_fields.json`

```json
{
  "fields": {
    "amount_lost":     { "kind": "amount", "order": 10 },
    "date_lost":       { "kind": "date",   "order": 20 },
    "payment_method":  { "kind": "choice", "order": 30, "options": ["bank_transfer", "card", "ez_cash", "cash_deposit", "other"] },
    "bank":            { "kind": "bank",   "order": 40 },
    "card_last4":      { "kind": "last4",  "order": 50 },
    "transaction_ref": { "kind": "text",   "order": 60 },
    "insurer":         { "kind": "insurer","order": 70 },
    "policy_number":   { "kind": "text",   "order": 80 },
    "agent_contact":   { "kind": "text",   "order": 90 },
    "account_hijacked":{ "kind": "choice", "order": 100, "options": ["whatsapp", "facebook", "telegram", "email", "other"] },
    "what_happened":   { "kind": "text",   "order": 5 }
  },
  "required_by": {
    "BANK":   ["what_happened", "bank", "card_last4", "amount_lost", "date_lost", "transaction_ref"],
    "INS":    ["what_happened", "insurer", "policy_number", "agent_contact", "amount_lost", "date_lost"],
    "POLICE": ["what_happened", "amount_lost", "payment_method", "date_lost"],
    "CYBER":  ["what_happened", "account_hijacked"]
  },
  "only_if_money_lost": ["amount_lost", "payment_method", "date_lost", "transaction_ref"],
  "only_if_bank_involved": ["bank", "card_last4"]
}
```

**Rules**
- A complaint's required fields are the union over its departments, ordered by `order`.
- Fields in `only_if_money_lost` are dropped when `sent_money` is false.
- Fields in `only_if_bank_involved` are dropped when `sent_money`, `used_bank_card` and
  `shared_code` are all false.
- Together these two rules cover the spec's edge case "the user answers no to every follow-up".
- Each field has the templates `question.<key>` and `label.<key>` in en, si and ta.
- `what_happened` (order 5) is the open first question ("Tell us what happened, in your own
  words"). Its answer is the narrative, and Gemini fills other fields from it.
- The prefilled fields (scam type, message, link, origin, time received) are not listed here.
  They come from the check.

## `institutions.json`

```json
{ "banks": [ { "code": "BOC", "name": "Bank of Ceylon" }, … ],
  "insurers": [ { "code": "SLIC", "name": "Sri Lanka Insurance" }, … ] }
```

These are names only, from the licensed lists, with a `source` URL for each list. They are used
to validate the `bank` and `insurer` fields.
