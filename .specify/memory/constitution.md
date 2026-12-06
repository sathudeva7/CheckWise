<!--
Sync Impact Report
- Version: 1.5.0 -> 1.6.0 (MINOR, 2026-12-06): owner decision, the app is the only channel. The
  Telegram bot (spec 001) and the WhatsApp bot pilot are removed; the app still checks the SMS and
  WhatsApp messages it reads on the phone. Preamble drops forwarding to the bot. I drops Gemini
  Flash routing of the bot's chat intents. III and V say "the app" where they said "the app and the
  bot"; no safety rule changes meaning. VIII names the Android app and the iPhone app as the demo
  channels and drops the WhatsApp bot from the pilot list. Constraints: "Channel policy" (the
  bot and WhatsApp's rule on AI assistants) becomes "Scope of checks" (the app refuses off-topic
  text).
- Templates: no changes needed
- Follow-up: none. AGENTS.md and docs/project-document.md were updated with this amendment.

Previous: 1.4.0 -> 1.5.0 (MINOR, 2026-12-05): spec 003 User Story 2 (iPhone automatic warnings).
  The iPhone "Check message" action now runs the on-device filter, so the v1.3.0 temporary inbox
  exception in V ends. V gains a new bounded exception (owner decision, 5 Dec): the iPhone
  automation does not skip saved contacts until spec 005 User Story 5 is built; it still runs the
  on-device filter first and sends only flagged, masked messages. V also says the iPhone action
  runs the same filter code as Android (the exported patterns and the phone classifier), in
  JavaScriptCore, never a port.
- Templates: no changes needed

Previous: 1.3.0 -> 1.4.0 (MINOR, 2026-11-30): spec 005 (specs/005-skip-saved-contacts). V gains
  the contact lookup: the app asks the phone whether a message's sender is a saved contact, only
  after an in-app disclosure; a saved contact's message is not read further; contacts are never
  copied, stored or sent; without the lookup nothing is checked automatically. Constraints name the
  Contacts permission and limit it to that lookup.
- Templates: no changes needed

Previous: 1.2.0 -> 1.3.0 (MINOR, 2026-11-29): owner decision during spec 003. V gains a temporary,
  bounded exception: until the iPhone on-device filter is built (spec 003 US2), the iPhone app may
  keep the messages the Shortcuts automation passes to it on the phone (newest 20, 24 hours), to
  list them on Home as "not checked yet", like Android's in-memory list. It never sends them. The
  exception ends when the filter lands; then only flagged messages are kept.
- Templates: no changes needed

