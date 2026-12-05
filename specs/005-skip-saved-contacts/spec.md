# Feature Specification: Skip messages from saved contacts

**Feature Branch**: `feat/skip-saved-contacts`

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "Skip messages from saved contacts. The app only checks messages
whose sender is NOT in the phone's contact list; a message from a saved contact is dropped on the
phone at once, before the on-device filter, and is never checked, stored or sent. On Android the
listener looks the sender up in the phone's contacts; on iPhone the app drops saved senders itself
when the automation passes the sender. A scam from a hijacked contact no longer alerts
automatically; the user can still paste or share it. Never call a skipped message safe."

**Builds on**: spec 003 automatic scam alerts (`specs/003-auto-alerts`, branch
`feat/003-auto-alerts`). The contact check goes in front of that spec's on-device filter, which
still runs on every message from an unknown sender. The iPhone part builds on the iPhone message
checks spec (`specs/003-iphone-message-checks` on `feat/ios-app`).

**Numbering note**: two specs are numbered 003 on different branches. This spec takes 005 so that
one of them can become 004 without a third clash.

## Clarifications

### Session 2026-11-30

- Q: What does the app do with incoming messages when the user refuses the contact lookup? → A:
  It checks nothing automatically (paste and share only), and says clearly that automatic alerts
  are off until the lookup is allowed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Messages from people I know stay private (Priority: P1)

Kamala has Suraksha-Pay set up on her Android phone. Her daughter, who is saved in her contacts,
sends an SMS: "Amma, send Rs. 5,000 to my account 1234567890 today." The message has an amount and
an account number, so until now the app would have masked it and sent it for a check. Now the app
sees that the sender is a saved contact and drops the message at once. Nothing is checked, stored
or sent, and no alert appears.

**Why this priority**: This is the point of the feature. People do not want a safety app reading
their family's and friends' messages, and most messages that match the filter by accident (amounts,
phone numbers, links shared by friends) come from contacts.

**Independent Test**: On the emulator, save a number as a contact, send an SMS from it that
matches the on-device filter, and confirm that no check request reaches the server, nothing is
listed on Home and no alert is posted.

**Acceptance Scenarios**:

1. **Given** the app is set up and may look up contacts, **When** an SMS arrives from a number
   saved in the phone's contacts, **Then** the app does not run the on-device filter on it, sends
   nothing to the server, stores nothing of its text and posts no alert.
2. **Given** the same setup, **When** a saved contact sends a message that would have been rated a
   scam, **Then** the app still does nothing with it (the known limit below).
3. **Given** a message from a saved contact was skipped, **When** the user opens the app, **Then**
   no screen calls that message "safe" or "checked".
4. **Given** the number is saved in a different format from the one the message shows (with or
   without +94, spaces or a leading 0), **When** a message arrives from it, **Then** it is still
   recognised as a saved contact.

---

### User Story 2 - Messages from unknown senders are still checked (Priority: P1)

An SMS arrives from a number Kamala has never saved: "BOC Alert: your account is suspended. Verify
now at http://boc-verify-lk.top". The sender is not a contact, so the message goes through the
on-device filter, the masking and the check exactly as in spec 003, and the alert appears within
seconds. The same holds for sender names such as "BOC" or "Dialog", which are never contacts.

**Why this priority**: The contact check must not weaken the main promise. Almost all scam SMS come
from unknown numbers and sender names.

**Independent Test**: Run the spec 003 demo messages from numbers that are not saved; every result
must match spec 003 (same alerts, same timing, same Home list).

**Acceptance Scenarios**:

1. **Given** the sender is a phone number that is not in the contacts, **When** a scam SMS arrives,
   **Then** it is filtered, masked, checked and alerted as in spec 003, within the same time.
2. **Given** the sender is a name set by the network (letters, not a number), **When** a message
   arrives, **Then** it is treated as an unknown sender.
