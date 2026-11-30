# Research: Skip messages from saved contacts

Decisions made while planning spec 005 (2026-11-30). Spec 003's decisions still hold; this spec
adds one step in front of its pipeline.

Two decisions (R3 and R8) rest on what real notifications contain. That has not been checked on a
device yet, so each has a spike that must run before the code that depends on it.

## R1. Where the contact check runs (FR-001, FR-002)

- **Decision**: in Kotlin, inside `SurakshaNotificationListenerService.onNotificationPosted`,
  after the existing skips (own package, unwatched apps, summaries, status notifications) and
  before `IncomingMessageTaskService.start`. A message from a saved contact never starts the
  JavaScript task, so its text and sender never reach JavaScript, the filter, storage or the
  network. The decision itself lives in one new file, `ContactCheck.kt`.
- **Rationale**: FR-002 says nothing of the message may be kept "in memory or in storage". The
  earliest point is the listener. It also saves starting a background task for every chat message
  from family and friends.
- **Alternatives**: checking in JavaScript at the top of `handleIncoming` (rejected: the text has
  already crossed into JavaScript and a task has started); a list of contact numbers copied into
  the app's storage and matched in JavaScript (rejected by FR-007: the contact list must not be
  copied).

## R2. How a number is looked up (FR-004, FR-007)

- **Decision**: Android's own phone lookup (`ContactsContract.PhoneLookup.CONTENT_FILTER_URI` with
  the sender's number, asking only for the `_ID` column). The app asks "is this number saved" and
  gets back a row or nothing; it reads no names, no other numbers and no list. Android's lookup
  already matches local and international forms of one number.
- **Checked on the emulator (2026-11-30, Android 16)**: with a contact saved as `0771234567`,
  Android's lookup found `0771234567` and `077 123 4567` but not `+94771234567` or
  `94771234567` (the emulator has no Sri Lankan SIM, so Android does not know the country). The
  app therefore does not rely on Android for this: `ContactCheck.normalise` turns every Sri Lankan
  form into `+94` and nine digits, and the lookup is tried with that form and with the local
  `0…` form (SC-003, covered by unit tests).
- **Alternatives**: reading all contacts once and caching normalised numbers (rejected: FR-007,
  and it goes stale when contacts change).

## R3. Telling a saved contact from an unknown sender (FR-003, FR-005) — needs spike S1

The listener does not always get a phone number. Messaging apps show the contact's saved name
when the sender is saved, and the number (or a sender name set by the network, such as "BOC")
when it is not. So "look the number up" only works for senders that are already unknown.

- **Decision**: decide in this order and stop at the first answer.
  1. **A contact link on the notification.** Chat notifications can carry the sender as a
     `Person` with a link (`content://com.android.contacts/...` or `tel:`), on the message
     (`sender_person`) or on the notification (`EXTRA_PEOPLE_LIST`). A contacts link that
     resolves means **saved contact**. A `tel:` link is looked up as in R2.
  2. **The sender looks like a phone number** (digits, spaces, dashes, a leading `+`, at least 7
     digits): look it up as in R2. Found means **saved contact**, otherwise **unknown**.
  3. **The sender is a name** (anything else): **unknown**, unless the app it came from is on
     the name-rule list (below). For an app on that list, the sender is a **saved contact** when
     at least one contact has that exact display name. Names starting with `~` (WhatsApp's mark
     for a name the sender chose) are always **unknown**, for every app.
  4. **No sender**: **unknown**.
- **The name-rule list** (`ContactCheck.NAME_RULE_APPS`) is empty by default. The spec's edge
  case says a name the sender chose must never count as proof of a saved contact, so an app is
  added only when spike S1 shows that the app never shows a sender-chosen name for an unsaved
  sender (for example, it shows the number). SMS apps can never be on the list: an SMS sender
  name such as "BOC" or "Amma" is chosen by the sender.
