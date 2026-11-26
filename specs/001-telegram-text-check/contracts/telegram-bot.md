# Contract: Telegram bot behaviour

What the bot does for each kind of incoming Telegram update. This is the user-facing contract; the
tests in `backend/tests/test_ai_worker.py` must cover every row.

## Incoming updates

Only `message` updates are requested (`allowed_updates=["message"]`). Edited messages, channel
posts and callbacks are ignored.

| # | Condition (checked in this order) | Bot does | Reply template |
| --- | --- | --- | --- |
| 1 | Update id already handled | Nothing | — |
| 2 | Chat is not private (group, supergroup, channel) | Reply once per chat, then ignore | `group_redirect` |
| 3 | User over 10 messages this minute | First time this minute: reply; then ignore | `slow_down` |
| 4 | Text is `/start`, `/help`, or a greeting / thanks (short regex list in si / ta / en) | Reply | `welcome` |
| 5 | No text (photo, voice, video, sticker, document, with or without caption) | Reply | `text_only` |
| 6 | Text present | Run the check (rows below), reply, store | verdict reply |

Commands `/mydata`, `/delete` and `NEW` are not handled in this feature; they are treated as text
to check until the Dec 4 milestone adds them.

## Verdict reply structure (row 6)

Blocks in this order; each comes from the reviewed templates in the reply language
(see [data-model.md](../data-model.md), `reply_language`):

1. `basic_check_label` — only when the check is rules-only.
2. Verdict line — `verdict_critical` | `verdict_uncertain` | `verdict_high` | `verdict_medium` | `verdict_low`.
3. Type line — `type.<CODE>` or `type.unknown` (new; FR-002).
4. `bank_first` (with the `bank_note` template) — only when the verdict says the bank comes first. Always before any other contact.
5. Up to 3 warning signs — `red_flags_heading` + one line each: rule and enrichment flags from `flag.<key>` templates, model flags as Gemini wrote them in the message's language.
6. Contacts — only for Critical / bank-first: CERT and CID from the directory (never CBSL here).
7. Next step — `offer_report` (High / Critical) or `verify_steps` (Medium / uncertain).
8. `universal_rule` — always last.

Off-topic messages (verdict `off_topic`) get only `off_topic` + `universal_rule`.

## Guarantees (each has a test)

- Exactly one reply per update; none for ignored rows.
- No phone number, email or link in a reply except those in the directory.
- No value in a reply or in the database that was not in the message or the directory.
- Unmasked OTP / PIN / CVV / password / card numbers never reach Gemini or the database.
- A reply is sent within 10 s of the job starting, including the 8 s Gemini limit.
- Plain text only (no Markdown parse mode), so message content cannot inject formatting.
