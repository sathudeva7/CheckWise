# Data model: The phone decides what is a scam

No database change on the server. New files in the repository and new fields on the phone.

## `LabelledMessage` (one line in `eval/messages/*.jsonl`; contract: contracts/message-set.md)

| Field | Type | Rules |
| --- | --- | --- |
| `id` | string | Unique across all files, `<source>-<n>` |
| `text` | string | Personal numbers masked with zeros keeping their shape (`077 000 0000`); names and addresses as `<NAME>`, `<ADDRESS>` |
| `label` | `"scam"` \| `"genuine"` | |
| `scam_type` | `OTP` … `FAM` \| null | The 11 scam codes of `schemas/analysis.py`; null for genuine |
| `lang` | `"si"` \| `"ta"` \| `"en"` \| `"si-Latn"` \| `"ta-Latn"` | Main language form |
| `origin` | `"real"` \| `"generated"` | Only `real` messages are ever scored |
| `source` | string | Dataset name, URL of the public warning, `team-consent`, or `gemini:<model>` |
| `licence` | string | For public data; `consent` for team messages; `generated` |
| `reviewed_by` | string \| null | Required for Sinhala and Tamil generated messages before training uses them |

## `PhoneModel` (exported to `mobile/src/filter/classifier.ts`; contract: contracts/phone-model.md)

| Field | Type | Rules |
| --- | --- | --- |
| `version` | string | `<date>-<short hash of the training data>` |
| `buckets` | integer | 262144 (2^18) |
| `ngram` | `[2, 5]` | Character n-gram range |
| `weights` | `{ [bucket]: number }` | Only kept buckets; 4 decimals |
| `bias` | number | |
| `threshold` | number | Probability at or above which the message is sent for checking (false alarms ≤ 10%) |
| `alert_threshold` | number | Probability at or above which the phone alerts by itself (false alarms ≤ 1%); never below `threshold` |
| `mode` | `"assist"` \| `"decide"` | Research R3; `decide` only with a passing score report |
| `scores` | object | The scorer's report on the exported weights: catch and false-alarm rates with their 95% ranges, overall and per language; count of real test messages; `weights_scored` |
| `samples` | `{ text, probability }[]` | Parity samples for the app's test |

## Phone: `Decision.outcome` and device hits (changes to spec 003)

- New device hits (sent in `device_hits`): `model.scam` when the classifier's score reaches
  `alert_threshold`, `model.check` when it only reaches `threshold`.
- New decision outcome `flagged_offline` in the developer log: the phone alerted before the server
  answered.
- `WaitingMessage` gains `phoneAlerted: boolean` so a retry updates the existing alert instead of
  posting a second one.

## Server: `Verdict.overrides`

- New override note `phone classifier flagged: Low → Medium, uncertain` written by the guard when it
  raises a risk because of `model.scam` (audit trail, constitution II).

## Lifecycle of one message (Android)

```text
notification ─► saved contact? (spec 005) ── yes ─► dropped
                     │ no
                     ▼
        patterns (spec 003)  +  classifier (this spec)       ── all on the phone
                     │
   ┌─────────────────┼───────────────────────────────┬────────────────────────────────┐
   ▼                 ▼                               ▼                                ▼
 classifier or     only an indicator               nothing                         model missing
 full rule flags   (link / number), mode=assist    flags                           or broken
 → alert NOW       → send quietly (as spec 003)    → counted, forgotten             → patterns only
 → send masked     ("decide": counted, forgotten)
   │
   ▼
 /app/check (device_hits incl. model.scam) → guard: never lower; Low → Medium + uncertain
   │
   ▼
 update the alert and the found-scams list with Gemini's type, warning signs and steps
```