3. **Given** the notification carries no sender at all, **When** a message arrives, **Then** it is
   treated as an unknown sender.
4. **Given** an ordinary message from an unknown sender with nothing the filter looks for, **When**
   it arrives, **Then** it stays on the phone and is only counted, as in spec 003.

---

### User Story 3 - The app explains the contact check and asks once (Priority: P2)

During setup, after the notification-access step, the app explains in Kamala's language that it
skips messages from people in her contacts, that it only asks the phone whether a number is saved,
and that her contacts are never copied, stored or sent. Then it asks for permission to look up
contacts. Settings shows whether the contact check is on and lets her allow it later.

**Why this priority**: The lookup needs a permission, and app-store rules and the constitution
require a clear explanation before asking. Without the permission the feature cannot work.

**Independent Test**: Go through setup on a fresh install; the explanation appears before the
system permission prompt, in each of the three languages, and Settings shows the right state after
allowing and after refusing.

**Acceptance Scenarios**:

1. **Given** a fresh install, **When** the user reaches the contact step, **Then** the explanation
   is shown before the system permission prompt, in the app's language.
2. **Given** the user allowed the lookup, **When** they open Settings, **Then** it shows that
   messages from saved contacts are skipped.
3. **Given** the user refused the lookup, **When** messages arrive, **Then** the app checks none
   of them automatically: nothing is filtered, sent, stored or alerted. Pasting and sharing still
   work.
4. **Given** the user refused, **When** they open Home or Settings, **Then** the app says that
   automatic alerts are off because it may not look up contacts, and offers a way to allow the
   lookup.
5. **Given** the user removes the permission later in the phone's settings, **When** the next
   message arrives, **Then** the app follows the same "refused" behaviour without failing.

---

### User Story 4 - WhatsApp and Viber messages from saved contacts are skipped (Priority: P2)

A friend saved in Kamala's contacts sends a WhatsApp message with a link. WhatsApp shows the
friend's saved name, so the app treats the sender as a contact and skips the message. A WhatsApp
message from a number she has not saved shows the number, so it is checked as before.

**Why this priority**: WhatsApp is the second demo channel, but what its notifications reveal about
the sender is less exact than for SMS and must be tested on a device before the rule is final.

**Independent Test**: On a phone with WhatsApp, receive one message from a saved contact and one
from an unsaved number, each matching the filter; only the second may produce a check.

**Acceptance Scenarios**:

1. **Given** a WhatsApp or Viber message from a saved contact, **When** it arrives, **Then** it is
   skipped as in User Story 1.
2. **Given** a WhatsApp or Viber message from an unsaved number, **When** it arrives, **Then** it
   is filtered and checked as in spec 003.
3. **Given** a group chat, **When** a message arrives, **Then** it is judged by the person who
   sent it, not by the group: skipped if that person is a saved contact, checked otherwise.
4. **Given** the app cannot tell whether the sender is saved, **When** a message arrives, **Then**
   the sender counts as unknown and the message goes through the filter.

---

### User Story 5 - The same rule on iPhone (Priority: P3)

On Nimal's iPhone the Shortcuts automation passes each received message to Suraksha-Pay. When the
automation passes the sender and the sender is in his contacts, the app drops the message at once.
Messages from unknown senders go on to the check as the iPhone spec describes.

**Why this priority**: The iPhone path is newer and depends on what the automation passes; Android
is the main demo channel.

**Independent Test**: On an iPhone with the automation set up, send one message from a saved
contact and one from an unsaved number; only the second may be checked.

**Acceptance Scenarios**:

1. **Given** the automation passes a sender who is in the contacts, **When** the message reaches
   the app, **Then** it is dropped before any check and nothing of it is kept.
2. **Given** the automation passes a sender who is not in the contacts, **When** the message
   reaches the app, **Then** it is checked as in the iPhone spec.
3. **Given** the automation passes no sender, **When** the message reaches the app, **Then** the
   sender counts as unknown.