- **What S1 decides, per app**:
  - the app carries a contact link for saved senders → step 1 is enough; not on the list;
  - no link, but unsaved senders always show as a number (or `~name`) → on the list;
  - no link, and unsaved senders can show a name they chose → the app cannot tell contacts
    apart. Every sender from it counts as unknown, so its contacts' messages are checked like
    anyone else's. If this is the result for SMS, User Story 1 does not hold for SMS and the owner
    decides before any code: accept that, or accept the name rule for SMS as a second known limit
    written into the spec and the help text.
- **S1 result so far (emulator, 2026-11-30, Android 16, Google Messages only)**:

  | App | Sender | Title shown | People list on the notification | Decision |
  | --- | --- | --- | --- | --- |
  | Google Messages | saved (`0771234567`, "Amma") | the contact's name | one person, with a contact link that resolves | saved contact, by step 1 |
  | Google Messages | not saved (`0779876543`) | the number | none | unknown, by step 2 |

  Read with `adb shell dumpsys notification --noredact`, so no logging code was needed. The link
  was confirmed by behaviour: with the name-rule list empty, a message shown as "Amma" can only be
  judged a saved contact through its link, and it was. So Google Messages needs no name rule.
  **Still to test on a real phone**: Samsung Messages, WhatsApp (chat and group) and Viber. Until
  then they are not on the name-rule list, so a sender they show as a name counts as unknown.
- **Spike S1** (half a day, real phone preferred): log, for one saved and one unsaved sender, the
  title, `sender_person` name and link, and `EXTRA_PEOPLE_LIST` of notifications from Google
  Messages, Samsung Messages, WhatsApp (chat and group) and Viber. Done on a throwaway branch
  `spike/contact-notification-extras` that is never merged: a temporary `Log.d` in
  `extractMessage` of `SurakshaNotificationListenerService.kt`, debug build only, test messages
  only, read with `adb logcat`; nothing is stored. Only the results table comes back to this
  branch.
- **Alternatives**: reading the SMS inbox to get the real number (rejected: SMS permissions are
  ruled out by the constitution and Google Play policy); treating every name as unknown (rejected
  unless S1 shows step 1 works everywhere: without it, every message from a saved contact would be
  checked, which defeats the feature).

## R4. The permission and its disclosure (FR-008, FR-010)

- **Decision**: `android.permission.READ_CONTACTS`, declared in the module's manifest and asked
  for at run time with React Native's `PermissionsAndroid` (already used for the notification
  permission). A new setup screen, after the Notification access screen, explains the lookup
  before the system prompt. A new module function `isContactLookupAllowed()` reports the state;
  Home and Settings read it each time the app comes to the foreground, as they already do for
  `areAlertsAllowed()`. "Allow" from Settings re-asks, or opens the app's system settings page
  when Android no longer shows the prompt.
- **Google Play**: Contacts is a sensitive permission. It needs the in-app disclosure above, an
  entry in the Data safety form ("contacts: not collected, not shared; used on the device only")
  and a line in the privacy policy.
- **Alternatives**: the system contact picker (rejected: it picks one contact by hand, it cannot
  answer "is this sender saved" in the background).

## R5. No permission means no automatic checks (FR-009)

- **Decision**: the listener asks `ContactCheck.allowed(context)` first. When the permission is
  missing, it drops every message exactly as it drops unwatched apps: no task, nothing kept. Home
  shows a banner and Settings a row, both from new app strings, saying automatic alerts are off
  until the lookup is allowed. The banner replaces the "protection is on" wording while it shows.
- **Waiting messages** (spec 003): `retryWaiting` does nothing while the lookup is not allowed;
  the messages expire after 24 hours as before.
- **Rationale**: clarified on 2026-11-30 (option B). It is also the only choice that keeps "a
  contact's message is never looked at" true without the permission.

## R6. A waiting message whose sender becomes a contact (edge case)

- **Decision**: a new module function `isSavedContact(packageName, sender)` runs the same
  decision as R3 steps 2 to 4 for a stored sender. It takes the app's package name (a waiting
  message already stores it as `app`) so that the name-rule list applies to it as well.
  `retryWaiting` calls it through a new `Deps.contacts` entry before each retry; a saved sender's
  message is removed and its "could not check" notice cancelled.
