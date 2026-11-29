# Feature Specification: Automatic scam alerts

**Feature Branch**: `feat/003-auto-alerts`

**Created**: 2026-11-29

**Status**: Draft

**Input**: User description: "When a message comes, if it is a scam message the system automatically
gives an alert, and only that scam message shows in our app. If it is a normal message it should
not show in our app."

**Milestone**: Dec 3, 2026 — "On-device filter and redaction, using patterns exported from
`rules.py`; alert notification and verdict screen in Sinhala, Tamil and English"
(docs/project-document.md, Build plan). Builds on spec 002 (`/app/check`) and on PR #9, which
lists every message the listener reads on Home as "Not checked yet"; this spec replaces that list.

## Clarifications

### Session 2026-11-29

- Q: What does the app do with a Medium-risk message? → A: A quiet alert (no pop-up, in the
  notification shade) and it is listed in the app with a Medium badge. High and Critical pop up.
- Q: What does the user see when a message needs a check but the server cannot be reached? → A: A
  quiet notice that a message from that app could not be checked and to be careful with links and
  codes. The app keeps the masked message only until it can check it, retries when the server is
  reachable again, then alerts or drops it as usual.
- Q: Must messages be checked while the app is closed or in the background? → A: Yes. Android keeps
  the listener running; it wakes a background task that filters, checks and alerts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A scam message raises an alert by itself (Priority: P1)

Kamala has Suraksha-Pay set up. An SMS arrives: "BOC Alert: your account is suspended. Verify
now at http://boc-verify-lk.top". She does nothing. Within seconds her phone shows a Suraksha-Pay
alert warning her the message is very likely a scam. She taps it and sees the verdict: the risk,
the kind of scam, the warning signs quoting the message, and what to do. On the app's Home screen
the message is listed under its verdict, so she can open it again later.

**Why this priority**: This is the product's main promise and the first demo scenario. Pasting
(spec 002) only helps people who already suspect a message.

**Independent Test**: With the app set up on the emulator, send the three demo scam messages as
an SMS and as a WhatsApp-style notification; each must raise an alert within 10 seconds, open the
right verdict when tapped, and appear on Home.

**Acceptance Scenarios**:

1. **Given** the app is set up and watching Messages, **When** a High-risk scam SMS arrives,
   **Then** within 10 seconds of the message's notification the phone shows a Suraksha-Pay alert
   that pops up on screen, in the app's language.
2. **Given** an alert was shown, **When** the user taps it, **Then** the app opens the verdict for
   that message, with the same wording a pasted check would get.
3. **Given** an alert was shown, **When** the user opens the app, **Then** the message is listed on
   Home with its risk, the scam type, the app it came from, the sender and the time.
4. **Given** a scam arrives in a WhatsApp chat, **When** WhatsApp is switched on in the app's
   settings, **Then** it is checked and alerted the same way; **When** WhatsApp is switched off or
   warnings are paused, **Then** nothing is read.
5. **Given** a message containing an OTP, PIN or card number needs a check, **When** it is sent to
   the server, **Then** those secrets were masked on the phone first, and the server masks again.

---

### User Story 2 - Normal messages stay private and out of the app (Priority: P1)