4. **Given** the iPhone SMS filter (a stretch item of the iPhone spec) is on, **When** an SMS
   arrives, **Then** nothing changes there: iOS already gives that filter only messages from
   senders who are not in the contacts.

---

### Edge Cases

- **A scam sent from a contact's hijacked account** ("Machan, send me the 6-digit code" on
  WhatsApp from a friend's real number): the app skips it and raises no alert. This is a known and
  accepted limit of this feature. The user can still paste or share the message into the app to
  check it, and the app's help text says so.
- **A contact with no phone number** (email only) or a number saved only on a SIM or another
  account that the phone does not list: the sender counts as unknown.
- **A contact saved after a message arrived**: only later messages are skipped; a scam already
  found stays listed.
- **A contact deleted later**: later messages from that number are checked again.
- **A scammer's display name that copies a contact's name** in WhatsApp or Viber: the app must not
  treat a name the sender chose as proof of a saved contact; when it cannot tell, the sender counts
  as unknown.
- **A waiting message** (spec 003, check failed and kept for a retry) whose sender is saved as a
  contact before the retry: it is dropped without a check and its notice is removed.
- **Pause warnings is on, or Notification access is off**: nothing is read, as in spec 003; the
  contact check does not run either.
- **Pasted or shared messages**: never affected. A user who pastes a message from a contact gets a
  full check.
- **Telegram bot**: not affected.

## Requirements *(mandatory)*

### Functional Requirements

**The contact check**

- **FR-001**: For every message the app receives automatically, the app MUST first decide on the
  phone whether the sender is a saved contact, before the on-device filter of spec 003 runs.
- **FR-002**: A message from a saved contact MUST be dropped at once: the on-device filter MUST
  NOT run on it, it MUST NOT be masked, sent, checked or alerted, and the app MUST NOT keep its
  text or its sender anywhere, in memory or in storage, after the decision.
- **FR-003**: A message whose sender is not a saved contact, has no sender, or cannot be judged
  MUST continue through spec 003 unchanged (filter, masking, check, alert, retry).
- **FR-004**: Phone numbers MUST be compared in a way that ignores formatting, so the local form,
  the international form and forms with spaces or dashes match the same contact.
- **FR-005**: For WhatsApp and Viber the app MUST decide from what the notification gives about
  the sender, and MUST treat the sender as unknown whenever that is not enough to be sure. In a
  group chat the person who sent the message is judged, not the group.
- **FR-006**: On iPhone, when the automation passes a sender, the app MUST apply FR-001 to FR-004
  before any check. When no sender is passed, the sender counts as unknown.

**Contacts and privacy**

- **FR-007**: The app MUST only ask the phone whether a given sender is saved. It MUST NOT copy,
  store, upload or log the contact list, any contact's name or any contact's number.
- **FR-008**: The app MUST show an explanation in the app's language before asking for the
  permission to look up contacts, covering what is looked up, that nothing is copied or sent, and
  that messages from contacts will not be checked.
- **FR-009**: When the lookup is refused or later removed, the app MUST NOT check any message
  automatically, on Android or iPhone: no message is filtered, masked, sent, stored or alerted.
  Home and Settings MUST say plainly that automatic alerts are off and why, and offer a way to
  allow the lookup. The app MUST NOT present this state as protection being on. Pasted and shared
  messages are still checked.
- **FR-010**: Settings MUST show whether messages from saved contacts are being skipped.

**What the user is told**

- **FR-011**: The app MUST NOT call a skipped message "safe" or "checked", on any screen, alert or
  counter.
- **FR-012**: The app's setup and help text MUST state the known limit: a scam sent from a saved
  contact's account is not alerted automatically, and the user can paste or share any message to
  check it.
- **FR-013**: The developer decision log of spec 003 MAY record that a message was skipped because
  its sender is a contact, with the app and the time only, never the text or the sender.
