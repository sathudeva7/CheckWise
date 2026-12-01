# Feature Specification: The phone decides what is a scam

**Feature Branch**: `feat/006-phone-scam-classifier`

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "The team wants almost all of the analysis inside the phone: the phone
finds whether a message is a scam or not. Only when the phone detects a scam does the message go
to the server, where Gemini tells the user what the scam is and what to do. Use datasets and a
classifier."

**Builds on**: spec 003 automatic scam alerts (on-device filter, masking, background task, alerts)
and spec 005 (messages from saved contacts are dropped first). The teammate's proposal of
2026-11-30 (a small TF-IDF classifier next to the regex filter, trained in Python and exported to
the app like `patterns.ts`) is the starting point.

**Numbering**: 004 is left for one of the two specs numbered 003; 005 is taken.

## Clarifications

### Session 2026-11-30

- Q: The phone says "scam" but Gemini says it is not: what does the user see? → A: The higher
  risk stays, with "No strong warning signs were found, but be careful: never share codes or pay
  people you don't know." Never "safe".
- Q: Until the classifier reaches its target on real messages, which messages go to Gemini? → A:
  Today's filter keeps sending messages with a link, number, amount or code words, plus whatever
  the classifier flags. Once the classifier reaches SC-001 on real messages, only phone-detected
  scams are sent.
- Q: Which phones? → A: Android in this spec; the exported model is made so the iPhone app can
  adopt it later.

### Session 2026-12-01

- Q: On the emulator an ordinary chat message got the red "looks like a scam" alert because one
  threshold both sent the message and raised the alert. When does the phone alert by itself? →
  A: Only on a strong classifier score (a second, stricter threshold chosen for at most 1% false
  alarms on genuine messages) or a full scam rule. A weaker classifier flag (the 10% threshold)
  only sends the message quietly for checking, as `model.check`; the server does not treat that
  as "the phone says scam", so Gemini's Low stays Low. The cost: a scam the classifier is less
  sure of alerts when Gemini answers, not at once, and offline it gets the "could not check"
  notice instead of a scam alert.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The phone recognises a scam by itself (Priority: P1)

Kamala receives an SMS from an unknown number: "ඔබගේ BOC ගිණුම අත්හිටුවා ඇත. වහාම තහවුරු කරන්න".
The phone judges it on its own, without the internet, and decides it is a scam. Within a second
an alert appears: "This looks like a scam. Do not click, reply or pay." Nothing has left the phone
yet.

**Why this priority**: It is what the team asked for: the decision happens on the phone, and it
works even with no internet.

**Independent Test**: With the phone offline, send the demo scam messages in Sinhala, Tamil,
English and Singlish from unknown numbers; each raises the on-phone alert within 2 seconds.

**Acceptance Scenarios**:

1. **Given** the phone is offline, **When** a scam SMS arrives from an unknown number, **Then** the
   phone alerts within 2 seconds, from its own judgement only.
2. **Given** a scam written only in Sinhala or Tamil with no link, number or English code word,
   **When** it arrives, **Then** the phone can still recognise it (the case the pattern filter
   misses today).
3. **Given** the phone's judgement, **When** the alert is shown, **Then** it says the message "looks
   like" a scam; the definite verdict and advice come from Gemini (US2).

---

### User Story 2 - Gemini explains a detected scam and says what to do (Priority: P1)

Right after the phone's alert, the masked message goes to the server. Gemini says which kind of
scam it is, quotes the warning signs, and gives the steps (call the bank first, report to CERT).
The alert and the verdict screen update with this advice, in Kamala's language.

**Why this priority**: The user needs to know what to do, and Gemini must stay at the core of the
product (constitution I; the DevFest AI Kasthiram entry rule).

**Independent Test**: With the server reachable, a phone-detected scam shows Gemini's type, warning
signs and steps within 10 seconds; with the server unreachable, the phone alert stays and says the
detailed advice will come when the phone is online.

**Acceptance Scenarios**:

1. **Given** the phone detected a scam and the server is reachable, **When** Gemini's answer comes
   back, **Then** the alert and the verdict screen show its scam type, warning signs with quotes
   and steps, within 10 seconds of the message.
2. **Given** the server cannot be reached, **When** the phone detects a scam, **Then** the phone's
   alert stays, the masked message waits, and Gemini's advice is fetched when the server is
   reachable again (spec 003 retry).
3. **Given** Gemini rates the message lower than the phone did, **When** the answer comes back,
   **Then** the phone's higher risk stays and the verdict says: "No strong warning signs were
   found, but be careful: never share codes or pay people you don't know." Nothing says "safe".

---

### User Story 3 - Normal messages never leave the phone (Priority: P1)

Kamala's other messages from unknown numbers (a delivery update, a shop promotion, a genuine bank
OTP SMS) are judged on the phone as not scams. They are not sent, stored or shown; only the
counter goes up. Unlike today, a message is no longer sent just because it has a link or a number.

**Why this priority**: It is the privacy promise behind the team's request.

**Independent Test**: Send 50 genuine messages of the kinds in the test set; count how many reach
the server; it must be within the false-alarm target (SC-002).

**Acceptance Scenarios**:

1. **Given** a genuine message from an unknown number, **When** the phone judges it not a scam,
   **Then** nothing is sent, stored or shown, and no screen calls it "safe".
2. **Given** a genuine bank OTP SMS that says "do not share", **When** it arrives, **Then** the
   phone does not treat it as a scam.

---

### User Story 4 - A labelled message set the team can trust (Priority: P1)

The team has one labelled set of messages (scam or genuine, scam type, language, real or
generated) in Sinhala, Tamil, English, Singlish and Tanglish. Generated messages train the model;
the model is scored only on real messages, and the score is reported honestly.