- **Rationale**: the waiting list is the only place a message outlives the listener.

## R7. Counting and the decision log (FR-013, FR-014)

- **Decision**: Kotlin keeps one number in the module's private preferences: how many messages
  were skipped because of a contact since the last reset. No text, sender, app or time. The
  Developer screen shows it ("from your contacts, not looked at: N"); Home's "stayed on your
  phone" counter is not changed. "Delete my data" resets it through a new module function
  `resetContactSkips()`.
- **Rationale**: starting the JavaScript task only to write a log line would undo the saving of
  R1. FR-013 allows the log but does not require it.

## R8. iPhone (FR-006) — needs spike S2, built after the iPhone branch merges

- **Decision**: not built on this branch. `feat/003-auto-alerts` has no iPhone code; the "Check
  message" Shortcuts action lives on `feat/ios-app`. Once both are merged, the action asks the
  Contacts framework whether the sender is saved (`CNContactStore` with a phone-number match)
  before any check, and applies R5 when access is missing. `NSContactsUsageDescription` carries
  the same explanation as the Android screen.
- **Spike S2**: confirm on a device that the "When I get a message" automation passes the sender
  to the action in a form that can be looked up. If it does not, User Story 5 is dropped and only
  the iPhone SMS filter (which iOS limits to unknown senders by itself) applies the rule.
- **Note**: since iOS 18 a user can share only some contacts with an app. Contacts that are not
  shared look unknown, so their messages are checked. The disclosure must say so.

## R9. Constitution amendment (gate)

- **Decision**: a separate pull request amends `.specify/memory/constitution.md` before any code
  of this spec merges (CODEOWNERS path, owner review). Changes: principle V gains "the app looks
  up whether a sender is a saved contact only after an in-app disclosure; it never copies, stores
  or sends contacts; a message from a saved contact is not read further"; the Platform policy
  constraint gains "the app requests the Contacts permission for that lookup only". MINOR version
  bump from whatever version `main` has then (1.1.0 here, 1.2.0 on `feat/ios-app`).
- **AGENTS.md**: the safety summary gains the same rule.

## R10. Testing

- **Kotlin** (new, JVM unit tests in the module): `ContactCheck`'s pure part — "looks like a
  phone number", normalisation, the `~` rule, the name-rule list, the order of R3 — with a fake
  lookup. The module has no unit tests today; `testImplementation 'junit:junit:4.13.2'` is added
  to its `build.gradle` and the tests run with
  `./gradlew :notification-listener:testDebugUnitTest` from `mobile/android`.
- **Nothing kept (SC-004)**: the listener's choice is moved into one pure function,
  `MessageGate.handle`, which gets the decision and two callbacks ("start the task" and "count a
  skip"). Its tests prove that for a saved contact and for a missing permission the start
  callback is never called, so the text and sender go nowhere, and that a skip is counted with no
  arguments.
- **Nothing from the contacts leaves (SC-005, FR-007)**: the contacts provider is reached only
  through a small interface, `ContactLookup`, whose three functions return a yes or no and
  nothing else. A test fixes the columns the real lookup asks for to the id column alone, and a
  test fixes that `ContactCheck` and the module functions hand back only a decision, a yes or no,
  or a count. So no name or number from the contact list can reach JavaScript, storage or a
  request.
- **App** (`pnpm test`, Node): `alerts/process.test.ts` gains: a waiting message whose sender is
  now a contact is dropped, its notice cancelled and the check never called; nothing is retried
  while the lookup is not allowed; a check request carries only the masked text, origin, sender
  and hits of its own message; no string produced contains "safe". `strings.test.ts` covers the
  new keys in all three languages.
- **Emulator and phone**: quickstart.md (SC-001, SC-002, SC-003, SC-007 on the emulator; SC-008
  needs a phone with WhatsApp).
