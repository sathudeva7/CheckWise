# Draft constitution amendment for spec 007 (task T004)

**For the owner (Sathursan) to edit and commit.** Nobody else changes
`.specify/memory/constitution.md`. This draft only proposes the text.

- Proposed version: 1.4.0 → **1.5.0** if it is merged with the pending spec 006 draft
  (`specs/006-phone-scam-classifier/amendment-draft.md`), otherwise 1.5.0 → **1.6.0** (MINOR:
  principles I, V and VI are expanded; none is removed).
- Why: spec 007 (phase 2) lets a citizen file a complaint from the app with an AI helper. The
  complaint becomes a ticket in the team-hosted **Authority Desk**, a demo portal that plays
  the authorities' role for the competition. The complaint needs the complainant's name, NIC and
  phone number, given with consent.

## I. Gemini at the core: add one sentence

> In a complaint (spec 007), Gemini reads the user's answers to fill the complaint form, and
> every value must quote the user's words. It also writes the English statement, with
> placeholders only for facts, and a short summary for the Authority Desk. The statement in
> Sinhala or Tamil comes from a reviewed template.

## V. Untrusted input, minimal data: add after the masking bullet

> - A complaint may store the complainant's name, NIC, phone number and district (spec 007).
>   They are given only for that complaint, with the user's consent. They are stored encrypted,
>   never sent to Gemini, and shown only to signed-in Authority Desk admins, and every view is
>   logged. They are deleted when the user asks, or 180 days after the ticket is closed. NIC
>   numbers inside free text are masked like card numbers.

## VI. The user approves every filing: replace the last sentence

Current:

> The hackathon demo uses a team-hosted copy of the CERT form, never a real government portal.

Proposed:

> The hackathon demo files complaints only to the team-hosted Authority Desk (spec 007), a demo
> portal clearly marked as not a government system, never to a real government portal or
> mailbox. A complaint reaches it only after the user approves the exact final text.

## Sync Impact Report line (top of the file)

> - Version: … -> … (MINOR, 2026-12-0x): spec 007 (specs/007-complaint-desk). I names the
>   complaint helper's extraction, the English statement and the admin summary as Gemini uses.
>   V allows complainant identity per complaint, with consent, encrypted, never sent to Gemini,
>   with logged views and deletion. VI replaces the CERT-form copy with the team-hosted
>   Authority Desk.
> - Templates: no changes needed