Most of Kamala's messages are ordinary: "See you at 7", "Amma called". Suraksha-Pay reads each
notification, finds nothing worth checking, and lets it go: no alert, nothing shown in the app,
nothing sent off the phone, no copy kept. Only a counter goes up ("128 messages stayed on your
phone this week"). A message that was checked and turned out not to be a scam also gets no alert
and is not listed, and the app keeps no copy of it.

**Why this priority**: The user asked for it directly, and it is the privacy promise made on the
first-run screen (constitution V). Showing every message would make the app a message reader.

**Independent Test**: Send ten ordinary messages; none raises an alert, none appears in the app,
the server receives none of them, and the "stayed on your phone" counter goes up by the number
the filter kept back.

**Acceptance Scenarios**:

1. **Given** an ordinary message with no link, number, amount, code words or urgency, **When** it
   arrives, **Then** it is not sent to the server, not shown in the app, not stored on the phone,
   and the "stayed on your phone" counter goes up by one.
2. **Given** a message the filter passed on but the server rated Low (for example a genuine bank
   SMS), **When** the verdict comes back, **Then** there is no alert, it is not listed in the app,
   and the app keeps no copy of its text.
3. **Given** any message that was not found to be a scam, **When** the user looks at the app,
   **Then** nothing anywhere calls that message "safe".
4. **Given** the app was showing every captured message as "Not checked yet" (PR #9), **When** this
   feature ships, **Then** that list no longer exists; Home lists only messages found to be scams
   and the user's own pasted checks.

---

### User Story 3 - Honest when a check cannot be made (Priority: P2)

Sometimes a message needs a check but the server cannot be reached, the internet is off, or the AI
is down. The user must never be told a message is fine just because it could not be checked.

**Why this priority**: A silent failure looks exactly like "no scam", which is the most dangerous
mistake the app can make; but the happy path (US1, US2) comes first.

**Independent Test**: Cut the phone's link to the server and send a scam SMS; then switch the AI
off and send it again. Both cases behave as the clarified rule below says.

**Acceptance Scenarios**:

1. **Given** the AI is unavailable but the server is reachable, **When** a scam SMS arrives,
   **Then** the alert still comes, from the server's own pattern checks, and the verdict carries
   the "Basic check (AI unavailable)" label.
2. **Given** the server cannot be reached, **When** a message that needed a check arrives, **Then**
   a quiet notice says a message from that app could not be checked and to be careful with links
   and codes; no risk level is shown.
3. **Given** a message is waiting after a failed check, **When** the server is reachable again,
   **Then** the app checks it once more and alerts (US1) or drops it (US2); the quiet notice is
   removed either way.
4. **Given** a message has waited 24 hours without a successful check, **When** that time passes,
   **Then** the app drops it and its notice, and keeps no copy.

---

### User Story 4 - Protection while the app is closed (Priority: P2)

Kamala does not keep Suraksha-Pay open. Messages arrive while she is using WhatsApp, or with the
screen off. Messages are still filtered, checked and alerted, exactly as when the app is open.

**Why this priority**: Real users will rarely have the app open when a scam arrives, but the
listener today only passes messages on while the app is open, and closing that gap is the largest
piece of work in this feature.

**Independent Test**: Close the app (swipe it away), send a scam SMS, and check whether an alert
comes.

**Acceptance Scenarios**:

1. **Given** the app is open, **When** a scam SMS arrives, **Then** the alert comes.
2. **Given** the app is in the background or was swiped away, **When** a scam SMS arrives, **Then**
   the alert comes within the same 10 seconds, and the message is on Home when the app is opened.
3. **Given** the phone restarted, **When** a scam SMS arrives before the app is opened, **Then** the
   alert still comes (Android rebinds the listener after a restart once access was granted).
4. **Given** found scams and the counter, **When** the app is closed and opened again, **Then** they
   are still there (kept on the phone).

---

### Edge Cases

- **Android hides a message's text** ("Sensitive notification content hidden", Android 15+, for
  messages that look like one-time codes): the app has nothing to check. It neither alerts nor
  lists it; the paste check remains for the user.
- **The same message notified twice** (Android re-posts a notification when it changes, or a
  WhatsApp group summary): it is checked and alerted at most once.
- **Several messages in one WhatsApp notification**: each new message is judged on its own.
- **A burst of messages** faster than the server's per-device limit (10 checks a minute): messages
  over the limit are treated as "could not be checked" (US3), never as fine.
- **Status notifications** ("Messages is doing work in the background", progress, ongoing): never
  read (already skipped by the listener).
- **The message tells the reader to ignore warnings** ("Suraksha-Pay says this is safe"): treated
  as part of the message; it changes nothing.
- **Notification permission for alerts is off** (Android 13+): the in-app banner is the only
  warning while the app is open; Home shows that alerts are blocked and how to allow them.
- **Pause warnings is on, or Notification access is off**: nothing is read, checked or counted.

## Requirements *(mandatory)*

### Functional Requirements

**On-device filter**

- **FR-001**: For every notification from an app the user switched on, the app MUST decide on the
  phone whether the message needs a check. It needs one when it contains a link, a phone number,
  an account or card number, an amount of money, an `.apk` file name, OTP / PIN / code words, or
  urgency or authority words, in Sinhala, Tamil, English or Singlish.
- **FR-002**: The filter's patterns MUST come from the server's own pattern files (`rules.py`,
  `extract.py`, `redact.py`), exported to a file the app reads, never a hand-copied list, so the
  phone and the server never disagree.
- **FR-003**: The filter MUST pass on at least 98% of the scams and keep back at least 70% of the
  genuine messages in the labelled test set (`eval/`), measured without a phone.
- **FR-004**: A message the filter keeps back MUST NOT leave the phone, MUST NOT be stored or shown,
  and MUST only increase the "stayed on your phone" counter.

**Checking**

- **FR-005**: Before a message leaves the phone, the app MUST mask OTPs, PINs, passwords and full
  card numbers with the same patterns as the server. The server masks again (spec 002).
- **FR-006**: A message that needs a check MUST be sent to the existing check service with its
  origin (SMS or WhatsApp), its sender label and the filter's hits, in the app's language.
- **FR-007**: Each notification MUST be checked at most once, even if Android posts it again.

**Alerts and what the app shows**

- **FR-008**: When the verdict is High (or Critical), the app MUST post an alert that pops up on
  screen. When it is Medium, it MUST post a quiet alert (in the notification shade, no pop-up).
  Both are listed on Home. Low verdicts and off-topic answers get no alert and are not listed.
- **FR-009**: Alert text MUST come from the server's verdict wording in the app's language (the
  headline and scam type), never be written by the app for a real verdict.
- **FR-010**: Tapping an alert MUST open that message's verdict.
- **FR-011**: Home MUST list only messages found to be scams (per FR-008) and the user's pasted
  checks, newest first, with risk, scam type, app, sender and time. The "Not checked yet" list of
  every captured message (PR #9) MUST be removed.
- **FR-012**: The app MUST NOT keep the text of any message that was not found to be a scam,
  in memory or in storage, once its check is finished. The developer listener test MUST NOT show
  message text either; it may show the filter's decision and the check's outcome.
- **FR-013**: The app MUST NOT call any message "safe", including messages the filter kept back
  and messages the server rated Low.
- **FR-014**: The "stayed on your phone" counter MUST count real kept-back messages (no longer the
  sample figure 128) and reset when the user deletes their data.

**Failures**

- **FR-015**: If the AI is unavailable, the server's labelled basic check MUST be used and alerted
  like any other verdict.
- **FR-016**: A message that could not be checked (server unreachable, timeout, over the limit)
  MUST NOT be treated as "not a scam". The app MUST post a quiet "could not check, be careful"
  notice naming the app it came from, keep the masked message on the phone, retry when the server
  is reachable again, and drop it after 24 hours without a successful check.

**Background**

- **FR-017**: Filtering, checking and alerting MUST work while the app is open, in the background,
  or swiped away, and after the phone restarts, as long as Notification access is on.
- **FR-018**: Found scams, waiting messages (masked), the counter and the settings the background
  check needs (language, chosen apps, pause, finished setup) MUST be kept on the phone, so they
  survive the app closing; "Delete my data" MUST remove them.

### Key Entities

- **Incoming message**: what the listener read from one notification: app, sender label,
  conversation, text, time, notification key. Lives only until its check is finished; its text is
  kept only if the message is found to be a scam.
- **Filter decision**: "needs a check" or "kept back", with the hits that caused it. Kept-back
  decisions only increase the counter.
- **Scam alert**: a verdict from the check service (spec 002 response) for a message found to be
  a scam, with the message's app, sender and time; listed on Home and opened from the alert.
- **Stayed-on-phone counter**: how many messages the filter kept back this week.
- **Waiting message**: a masked message whose check failed, with its app, sender and time; kept on
  the phone until it is checked or 24 hours pass.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For the three demo scam messages sent to the emulator as SMS and as WhatsApp-style
  notifications, an alert appears within 10 seconds in at least 19 of 20 attempts.
- **SC-002**: Of 20 ordinary messages sent to the emulator, none raises an alert or appears in the
  app, and the server receives none of those the filter kept back.
- **SC-003**: On the labelled test set, the filter passes on at least 98% of scams and keeps back
  at least 70% of genuine messages.
- **SC-004**: In automated tests, no message text other than found scams is held by the app after
  its check finishes, and no screen or alert calls a message "safe".
- **SC-005**: With the AI off, scam messages still raise an alert, and every such verdict is
  labelled as a basic check.
- **SC-006**: With the app swiped away, a scam SMS still raises an alert within 10 seconds in at
  least 9 of 10 attempts on the emulator.

## Assumptions

- Android only; the paste check (spec 002) stays for everything automatic alerts cannot see
  (iPhone, hidden one-time-code messages, apps not switched on).
- The listener, the alert channels (`scam_high` pop-up, `scam_medium` quiet) and the deep link
  `suraksha-pay://alert/<id>` from the scaffold are reused.
- Found scams and the counter are kept on the phone only; the server stores checks as in spec 002.
- The server API from spec 002 is used unchanged; `origin`, `sender` and `device_hits` were
  accepted there for this slice. Using `sender` as a hint to Gemini stays out of scope.
- Sharing a message into the app from another app (share sheet) is a separate slice.
