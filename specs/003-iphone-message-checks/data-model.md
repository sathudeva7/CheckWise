# Data model: iPhone message checks (spec 003)

No database migration. Spec 002's tables are reused; two string columns gain new values. Most new
data lives on the phone.

## Server (PostgreSQL)

| Table.column | Change | Values |
| --- | --- | --- |
| `devices.platform` (`String(16)`) | new value | `"android"`, `"ios"` |
| `messages.origin` (`String(16)`) | new value | `"paste"`, `"sms"`, `"whatsapp"`, `"share"`, `"automation"` |

- An iPhone install registers like an Android one (spec 002 FR-001–FR-005): one app user, one
  device, token stored only as a SHA-256 hash.
- A shared message is stored with `origin = "share"`, an automated one with
  `origin = "automation"`. As in spec 002, only the redacted text, origin, language and analysis
  are stored; never the sender, the unredacted text or the device hits.
- Messages the on-device filter does not flag never reach the server, so they have no row.

## Phone (iPhone)

### Keychain item (shared by the app and the extensions)

| Attribute | Value |
| --- | --- |
| Class | generic password |
| Service | `suraksha:no-auth` (what `expo-secure-store` writes for `keychainService: "suraksha"`) |
| Account | `suraksha_device_token` (UTF-8 bytes) |
| Access group | `<TeamID>.lk.surakshapay.shared` |
| Value | the device token from `POST /app/devices` |

| Accessible | after first unlock (the action mostly runs while the phone is locked) |

Written by the app only (on the setup page, or its first check); the action reads it and never
registers. Never shown on screen, never in the Shortcuts app (FR-016). Deleting the app deletes it.

### App Group `group.lk.surakshapay.app`

| Key / path | Written by | Read by | Content | Lifetime |
| --- | --- | --- | --- | --- |
| UserDefaults `lang` | app, whenever the language changes | action | `"si"`, `"ta"` or `"en"` | until changed |
| UserDefaults `paused` | app, when "Pause warnings" changes | action | `"true"` or `"false"` | until changed |
| UserDefaults `found` | action, for a flagged message with a Medium+ or uncertain verdict | app (Home, alert tap) | JSON string: array, newest first, of `{ "id", "received_at": ISO time, "reply": the full /app/check response }` (masked text and wording) | newest 20, at most 7 days; "Delete my data" removes it |
| UserDefaults `waiting` | action, for a flagged message whose check failed | action (retry) | JSON string: array, oldest first, of `{ "id", "received_at", "masked", "hits", "warned" }` | removed once checked; at most 24 hours; newest 20; "Delete my data" removes it |
| UserDefaults `inbox` (ended 5 Dec) | — | — | the FR-027 temporary list; no longer written; "Delete my data" removes any left | — |

`<id>` is a random UUID made by the action. Nothing is written for a message the filter did not
flag, or for a Low verdict.

`expo-share-intent` also uses this App Group for the shared item while the app opens; the app
clears it after reading (library behaviour).

## The filter the action runs (`filter.js`, research R13)

Generated at build time by `mobile/scripts/build-ios-filter.mjs` from `mobile/src/filter/`
(`ios-entry.ts`, `decide.ts`, `index.ts`, `redact.ts`, `model.ts`, and the generated
`patterns.ts` and `classifier.ts`). Gitignored; never edited by hand. `SurakshaFilter.check(text)`
returns the JSON of `Decision` (`decide.ts`): `{ "send": false }` or `{ "send": true, "hits",
"masked", "warnNow" }`. `iosBundle.test.ts` (Node) and `pnpm check:ios-filter` (JavaScriptCore)
check it decides every exported sample exactly as the Android code does.

## State of one message in the "Check message" action

```text
received ──filter: nothing──▶ dropped (nothing sent, kept or shown)
   │
   └─filter: flagged──▶ (warnNow: "looks like a scam" now) ──▶ masked ──POST /app/check──▶ reply
                                   │                   ├─ Low / off-topic ──▶ early warning removed
                                   │                   └─ Medium/High/Critical/uncertain
                                   │                         ──▶ saved in `found` + verdict notification
                                   └─ error / timeout / 401 / 429 / no token
                                         ──▶ "could not check" (unless warned) + kept in `waiting` (24 h)
```

The action does not register or re-register: the app owns the token. Nothing in this diagram ever
labels a message safe.
