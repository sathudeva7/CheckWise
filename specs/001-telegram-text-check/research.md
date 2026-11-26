# Research: Text scam check on Telegram

Decisions made while planning spec 001. Library facts were checked against the installed versions
(`google-genai` 3.6.1, `python-telegram-bot` 22.8, `arq` 0.28) on 2026-11-27.

## R1. The Gemini analysis call

- **Decision**: `google.genai.Client(api_key=...).aio.models.generate_content(...)` with
  `GenerateContentConfig(system_instruction=<analyse_system.md>, response_mime_type="application/json",
  response_schema=GeminiAnalysis, temperature=0)`. Read `response.parsed`; if it is not a
  `GeminiAnalysis`, validate `response.text` with `GeminiAnalysis.model_validate_json`. Any failure
  raises, and `check.py` turns it into the labelled basic check (already built).
- **Forwarded content** goes in the user turn inside clear delimiters, after a short JSON block of
  hints (regex indicators, rule hits). The system prompt already says the content is untrusted.
- **Model**: `GEMINI_FLASH_MODEL` only. Pro is deferred (spec clarification: one reply, 8 s, no retry).
- **Thinking / reasoning tokens**: add optional `GEMINI_THINKING_BUDGET`. When set, pass a
  `ThinkingConfig` with that budget; when empty, use the model default. Pick the value by timing
  the 3 demo messages in AI Studio (latency matters more than depth here).
- **Rationale**: one call keeps latency inside 8 s; the schema is enforced by the API and again by
  pydantic; the timeout and fallback stay in one place (`check.py`).
- **Alternatives**: free-text output parsed by regex (rejected: constitution II); a separate
  extraction call (rejected: latency).

## R2. Telling "a message to check" from chat with the bot

