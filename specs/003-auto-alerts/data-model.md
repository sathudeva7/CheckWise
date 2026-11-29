# Data model: Automatic scam alerts

No server change: the server stores checks exactly as in spec 002 (origin `sms` or `whatsapp`).
Everything below lives on the phone, in one JSON file in the app's private documents folder
(`suraksha.json`), research R5.

## `StoredState`

| Field | Type | Rules |
| --- | --- | --- |
| `version` | `1` | File format version |
| `settings.lang` | `"si" \| "ta" \| "en"` | Language for checks and notices made in the background |
| `settings.onboarded` | boolean | Setup finished; the app opens on Home |
| `settings.apps` | `{ sms, wa, wab, viber: boolean }` | Same as the in-app switches; the native watched-package list follows it |
| `settings.paused` | boolean | When true nothing is read, checked or counted |
| `found` | `FoundScam[]` | Newest first, at most 50 |
| `waiting` | `WaitingMessage[]` | Oldest first, at most 20; each dropped 24 h after `receivedAt` |
| `counter.weekStart` | ISO date (Monday) | When the week changes, `kept` resets to 0 |
| `counter.kept` | integer ≥ 0 | Messages the filter kept back this week (FR-014) |
| `handled` | `{ id, at }[]` | Message ids handled in the last 24 h, at most 200 (FR-007) |
| `log` | `Decision[]` | Last 20 decisions for the developer test; never message text (FR-012) |

## `FoundScam` (FR-008, FR-011)

| Field | Type | Rules |
| --- | --- | --- |
| `id` | string | Message id (R6); also the alert id and deep-link id |
| `app` | string | Android package name |
| `sender` | string \| null | From the notification; kept on the phone only |
| `receivedAt` | number (ms) | Notification time |
| `check` | `CheckResponse` | The spec 002 response; `risk` is Medium, High or Critical, never Low or off-topic |

## `WaitingMessage` (FR-016)

| Field | Type | Rules |
| --- | --- | --- |
| `id`, `app`, `sender`, `receivedAt` | as above | |
| `masked` | string | The message after masking on the phone; never the original text |
| `hits` | string[] | Filter pattern ids, sent as `device_hits` |
| `attempts` | integer | Increases on every failed retry |

## `Decision` (developer test only)

`{ at, app, outcome: "kept_back" | "low" | "medium" | "high" | "critical" | "off_topic" |
"could_not_check" | "duplicate" | "hidden" }` — no text, no sender.

## Lifecycle of one message

```text
notification ─► duplicate? ── yes ─► log "duplicate", stop
                     │ no
                     ▼
               filter (patterns.ts) ── no hit ─► counter.kept += 1, log "kept_back", forget text
                     │ hit
                     ▼
               mask on phone ─► /app/check (lang, origin, sender, device_hits)
                     │
   ┌─────────────────┼──────────────────────────┬─────────────────────────────┐
   ▼                 ▼                          ▼                             ▼
 High/Critical     Medium                Low / off-topic               failed / 429 / timeout
 pop-up alert,     quiet alert,          no alert, nothing kept,       quiet "could not check" notice,
 add to found      add to found          log outcome                   add to waiting (masked)
                                                                        └─► retry (R2) ─► one of the
                                                                            first three; notice cancelled;
                                                                            after 24 h: dropped
```

"Delete my data" empties `found`, `waiting`, `handled`, `log` and the counter (and, as before, the
device token).