Previous: 1.1.0 -> 1.2.0 (MINOR, 2026-11-29): iPhone joins the demo (spec 003,
  specs/003-iphone-message-checks/spec.md). Preamble says how iPhone works (no app can read
  messages; share, paste or a Shortcuts automation that runs the app's check). III adds that an
  iPhone SMS filter that finds nothing gives no verdict. V extends the on-device filter and on-phone
  masking to the iPhone automation and makes the build-time export (rules.py and redaction
  patterns) one export for both platforms. VII applies the filter recall gate to both platforms.
  VIII adds the iPhone app as a demo channel and moves the iPhone Message Filter extension from
  pilot to a spec 003 stretch goal. Constraints allow small native Swift pieces for iPhone, add
  App Store review and the iPhone message-access limit, and extend the alert latency definition.
- Templates: no changes needed
- Follow-up: AGENTS.md "Mobile app" convention and project summary still say native code only in
  the one Kotlin module; update them to match (outside this command's scope).

Previous: 1.0.1 -> 1.1.0 (MINOR, 2026-11-27): plan changed to a mobile app that alerts
  automatically on scam SMS and WhatsApp messages, with the Telegram bot kept as a second channel
  (docs/project-document.md, revised 27 Nov). Preamble reworded; III adds "a skipped message gets
  no verdict"; V adds the on-device filter, on-phone redaction and notification-access consent;
  VII adds the on-device filter recall gate; VIII names the app and the bot as demo channels;
  Constraints add the React Native stack, app latency and Google Play policy.
- Templates: no changes needed

Previous: 1.0.0 -> 1.0.1 (PATCH, 2026-11-27): Development Workflow item 2 clarified — a branch and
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

Suraksha-Pay warns a Sri Lankan citizen, in Sinhala, Tamil or English and within seconds, when an
SMS or WhatsApp message they receive is a scam, and tells them exactly what to do next. On Android
the app alerts automatically; anyone can also paste or share a message into the app. iOS lets no
app read notifications, SMS or WhatsApp messages, so on iPhone people share or paste a message, or
set up a Shortcuts automation that runs the app's own check. The app is the only channel: there is
no chat bot. A wrong answer can cost someone their savings, so the principles below put safety
ahead of features. Source: `docs/project-document.md`.

## Core Principles

### I. Gemini at the core (NON-NEGOTIABLE)

The Gemini API does the core AI work: one multimodal call reads, transcribes and classifies each
message, and Gemini fills only the "why" lines of a reply. This is the DevFest AI Kasthiram entry
rule. Other AI services are allowed only as fallbacks (Google Cloud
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

- A fact the user did not give (amount, name, account, number) stays empty; the app asks for it.
  An indicator the model reports that is not in the message is dropped.
- If Gemini fails or exceeds its timeout, the reply is built from rules alone and labelled
  "Basic check (AI unavailable)". Fallbacks are never silent.
- A message the app's on-device filter skipped gets no verdict and no "safe" label. The filter only
  decides whether a message needs a check; it never lowers a risk. The same holds on iPhone: the
  automation's check stops silently when the filter finds nothing, and an iPhone SMS filter that
  finds nothing gives no verdict at all, never "allowed" or any other trusted category.
- The app never claims a report was filed when it was not, and never calls a message
  "100% safe".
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
  Gemini. The app masks them on the phone before sending, on Android and on iPhone (including the
  check the Shortcuts automation runs), and the server masks again. The app never asks a user
  for their own secrets.
- The app reads notifications only after an in-app disclosure, and only from apps the user turned
  on. A message in which the on-device filter finds nothing never leaves the phone, and the app
  keeps no copy of it. On iPhone, the automation's check runs the on-device filter first and sends
  nothing when it finds nothing; an iPhone SMS filter never sends any part of a message off the
  phone.
- The app checks only messages whose sender is not a saved contact (spec 005). It asks the phone
  whether a sender is saved only after an in-app disclosure, and gets a yes or a no: contacts are
  never copied, stored, logged or sent. A saved contact's message is dropped before the on-device
  filter and is not read further, kept or sent. A sender shown only as a name the sender could
  have chosen does not count as a saved contact. Without the contact lookup the app checks no
  message automatically and says so; it never presents that state as protection being on.
- Temporary exception (spec 003 and spec 005, owner decision 2026-12-05, until spec 005 User
  Story 5 is built): the iPhone Shortcuts automation does not skip messages from saved contacts,
  because the automation does not say whether a sender is saved. Everything else above still
  holds: the on-device filter runs first, a message it does not flag is not sent or kept, and a
  flagged message is masked before it is sent. The iPhone setup page says that saved contacts are
  looked at too for now.
- The on-device filter and on-phone masking use the same patterns as
  `backend/app/pipeline/rules.py` and the server's redaction step, exported at build time as one
  export used by both platforms, never a hand-copied list. The iPhone action runs the same filter
  code as the Android app (patterns, masking and the phone classifier from `mobile/src/filter/`),
  packed at build time and run in JavaScriptCore, never a port.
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
  false-alarm rate ≤ 10% on genuine messages. The on-device filter passes on ≥ 98% of scams in the
  test set, on Android and on iPhone alike. The rules-only fallback check runs in CI on every PR.

### VIII. Simple and on time

The submission is due 10 Dec 2026 and the finals are 3 Jan 2027. Build the smallest thing that
demonstrates the three demo scenarios end to end. The Android app (automatic alerts, paste and
share) and the iPhone app (share, paste and the Shortcuts automation) are the demo channels. The
iPhone Message Filter extension is a stretch goal of spec 003, built only after its must-have
stories. An on-device classifier, campaign clustering and referral tracking are pilot features.
Stubs keep fixed contracts so work can proceed in parallel. Do not add abstractions, services or
features a spec does not need.

## Constraints

- **Stack:** Python 3.12, FastAPI, arq on Redis, PostgreSQL with Alembic migrations; React, Vite and
  TypeScript for the dashboard, with Firebase Authentication; React Native with Expo (development
  build) and TypeScript for the app, with one small Kotlin module for Android notification access
  and small native Swift pieces for iPhone: a share target, the "Check message" action the
  Shortcuts app runs, and (stretch) a Message Filter extension. Native code stays minimal; screens
  stay in React Native. `google-genai` for Gemini. The app never holds a Gemini key.
- **Latency:** median under 10 s for text and under 20 s for images or voice notes, end to end (for
  app alerts: from the notification arriving, or on iPhone the SMS arriving, to the alert showing).
- **Platform policy:** the app requests no SMS permissions; Notification access is asked for only
  after a prominent in-app disclosure (Google Play User Data policy). The Contacts permission is
  requested for the saved-contact lookup only, after its own in-app disclosure. The iPhone app passes App
  Store review and gets no access to messages beyond what the user shares or the automation passes
  to it.
- **Languages:** replies in Sinhala, Tamil and English come from pre-reviewed templates; Sinhala and
  Tamil copy is written or reviewed by a native speaker.
- **Scope of checks:** the app stays narrowly about scam checking and politely refuses text that is
  not a message to check.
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

**Version**: 1.6.0 | **Ratified**: 2026-11-27 | **Last Amended**: 2026-12-06
