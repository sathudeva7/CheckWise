# Contract: the iPhone "Check message" action

An App Intents extension target (`mobile/targets/check-message`) that the Shortcuts app can run.
It never opens the app.

## How the user sees it

- Shortcuts app → action list → **Suraksha-Pay → Check message**, available as soon as the app is
  installed (App Shortcut).
- The automation (created by hand, FR-007): **Message** → **Message Contains** = the wake-up word
  (a space; `.` if iOS refuses a space) → **Run Immediately**, **Notify When Run** off → action
  **Check message** with **Message** = the automation's *Shortcut Input* (the message).

## Input

| Parameter | Type | Rules |
| --- | --- | --- |
| `message` | text | The received message. Empty or whitespace → stop, nothing shown |

The sender is not used.

## Behaviour

1. Load the bundled export ([device-patterns.md](device-patterns.md)). If it cannot be loaded,
   stop: nothing is sent, nothing shown (a broken export must never send everything).
   If iOS cancels the action at any point before the reply is handled, nothing is saved and
   nothing is shown.
2. Run the filter. **Not flagged → stop.** No request, nothing saved, no notification, no log line
   containing the text.
3. Mask with the export's redaction patterns. Cut to 4,000 characters (spec 002 limit).
4. Read the token from the keychain (data-model.md); none → `POST /app/devices`
   (`platform: "ios"`, `lang`) and save it.
5. `POST /app/check` with `{ text, origin: "automation", lang, device_hits: [matched ids] }`,
   15 s timeout. 401 → register once, retry once.
6. Act on the result:

| Result | Notification | Saved in the App Group |
| --- | --- | --- |
| `risk` Low, not `uncertain`, not `off_topic` | none | none |
| `off_topic` | none | none |
| `risk` Medium, High or Critical, or `uncertain` | title: `basic_label` + `headline`; body: `bank_step` ?? `advice` ?? `flags[0].text`, then a new line with `universal_rule` | UserDefaults `verdict.<id>` = `{ "saved_at", "reply" }` |
| 429, error, timeout, second 401 | the bundled "could not check, open the app" text in `lang`, then a new line with the bundled reminder (FR-013) | none |

Notifications carry `userInfo = { "verdict": "<id>" }` when a verdict was saved. No notification
text is written in Swift: wording comes from the response, and the fallback texts are bundled
from `mobile/src/i18n/strings.json` (keys `ios_could_not_check` and `v_rule`) at build time by
`mobile/scripts/sync-ios-resources.mjs`. Every notification ends with the reminder that no bank,
police officer or CBSL will ever ask for an OTP, PIN or CVV (constitution III).

## Returns to Shortcuts

Nothing the automation uses. The action finishes with an empty result so Shortcuts shows nothing
of its own.

## App side

- On a notification tap with `verdict`, the app reads UserDefaults `verdict.<id>`, shows it on the
  Verdict screen exactly as a spec 002 reply, then removes the entry.
- Missing entry (already shown or cleaned up) → Home, with no error and no verdict.

## Must never

- send, keep or show anything for a message the filter did not flag;
- show a risk the server did not return, or the word "safe";
- put the message text or the token in a link, a log or the Shortcuts app.
