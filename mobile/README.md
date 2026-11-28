# Suraksha-Pay mobile app

React Native with Expo SDK 58 (development build, not Expo Go), TypeScript strict, Android first.
The screens follow `docs/Suraksha-Pay-App-Prototype.pdf`. Spec 002 (`specs/002-app-check/`) connects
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
| `modules/notification-listener/` | Local Expo module (Kotlin): reads notifications from the apps the user chose, posts the app's own scam alerts (High = heads-up, Medium = quiet), opens Android's access and battery settings |

No SMS permission is requested; the app sees only what a notification shows.

**Real now (spec 002):** pasted messages are checked by the backend (`/app/check`: redaction, rules,
Gemini within 8 s, the guard) and the verdict screen shows the server's verdict and wording in the
app's language. If the server cannot be reached the app says it could not check, and shows no risk.
The install registers itself the first time; the token is kept in Android's secure storage.

**Also real:** Notification access (opens Android settings, detects when it is on), choosing apps
and pausing (the listener reads only those apps, nothing while paused), battery settings, the app's
own Android alerts and tapping them to open the verdict, the three languages. Messages read while
the app is open appear at the top of Home's recent checks as "Not checked yet" (in memory only,
last 20; "Delete my data" clears them).

**Sample for now:** the demo alerts' verdicts, the "128 messages stayed on your phone" counter, and
the complaint flow: the draft and My reports say "Demo: nothing is sent yet". Automatic checks of
notifications, the on-device filter and the filing agent come next. In development builds, **Settings → Demo controls** posts a sample
High or Medium alert, toggles the "AI unavailable" label, opens the listener test and restarts the
first-run setup. Settings are kept in memory, so the app starts at language choice on each launch.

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
library (spec 002 added `expo-secure-store`).

## Test on the emulator

1. Open the app and tap **Open Notification access settings**, turn on Suraksha-Pay, go back.
2. Send a fake SMS: `adb emu sms send 0771234567 "BOC Alert: your account is suspended..."`
3. Post a WhatsApp-style chat notification (debug builds accept `com.android.shell`):
   `adb shell cmd notification post -S messaging --conversation "Jobs LK" --message "Kasun:Pay Rs 2000 to register" wa_test "x"`

Both appear in the app's list within a second or two.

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
- Messages are only passed on while the app is open; checking them with the app closed comes next.
- **Windows builds and long paths.** Libraries with generated C++ code can exceed Windows' 260-character
  path limit (`react-native-safe-area-context` did, at 267). It is left out for now and the status
  bar height comes from React Native (`src/insets.ts`). To add such libraries later: turn on Windows
  long paths and use a newer CMake from the Android SDK. On Windows, keep `pnpm-workspace.yaml`'s
  `nodeLinker: hoisted`, or the C++ build loops.
