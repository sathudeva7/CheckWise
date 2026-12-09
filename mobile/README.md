# CheckWise mobile app

React Native with Expo SDK 58 (development build, not Expo Go), TypeScript strict, Android first.
The screens follow `docs/CheckWise-App-Prototype.pdf`. Spec 002 (`specs/002-app-check/`) connects
the "Check a message" screen to the backend.

## What is here

| Path | What |
| --- | --- |
| `src/api.ts`, `src/config.ts` | Calls to the backend: registers the install (no sign-in; token in secure storage), `POST /app/check`, 15 s timeout |
| `src/verdictView.ts` | What the screen shows for a server verdict or a failed check (pure, tested with `pnpm test`) |
| `App.tsx` | Screen routing, top bars, Android back button, in-app alert banner, alert links (`suraksha-pay://alert/…`) |
| `src/screens/` | The prototype's screens: first run (`Onboarding`), Home, reports, settings, delete (`Main`), paste, checking, verdict (`Verdict`), emergency and complaint (`Report`), and a developer listener test (`Developer`) |
| `src/i18n/strings.json` | All app text in English, Sinhala and Tamil, extracted from the prototype. **Sinhala and Tamil are drafts awaiting native review** |
| `src/data/samples.ts` | The prototype's fictional sample verdicts, used until the app calls `/app/check` |
| `src/theme.ts`, `src/components/` | Colours, type sizes, icons and building blocks from the prototype |
| `src/filter/` | On-device filter and masking. `patterns.ts` is generated from the server's own patterns by `backend/scripts/export_mobile_patterns.py`; never edit it |
| `src/alerts/` | Automatic alerts (spec 003): `process.ts` (one message → filter → mask → check → alert), `store.ts` (what the phone keeps), `task.ts` (the background task) |
| `modules/notification-listener/` | Local Expo module (Kotlin): reads notifications from the apps the user chose, starts the background task for each message (also when the app is closed) and on network return, posts and removes the app's own alerts (High = heads-up, Medium = quiet), opens Android's access and battery settings |

No SMS permission is requested; the app sees only what a notification shows.

**Real now (spec 002):** pasted messages are checked by the backend (`/app/check`: redaction, rules,
Gemini within 8 s, the guard) and the verdict screen shows the server's verdict and wording in the
app's language. If the server cannot be reached the app says it could not check, and shows no risk.
The install registers itself the first time; the token is kept in Android's secure storage.

**Real now (spec 003): automatic alerts.** Every message from a watched app goes through a
background task, whether the app is open, in the background or swiped away:

