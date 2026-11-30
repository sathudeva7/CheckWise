# Quickstart: validate spec 003

## Prerequisites

`docker compose up -d`; the API running (`uv run uvicorn app.main:app` in `backend/`); the emulator
running with the app built (`pnpm android` once: the Kotlin module changes); `adb reverse tcp:8000
tcp:8000` and `adb reverse tcp:8081 tcp:8081`; setup finished in the app with Messages switched on
and notifications allowed.

## Automated

```sh
# backend/
uv run python scripts/export_mobile_patterns.py   # after changing rules.py, extract.py or redact.py
uv run pytest && uv run ruff check . && uv run pyright
# repo root
uv run --project backend python eval/score.py --gemini-off   # also prints the filter's rates
# mobile/
pnpm typecheck && pnpm test
```

## On the emulator

```sh
adb emu sms send 0771234567 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"
adb emu sms send 0779876543 "See you at 7 for dinner"
adb shell cmd notification post -S messaging --conversation "Jobs LK" --message "Kasun:Pay Rs 2000 registration fee to start, reply with your OTP" wa_test "x"
```

| Scenario | Steps | Expected |
| --- | --- | --- |
| Scam, app open (US1) | Send the BOC SMS | Pop-up alert within 10 s; tap → verdict; listed on Home |
| Normal message (US2) | Send "See you at 7" | No alert; not on Home; counter +1; API log shows no request |
| Medium (FR-008) | Send "Your parcel is waiting, track it at http://parcel-lk.info" | Quiet notification, Medium badge on Home |
| App swiped away (US4, SC-006) | Recents → swipe the app away; send the BOC SMS | Pop-up alert within 10 s; on Home after opening |
| Server down (US3) | `adb reverse --remove tcp:8000`; send the BOC SMS | Quiet "could not check" notice; no risk shown |
| Retry (US3) | `adb reverse tcp:8000 tcp:8000`; toggle Wi-Fi off and on (or open the app) | Notice replaced by the pop-up alert |
| AI off (SC-005) | Restart the API with `GEMINI_API_KEY=`; send the BOC SMS | Alert; verdict labelled "Basic check (AI unavailable)" |
| Duplicate (FR-007) | Post the same WhatsApp-style notification twice | One alert |
| Delete (FR-018) | Settings → Delete my data | Home empty; counter 0 |
