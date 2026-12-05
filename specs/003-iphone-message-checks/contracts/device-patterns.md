# Contract: on-device pattern export

> **Superseded 2026-12-05 (research R13).** This export was never built. The Android filter was
> built first from `backend/scripts/export_mobile_patterns.py` → `mobile/src/filter/patterns.ts`,
> and spec 006 added the phone classifier (`mobile/src/filter/classifier.ts`). The iPhone action
> runs that same TypeScript, packed into `filter.js`, so there is no second export and no Swift
> port. Kept for the record.

Produced by `backend/app/device_patterns.py`, the only source of the patterns the phones use
(constitution V). Read by the iPhone Swift core now and the Android filter later.

## Commands

```bash
# from backend/
uv run python -m app.device_patterns          # writes both files below
uv run pytest tests/test_device_patterns.py   # fails if the committed files are stale
```

## `mobile/assets/device-patterns.json`

```json
{
  "format": 1,
  "version": "sha256:<first 12 hex of the content hash>",
  "flags": "i",
  "rules": [
    {
      "id": "meeting_code",
      "risk": "High",
      "scam_type": "OTP",
      "all_of": ["\\b(zoom|meeting|meet|join)\\b", "\\b(code|otp|6[- ]digit)\\b"]
    }
  ],
  "do_not_share": { "applies_to": ["credential_request"], "pattern": "\\b(do not|don't|never)\\s+(share|disclose|give)\\b" },
  "signals": [
    { "id": "link", "any_of": ["https?://", "\\bwww\\.", "\\b(bit\\.ly|tinyurl\\.com)/"] }
  ],
  "redaction": {
    "card": { "pattern": "(?<!\\d)(?:\\d[ -]?){12,18}\\d(?!\\d)", "luhn": true, "label": "[CARD ••••{last4}]" },
    "secret_before": { "pattern": "...", "labels": { "pin": "[PIN REDACTED]", "cvv": "[CVV REDACTED]", "otp": "[OTP REDACTED]" } },
    "secret_after": { "pattern": "..." },
    "password": { "pattern": "...", "label": "[PASSWORD REDACTED]" }
  }
}
```

(Values above are illustrative; the real ones are whatever `rules.py` and `redact.py` hold.)

| Field | Rules |
| --- | --- |
| `format` | Bumped only when the shape changes; readers refuse an unknown format |
| `flags` | Applied to every pattern: case-insensitive, Unicode |
| `rules[].all_of` | Every pattern must match somewhere in the text, as in `run_rules` |
| `do_not_share` | When it matches, the rules in `applies_to` do not count |
| `signals[].any_of` | Any pattern matching makes the signal match. Signals never carry a risk |
| `redaction` | Applied in the order card → secret_before → secret_after → password, as `redact()` does; named groups use `(?<name>…)` |

**Flagged** = any rule (after the exception) or any signal matches. **Junk** (SMS filter only) =
any rule with `risk: "High"` matches after the exception.

**Dialect**: the export writes `(?<name>` for Python's `(?P<name>` and refuses patterns that use
anything outside the subset both Python `re` and ICU support (for example possessive
quantifiers, `(?P=name)` back-references, conditional groups, unbounded look-behind).

## `mobile/assets/device-patterns.vectors.json`

```json
{
  "version": "<same as the export>",
  "cases": [
    {
      "text": "Share the 6 digit code to join the Zoom meeting",
      "flagged": true,
      "rule_ids": ["meeting_code", "credential_request"],
      "signal_ids": ["otp_word"],
      "junk": true,
      "masked_text": "Share the 6 digit code to join the Zoom meeting"
    }
  ]
}
```

Cases come from the eval samples, the `rules.py` and `redact.py` test inputs, and hand-picked
edge cases (Sinhala and Tamil script, a genuine "do not share" OTP SMS, card numbers that fail
Luhn). Every Swift implementation must reproduce every case exactly.
