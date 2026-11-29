# Contracts: background task and exported patterns

## 1. Kotlin → JavaScript: the `SurakshaIncoming` headless task

Started by `SurakshaNotificationListenerService` through `IncomingMessageTaskService`
(`HeadlessJsTaskService`, `allowedInForeground = true`, timeout 30 s).

New message (only from watched apps, after the existing skips: own package, group summaries,
ongoing / foreground-service / service / progress notifications):

```json
{ "kind": "message", "key": "0|com.google.android.apps.messaging|…", "packageName": "com.google.android.apps.messaging",
  "sender": "BOC", "conversation": null, "text": "BOC Alert: …", "postedAt": 1796000000000 }
```

A notification whose text Android replaced with "Sensitive notification content hidden" is sent
with `"hidden": true` and no `text`; JavaScript logs it and does nothing else.

Network back (`ConnectivityManager` default-network `onAvailable`):

```json
{ "kind": "retry" }
```

JavaScript resolves the task's promise when the message is fully handled (alert posted or dropped,
storage written). The Kotlin side keeps nothing.

## 2. JavaScript → Kotlin: module functions (additions)

| Function | Purpose |
| --- | --- |
| `postAlert(id, title, body, high)` | Existing. `high` = pop-up channel `scam_high`; otherwise quiet `scam_medium` |
| `cancelAlert(id)` | New. Removes the alert or notice with that id (the waiting notice `wait-<id>`) |
| `areAlertsAllowed()` | New. False when the user blocked the app's notifications (Home shows how to allow them) |

## 3. `mobile/src/filter/patterns.ts` (generated; do not edit)

Written by `uv run python scripts/export_mobile_patterns.py` from `backend/`.

```json
{
  "_generated": "by backend/scripts/export_mobile_patterns.py from rules.py, extract.py, redact.py — do not edit",
  "filter": [ { "id": "extract.url", "source": "\\b(?:https?://|www\\.)[^\\s<>\"']+", "flags": "i" }, … ],
  "redact": {
    "card": { "source": "…", "flags": "" },
    "secret_before": { "source": "…", "flags": "i" },
    "secret_after": { "source": "…", "flags": "i" },
    "password": { "source": "…", "flags": "i" }
  },
  "samples": [ { "text": "…", "needs_check": true, "hits": ["rule.meeting_code.0", "…"], "masked": "…" }, … ]
}
```

- `filter[].id` is `extract.<name>`, `rule.<rule id>.<n>` or `redact.<name>`; ids are sent to the
  server as `device_hits` (≤ 20, ≤ 64 characters each, spec 002 contract).
- `flags` contains only `i`; the exporter refuses a pattern it cannot translate.
- `samples` come from `eval/samples/*.jsonl` plus fixed examples in the exporter (genuine bank
  OTP SMS, ordinary chat in four languages, card numbers, passwords).