- **Decision**: add one field to the Gemini output, `is_received_message: bool` ("true if the user
  is sharing or describing a message, call or offer they received; false if they are chatting with
  the bot or asking it something unrelated"). The reply is the off-topic refusal only when the
  model says false **and** no rule matched **and** no indicator was extracted. Rules-only checks
  never refuse.
- **Rationale**: FR-014 needs a polite refusal for unrelated requests, but a separate intent-router
  call would add 1–2 s to every message. A scam must never be refused, so any deterministic signal
  overrides the model.
- **Deviation**: the project document's JSON has no such field. Recorded here and in the data model.
- **Alternatives**: Gemini Flash intent router before every analysis (rejected for Dec 1: latency;
  it returns for follow-up messages in the Dec 4 milestone); keyword lists (rejected: brittle in
  three languages).

## R3. Who sets `user_acted` (open question 2 in AGENTS.md)

- **Decision**: for this milestone, the analysis call sets it from the same message, and code then
  applies Critical (already built in `guard.py`). There is no session or intent router yet.
- **Rationale**: spec story 3 covers only the single-message case; follow-ups are Dec 4.

## R4. Getting Telegram updates in

- **Decision**: two entry points, one job. **Webhook** (`POST /webhooks/telegram`, already built,
  secret-token check, fails closed) for any deployed instance. **Long polling** runner
  (`app/channels/telegram_poll.py`) for local development and the recorded demo, so no public URL or
  tunnel is needed. Both enqueue the same `process_update` job. Only `message` updates are requested.
- **Rationale**: the rules do not require hosting; a laptop demo with polling is the most reliable.
- **Alternatives**: webhook + tunnel only (rejected: extra moving part on demo day).

## R5. Answering each message exactly once (FR-015)

- **Decision**: enqueue with `_job_id = "tg-<update_id>"`. arq refuses a second job with the same
  id while the first is queued, running, or its result is kept (default 1 h), so redelivered
  updates are dropped. Inside the job, set a Redis marker `tg:replied:<update_id>` right after the
  reply is sent and check it first, so an arq retry after a successful send does not reply twice.
- **Rationale**: uses what arq already does; the marker closes the retry gap.

## R6. Reply language (FR-003, SC-004)

- **Decision**: decide in code. If most letters in the message are Sinhala script (U+0D80–U+0DFF)
  reply in Sinhala; if Tamil script (U+0B80–U+0BFF), Tamil. For Latin-script text use Gemini's
  `language`: `si-Latn` → Sinhala, `ta-Latn` → Tamil (spec clarification), `en` → English. With no
  Gemini answer, Latin text gets English.
- **Change to existing code**: `respond.py` currently maps Singlish and Tanglish to English; it must
  map them to Sinhala and Tamil.
- **Rationale**: script detection is exact and works in the fallback; the model is needed only to
  tell Singlish from English.

## R7. Pseudonymous user identifier (FR-019)

- **Decision**: `channel_user_hash = HMAC-SHA256(USER_ID_SECRET, "tg:" + chat_id)`, hex. New setting
  `USER_ID_SECRET`. The raw chat id lives only in the queued job (needed to reply) and is never
  written to PostgreSQL. Telegram names and usernames are never stored.

## R8. Rate limit, group chats, non-text messages

- **Rate limit (FR-017)**: Redis counter per user per minute (`INCR`, 60 s expiry). The 11th message
  in a minute gets one "please slow down" reply; later ones in that minute are dropped silently.
- **Groups (FR-018)**: if the chat is not private, reply once per chat (Redis `SET NX` marker,
  30-day expiry) suggesting a private chat; otherwise ignore.
- **Non-text (FR-013)**: a message with a photo, voice note, video, sticker or document and no
  text gets the "text only for now" reply. A photo with a caption is also answered this way (the
  screenshot is the point; captions are checked from Dec 4).
- **Long text**: Telegram splits anything over 4,096 characters into separate messages, so each part
  is checked on its own; no truncation logic is needed in the bot.

## R9. What is stored (FR-019, SC-005)

- **Decision**: per check, upsert `users` (by hash), insert `messages` (type text, masked text,
  reply language) and `analyses`. Add to `analyses`: `needs_review`, `bank_first`, `indicators`
  (JSON snapshot of the verdict's indicators) and `prompt_version`. No `sessions`, `cases` or
  indicator counts yet (Dec 4 / Dec 7).
- **Rationale**: everything SC-001–SC-005 measure must be queryable later; nothing more.
- **Masking check**: a test feeds the three demo messages plus secrets through the worker with a
  fake Gemini and asserts no unmasked OTP / card number reaches the database.

## R10. Reply wording

- **Decision**: new template keys: `welcome` (three languages in one message), `text_only`,
  `off_topic`, `slow_down`, `group_redirect`, and one plain-language name per scam type
  (`type.OTP` … `type.OK`, plus `type.unknown`). The reply gains a "type" line after the verdict
  line (FR-002 asks for the scam type in plain words; the current reply leaves it out).
- **Warning signs in the reply language**: rule and enrichment warning signs become template keys
  (`flag.meeting_code`, `flag.authority_demand`, `flag.apk_file`, `flag.credential_request`,
  `flag.advance_fee`, `flag.urgency`, `flag.lookalike_domain`, `flag.unsafe_url`,
  `flag.frequently_reported`), translated like every other key. The prompt tells Gemini to write
  its own `flag` text in the message's language (Sinhala script for Singlish, Tamil script for
  Tanglish); `evidence` stays an exact quote. The bank-first line uses a `bank_note` template
  instead of the English `note` in the directory. Constitution: reply wording comes from reviewed
  templates; Gemini writes only the "why" lines.
- **Owner**: English is written in the PR; Sinhala and Tamil are written or reviewed by the
  Product, language and pitch teammate before Dec 1 (spec assumption).

## R11. Latency budget (SC-001: median ≤ 10 s, p95 ≤ 15 s)

| Step | Budget |
| --- | --- |
| Telegram → webhook / poll → enqueue | ≤ 0.5 s |
| Worker pick-up (arq `poll_delay` 0.5 s) | ≤ 0.5 s |
| Redact, extract, rules, enrich (no lookups yet) | < 0.05 s |
| Gemini Flash (hard limit) | ≤ 8 s |
| Guard, reply build, database writes | < 0.2 s |
| Send to Telegram | ≤ 0.5 s |
| **Worst case** | **≈ 9.7 s** |

The worker sends a "typing…" chat action when it starts so the user sees activity. Every analysis
already records `latency_ms`; the scorer reports p50 / p95.

## R12. Test set for Dec 1 (SC-002, SC-004)

- **Decision**: at least 30 samples by Dec 1: 8+ each in Sinhala, Tamil and English, 4+ Singlish,
  6+ genuine messages; drawn from public CERT / Police / CBSL / bank warnings with made-up
  details. The scorer adds a reply-language check (expected script vs. reply script).
- **Free tier**: the scorer runs samples one at a time to stay within AI Studio rate limits.
