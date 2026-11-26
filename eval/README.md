# Eval: the labelled test set

The test set measures whether Suraksha-Pay gives the right verdict. CI runs it, and the
submission's accuracy figures come from it.

## Sample format

One JSON object per line in `samples/*.jsonl`:

| Field | Meaning |
| --- | --- |
| `id` | Unique, `<lang>-<type>-<nnn>`, e.g. `si-bnk-004` |
| `lang` | `si`, `ta`, `en`, `si-Latn` (Singlish) or `ta-Latn` (Tanglish) |
| `source` | Where it came from: a public CERT / Police / CBSL / bank warning (with link), or `synthetic: ...` |
| `tags` | `scam`, `hard_negative` (a genuine message that looks risky), `two_message` |
| `turns` | The messages, in order. Usually one; two for "forward a scam, then say I acted" scenarios |
| `expect.scam` | `true` if it is a scam |
| `expect.scam_type` | One of the 12 codes, or `OK` |
| `expect.final_risk` | Optional. Two-message scenarios expect `Critical` |
| `expect.bank_first` | Optional. `true` if the last reply must start with the bank-first step |

Rules:
- **Never use real people's data.** Replace names, numbers, accounts and links with made-up ones.
- Hard negatives matter as much as scams: genuine bank OTP SMS, real job adverts, real promotions.
- Targets: 100 samples for the hackathon, 1,000+ for the pilot. Include 15 two-message scenarios.

## Running it

From the repo root:

```bash
uv run --project backend python eval/score.py              # uses Gemini if GEMINI_API_KEY is set
uv run --project backend python eval/score.py --gemini-off # rules-only fallback check (runs in CI on every PR)
```

What counts:
- A scam is **caught** if its final risk is High or Critical. **Recall** = caught / scams.
- A genuine message is a **false alarm** if its risk is High or Critical. **False-alarm rate** = false alarms / genuine.
- Gates (with Gemini): recall ≥ 90%, false-alarm rate ≤ 10%. The script exits non-zero below them.
- `--gemini-off` passes if every reply is labelled as a basic check and contains no number
  that is not in the message or the contact directory.
- Two-message scenarios are skipped until the conversation handler is built; the scorer says so.

Results are written to `eval/results/` (not committed).
