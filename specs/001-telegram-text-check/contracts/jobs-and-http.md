# Contract: queue jobs and HTTP endpoints

## Job `process_update(channel: str, update: dict)` — AI agent worker

- Enqueued by the webhook and by the polling runner with `_job_id="tg-<update_id>"`.
- `channel` is `"tg"`; `update` is the raw Telegram update JSON.
- Idempotent: checks `tg:replied:<update_id>` before sending, sets it right after.
- Never raises after the reply is sent (errors are logged), so arq does not retry a sent reply.
- Worker setting `max_tries = 3` for failures before sending (e.g. Telegram API hiccup).

## `POST /webhooks/telegram` (exists)

Unchanged: requires `X-Telegram-Bot-Api-Secret-Token`, fails closed with 503 when no secret is
configured, 401 on mismatch; on success enqueues the job above (now with `_job_id`) and returns
`{"ok": true}`.

## `POST /analyse` (exists) — response gains two fields

```json
{
  "verdict": { "...": "...", "off_topic": false, "reply_language": "en" },
  "reply": "...",
  "redacted_text": "...",
  "latency_ms": 1234
}
```

The request is unchanged. The reply language is decided the same way as on Telegram (research R6),
so `/analyse` and the bot give identical replies for the same text.

## Polling runner (new, development and demo)

`uv run python -m app.channels.telegram_poll` — deletes any webhook, long-polls `getUpdates`
for `message` updates, enqueues each with the same job id rule. Stops cleanly on Ctrl-C.
