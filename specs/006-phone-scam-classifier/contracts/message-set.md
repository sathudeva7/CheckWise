# Contract: the labelled message set (`eval/messages/`)

One JSON object per line, UTF-8, one file per source:

```json
{"id": "cert-2026-003", "text": "Your BOC account is suspended. Verify at <URL>", "label": "scam",
 "scam_type": "BNK", "lang": "en", "origin": "real",
 "source": "https://www.cert.gov.lk/…", "licence": "public warning quote", "reviewed_by": null}
```

Files:

| File | Contents |
| --- | --- |
| `eval/messages/README.md` | Sources, licences, consent process, how to add messages |
| `eval/messages/<source>.jsonl` | One file per source (`team-consent.jsonl`, `cert-warnings.jsonl`, `teammate-250.jsonl`, `generated-si.jsonl`, …) |
| `eval/messages/split.json` | Written by the trainer: ids in `test`, ids removed as near-duplicates |

Rules (checked by `eval/classifier/check_messages.py` in CI):

- Every field present; `label`, `lang`, `origin`, `scam_type` from the allowed values.
- No run of 7 or more digits (spaces and dashes allowed between them) whose digits after the
  first three are not all `0`: phone, account and card numbers are masked with zeros, keeping
  their shape (`077 000 0000`), because the model turns digits into `0` anyway. Names and
  addresses become `<NAME>` and `<ADDRESS>`.
- `origin: "generated"` with `lang` in `si`, `ta`, `si-Latn`, `ta-Latn` and `reviewed_by: null` is
  allowed in the files but skipped by the trainer.
- `id` unique across all files.
- `eval/samples/*.jsonl` (the spec 001 eval set) is not part of this set; it keeps its own scorer.
