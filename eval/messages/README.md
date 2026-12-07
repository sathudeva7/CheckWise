# Labelled message set (spec 006)

Scam and genuine messages in Sinhala, Tamil, English, Singlish and Tanglish, used to train and
score the phone's scam classifier. Format: `specs/006-phone-scam-classifier/contracts/message-set.md`.

**Generated messages train the model; only real messages score it.** Never put a message you use
for scoring into a training-only file, and never score on generated messages.

## One message per line

```json
{"id": "team-0001", "text": "Your BOC account is suspended. Verify at http://boc-verify-lk.top",
 "label": "scam", "scam_type": "BNK", "lang": "en", "origin": "real",
 "source": "team-consent", "licence": "consent", "reviewed_by": null}
```

| Field | Values |
| --- | --- |
| `id` | Unique across all files: `<file name>-<number>` |
| `text` | The message, with personal details removed (below) |
| `label` | `scam` or `genuine` |
| `scam_type` | For scams: `OTP`, `IMP`, `BNK`, `APK`, `JOB`, `INV`, `LOT`, `LOAN`, `ROM`, `SHOP`, `FAM`. For genuine: `null` |
| `lang` | `si`, `ta`, `en`, `si-Latn` (Singlish), `ta-Latn` (Tanglish) |
| `origin` | `real` (someone received it) or `generated` (written by Gemini or a person) |
| `source` | Dataset name, the URL of a public warning, `team-consent`, or `gemini:<model>` |
| `licence` | The dataset's licence, `public warning quote`, `consent`, or `generated` |
| `reviewed_by` | Name or initials of the native speaker who checked a Sinhala or Tamil generated message; `null` until checked |

## Removing personal details (required for every real message)

The model turns every digit into `0`, so mask numbers **with zeros** and keep their shape:

| Detail | Write it as |
| --- | --- |
| Phone number | `077 000 0000`, `+94 11 000 0000` (keep the first 2–3 digits, zero the rest) |
| Account or card number | `1230000000`, `4000 0000 0000 0000` |
| A one-time code the victim received | `000000` |
| A person's name | `<NAME>` |
| An address | `<ADDRESS>` |

Keep scam links, amounts ("Rs 5,000") and sender names of companies ("BOC", "Dialog") as they
are: they are what the model must learn. `eval/classifier/check_messages.py` rejects any number of
7 or more digits that is not zero-masked.

## Files

| File | What |
| --- | --- |
| `teammate-250.jsonl` | Scam messages from three Sri Lankan open-source projects (licence per project) |
| `public-*.jsonl` | Public datasets (English smishing, SMS spam "ham", Tamil spam) after their licences are checked |
| `public-warnings.jsonl` | Scam texts quoted in Sri Lanka CERT, CBSL, Police, bank and news warnings |
| `team-consent.jsonl` | Messages team members and their families received, shared with consent |
| `generated-<lang>.jsonl` | Written by Gemini (`eval/classifier/generate.py`); Sinhala and Tamil ones are used only after a native speaker sets `reviewed_by` |
| `generated-templates.jsonl` | 88 template messages (en, si, ta) added by the owner on 2026-12-07: lottery, job, bank, fine and parcel scams, and bills, OTPs, data offers and deliveries. Not real, and not reviewed by a native speaker |
| `split.json` | Written by `eval/classifier/split.py`: which real messages are kept for scoring |

## Consent for team messages

Ask the person first, tell them the message will be stored in this repository with personal
details removed and used to train a scam detector, and write `consent` in `licence` only if they
agree. Do not add messages from people who were not asked.

## Commands (from the repo root)

```sh
uv run --project backend python eval/classifier/check_messages.py   # validate every file
uv run --project backend python eval/classifier/split.py            # choose the scoring messages
```