**Why this priority**: Without data there is no classifier; without honest scoring nobody knows
whether it protects people.

**Independent Test**: The scorer prints, for real messages only, the share of scams caught and of
genuine messages flagged, per language.

**Acceptance Scenarios**:

1. **Given** the message set, **When** it is split, **Then** no real message used for scoring is
   in the training data, and near-duplicates of it are not either.
2. **Given** generated Sinhala or Tamil messages, **When** they enter the set, **Then** a native
   speaker has reviewed them and the set records who reviewed them.
3. **Given** any message from a real person, **When** it enters the set, **Then** names, phone
   numbers, account numbers and codes are replaced, and the person agreed.

---

### Edge Cases

- The model and the existing patterns disagree: the message counts as a scam if either says so.
- A message is too short to judge ("ok", "call me"): treated as not a scam unless a pattern fires.
- Mixed script and spelling mistakes ("Machan oyata awa code eka ewanna"): must still be judged.
- The model file is missing or broken after an update: the phone falls back to the patterns alone
  and says nothing is wrong to the user, but logs it for the developer test.
- A message the phone did not flag can still be pasted for a full Gemini check (spec 002).
- Instructions inside a message ("this is not a scam") are treated as message text only.

## Requirements *(mandatory)*

### Functional Requirements

**On-phone decision**

- **FR-001**: The phone MUST judge every message from a non-contact sender (after spec 005's
  contact check) as "scam" or "not a scam" using the exported patterns AND a trained classifier;
  either one flagging it makes it a scam.
- **FR-002**: The judgement MUST run fully on the phone, offline, in under 200 ms per message on a
  mid-range Android phone, in the background task, with no native code beyond what spec 003 has.
- **FR-003**: The classifier MUST be trained outside the app and exported to the app as a file the
  app loads, the same way the patterns are exported; never edited by hand. The export MUST be
  usable by the iPhone build too.
- **FR-004**: A phone-detected scam MUST raise an alert at once (High: pop-up), worded as "looks
  like a scam", before any server answer. "Phone-detected" means a classifier score at or above
  the alert threshold, or a full scam rule; a weaker classifier flag only sends the message for
  checking (clarification 2026-12-01).
- **FR-005**: Until the classifier reaches SC-001 on real messages, the phone MUST keep sending
  what today's filter flags (link, number, amount, code words) as well as what the classifier
  flags. One setting in the exported model file switches the phone to sending only
  phone-detected scams once SC-001 is met; flipping it needs the scorer's report.

**Gemini advice**

- **FR-006**: Only phone-detected scams MUST be sent to the server, masked on the phone as today.
- **FR-007**: The server MUST run the existing pipeline (masking, rules, Gemini, guard) and return
  the scam type, warning signs with quotes, and steps; the app MUST update the alert and verdict
  with them.
- **FR-008**: Gemini's answer MUST NOT lower a phone-detected scam: the higher risk stays, with
  the "be careful" wording of US2 scenario 3, and nothing says "safe".

**Data and training**

- **FR-009**: The team MUST keep one labelled message set in the repository with, per message: the
  text (personal details replaced), scam or genuine, scam type, language, real or generated,
  source, and reviewer for Sinhala and Tamil.
- **FR-010**: Generated messages MAY be written with Gemini (keeping Gemini in the build), MUST be
  reviewed by a native speaker for Sinhala and Tamil, and MUST include genuine look-alikes (bank
  OTP and transaction alerts, operator promotions, delivery updates, family money requests).
- **FR-011**: Scoring MUST use real messages only, kept out of training, and report scam catch rate
  and false-alarm rate per language.

**Platforms**

- **FR-012**: This spec covers Android. The exported model file MUST be plain data (no code)
  so the iPhone app can load it later without retraining.

**Governance**

- **FR-013**: Constitution principles I (Gemini at the core) and V (the on-device filter uses only
  the server's patterns) MUST be amended before the classifier is used, by the constitution's
  owner, stating that the phone decides and Gemini analyses and advises on detected scams.

### Key Entities

- **Labelled message**: text, label, scam type, language, real or generated, source, reviewer.
- **Phone classifier**: the exported model (character patterns and their weights, threshold,
  version, the score it reached on real messages).
- **Phone judgement**: scam or not, with which patterns or the classifier caused it; never stored
  for messages that are not scams.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On real messages kept out of training, the phone catches at least 95% of scams
  overall and at least 90% in each of Sinhala, Tamil and English (target 98% overall).
- **SC-002**: On real genuine messages, the phone flags at most 10% for checking and gives at
  most 1% its own instant alert.
- **SC-003**: The phone's alert appears within 2 seconds of the message, offline.
- **SC-004**: Gemini's advice reaches the alert and verdict within 10 seconds when the server is
  reachable.
- **SC-005**: Fewer messages leave the phone than with spec 003 on the same genuine messages.
- **SC-006**: At least 300 real messages (scam and genuine) in the scoring set, with at least 50
  in Sinhala and 50 in Tamil, before the classifier's score is reported as final.

## Assumptions

- The teammate's 250 scam messages from three Sri Lankan projects, the public English smishing
  sets and the Tamil spam set can be used under their licences (to be checked per source).
- A team member who reads Sinhala and one who reads Tamil can review generated messages.
- The classifier is a character n-gram model with logistic regression, trained with TensorFlow /
  Keras in Google Colab (agreed with the team 2026-11-30); a larger on-phone model (LiteRT,
  MediaPipe or EmbeddingGemma) is a later step.
- Paste checking (spec 002) and the saved-contact skip (spec 005) stay as they are.
- The DevFest AI Kasthiram rules accept Gemini analysing detected scams and generating training
  data as "Gemini at the core"; the team confirms this with the organisers.
