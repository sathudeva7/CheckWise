# Quickstart: validate spec 006

## Data and model (repo root)

```sh
uv run --project backend python eval/classifier/check_messages.py      # message set is valid
uv run --project backend python eval/classifier/generate.py --lang si --type BNK --n 40   # optional, needs GEMINI_API_KEY; then review
uv run --project backend python eval/classifier/train.py               # split, dedupe, train
uv run --project backend python eval/classifier/score.py               # real-message report
uv run --project backend python eval/classifier/export.py              # writes mobile/src/filter/classifier.ts (mode assist)
```

Expected: the report lists catch and false-alarm rates on real messages, overall and per language,
the threshold and the top n-grams. `export.py --mode decide` refuses until SC-001 and SC-006 pass.

## Checks

```sh
cd backend && uv run pytest && uv run ruff check . && uv run pyright
cd mobile && pnpm typecheck && pnpm test
```

## On the emulator (Android)

| Scenario | Steps | Expected |
| --- | --- | --- |
| Offline scam (US1) | Airplane mode on; `adb emu sms send 0778889999 "<Sinhala scam with no link>"` | "This looks like a scam" alert within 2 s |
| Advice (US2) | Airplane mode off | The alert updates with Gemini's type and steps; verdict screen shows warning signs |
| Disagreement (US2 #3) | Send a genuine-looking message the classifier flags | Verdict: "I'm not sure about this message…" with verify steps; never "safe" |
| Normal message (US3) | Send a delivery update with a link, mode assist | Sent quietly, no immediate alert; no alert if Gemini says Low |
| Normal message, decide (US3) | Same, after switching to decide | Not sent at all; counter +1 |
| Saved contact (spec 005) | Send a scam from a saved contact | Nothing, as before |
