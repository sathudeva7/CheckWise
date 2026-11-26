# Data model: Text scam check on Telegram

Builds on the tables already in `backend/app/models/tables.py` (initial migration). Only the
changes and the parts this feature uses are listed.

## GeminiAnalysis (model output) — one field added

Schema in `backend/app/schemas/analysis.py`, sent to Gemini as `response_schema`.
Full shape: [contracts/gemini-analysis.md](contracts/gemini-analysis.md).

| Field | Change | Rule |
| --- | --- | --- |
| `is_received_message` | **new**, bool | True if the user shares or describes something they received; false if chatting with the bot. See research R2. |

All other fields unchanged. `risk` still cannot be Critical.

## Verdict (after the guard) — fields added

| Field | Type | Set by |
| --- | --- | --- |
| `off_topic` | bool | Guard: model said `is_received_message=false` AND no rule hit AND no indicator. Always false for rules-only checks. |
| `reply_language` | `si` \| `ta` \| `en` | Code, per research R6 (script first, then Gemini's language). |
| `red_flags` | list of `VerdictFlag` (was `RedFlag`) | `VerdictFlag` = `RedFlag` + `origin` (`model` \| `rule` \| `enrichment`) + `key` (template key for rule and enrichment flags, else null). `GeminiAnalysis` keeps plain `RedFlag`, so the model never sees `key`. Rule and enrichment flags are rendered from `flag.<key>` templates in the reply language (research R10). |

Existing rules stay (tests in `tests/test_guard.py`): Critical only when High and `user_acted`;
rules raise, never lower; evidence-checked red flags; no invented indicators; `uncertain` drives
"I'm not sure" and `needs_review`.

## Tables

### users (existing, now written)

| Column | Use in this feature |
| --- | --- |
| `channel` | `tg` |
| `channel_user_hash` | HMAC-SHA256(`USER_ID_SECRET`, `"tg:" + chat_id`). Unique with `channel`. Upsert key. |
| `preferred_lang` | Last `Verdict.reply_language` (`si` / `ta` / `en`) |

Never stored: chat id, Telegram name, username, phone number.

### messages (existing, now written)

| Column | Use |
| --- | --- |
| `type` | `text` only in this feature |
| `extracted_text` | The **masked** text (output of `redact`) — never the raw message |
| `lang` | Detected language of the message: Gemini's `language` (`si`, `ta`, `en`, `si-Latn`, `ta-Latn`), or the script-detected `si` / `ta` / `en` for basic checks — keeps Singlish and Tanglish distinguishable |
| `raw_ref` | null (no media yet) |

### analyses (existing, **4 columns added** — migration 002)

| Column | Type | New? | Meaning |
| --- | --- | --- | --- |
| `scam_type`, `risk`, `red_flags`, `user_acted`, `source`, `overrides`, `model_version`, `latency_ms` | — | no | As before. `latency_ms` = time from job start to reply sent. |
| `needs_review` | bool, default false | **yes** | Verdict was `uncertain` (FR-011) |
| `bank_first` | bool, default false | **yes** | Reply put the bank step first (FR-010) |
| `indicators` | jsonb, default `[]` | **yes** | Snapshot of the verdict's indicators `[{kind, value}]` |
| `prompt_version` | varchar(32), null | **yes** | Hash of `analyse_system.md` used, so accuracy can be traced to a prompt |

Not written in this feature: `sessions`, `cases`, `referrals`, `indicators` / `message_indicators`
counts (Dec 4 and Dec 7).

## Redis keys (short-lived, not personal data at rest)

| Key | Value | Expiry | Purpose |
| --- | --- | --- | --- |
| arq job `tg-<update_id>` | the update | job result kept 1 h | Drop redelivered updates (R5) |
| `tg:replied:<update_id>` | `1` | 1 h | No second reply on job retry (R5) |
| `rl:<user_hash>:<minute>` | counter | 60 s | Rate limit, 10 / minute (R8) |
| `tg:group:<chat_id>` | `1` | 30 days | Group redirect sent once (R8) |

## State transitions

None in this feature: there is no session yet. Every text message is checked independently. The
conversation state machine (`conversation/states.py`) is used from the Dec 4 milestone.