1. The on-device filter (the server's own patterns) decides whether it needs a check. If not, it
   stays on the phone: it is only counted ("messages stayed on your phone"), never stored or shown.
2. Otherwise it is masked on the phone and sent to `/app/check` with its origin and sender.
3. High or Critical: a pop-up alert. Medium: a quiet alert. Both are kept on the phone and listed
   on Home; tapping the alert opens the verdict. Low: nothing is shown or kept.
4. If the check fails (no internet, server down, over the limit): a quiet "could not check"
   notice; the masked message waits and is retried when the network comes back or the app is
   opened, for up to 24 hours.

Found scams, waiting messages, the counter and the settings are kept in one file in the app's
private storage, so the app opens on Home after setup. "Delete my data" empties it.

**Also real:** Notification access, choosing apps and pausing (nothing is read while paused),
battery settings, the three languages.

**Also real (spec 007):** the complaint flow. The AI helper asks for what is missing, the user
approves the statement, and the complaint becomes a ticket in the Authority Desk; "My reports" shows
its read-only status. Nothing goes to a real authority.

**Sample for now:** the demo alerts in **Settings → Demo controls** (development builds). The developer test
(Demo controls → listener test) shows the background check's last decisions, never message text.

## Set up (once)

JDK 17, the Android SDK (`ANDROID_HOME`), and an emulator or a phone with USB debugging.
See [Expo's Android setup](https://docs.expo.dev/get-started/set-up-your-environment/).

```sh
pnpm install
```

## Run

```sh
pnpm android        # builds the native app, installs it on the emulator or phone (first build is slow)
pnpm start          # after that, JavaScript-only changes just need the dev server
pnpm typecheck
pnpm test           # Node's built-in test runner on src/**/*.test.ts
```

The app calls the API at `EXPO_PUBLIC_API_URL` (default `http://localhost:8000`, see `.env.example`).
Start the backend (`uv run uvicorn app.main:app` in `backend/`), then forward the ports so
`localhost` on the emulator or a USB phone reaches your laptop:

```sh
adb reverse tcp:8000 tcp:8000   # the API
adb reverse tcp:8081 tcp:8081   # the dev server
```

Debug builds allow plain HTTP to the laptop; a release build needs an HTTPS API.

Rebuild with `pnpm android` after changing anything in `modules/` or `app.json`, or adding a native
library (spec 002 added `expo-secure-store`; spec 003 changed the Kotlin module).

After changing `rules.py`, `extract.py` or `redact.py` in the backend, regenerate the phone's
patterns: `uv run python scripts/export_mobile_patterns.py` (from `backend/`). The backend and
app tests fail until you do.

## Test on the emulator

1. Finish setup in the app (Notification access on, Messages switched on, alerts allowed).
2. A scam SMS: `adb emu sms send 0771234567 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"`
   gives a pop-up alert within seconds, and the message appears on Home.
3. A normal SMS: `adb emu sms send 0779876543 "See you at 7 for dinner"` gives nothing; the
   "stayed on your phone" counter goes up.
4. A WhatsApp-style chat notification (debug builds accept `com.android.shell`):
   `adb shell cmd notification post -S messaging --conversation "Jobs LK" --message "Kasun:Pay Rs 2000 registration fee, reply with your OTP" wa_test "x"`
5. With the app swiped away from Recents, step 2 still gives an alert.

The full checklist is `specs/003-auto-alerts/quickstart.md`.

### Messages from saved contacts are skipped (spec 005)

The app checks only messages whose sender is not in the phone's contacts. The listener asks
Android "is this sender saved" and drops a contact's message before anything else sees it. It
needs the Contacts permission, asked for in setup after an explanation; without it the app checks
no messages by itself and Home says "Automatic alerts are off". Contacts are never copied, stored
or sent.

To test: save a contact on the emulator, then send from that number and from another one.

```sh
adb shell am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact -e name "Amma" -e phone 0771234567
adb emu sms send 0771234567 "Send Rs. 5,000 to account 1234567890 today"   # contact: nothing happens
adb emu sms send 0779876543 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"   # alert
adb shell pm revoke lk.surakshapay.app android.permission.READ_CONTACTS   # then nothing is checked
```

Kotlin unit tests: `./gradlew :notification-listener:testDebugUnitTest` from `mobile/android`.
The full checklist is `specs/005-skip-saved-contacts/quickstart.md`.

Known limits of the contact check:

- A scam sent from a saved contact's hijacked account gets no automatic alert. The setup screen
  and Settings say so and tell the user to paste such a message.
- Only Google Messages has been tested (emulator). WhatsApp, Viber and Samsung Messages still need
  a test on a real phone; until then a sender they show as a name counts as unknown, so their
  contacts' messages may still be checked.
- Before a Google Play release: add Contacts to the Data safety form (used on the device only, not
  collected, not shared) and to the privacy policy.

## Known limits found in testing (28 Nov 2026, emulator, Android 16)

- **Android hides one-time-code messages from the app.** Android 15+ shows a notification listener
  "Sensitive notification content hidden", with no sender, when it decides the message carries or
  asks for a one-time code. In our tests: "Your verification code is 482915" and "Share the 6-digit
  code we just sent you" were hidden; "share the OTP with our officer" and a message with a phone
  number were not. So a scam that asks for "the 6-digit code" can reach the user unseen. Idea to
  discuss: when a hidden message arrives from a watched app, post a "Never share a code with anyone"
  reminder and offer a manual check. Still to test on a real phone, and on Android 14 or older.
- **Status notifications** (for example "Messages is doing work in the background") are skipped by
  the listener: ongoing, foreground-service, service and progress notifications are ignored.
- **Filter recall in Sinhala and Tamil without links or numbers.** The filter's word patterns
  come from `rules.py`, which has few Sinhala and Tamil words yet. A scam in pure Sinhala or Tamil
  with no link, number, amount or English code word is kept back. Adding words to `rules.py`
  (and re-exporting) fixes it for both the server and the phone.
- **Windows builds and long paths.** Libraries with generated C++ code can exceed Windows' 260-character
  path limit (`react-native-safe-area-context` did, at 267). It is left out for now and the status
  bar height comes from React Native (`src/insets.ts`). To add such libraries later: turn on Windows
  long paths and use a newer CMake from the Android SDK. On Windows, keep `pnpm-workspace.yaml`'s
  `nodeLinker: hoisted`, or the C++ build loops.
