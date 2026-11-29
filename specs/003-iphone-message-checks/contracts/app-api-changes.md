# Contract changes: app API (`/app/*`)

Changes to [spec 002's app API contract](../../002-app-check/contracts/app-api.md). Everything not
listed here is unchanged: authentication, limits, response shape, errors and app behaviour.

## `POST /app/devices`

| Field | Before | After |
| --- | --- | --- |
| `platform` | `"android"` | `"android"` or `"ios"` |

The value is stored in `devices.platform`. An unknown value is still a 422.

## `POST /app/check`

| Field | Before | After |
| --- | --- | --- |
| `origin` | `"paste"`, `"sms"`, `"whatsapp"`, `"share"` | adds `"automation"`: sent only by the iPhone "Check message" action |

- iPhone share uses the existing `"share"`.
- `"automation"` requests carry text already masked on the phone ([check-message-action.md](check-message-action.md)); the server still redacts again (spec 002 FR-007).
- `device_hits` from the action list the rule and signal ids the on-device filter matched. As in
  spec 002 they never lower a risk and are not stored.

## Not added

No new endpoint. Opening an automated verdict uses the reply the action saved on the phone
(research R7), not a server read.
