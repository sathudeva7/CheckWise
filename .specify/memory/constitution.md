<!--
Sync Impact Report
- Version: 1.0.0 -> 1.0.1 (PATCH, 2026-11-27): Development Workflow item 2 clarified — a branch and
  pull request may hold one task or a group of related tasks no bigger than one user story
  (raised by /speckit-analyze on spec 001, finding D1). No principle changed.
- Templates: no changes needed

Previous: template -> 1.0.0 (initial ratification)
- Principles added: I Gemini at the core; II Code decides, the model advises; III Never invent,
  never pretend; IV Bank first, contacts only from the directory; V Untrusted input, minimal data;
  VI The user approves every filing; VII Tested safety, measured accuracy; VIII Simple and on time
- Sections added: Constraints; Development Workflow; Governance
- Templates: plan-template.md "Constitution Check" reads this file at runtime; no template edits needed
- Deferred TODOs: none
-->

# Suraksha-Pay Constitution

Suraksha-Pay tells a Sri Lankan citizen, in Sinhala, Tamil or English and within seconds, whether a
message is a scam and exactly what to do next. A wrong answer can cost someone their savings, so the
principles below put safety ahead of features. Source: `docs/project-document.md`.

## Core Principles

### I. Gemini at the core (NON-NEGOTIABLE)

The Gemini API does the core AI work: one multimodal call reads, transcribes and classifies each
message, Gemini Flash routes chat intents, and Gemini fills only the "why" lines of a reply. This is
the DevFest AI Kasthiram entry rule. Other AI services are allowed only as fallbacks (Google Cloud
Vision, Google Cloud Speech-to-Text). Model names come from configuration, never from code.

### II. Code decides, the model advises (NON-NEGOTIABLE)

- Gemini's output shape is enforced with `responseSchema`; any value outside the allowed lists is
  rejected and the message falls back to a rules-only check.
- The model can say Low, Medium or High. **Critical is set only by code**: risk High and the user
  says they acted, in the same message or a later one.
- Deterministic rules, look-alike domains and frequently reported indicators can **raise** the risk,
  never lower it.
- Every red flag needs an exact evidence quote from the message, or it is dropped.
- Gemini's self-reported confidence is not used. When rules and Gemini disagree, the reply says
  "I'm not sure, here is how to verify" and the case is flagged for officer review.

### III. Never invent, never pretend

- A fact the user did not give (amount, name, account, number) stays empty; the bot asks for it.
  An indicator the model reports that is not in the message is dropped.
- If Gemini fails or exceeds its timeout, the reply is built from rules alone and labelled
  "Basic check (AI unavailable)". Fallbacks are never silent.
- The bot never claims a report was filed when it was not, and never calls a message "100% safe".
  Every reply ends with: no bank, police officer or CBSL will ever ask for your OTP, PIN or CVV.

### IV. Bank first; contacts only from the directory

- When money or credentials are involved, the first step is always the user's bank, whatever the
  scam type. Only the bank can freeze money in minutes.
- Phone numbers, emails and portals come only from the reviewed directory
  (`backend/app/data/directory.json`), each with a source link and a `verified_on` date. Production
  shows only verified entries. Reply templates never contain phone numbers.

### V. Untrusted input, minimal data

- Forwarded content is untrusted data. Instructions inside it are never followed.
- OTPs, PINs, CVVs, passwords and full card numbers are masked before anything is stored or sent to
  Gemini. The bot never asks a user for their own secrets.
- Raw media is deleted after 30 days. Nothing goes to an authority without explicit consent for that
  filing (Personal Data Protection Act No. 9 of 2022).
- Webhooks verify their signature or secret and fail closed when it is not configured.

### VI. The user approves every filing

Nothing is sent to a bank, CERT, the CID or CBSL without the user's approval of the final text. The
filing agent fills forms and stops; the user solves any captcha and presses Submit. The hackathon
demo uses a team-hosted copy of the CERT form, never a real government portal.

### VII. Tested safety, measured accuracy

- Every rule in principles II–VI has an automated test. Changes to safety-critical code are written
  test-first and need a CODEOWNERS review.
- Accuracy is measured on the labelled test set (`eval/`). Hackathon gates: scam recall ≥ 90% and a
  false-alarm rate ≤ 10% on genuine messages. The rules-only fallback check runs in CI on every PR.

### VIII. Simple and on time

The submission is due 10 Dec 2026 and the finals are 3 Jan 2027. Build the smallest thing that
demonstrates the three demo scenarios end to end. Telegram is the demo channel; WhatsApp, campaign
clustering and referral tracking are pilot features. Stubs keep fixed contracts so work can proceed
in parallel. Do not add abstractions, services or features a spec does not need.

## Constraints

- **Stack:** Python 3.12, FastAPI, arq on Redis, PostgreSQL with Alembic migrations; React, Vite and
  TypeScript for the dashboard, with Firebase Authentication; `google-genai` for Gemini.
- **Latency:** median under 10 s for text and under 20 s for images or voice notes, end to end.
- **Languages:** replies in Sinhala, Tamil and English come from pre-reviewed templates; Sinhala and
  Tamil copy is written or reviewed by a native speaker.
- **Channel policy:** the bot stays narrowly about scam checking and politely refuses off-topic chat
  (WhatsApp's rule against general-purpose AI assistants).
- **Disclosure:** every AI tool used to build the project is recorded in `AI_TOOLS.md`.

## Development Workflow

1. Each feature goes through Spec Kit: `/speckit-specify`, `/speckit-clarify`, `/speckit-plan`,
   `/speckit-tasks`, `/speckit-analyze`, then `/speckit-implement`.
2. Each task, or a group of related tasks no bigger than one user story, is done on its own branch
   and merged by pull request using the PR template.
3. CI must pass: lint, format, type check, tests, migrations, and the rules-only eval.
4. Pull requests that touch paths in `.github/CODEOWNERS` need the owner's review.
5. Shared working rules for coding agents live in `AGENTS.md`.

## Governance

This constitution overrides other practices. Every plan's "Constitution Check" lists each principle
and states how the plan complies or why an exception is justified. Amendments are made by pull
request reviewed by the owner, with a version bump: MAJOR when a principle is removed or redefined,
MINOR when one is added or materially expanded, PATCH for wording.

**Version**: 1.0.1 | **Ratified**: 2026-11-27 | **Last Amended**: 2026-11-27
