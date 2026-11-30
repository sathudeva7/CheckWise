# Quickstart: validate iPhone message checks (spec 003)

How to prove the feature works end to end. Commands run from the folder named in each step.

## Prerequisites

- A Mac with **Xcode 26 or later**, selected with `sudo xcode-select -s /Applications/Xcode.app`
  (check with `xcodebuild -version`). Expo SDK 58 needs Swift 6.2; Xcode 16.4 fails with "package
  'apple' is using Swift tools version 6.2.0".
- A paid Apple Developer account (team ID in `mobile/app.json` `ios.appleTeamId`), and a real
  iPhone on iOS 17+ with Developer Mode on. The simulator cannot receive SMS.
- A second phone to send test SMS.
- The backend reachable from the iPhone over **HTTPS**: a deployment, or a tunnel to
  `localhost:8000`. Put the address in `mobile/.env` as `EXPO_PUBLIC_API_URL`.
- Postgres and Redis running (`docker compose up -d`), migrations applied, API running.

## 1. Backend and export checks

```bash
# backend/
uv run pytest tests/test_app_api.py tests/test_rules.py tests/test_device_patterns.py
uv run python -m app.device_patterns && git diff --exit-code ../mobile/assets/   # export is fresh
# repo root
uv run --project backend python eval/score.py --gemini-off --device-filter
```

Expected: tests pass; no diff; the scorer prints the share of scams the on-device filter flags
(gate ≥ 98%) and the share of genuine messages it flags.

## 2. Swift core

```bash
# mobile/
pnpm test:ios-core      # swift test in targets/
```

Expected: every case in `assets/device-patterns.vectors.json` gives the same `flagged`, ids,
`junk` and `masked_text` as Python; the "not flagged sends nothing" and notification-choice tests
pass.

## 3. Build and install on the iPhone

```bash
# mobile/
pnpm install
pnpm ios --device       # prebuild + build + install; again after changing targets/ or app.json
pnpm typecheck && pnpm test
```

Expected: the app opens on the iPhone; first run shows the iPhone page, never notification access
or the watched-apps list (Story 3).

## 4. Story 1: share

1. In WhatsApp on the iPhone, long-press a received copy of each spec 001 demo message → Forward →
   share icon → **Suraksha-Pay**.
2. Expected: the app opens on Checking, then the verdict for that text, in the app's language,
   within 10 s (SC-001).
3. Share a photo: the "text only for now" note, no verdict.
4. Stop the backend and share again: "could not check" with Try again, no risk shown.

## 5. Story 2: Shortcuts automation

1. In the app: Settings → **Automatic SMS warnings (iPhone)** → allow notifications → copy the
   wake-up word → **Open Shortcuts**.
2. Shortcuts → Automation → + → Message → Message Contains: paste → Run Immediately, Notify When
   Run off → Next → add **Suraksha-Pay: Check message** with Message = Shortcut Input → Done.
   Time it (SC-005: under 2 minutes).
3. From the second phone send the three demo scams (English, Sinhala, Tamil). Expected: a
   notification with the server's headline and first step within 10 s of each SMS (SC-002); tap
   → the full verdict in the app.
4. Send 20 ordinary messages ("See you at 6", "ඔයා කොහෙද?"). Expected: no notification, and the
   API log shows no `/app/check` request from this device (SC-003).
5. Send a scam containing "OTP 482913". Expected: the server log and stored row show
   `[OTP REDACTED]`, never the digits.
6. Stop the backend, send a scam. Expected: the "could not check, open the app" notice, no risk.

## 6. Story 4 (stretch): SMS filter

1. iPhone Settings → Apps → Messages → Unknown & Spam → turn on **Suraksha-Pay**.
2. From a number not in contacts, send the meeting-code scam and a genuine "Your OTP is 482913. Do
   not share this OTP" message.
3. Expected: the scam is under Junk; the genuine one stays in the inbox (SC-007). Repeat with mobile
   data and Wi-Fi turned off (SMS still arrives): same result.

## 7. Android unchanged

```bash
# mobile/
pnpm android
```

Expected: first run, Home, notification capture and paste checks behave as before (SC-008).

## Done when

All steps above pass, `uv run ruff check . && uv run ruff format --check . && uv run pyright`
(backend) and `pnpm typecheck && pnpm test` (mobile) are clean, and the results are noted in the
pull request.
