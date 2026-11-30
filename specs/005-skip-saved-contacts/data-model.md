# Data model: Skip messages from saved contacts

No server change and no new table. Nothing about contacts is stored anywhere: the decision is
made for one message and forgotten. The only new stored value is one counter.

## Contact decision (not stored)

Made in Kotlin for each notification from a watched app (research R1, R3).

| Value | Meaning | What happens next |
| --- | --- | --- |
| `NOT_ALLOWED` | The contact lookup permission is missing | Message dropped; nothing counted (FR-009) |
| `SAVED_CONTACT` | The sender is in the phone's contacts | Message dropped; skip counter +1 (FR-002) |
| `UNKNOWN` | Not a contact, no sender, or cannot be judged | Spec 003 pipeline starts, unchanged (FR-003) |

Inputs to the decision: the sender text, the sender's contact link when the notification has one,
and the app's package name (to switch the name rule off for SMS apps if spike S1 says so). None of
them is kept after the decision.

## Stored on the phone

| Where | Field | Type | Rules |
| --- | --- | --- | --- |
| Module preferences (Kotlin) | `contact_skips` | integer ≥ 0 | Messages skipped because of a contact since the last reset. No text, sender, app or time. Reset by "Delete my data" |

`StoredState` (spec 003, `suraksha.json`) is unchanged: no new field, no migration.

## Changes to spec 003's lifecycle

```text
notification ─► watched app? status / summary? ── no ─► dropped (as before)
                     │ yes
                     ▼
               lookup allowed? ── no ─► dropped; Home and Settings say automatic alerts are off
                     │ yes
                     ▼
               sender a saved contact? ── yes ─► dropped; contact_skips += 1
                     │ no / cannot tell
                     ▼
               spec 003: duplicate? ─► filter ─► mask ─► /app/check ─► alert / nothing / waiting
```

Waiting messages (spec 003 `WaitingMessage`): before each retry the stored `sender` is judged
again. `SAVED_CONTACT` removes the message and cancels its notice; `NOT_ALLOWED` leaves it
untouched until it expires after 24 hours.

## Settings state (derived, not stored)

| Value | Source | Shown as |
| --- | --- | --- |
| Contact lookup allowed | `isContactLookupAllowed()` at app foreground | Settings: "Messages from your contacts are skipped" |
| Contact lookup not allowed | same | Home banner and Settings row: automatic alerts are off, with an "Allow" button |
