# Quickstart: validate spec 005

## Prerequisites

Everything in `specs/003-auto-alerts/quickstart.md` (Postgres and Redis, the API, the emulator
with the app built by `pnpm android`, both `adb reverse` lines, setup finished with Messages on).

Save one contact on the emulator: run the line below, then tap **Save** in the Contacts app.

```sh
adb shell am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact -e name "Amma" -e phone 0771234567
```

## Automated

```sh
# mobile/
pnpm typecheck && pnpm test
# mobile/android
./gradlew :notification-listener:testDebugUnitTest
# backend/ (nothing changes there; run to confirm)
uv run pytest
```

## On the emulator

`0771234567` is the saved contact; `0779876543` is not saved.

| Scenario | Steps | Expected |
| --- | --- | --- |
| Setup explains first (US3) | Fresh install, go through setup | The contact explanation appears before Android's permission prompt, in the chosen language |
| Contact skipped (US1, SC-001) | `adb emu sms send 0771234567 "Send Rs. 5,000 to account 1234567890 today"` | No alert; not on Home; API log shows no request; Developer screen: contacts counter +1 |
| Contact scam skipped (US1.2) | `adb emu sms send 0771234567 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"` | No alert; nothing on Home (the known limit) |
| Paste still works (FR-015) | Paste that BOC text into the app | Full verdict as in spec 002 |
| Unknown number checked (US2, SC-002) | `adb emu sms send 0779876543 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"` | Pop-up alert within 10 s; listed on Home |
| Sender name checked (US2.2) | `adb emu sms send BOC "Your account is suspended. Verify at http://boc-verify-lk.top"` (if the emulator refuses a name, use a phone) | Alert as above |
| Number formats (SC-003) | Send from `+94771234567` and `94771234567` | Both skipped as the saved contact |
| Unknown, ordinary (US2.4) | `adb emu sms send 0779876543 "See you at 7 for dinner"` | No alert; "stayed on your phone" counter +1 as in spec 003 |
| Permission refused (FR-009, SC-007) | `adb shell pm revoke lk.surakshapay.app android.permission.READ_CONTACTS`; send both BOC messages | No alert, no API request; Home banner says automatic alerts are off; Settings offers "Allow" |
| Permission back | Tap "Allow"; send the BOC SMS from `0779876543` | Alert again |
| Contact saved while waiting (edge) | `adb reverse --remove tcp:8000`; send the BOC SMS from `0778888888`; save `0778888888` as a contact; `adb reverse tcp:8000 tcp:8000`; open the app | "Could not check" notice disappears; no alert; no API request |
| Delete (R7) | Settings → Delete my data | Developer screen: contacts counter 0 |

## On a phone with WhatsApp (US4, SC-008)

Run after spike S1. From a saved contact and from an unsaved number, send a message with a link,
in a chat and in a group. Only the unsaved sender's messages may reach the API.
