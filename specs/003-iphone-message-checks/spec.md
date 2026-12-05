# Feature Specification: iPhone message checks

**Feature Branch**: `feat/ios-message-checks`

**Created**: 2026-11-29

**Status**: Draft

**Input**: User description: "iPhone (iOS) support for the Suraksha-Pay citizen app. iOS does not let
any app read notifications, SMS or WhatsApp messages, so the Android automatic alert cannot be
ported. Instead, iPhone users get three ways to have a message checked, all using the existing
/app/check endpoint and the existing app registration: (1) a share extension (must have) from
WhatsApp, Messages or any app, with paste-and-check working as today; (2) a Shortcuts automation
(must have, demo / power-user) on 'Message' with a 'Message Contains' keyword trigger that sends the
message for a check and shows a notification with the server's warning text when the risk is medium
or higher; the keyword trigger acts as the on-device filter and its keywords are derived from
rules.py; (3) an SMS filter extension (stretch) that runs offline checks on SMS from unknown senders
and moves matches to Junk, returning 'none' (never 'allow') when nothing matches. iPhone onboarding
replaces the Android notification-access step. Native iOS code needs a constitution / AGENTS.md
amendment; a paid Apple Developer account and a real iPhone are prerequisites; due 10 Dec 2026. Out
of scope: reading WhatsApp or notifications on iOS, push notifications, Twilio or staged demos,
call blocking."

**Context**: The original build plan (docs/project-document.md) has only Android automatic alerts
and lists the iPhone Message Filter extension as a pilot feature (constitution VIII). This spec,
added 29 Nov, brings iPhone users into the hackathon demo without pretending iOS allows what it does
not. It reuses spec 002's registration and check unchanged wherever it can.

## Clarifications

### Session 2026-11-29

- Q: Must secrets in automated SMS checks be masked on the phone, or only on the server? → A: On
  the phone. The automation hands the message to Suraksha-Pay's own "Check message" action, which
  masks it on the phone and sends it with the install's device token; the server masks again. No
  exception to principle V is needed, and no separate key is shown to the user.
- Q: Can the app add the automation by itself, and how many scams must the trigger words catch?
  → A: iOS gives apps no way to create an automation, so the user sets it up once by hand. The
  automation uses one broad wake-up word that appears in almost every message (a space, or "." if
  iOS refuses a space), so it runs the "Check message" action for nearly every SMS and iMessage. The
  action runs the on-device filter (the rules.py patterns, as on Android) and only messages the
  filter flags leave the phone. The coverage target is therefore the existing on-device filter gate:
  ≥ 98% of the scams in the labelled test set (constitution VII).
- Q: Before the on-device filter exists, what should the app's Home list on iPhone? → A (owner,
  29 Nov): every SMS and iMessage the automation passes to the app, like Android's list, marked
  "not checked yet". Later, once the filter is built, only the suspicious ones. Constitution
  v1.3.0 adds a temporary exception to principle V for this (FR-027).

### Session 2026-12-05

- Q: How does the iPhone action run the on-device filter, now that Android's filter (patterns,
  masking) and the spec 006 phone classifier are TypeScript in `mobile/src/filter/`? → A: The
  action runs that same code: a build step packs `mobile/src/filter/` into one JavaScript file
  that the Swift action runs in JavaScriptCore (research R13). No Swift port, so iPhone and Android
  decide every message alike. This replaces the planned Swift filter, masking and pattern export
  (contracts/device-patterns.md, superseded).
- Q: Does the iPhone action also show the phone's early "looks like a scam" warning, like Android
  (spec 006)? → A: Yes, with the same rule: a strong classifier flag or a full scam rule warns at
  once, and the server's verdict replaces that warning (FR-028).
- Q: The constitution (spec 005) says automatic checks skip saved contacts, and check nothing
  without the contact lookup. The automation does not say whether the sender is saved. → A (owner,
  5 Dec): defer. Until spec 005 User Story 5 is built, the iPhone action does not skip saved
  contacts; the filter still runs first and only flagged, masked messages are sent. Constitution
  v1.5.0 records this bounded exception, and the setup page says so.