- **FR-014**: Messages skipped because of a contact MUST NOT be added to the "stayed on your
  phone" counter of spec 003 as if the filter had judged them; if they are counted at all, they
  are counted separately and labelled as "from your contacts, not looked at".

**Unchanged behaviour**

- **FR-015**: Pasted and shared messages, the Telegram bot and the server's check MUST behave
  exactly as before.
- **FR-016**: For messages from unknown senders, every requirement and success measure of spec 003
  MUST still hold, including the alert time.

### Key Entities

- **Sender**: what a notification or automation gives about who sent a message: a phone number, a
  network sender name, a display name, or nothing.
- **Contact decision**: "saved contact" or "unknown sender" for one message, made on the phone
  before anything else. It is not stored with the message; a "saved contact" decision ends the
  message's life.
- **Contact lookup permission**: whether the user allowed the app to ask the phone if a number is
  saved; shown in Settings.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Of 20 messages sent from saved contacts, each matching the on-device filter, the
  server receives none, no alert is shown and nothing is listed in the app.
- **SC-002**: For the spec 003 demo scam messages sent from unsaved numbers and network sender
  names, an alert still appears within 10 seconds in at least 19 of 20 attempts.
- **SC-003**: A saved contact is recognised in at least 19 of 20 messages across the number
  formats used in Sri Lanka (0771234567, +94771234567, 077 123 4567, 94771234567).
- **SC-004**: In automated tests, after a contact's message is dropped the app holds none of its
  text or its sender, and no screen, alert or counter calls a skipped message "safe" or "checked".
- **SC-005**: Nothing from the contact list ever leaves the phone: in automated tests no request
  to the server contains a contact's name or number that did not come from the checked message
  itself.
- **SC-006**: On a fresh install, the explanation is shown before the permission prompt in all
  three languages, and at least 4 of 5 test users can say afterwards that messages from their
  contacts are not checked.
- **SC-007**: With the contact lookup refused, of 20 messages sent to the phone (scam and
  ordinary), the server receives none and no alert is shown, and Home says that automatic alerts
  are off.
- **SC-008**: On a phone with WhatsApp, of 10 messages from saved contacts and 10 from unsaved
  numbers, no contact's message is checked and no unsaved sender's message is skipped.

## Assumptions

- **iPhone deferred (owner decision 2026-12-05)**: User Story 5 (T032–T034) is not built yet. Until
  it is, the iPhone "Check message" action (spec 003) does not skip saved contacts; it still runs
  the on-device filter first and sends only flagged, masked messages. Constitution v1.5.0 records
  this as a bounded exception to principle V, and the iPhone setup page says that saved contacts
  are looked at too for now.
- The contact check is always on once the lookup is allowed; there is no switch to turn it off
  and no per-contact list. A user who wants a contact's message checked pastes or shares it.
- "Saved contact" means a number in the phone's own contact list at the moment the message
  arrives. Chat history ("someone I have messaged before") does not count.
- Losing automatic alerts for scams sent from a contact's hijacked account is accepted. The eval
  sample of that kind ("Machan, ... 6-digit code") stays in the test set for the server check and
  the paste path.
- The constitution needs a small amendment before this is built: principle V lists what the app
  reads only after an in-app disclosure, and the platform-policy constraint names the permissions
  the app requests. The contact lookup and its disclosure must be added to both.
- Sinhala and Tamil text for the explanation, Settings and help is written or reviewed by a native
  speaker, as for all user-facing text.
- What WhatsApp and Viber notifications reveal about the sender (saved name, number, or a name the
  sender chose) is not yet confirmed. A short device test settles User Story 4 before planning; if
  the notifications cannot separate saved contacts from unknown senders reliably, those apps treat
  every sender as unknown.
- Whether the iPhone automation passes the sender in a usable form is not yet confirmed; if it
  does not, User Story 5 is dropped and only the iPhone SMS filter applies the rule.
- The server API is unchanged.
