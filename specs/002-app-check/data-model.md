# Data model: App registration and real message checks

Changes to the spec 001 schema (`backend/app/models/tables.py`, `specs/001-telegram-text-check/
data-model.md`). One Alembic migration adds all of them. `backend/migrations/` is a CODEOWNERS path.

## `users` (changed)

| Field | Change |
| --- | --- |
| `channel` | New allowed value `app` (enum `Channel.APP = "app"`). The column is a non-native enum with a CHECK constraint, so the migration replaces the constraint |
| `channel_user_hash` | For app users: 64 random hex characters, unrelated to the token (research R2) |
| `preferred_lang` | The `lang` sent at registration, updated on each check |

No name, phone number or email column exists or is added.

## `devices` (new)

| Field | Type | Rules |
| --- | --- | --- |
| `id` | bigint PK | |
| `user_id` | FK `users.id`, ON DELETE CASCADE | One device per app user in the MVP |
| `token_hash` | varchar(64), unique, not null | `sha256(token)` hex; the token itself is never stored |
| `platform` | varchar(16), not null | `android` (only value sent in the MVP) |
| `created_at` | timestamptz, default now() | |
| `last_seen_at` | timestamptz, default now() | Updated on every authenticated check (FR-005) |

## `messages` (changed)

| Field | Change |
| --- | --- |
| `origin` | New nullable varchar(16): `paste`, `sms`, `whatsapp` or `share` for app checks; null for Telegram |
| `extracted_text` | Unchanged rule: always the server-redacted text |

Not stored anywhere: the device token, the sender label, on-device rule hits, the unredacted text,
the caller's IP address (Redis holds only a 16-character hash of it, for one hour).

## `analyses`

Unchanged. An app check writes the same row as a Telegram check (risk, scam type, flags, source,
overrides, model and prompt version, latency, needs_review, bank_first, indicators).

## Lifecycle

```text
POST /app/devices ──► users(app) + devices(token_hash)
POST /app/check   ──► devices.last_seen_at = now; users.preferred_lang = lang
                      messages(origin, redacted text) ──► analyses
"Delete my data"  ──► (later spec) delete users row; devices, messages, analyses cascade
```

## Redis keys (not in PostgreSQL)

| Key | TTL | Purpose |
| --- | --- | --- |
| `rl:app:dev:<device_id>:<minute>` | 60 s | Checks per device per minute (limit 10) |
| `rl:app:reg:<sha256(ip)[:16]>:<hour>` | 3600 s | Registrations per address per hour (limit 10) |