- Q: Who registers the device token the action uses? → A: The app, on the setup page ("Allow
  warnings"). The action never registers a device; with no token it shows "could not check".

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Share a message from any app and see the verdict (Priority: P1)

Nimal gets a WhatsApp message on his iPhone: "Your parcel is held at customs, pay the release fee
here". He long-presses it, taps **Forward**, then the share icon, and picks **Suraksha-Pay**. The
app opens on the "Checking…" screen with that text, and a few seconds later shows the same kind of
verdict an Android user gets for a pasted message: the risk, the kind of scam, warning signs quoting
the message and what to do next, in the language he chose in the app. The same works from Messages,
Mail, Viber or any app that can share text. Pasting a message into **Check a message** works on
iPhone exactly as on Android.

**Why this priority**: It is the only way an iPhone user can check a WhatsApp message, it works for
every app, and it needs no setup beyond installing the app, so it is the core of the iPhone demo.

**Independent Test**: On a real iPhone, share each of the three spec 001 demo messages from
WhatsApp and from Messages to Suraksha-Pay and confirm each verdict matches what the server returns
for that text, in the app's chosen language.

**Acceptance Scenarios**:

1. **Given** the app is installed and first-run setup is done, **When** the user shares a WhatsApp
   message's text to Suraksha-Pay, **Then** the app opens on the checking screen for exactly that
   text and shows the server's verdict within 10 seconds of the app opening.
2. **Given** the app has never registered, **When** the first shared message arrives, **Then** the
   app registers silently (spec 002) and the check goes ahead without any extra screen.
3. **Given** the app is already open on another screen, **When** a message is shared to it, **Then**
   it switches to checking the shared text; nothing the user had typed elsewhere is lost or sent.
4. **Given** the user shares something that has no text (only a photo or a file), **When** the app
   opens, **Then** it says it can only check text for now and offers **Check a message** (paste);
   it does not show a verdict.
5. **Given** the server cannot be reached, **When** a shared message is checked, **Then** the app
   shows spec 002's "could not check" message with Try again, keeps the shared text, and shows no
   risk level.
6. **Given** any verdict reached through sharing, **When** it is shown, **Then** it follows every
   rule of spec 002 (masked secrets, no contacts outside the directory, never "safe", the closing
   reminder, the basic-check label when the AI was unavailable).

---

### User Story 2 - Automatic warning for SMS through a Shortcuts automation (Priority: P1)

Kamala has set up the Suraksha-Pay automation in the iPhone's Shortcuts app by following the steps
in Suraksha-Pay: one wake-up word to paste and one action to pick. When an SMS or iMessage arrives,
the automation passes it to Suraksha-Pay's "Check message" action. The action first runs the
on-device filter, the same scam patterns the Android app uses. If the filter finds nothing, the
action stops: the message never leaves her phone and nothing is shown. If the filter flags it, the
action masks any codes on the phone and sends it for a check in the background. If the verdict is
Medium, High or "not sure", a notification appears within seconds with the headline and first step
from the server's reply, in her language. Tapping it opens Suraksha-Pay on the full verdict.
Low-risk results show nothing.

**Why this priority**: It is the closest an iPhone can come to the Android automatic alert, and a
judge can text the demo iPhone and watch the warning appear. It is marked a demo and power-user
feature because each user has to set it up by hand.

**Independent Test**: On a real iPhone with the automation set up, send the three spec 001 demo
messages (including the Sinhala-script bank phishing) from another phone and confirm a notification
with the correct risk appears for each; send ordinary messages ("See you at 6") and confirm the
server received nothing.

**Acceptance Scenarios**:

1. **Given** the automation is set up, **When** an SMS asking the user to share a code to join a
   meeting arrives, **Then** within 10 seconds of the SMS arriving the phone shows a notification
   whose wording comes from the server's reply in the user's language and says the risk is High.
2. **Given** the automation is set up, **When** an ordinary message in which the on-device filter
   finds nothing arrives, **Then** it is not sent anywhere, nothing is kept, and no notification is
   shown.
3. **Given** the automation is set up, **When** a scam written only in Sinhala or Tamil script
   arrives, **Then** the automation still runs (the wake-up word does not depend on the language)
   and the on-device filter decides as it would on Android.
4. **Given** the AI is unavailable, **When** a flagged message is checked, **Then** the
   notification carries the "Basic check (AI unavailable)" label.
5. **Given** the server cannot be reached or answers with an error, **When** a flagged message is
   checked, **Then** the phone shows a short "Suraksha-Pay could not check this message, open the
   app to try again" notice, never a risk level and never "safe".
6. **Given** a notification from the automation, **When** the user taps it, **Then** Suraksha-Pay
   opens on that check's full verdict (warning signs, what to do, report options).
7. **Given** a flagged message containing an OTP, PIN, password or full card number, **When** it
   is checked, **Then** that secret is masked on the phone before the message is sent, the server
   masks again, and the server never stores or forwards the unmasked value.
8. **Given** the user opens the automation setup in Suraksha-Pay, **When** they follow the steps,
   **Then** the app shows the one wake-up word to copy and what to choose in the Shortcuts app, and
   offers to open the Shortcuts app; the user never
   has to copy a token or key, and the page says plainly that the automation sees only the Messages
   app, not WhatsApp.

---

### User Story 3 - iPhone first-run setup (Priority: P2)

On first run, an iPhone user sees the same welcome, language choice and privacy explanation as on
Android, but the notification-access step is replaced by an iPhone page: how to share a message to
Suraksha-Pay, an optional "Set up automatic SMS warnings" step (User Story 2) and, if built, an
optional "Turn on the SMS filter" step (User Story 4). Android-only controls (the list of watched
apps, notification-access status, Android sample alerts) do not appear on iPhone.

**Why this priority**: Without it, the iPhone app would ask for something iOS cannot give and
confuse users and judges, but the checks in Stories 1 and 2 can be demonstrated before it is
polished.

**Independent Test**: Install on a clean iPhone and walk through first run; confirm no Android-only
step or control appears and every iPhone step can be skipped.

**Acceptance Scenarios**:

1. **Given** a fresh install on iPhone, **When** the user goes through first run, **Then** they are
   never asked for notification access or shown the watched-apps list.
2. **Given** a fresh install on iPhone, **When** the user skips the optional steps, **Then** they
   reach Home and can check a message by paste or share.
3. **Given** the app language is Tamil, **When** the iPhone setup pages are shown, **Then** every
   line is in Tamil from the reviewed strings.
4. **Given** the same app version on Android, **When** first run is shown there, **Then** it is
   unchanged from today.

---

### User Story 4 - SMS filter moves scam SMS to Junk (Priority: P3, stretch)

Sunil turns on the Suraksha-Pay SMS filter in the iPhone's Settings. When an SMS from a number not
in his contacts matches one of the High-risk scam rules, iOS puts it in the Junk folder of
Messages instead of his inbox, so he is not tempted to tap the link. The check runs entirely on the phone; nothing is sent
anywhere. Messages that match nothing are left to iOS's normal handling and are never marked as
safe or trusted.

**Why this priority**: It protects users with no setup beyond one switch, but it cannot explain why
a message was moved, it needs the most native work, and the constitution lists it as a pilot
feature. It is built only if Stories 1–3 are done in time.

**Independent Test**: With the filter on, send the demo scam SMS and a genuine bank OTP SMS ("do not
share this OTP") from a number not in contacts; confirm the scam lands in Junk and the genuine one
stays in the inbox.

**Acceptance Scenarios**:

1. **Given** the filter is on, **When** an SMS from an unknown number matches a High-risk scam
   rule, **Then** iOS files it under Junk. A message that only contains a broad signal (for example
   the word "OTP" or a link) is not filed under Junk.
2. **Given** the filter is on, **When** an SMS matches nothing, **Then** the filter gives no verdict
   at all (neither junk nor "allowed"), so iOS handles it as if there were no filter.
3. **Given** the filter is on, **When** a genuine bank OTP SMS saying "do not share this OTP"
   arrives, **Then** it is not filed under Junk.
4. **Given** the phone is offline, **When** a matching SMS arrives, **Then** it is still filed under
   Junk.
5. **Given** the filter is on, **When** any SMS is filtered, **Then** no part of it leaves the
   phone and the filter keeps no copy of it.

---

### Edge Cases

- A shared text longer than 4,000 characters: the app says only the first part can be checked and
  sends at most 4,000 characters (spec 002 rule), never dropping the end silently.
- A shared or automated message that is not a received message ("hello"): the same "this does not
  look like a message you received" answer as spec 002, not a verdict.
- A message that contains instructions aimed at the AI: treated as part of the message, never
  followed.
- Several flagged messages arrive at once (a burst of SMS): each is checked on its own; the
  per-device limit of 10 checks a minute applies, and an over-limit check shows the "could not check"
  notice rather than a verdict.
- The app is deleted while the automation still exists: the Suraksha-Pay action no longer exists,
  so iOS stops the automation; nothing is sent.
- The app has not registered yet when the first automated check runs: the action registers first
  (spec 002) and then checks, as the app does.
- The user changes the app language after setting up the automation: automated checks follow the
  new language from the next check on.
- A message without the wake-up word (for example a one-word SMS with no space): the automation
  does not run for it; the user can still share it (Story 1).
- A scam the on-device filter misses: it is not sent and not shown, exactly as on Android; it is
  never called safe. The user can still share it (Story 1).
- Many ordinary messages in a row (a busy group chat on iMessage): the action runs the filter on
  each, offline, and sends nothing; no notification and no visible "checked" marker appear.
- The action is interrupted by iOS before it finishes (low memory, time limit): nothing is shown
  and nothing is kept; a partial check never shows a risk.
- The server's rules change after the app was installed: the phone keeps using the patterns built
  into the installed app version; a rules change reaches phones with the next app build. A missing
  or unreadable pattern file makes the action and the filter do nothing (send nothing, file nothing),
  never block or send everything.

## Requirements *(mandatory)*

### Functional Requirements

**Platform**

- **FR-001**: The app MUST install and run on iPhone with the same screens, languages and checks
  as on Android, except where this spec replaces Android-only parts.
- **FR-002**: Registration (spec 002) MUST accept iPhone installs and record the platform as
  iPhone; everything else about registration stays the same (no sign-in, token hash only).
- **FR-003**: Android behaviour MUST NOT change: the same Android tests pass and the Android
  first-run, Home and automatic alerts look and behave as before.

**Share (Story 1)**

- **FR-004**: Suraksha-Pay MUST appear as a share target for text on iPhone. Sharing text MUST open
  the app on the checking screen for that text and send it as a check with the origin "share".
- **FR-005**: A shared item without text MUST NOT be sent; the app says it can check only text for
  now and offers paste.
- **FR-006**: A shared check MUST follow spec 002's app rules unchanged (FR-016 to FR-018): the
  wording comes from the server, the "could not check" path keeps the text and shows no risk.

**Automation (Story 2)**

- **FR-007**: The app MUST offer an "Automatic SMS warnings (iPhone)" setup page that shows: the
  one wake-up word with a copy button, step-by-step instructions for creating the automation in the
  Shortcuts app with Suraksha-Pay's "Check message" action as its only step, and a button that opens
  the Shortcuts app. Before the steps, the page MUST say plainly that Suraksha-Pay will look at
  every message the automation passes to it, on the phone, and that only messages its filter flags
  are sent, with codes masked, to the Suraksha-Pay server to be checked. The action MUST be
  available in the Shortcuts app as soon as Suraksha-Pay is installed, with nothing to import.
- **FR-008**: The wake-up word MUST be a single broad string found in almost every message in any
  of the three languages (a space, or "." if iOS refuses a space). It only starts the action; it is
  not a scam filter and carries no scam keywords.
- **FR-009**: The "Check message" action MUST run the on-device filter before anything else: the
  same filter code the Android app runs (`mobile/src/filter/`: the patterns exported from
  `backend/app/pipeline/rules.py`, `extract.py` and `redact.py`, and the spec 006 phone classifier),
  packed at build time, never a hand-copied list or a port (constitution V). The filter MUST pass
  at least 98% of the scams in the labelled test set (constitution VII), measured by the same test
  as the Android filter, and the packed copy MUST decide every exported sample exactly as the
  Android code does.
- **FR-010**: When the on-device filter finds nothing, the action MUST stop without sending
  anything, keeping any copy, or showing anything, and MUST NOT label the message safe
  (constitution III). Only a flagged message is masked and sent for a check.
- **FR-011**: The automation MUST hand the message to Suraksha-Pay's "Check message" action on the
  phone. The action MUST use the same check as the app, with an origin that marks it as coming from
  the iPhone automation, and the language the user chose in the app.
- **FR-012**: When the verdict is Medium, High or "not sure", the automation MUST show a
  notification whose text (headline and first step, and the basic-check label when present) comes
  from the server's reply and ends with the reply's reminder that no bank, police officer or CBSL
  will ever ask for an OTP, PIN or CVV (constitution III). When the verdict is Low, it MUST show nothing and MUST NOT say the
  message is safe.
- **FR-013**: When the check fails (no connection, error, refused, over the limit), the
  automation MUST show a fixed "could not check, open the app" notice in the user's language, ending
  with the same reminder, and MUST NOT show a risk level.
- **FR-014**: OTPs, PINs, CVVs, passwords and full card numbers in an automated message MUST be
  masked on the phone by the "Check message" action before the message is sent, using masking
  patterns exported from the server's redaction step (never a hand-copied list), and masked again
  by the server (spec 002 FR-007).
- **FR-015**: Tapping the notification MUST open the app on that check's verdict. The verdict MUST
  be fetched from the server by the check's reference or shown from the reply; the message text
  MUST NOT be put in a link.
- **FR-016**: The "Check message" action MUST use the install's device token from the phone's
  secure storage, saved there by the app when the user allows warnings on the setup page and
  readable while the phone is locked. The token MUST NOT appear in the Shortcuts app, in the
  automation or on any setup page. A flagged message whose check fails is kept on the phone,
  masked, for at most 24 hours and retried on later runs (as on Android).
- **FR-017**: The setup page MUST state that the automation sees only messages in the Messages app
  (SMS and iMessage), not WhatsApp, and that a message the filter does not flag is not checked,
  which does not mean it is safe.

**First-run setup (Story 3)**

- **FR-018**: On iPhone, first run MUST replace the notification-access step with an iPhone page
  that explains sharing and offers the optional automation and (if built) filter steps, each of
  which can be skipped.
- **FR-019**: On iPhone, the app MUST NOT show the watched-apps list, notification-access status
  or Android-only sample alerts.
- **FR-020**: All new user-facing text (setup pages, notices, notification fallback text) MUST come
  from the reviewed strings or the server's templates, in Sinhala, Tamil and English; Sinhala and
  Tamil reviewed by a native speaker.

**SMS filter (Story 4, stretch)**

- **FR-021**: The SMS filter MUST check SMS from unknown senders on the phone, using patterns
  exported from `backend/app/pipeline/rules.py`, and MUST file a message under Junk only when a
  High-risk rule matches (after the "do not share" exception); broad signals alone never move a
  message.
- **FR-022**: When nothing matches, the filter MUST give no verdict (not "allowed", not
  "transaction", not "promotion").
- **FR-023**: The filter MUST work offline, MUST NOT send any part of a message off the phone and
  MUST keep no copy of it.
- **FR-024**: A genuine bank message telling the user not to share a code MUST NOT be filed under
  Junk because of the code (the same exception as rules.py's "do not share" rule).
- **FR-025**: The filter MUST ship with a built-in copy of the exported patterns, so it works from
  the first install and offline.

- **FR-028**: When the phone classifier is sure (its alert threshold) or a full scam rule matches,
  the action MUST show the app's reviewed "This looks like a scam" warning at once, before the
  server answers, and the server's verdict MUST replace it (spec 006, as on Android).

**Temporary inbox (until the on-device filter, owner decision 29 Nov) — ended 5 Dec**

- **FR-027** (ended 2026-12-05: the action now runs the filter and keeps only flagged messages;
  constitution v1.5.0): Until the "Check message" action runs the on-device filter (FR-009), the action
  MUST save each message it receives (text, sender when the automation passes it, time) on the
  phone only, keep at most the newest 20 for at most 24 hours, and never send them anywhere. The
  app's Home MUST list them like Android's captured messages, marked "not checked yet", never with
  a risk level, with a note that they stay on the phone for 24 hours. When the filter lands, the
  action keeps only flagged messages and this requirement is removed (constitution V exception).

**Release**

- **FR-026**: The iPhone build MUST be ready for App Store review (constitution Constraints): it
  declares a privacy manifest and App Privacy details that match what the app sends (flagged,
  masked message text and a device token; no contacts, location or identifiers), and a TestFlight
  build is prepared so judges can install it. The demo itself may run as a development build.

### Key Entities

- **Device** (from spec 002): now also records the platform iPhone.
- **Check** (from spec 002): gains the new origin for the iPhone automation; "share" is already an
  origin.
- **Filter pattern set**: the rules.py patterns (and the redaction patterns for masking) exported at
  build time with a version and bundled with the app. The "Check message" action uses it, and so
  does the SMS filter (stretch); it is the same export the Android on-device filter uses.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For the three spec 001 demo messages shared from WhatsApp on a real iPhone, the app
  shows the correct risk in its chosen language within 10 seconds of opening, in 19 of 20 attempts.
- **SC-002**: With the automation set up, each of the three demo scam SMS (English, Sinhala, Tamil)
  produces a notification with the correct risk within 10 seconds of arriving, in 9 of 10 attempts
  on the demo iPhone.
- **SC-003**: Over a test run of at least 20 ordinary messages the filter does not flag, the server
  receives none of them and no notification appears.
- **SC-004**: The on-device filter used by the "Check message" action passes at least 98% of the
  scams in the labelled test set, measured on every pull request that changes the rules.
- **SC-005**: A team member who has not seen the feature sets up the automation from the in-app
  steps in under 2 minutes.
- **SC-006**: In the automated tests, no notification text or verdict reached through share or the
  automation contains a contact outside the reviewed directory, the word "safe" as a judgement, or
  an unmasked secret, and every rules-only result carries the basic-check label.
- **SC-007** (stretch): With the filter on, every scam SMS in the demo set lands in Junk, and no
  genuine message in the test set's genuine-bank group does.
- **SC-008**: The Android test suite and checks pass unchanged.

## Assumptions

- **Prerequisites**: a paid Apple Developer account and at least one real iPhone are available by
  30 Nov (the device spike needs them); the simulator cannot receive SMS, so Stories 2 and 4 are tested only on a device.
- **Backend reachable**: the iPhone reaches the backend over the internet (a deployment or a
  tunnel); the Android `adb reverse` set-up does not apply. The demo depends on it.
- **iOS behaviour to confirm on a device in research** (the first task of the plan): the Shortcuts
  "Message" automation needs a sender or a "Message Contains" word (confirmed by hand on 29 Nov); it
  is not yet confirmed that a space (or ".") is accepted as that word, that the automation can run
  immediately without asking, or that an app's action can run in the background long enough to
  filter and check. **Fallback** if the broad word is refused: a few wake-up words derived
  automatically from rules.py, with at least 80% of the test set's scams containing one, measured
  on every pull request; the on-device filter still runs inside the action. WhatsApp on iPhone can
  share a message's text through the share sheet. The minimum iOS version is set in the plan.
- **Shared filter export**: the Android on-device filter is not built yet (planned for Dec 3). The
  build-time export of the rules.py and redaction patterns is built once and used by both
  platforms, so this spec depends on it or builds it first.
- **No automatic set-up**: iOS gives apps no way to create a personal automation; the user creates
  it by hand from the in-app steps. The Suraksha-Pay "Check message" action appears in the Shortcuts
  app automatically once the app is installed, so there is no shortcut to import.
- **Verdict wording**: the notification uses only the headline, the first step and the basic-check
  label from the server's reply; the full verdict is in the app.
- **Constitution amendment needed before planning**: Constraints allow native code only in the one
  Kotlin module, and VIII lists the iPhone filter as a pilot feature and names only the Android app
  and the bot as demo channels. A MINOR amendment (and the matching AGENTS.md line) must allow small
  native iPhone pieces (share target, the "Check message" action, filter) and add the iPhone app as
  a demo channel.
- **Reused unchanged**: spec 002's check, verdict shape, limits (10 checks a minute per device),
  templates, contact directory and app verdict screens, except for the new origin and the iPhone
  platform value.
- **Out of scope**: reading WhatsApp or notifications on iPhone, push notifications, Twilio or any
  staged "incoming SMS", call blocking, the "Report Junk" extension, server checks from the SMS
  filter, sharing images or voice notes on iPhone.
