# Suraksha-Pay — Project Document

AI-powered bank & WhatsApp scam responder for Sri Lanka

Nov 26, 2026 · @Sabiq · revised Nov 27, 2026: mobile app with automatic alerts · revised Dec 6, 2026: the app is the only channel (no Telegram or WhatsApp bot) · revised Dec 7, 2026: brought in line with the code as built

## Executive summary

Suraksha-Pay is a mobile app that warns a Sri Lankan citizen, in Sinhala, Tamil or English and within seconds, when an SMS or WhatsApp message they just received is a scam, and tells them exactly what to do next. They don't have to forward anything. On Android the app reads each new notification from the SMS, WhatsApp and Viber apps the user turned on, and skips messages from saved contacts. A filter on the phone sets aside ordinary messages, and those never leave the device. Suspicious ones are masked on the phone, then checked by Gemini. If a message is a scam, the app shows its own alert ("⚠️ This looks like a scam. Don't click the link.") before the person acts on it.

The backend pulls out the links, phone numbers, account numbers and amounts, then classifies the scam type and returns a risk level (Low / Medium / High / Critical) with step-by-step guidance. On iPhone, where no app can read messages, a Shortcuts automation runs the same check for each SMS and iMessage. On either phone people can also paste or share a message into the app. The app is the only channel: there is no chat bot to forward messages to.

If the person has already opened the link, shared a code or sent money, the verdict becomes Critical. The app tells them to call their bank's 24-hour line first, then walks them through the next steps for that scam. An AI helper then fills in a complaint with them: it asks only for what is missing, the person confirms every value and approves the final text, and can follow the complaint's status in the app. They can also name one family member to be emailed when a scam is found.

Every approved complaint becomes a ticket in the Authority Desk, a demo portal that plays the authorities' role for the competition. An admin reads the statement and an AI summary, sees other tickets that share a link or number, changes the status and adds notes. In a pilot, staff at a bank's fraud desk, CERT or the police would take that seat and could spot a campaign early, such as one phishing domain hitting 200 people in a day.

**Why it wins:** it warns people before they click, without them having to suspect anything first, in their own language. Ordinary messages never leave the phone. The scam data that is scattered today becomes intelligence that authorities can act on.

## Fit with DevFest AI Kasthiram

Suraksha-Pay is built for [DevFest AI Kasthiram](https://hack.devfest.lk/), the DevFest Sri Lanka 2026 hackathon. Its one hard rule is a working prototype with at least one Google AI product at its core, so Gemini does the core work here: classifying each message, explaining its warning signs, and helping to fill in and draft the complaint.

| Requirement (hack.devfest.lk) | How Suraksha-Pay meets it |
| --- | --- |
| At least one Google AI product at the core (Gemini API, AI Studio, Vertex AI, Gemma, ADK) | Gemini API classifies every message that needs a check and explains its warning signs. In a complaint it proposes field values, drafts the statement and writes the admin's summary |
| Team of 2 to 4, locked Dec 5, 2026 | Four roles, set out in the implementation roadmap |
| Submission template, demo video and code by Dec 10, 2026, 11:59 PM | Demo video of the three scenarios (a scam SMS and a WhatsApp message arriving on a real Android phone, plus a Tamil message shared into the app on an iPhone) and the Authority Desk; public repo; template filled from this document |
| List every AI tool used and how it helped | Gemini API and Google AI Studio, plus any coding assistant the team uses (including Claude, used to research this document) |
| No Google Cloud hosting needed; a demo video is enough | Prototype on the Google AI Studio free tier; backend runs locally or on Cloud Run; the Android app is installed from an APK |
| 8 to 10 finalists, announced 21 Dec, present on Jan 3, 2027 at Monarch Imperial | The four-minute demo script below |

Open question: the four tracks went live on 21 Nov but were not on the public page when checked. Pick the track closest to fintech safety or social good once confirmed in the participant dashboard.

## Problem statement

Online scam complaints to Sri Lanka Police doubled in one year, from 1,528 in 2024 to 3,100 in 2025. Sri Lanka CERT logged more than 12,650 social-media and cyber complaints in 2025. Yet victims still have no single, instant and multilingual place to ask "is this a scam, and what do I do now?"

| Indicator | Figure | Period | Source |
| --- | --- | --- | --- |
| Online scam complaints to Police | 3,100 (up from 1,528) | 2025 vs 2024 | [Daily Mirror, 13 Jan 2026](https://www.dailymirror.lk/news/Online-scams-doubles-in-a-year-police-increase-crackdowns/239-330185) |
| Scam suspects arrested | 314 (442 in 2024) | 2025 | same |
| Foreign nationals arrested for online scams | 146 | 2025 | same |
| Sri Lanka CERT cyber / social-media complaints | 12,650+ | 2025 | [Ada Derana, 1 Jan 2026](https://adaderana.lk/news.php?nid=116652) |
| CERT social-media complaints, of which financial fraud | 6,512, of which 1,198 | Jan–Jul 2025 | [Newsfirst, 22 Sep 2025](https://www.newsfirst.lk/2025/09/22/over-6-500-cybercrime-complaints-reported-in-first-seven-months-of-the-year) |

**Scam patterns active in Sri Lanka (2025–2026)**

- **WhatsApp account takeover.** A fake Zoom or meeting link asks for a "code". The code is WhatsApp's own OTP, and the hijacked account then asks the victim's contacts for money ([CID via Ada Derana, Nov 2025](https://www.adaderana.lk/news.php?nid=114269)).
- **Authority impersonation.** Fake CID, Police or Central Bank officers on WhatsApp and Telegram, with forged IDs, demand OTPs, CVVs or PINs, transfers to "safe" accounts, or USDT purchases ([Police via Daily Mirror, Jul 2026](https://www.dailymirror.lk/front-page/No-Police-officer-will-ever-ask-for-your-OTP-or-bank-password-Police/238-346499)).
- **Malicious APKs.** Files disguised as wedding invitations, electricity bills or lottery notices read SMS messages and intercept bank OTPs ([Police via Ada Derana, Apr 2026](https://www.adaderana.lk/news.php?nid=121710)).
- **Bank phishing links, fake jobs, romance, crypto/forex investment, lottery/prize, online-shopping and loan scams** ([Daily Mirror, Jan 2026](https://www.dailymirror.lk/news/Online-scams-doubles-in-a-year-police-increase-crackdowns/239-330185)).
- **Pyramid schemes, illegal deposit-taking and "plantation" investments**, the focus of CBSL's June 2026 "Be Scam Proof" campaign ([Daily Mirror, Jun 2026](https://www.dailymirror.lk/business-news/CBSL-launches-anti-scam-drive-as-fraud-risks-grow/273-341822)).

**The gaps Suraksha-Pay fills**

1. **Timing.** Most people only ask "is this a scam?" after they have clicked. A warning has to arrive with the message, not after the victim thinks to check.
2. **Speed.** Money moved through OTP fraud is often gone within hours. Victims lose that window looking up whom to call.
3. **Language.** Warnings come out mostly as English press releases, while many targets read Sinhala or Tamil first.
4. **Fragmented reporting.** CERT, the CID, CBSL and each bank collect separate reports. Nobody sees a campaign forming across all of them.
5. **Shame and uncertainty.** Victims under-report because they don't know whether what happened "counts".

## Objectives and success metrics

The MVP succeeds if a judge sends a real Sri Lankan scam by SMS or WhatsApp to an Android phone running the app, in any of the three languages, and a correct, actionable alert appears in under 10 seconds without the phone's owner doing anything.

| Objective | Metric | Hackathon target | Pilot target |
| --- | --- | --- | --- |
| Fast verdict | Median time from message to verdict (app: notification received → alert shown) | < 10 s for text (images and voice notes are not built) | < 8 s for text; < 15 s for image or voice |
| Nothing missed on the phone | Share of scam messages in the test set that the on-device filter passes on to the AI check | ≥ 98% | ≥ 99% |
| Private by default | Share of genuine messages in the test set that the on-device filter keeps on the phone | ≥ 70% | ≥ 85% |
| Accurate detection | Recall on scam class (test set) | ≥ 90% on 100 curated samples | ≥ 95% on 1,000+ labelled samples |
| Low false alarms | False-positive rate on genuine bank SMS | ≤ 10% | ≤ 3% |
| Multilingual | Languages fully supported end to end | Sinhala, Tamil, English (incl. Singlish / Tanglish) | Same, with human-reviewed copy |
| Actionable help | Already-paid cases shown a bank hotline + report path | 100% | 100%, with time-to-bank-call tracked |
| Intelligence | Tickets that share a link, number or account are shown together | Demo with one pair of similar tickets | Campaigns grouped automatically; weekly trend report to partners |

## Target users and personas

| Persona | Context | Main need from Suraksha-Pay |
| --- | --- | --- |
| **Kamala, 58, retired teacher, Kurunegala** | Sinhala-first, Android phone, uses WhatsApp daily, gets "bank" and "lottery" messages; would not think to check a message | An automatic warning in Sinhala, a plain yes/no answer she trusts, no setup after the first day |
| **Ravi, 34, three-wheeler driver, Jaffna** | Tamil-first, Android phone, looking for overseas jobs | A warning when a job offer or APK link arrives; pastes or shares a job offer into the app before installing anything |
| **Nethmi, 24, university student, Colombo** | English/Singlish, iPhone, online shopping and part-time "task" job offers | Quick paste-in link and number check; how to recover a hijacked WhatsApp; track her complaint |
| **Already-victim** (any of the above) | Has shared an OTP or sent money in the last few hours | Calm, ordered steps: call the bank first, then report, with a pre-written summary |
| **Officer** (bank fraud desk, CERT analyst, CID cyber unit) | Handles many complaints with incomplete details | Structured cases, evidence attached, deduplicated campaigns, referral status |

## Scope and features

The MVP builds the app end to end and adds the Authority Desk, a demo portal that plays the authorities' role for the competition. In the tables below, *Built* means it is in the code today, *Not built* means it was planned for the MVP and is not there, and *Pilot* means it is designed for but left for after the hackathon.

**Citizen mobile app (React Native; Android and iPhone)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Automatic watch (Android) | With the user's permission ("Notification access"), reads each new notification from the apps the user turned on: SMS, WhatsApp, WhatsApp Business and Viber | Built |
| Saved contacts are skipped (Android) | The app asks the phone whether the sender is a saved contact and gets only a yes or a no. A saved contact's message is not read further. Without this lookup nothing is checked automatically, and the app says so | Built |
| Automatic check (iPhone) | A Shortcuts automation runs the app's "Check message" action for each SMS and iMessage. The action runs the same filter and masking as Android. It does not skip saved contacts yet | Built |
| On-device filter | The server's own patterns and a small classifier decide on the phone whether a message needs checking (link, phone number, account number, money, OTP or "code" words, APK, urgency). Messages that need no check never leave the phone | Built |
| Mask on the phone | Masks OTPs, PINs, CVVs, passwords and full card or NIC numbers before anything is sent | Built |
| Scam alert | A strong flag on the phone shows "looks like a scam" at once, and the verdict then updates that alert. High: a heads-up notification. Medium: a quiet notification. Low: no alert | Built |
| Verdict screen | Risk, scam type, up to three warning signs with the quoted evidence, and what to do, in Sinhala, Tamil or English | Built |
| "Did you act?" questions | On a High verdict, one-tap questions that depend on the scam type: opened the link, shared a code, installed the app, sent money, used a bank card. A yes makes the verdict Critical and opens the bank-first steps | Built |
| Paste or share a message | Paste text, or send it from another app with Android's or iPhone's share sheet | Built |
| Complaint helper | Offered on a High or Critical verdict. It asks only for what is missing; Gemini proposes a value from the user's own words and the user confirms, changes or skips each one. Name, NIC and phone are asked for that complaint only, with consent. The user approves the final statement before anything is submitted. If Gemini is unavailable the app shows a plain form | Built |
| My reports | Each complaint's reference number, the departments it went to and a read-only status | Built |
| Family contact | One person the user chooses is emailed when a scam is found or the user says they acted. The email never holds the message | Built |
| Settings | Choose which apps to watch, pause watching, change the language, see how many messages stayed on the phone, "Delete my data" | Built |
| When a check cannot be made | No connection: the app says it could not check, keeps the masked message and tries again. Gemini down: the server answers from the rules alone, labelled "Basic check (AI unavailable)" | Built |
| iPhone SMS filter | iOS Message Filter extension: SMS from unknown senders that look like scams go to the Junk folder (iOS allows no custom alert) | Not built (stretch goal) |

**Checks and reporting (the backend behind the app)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Message analysis | Analyses text, extracts URLs, phone numbers, account numbers, amounts | Built |
| Risk verdict | Low / Medium / High / Critical, scam type, and up to three warning signs in plain words | Built |
| Reply language | Replies in the language the user chose in the app. Singlish and Tanglish messages are understood | Built |
| Emergency steps | Bank first, then a playbook of steps for what the user did, for the scam types that have one. It includes taking back a hijacked WhatsApp account and turning on two-step verification | Built |
| Complaint to the Authority Desk | Code picks the departments from a reviewed table. The approved complaint becomes a ticket with a reference number, and Gemini writes a short summary for the admin | Built |
| Family alert email | Sent to the user's chosen contact when a High or Critical scam is found, or when the user says they acted | Built |
| Screenshot check | A screenshot shared into the app: OCR (Sinhala, Tamil, English), then the same analysis | Not built |
| Voice note check | A voice note shared into the app: speech-to-text in si / ta / en, then analysis | Not built |
| Link and number check | Domain age, look-alike bank domains, known-bad lists, previously reported numbers | Not built (the pipeline step is a stub) |
| Filing with real authorities | The filing agent drafts the complaint to CERT, the CID, Tell IGP or CBSL for the user to approve and submit | Pilot |
| Complaint follow-up | Tracks each filing's reference number, nudges after 3–5 days, drafts the CBSL escalation if the bank has not resolved it | Pilot |
| Scam alerts broadcast | Opt-in weekly "top scams this week" in three languages | Pilot |
| Follow-up nudges | "Did you reach your bank?" check-in after 30 min in emergency cases | Pilot |

Every check, whether automatic, pasted or shared, uses one backend pipeline, one set of reply templates and one directory, so a message gets the same verdict whichever way it arrives.

**Authority Desk (web, demo portal)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Sign-in | A Firebase account, which the backend then checks against its own list of officers. For the competition demo only, anyone who creates an account becomes an admin | Built |
| Inbox | Tickets with filters for department, status, risk, scam type, district and date. It reloads every 10 seconds | Built |
| Ticket | The masked message, the approved statement, the confirmed details, the indicators, an AI summary and a timeline | Built |
| Workflow | Status New → In review → Action taken → Closed, with an outcome; notes; the admin can change the departments | Built |
| Complainant details | Name, NIC and phone are shown only on request, and every view is logged | Built |
| Similar tickets | Other tickets whose checks found the same link, domain, phone number or account | Built |
| Overview | Counts by status, department, scam type, district and day, and the most reported indicators | Built |
| Campaign clustering | Groups cases by shared indicators or template text into named campaigns | Pilot |
| Referral tracking | Bank / CERT / CID referral status and SLA timers | Pilot |
| Access per organisation | Bank officers see only their bank's cases. Today one admin role sees every ticket, and departments are labels | Pilot |
| Indicator export | CSV / STIX export of bad URLs and numbers for banks and telcos | Pilot |

**Out of scope:** recovering money, contacting scammers, investigating on the user's behalf, blocking or deleting messages, reading chat history or messages the user has already opened, reading notifications from apps the user did not turn on, and sending a message off the phone when the on-device filter found nothing to check.

## User flows

**Automatic alert (Android app)**

1. **First run.** The user picks a language. The app explains what it reads and what never leaves the phone, then asks the user to turn on Notification access, allow the saved-contact check, pick which apps to watch and exclude the app from battery optimisation, so the phone does not stop it.
2. **A message arrives.** The SMS, WhatsApp or Viber app shows its notification. Suraksha-Pay receives a copy of the notification's text and sender.
3. **Saved contact?** The app asks the phone whether the sender is a saved contact. If yes, the message is not read further.
4. **On-device filter.** Patterns on the phone look for a link, phone number, account or card number, amount, OTP or "code" words, an `.apk`, or urgency and authority words, in Sinhala, Tamil, English and Singlish. A small classifier runs beside them. A message is sent for a check only when the classifier flags it or a full scam rule matches; a link or an amount alone is not enough. Otherwise the message is dropped and only a counter goes up. Nothing is stored or sent.
5. **Mask and send.** Something found: the phone masks OTPs, PINs, CVVs, passwords and full card or NIC numbers, then sends the masked text, the source app and the hits to the backend. If the phone's own flag is strong, it shows "looks like a scam" at once.
6. **Verdict.** The backend runs the pipeline and returns a verdict in the same request. High posts an alert at once; Medium posts a quiet notification; Low posts nothing.
7. **Alert tapped.** The verdict screen shows why and what to do, and asks one-tap questions such as "Did you open the link?" or "Did you share the code?". A yes makes the verdict Critical and opens the emergency steps: call your bank first, then the steps for that scam.
8. **Report.** The complaint helper asks for what is missing and the user confirms each value. The user reads and approves the final text in the app. The complaint then appears under "My reports" with its reference number and status.

If Gemini fails or is slow, step 6 answers from the rules alone and the alert says "Basic check (AI unavailable)". If the phone has no connection, the app says it could not check, keeps the masked message and tries again later.

**Automatic check (iPhone)**

iOS lets no app read messages. The user sets up a Shortcuts automation once, and it passes each new SMS and iMessage to the app's "Check message" action. From there steps 4 to 8 are the same, with one difference: the automation does not say whether the sender is a saved contact, so those messages are looked at too, and the setup page says so.

**Manual check (iPhone and Android)**

&#91;embedded content: citizen flow · 9 steps, 1 decision\]

The user pastes or shares a message into the app. Every message gets a verdict in the language the user chose. Low and Medium end with advice, and High offers a report. Anyone who says they opened the link, shared a code or paid goes to Critical, where the bank call always comes first. When the user chooses to report, the complaint helper fills in the complaint with them and the user approves the final text.

&#91;embedded content: officer case flow · 4 states, 4 referral targets\]

An approved complaint lands in the Authority Desk inbox as New, and its AI summary follows within seconds. The ticket page lists other tickets that share a link, number or account. Campaign grouping and referral tracking are pilot features.

## System architecture and tech stack

The prototype is a React Native app, one API service and a web portal, the Authority Desk. The app filters and masks on the phone; Gemini reads and judges each message that needs checking, inside the same request. Rules, the reply templates and the contact directory stay in our own code and reviewed data files, so safety-critical advice never depends on the model alone.

![System architecture](architecture.png)

The diagram's source is `docs/architecture.svg`; edit that file and export the PNG again.

The numbers 1 to 7 in the diagram follow one message from its arrival to a ticket. The verdict goes back to the app in the same request, and the app shows its own alert. Step 4 is where Gemini does the core work the competition requires: one call that reads and classifies the masked message, with its output held to a fixed schema. Code then checks that output (the guard) before anything reaches the user.

Gemini is used three more times in a complaint: to propose field values from the user's answers, to draft the statement with placeholders only, and to write a short summary for the desk admin. It never sees a complainant's name, NIC, phone number or district. A complaint the user approves becomes a ticket in the Authority Desk, a demo portal that plays the authorities' role for the competition; nothing is sent to a real bank, CERT or the police.

The boxes marked "not built yet" in the diagram are designed for but not built: enrichment lookups, the real-world filing agent, and screenshots and voice notes.

| Layer | Hackathon choice | Why |
| --- | --- | --- |
| Core AI (the required Google AI product) | Gemini API via Google AI Studio: one Flash model, named in configuration, with `responseSchema` output and an 8-second budget | Reads Sinhala, Tamil, English and mixed-script text in one call; structured JSON output that code can check |
| When Gemini fails or is slow | The rules alone, with the reply labelled "Basic check (AI unavailable)" | A fallback is never silent and never invents a value |
| Mobile app | React Native with Expo (development build, not Expo Go), TypeScript strict; Android and iPhone, built with EAS | One TypeScript codebase for both phones |
| Reading notifications (Android) | A small local Expo module in Kotlin wrapping `NotificationListenerService`. It also asks the phone whether a sender is a saved contact, gets a yes or a no, and skips those messages | The existing React Native libraries are out of date (see below); our own module keeps the native code small and under our control |
| iPhone | Share sheet and paste in the same app, plus a "Check message" action in Swift (App Intents) that a Shortcuts automation runs for each SMS and iMessage. The action runs the same filter code as Android, in JavaScriptCore | iOS lets no app read messages, so the automation is the only automatic path. The Message Filter extension for SMS is a stretch goal and is not built |
| On-device filter | The server's own patterns (`rules.py`, `extract.py`, `redact.py`) exported at build time, plus a small classifier: character n-grams, trained with TensorFlow / Keras on our labelled set, exported as plain weights and run in TypeScript. Masking runs on the phone too | No library detects scams in Sinhala or Tamil (see below); shared patterns mean the phone and the server never disagree |
| App alerts | Local notifications posted by the app itself. The verdict comes back in the same request, so there is no push server | A local notification needs no push server for the demo |
| Backend | Python FastAPI, one service: the app API, the check pipeline, complaints, the family alert and the Authority Desk API. Redis holds the rate-limit counters (or memory, for a one-server demo) | Quick to build; the app gets its verdict in the same request |
| Complaints | Code picks the departments from a reviewed table and asks the questions. Gemini only proposes values, each with a quote the user confirms, and drafts the statement with placeholders. Name, NIC and phone are encrypted (Fernet) | The user approves the final text and the submit must carry its hash, so no number or name can be invented |
| Family alert | Plain-text email over SMTP to one person the user chose | Someone can call them; the email holds no message text, link or number |
| Database | PostgreSQL with SQLAlchemy and Alembic migrations | Relational tickets and events; jsonb for warning signs and indicators |
| Authority Desk | React, Vite and TypeScript. Firebase Authentication for sign-in; the backend checks every ID token and then its own list of officers | A demo portal for the competition: one admin role, and a demo notice on every page |
| Hosting | API on Cloud Run; Authority Desk on Netlify; the app as an APK (Android) and an EAS internal build (iPhone) | The rules do not require Google Cloud hosting |
| Not built yet | Enrichment lookups (domain age, Safe Browsing, report counts), screenshots and voice notes, and filing with real authorities | The pipeline's enrich step and the filing worker are stubs with fixed contracts |

### How the app sees messages

| Source | Android | iPhone |
| --- | --- | --- |
| SMS | Automatic: the SMS app's notification, read through Notification access | Automatic once the user sets up a Shortcuts automation that runs the app's "Check message" action for each SMS and iMessage; otherwise paste or share. Stretch, not built: a Message Filter extension that sorts scam SMS from unknown senders into Junk |
| WhatsApp, Viber | Automatic: the app's notification, read through Notification access | Paste or share into the app. No iPhone app can read WhatsApp |
| Screenshot, voice note | Not built yet: checks are text only | Same |

Reading notifications instead of the SMS inbox means the app needs no `READ_SMS` permission, which Google Play reserves for default SMS apps and a short list of exceptions. One listener covers SMS, WhatsApp and Viber.

Known limits on Android, to state openly in the demo and the submission:

- The app sees only what a notification shows. Muted chats, a chat that is already open, and images or voice notes ("📷 Photo") give no usable text. When WhatsApp groups several messages, the app reads the separate messages from the notification's `MessagingStyle` data; if a phone hides them, the text may be only "3 new messages".
- The alert comes a second or two after the message arrives. It warns before the user taps a link; it does not block the message.
- Some phone makers (Xiaomi, Oppo, Vivo, Samsung) stop background apps to save battery. First run asks to exclude the app, and the app's home screen shows a warning when Notification access has been turned off.

**React Native libraries checked (27 Nov 2026).** `react-native-android-notification-listener` reads notifications in a headless JavaScript task, but its README only lists support for React Native 0.67 and older. `@maniac-tech/react-native-expo-read-sms` reads incoming SMS, but its latest release is an alpha tested on Expo SDK 44–50, and it needs the restricted SMS permissions. Neither is a safe base, so the app uses its own small Kotlin module. Expo modules make this a supported, documented path.

### On-device filter

The filter's only job is to decide **"needs a check"** or **"no check needed"**. It never tells the user a message is safe, and it never lowers a risk. It is tuned so that scams are almost never dropped: a missed scam gets no check at all, while a genuine message that is passed on only costs one Gemini call.

What we looked for (27 Nov 2026), and what we chose:

| Option | Languages | Verdict |
| --- | --- | --- |
| Ready-made SMS spam models (TFLite demos trained on the English "SMS Spam Collection") | English only | Spam ≠ scam, no Sinhala or Tamil. Not used |
| Public Sinhala / Tamil scam datasets | Tamil spam set on IEEE DataPort (access-restricted); no public Sinhala set found | Nothing ready to use; we build our own from `eval/` |
| Gemini Nano on the phone (ML Kit Prompt API) | Multilingual | Runs only on recent flagship phones, not on most phones used in Sri Lanka. Pilot option, not MVP |
| Our own rules on the phone (chosen for MVP) | si / ta / en / Singlish via our keyword lists | Deterministic, explainable, tested, and the same patterns as the server |
| Our own small classifier (built, spec 006) | Trained on our labelled set; character n-grams handle Sinhala, Tamil and mixed script | Runs beside the rules and only adds to them. A message it flags is sent for a check even when no rule matched, and a strong flag shows a "looks like a scam" alert at once, before the verdict. It never keeps back a message the rules passed on |

### Identity and sign-in

Citizens never sign in; officers always do.

| Who | How |
| --- | --- |
| App user | No account and no sign-in screen. On first run the app calls `POST /app/devices`, which creates one `users` row (channel `app`) and one `devices` row, and returns a device token. The phone keeps the token in Android's Keystore or iOS's Keychain and sends it with every request; the server stores only its hash. One install is one user. No phone number, name or email is asked for, with one optional exception: the family alert below |
| Desk admin | Firebase Authentication on the Authority Desk. The backend checks the ID token and then its own list of officers; there is one admin role |

Why there is no citizen sign-in:

- **Protection starts at once.** Every sign-up step loses users like Kamala before the app has warned them of anything.
- **No phone-OTP login, ever.** The app teaches "never type a code you received into anything". A sign-in that asks for an SMS code would teach the opposite, and a fake Suraksha-Pay APK could copy the screen.
- **Less personal data on the server.** Nothing ties a check to a real name until the user files a report.

**Details for a complaint.** A complaint goes in the victim's own name, so the report screen asks for name, NIC and phone number at that point, for that filing only, with explicit consent. The phone keeps them so the user need not retype them. On the server they are stored encrypted with that complaint, never on the `users` row, and are never sent to Gemini. They are deleted on request, or 180 days after the ticket closes.

**Family alert (optional, added 6 Dec).** In Settings the user can add one person they trust, with the name that person knows them by and an email address. We email that person when a message is judged High or Critical, and when the user says they clicked, shared a code or paid, so that someone can call them. The email holds the scam type and the time, never the message. Only the user's own phone can add or remove the person; the details are stored encrypted and "Delete my data" removes them. For the demo the person is not asked to confirm: their first email says who added them and how to stop. A confirm step comes before any pilot.

**Reinstall or new phone.** The token is lost, and "My reports" starts empty on the new install. For the MVP this is accepted: the app shows each case's reference number prominently, and the authority's own reference number is what matters for follow-up. Restoring history through an optional Google Sign-In link is a pilot.

**Abuse of `/app/devices`.** Anyone can call it, so the MVP rate-limits checks per device token and new registrations per IP address. Pilot: Firebase App Check with Play Integrity (Android) and App Attest (iPhone), so only our real app gets a token; it also makes a fake APK useless against our backend.

**"Delete my data".**

| Where | What is deleted |
| --- | --- |
| Phone | Device token, settings, saved complaint details, the "stayed on the phone" counter |
| Server | The `users` and `devices` rows, messages, analyses and stored media |
| Cases already filed | The Authority Desk copy is anonymised: the link to the user and the complainant details are removed; the scam indicators (links, numbers) stay as intelligence. A complaint already sent to CERT, the CID or a bank cannot be withdrawn by us, and the delete screen says so before the user confirms |

**As built.** The server deletes first (`DELETE /app/me`), then the phone, so the phone never says "deleted" while the server still holds the data. The phone clears the device token, the found scams, the waiting messages, the counters and the saved complaint details, and "Start again" resets the settings. The server deletes the `devices` row, the family contact, the checked messages with their analyses, unfinished complaints, and the name, NIC, phone number and district on every complaint. If no complaint was sent, the `users` row goes too. If one was, its ticket stays with the masked message and result it shows, and the `users` row stays as the ticket's owner: it holds no name, number or token, and with the device gone no phone can reach it. There is no stored media yet.

## AI design

The classifier combines deterministic rules with LLM reasoning. Rules catch the obvious, auditable signals, such as an OTP request or a look-alike bank domain. The LLM handles context, language mixing and new scripts, and must quote the evidence for each red flag it found. Gemini never outputs "Critical": code sets it when the risk is High and the user says they acted.

**Scam taxonomy (13 classes)**

| Code | Scam type | Typical Sri Lankan hook |
| --- | --- | --- |
| OTP | OTP / account takeover | "Share the 6-digit code to join the meeting" (WhatsApp hijack) |
| IMP | Authority impersonation | Fake CID, Police or CBSL officer; "your account is linked to money laundering" |
| BNK | Bank phishing link | Look-alike bank domain; "your account will be suspended" |
| APK | Malicious app / file | Wedding invitation, CEB bill or lottery ".apk" |
| JOB | Job / task scam | Overseas job, "like YouTube videos and earn" |
| INV | Investment / crypto / pyramid | USDT, forex, plantation schemes, guaranteed returns |
| LOT | Lottery / prize / gift | "You won a car, pay customs fee" |
| LOAN | Instant-loan app | Low-doc loan, then harassment and contact scraping |
| ROM | Romance / sextortion | Foreign "friend" sends a parcel, then customs fee |
| SHOP | Online shopping / marketplace | Advance payment for goods never delivered |
| FAM | Friend-in-need | Hijacked contact asks for urgent money |
| INS | Insurance scam | Fake policy or fake agent; "your policy has matured, pay a processing fee to release it" |
| OK | Not a scam / genuine | Real bank SMS alert, genuine OTP *you* requested |

**Risk levels and what the app says**

| Level | Rule of thumb | App response |
| --- | --- | --- |
| Low | No red flags, or matches a known genuine template | "Looks safe, but never share OTP / PIN." |
| Medium | 1 soft red flag (urgency, unknown sender, a link) | Explain the flag; how to verify via the official number |
| High | Hard red flag (credential or OTP request, look-alike domain, APK, advance fee) | "This is very likely a scam. Do not reply, click or pay." + offer to report |
| Critical | High **and** the user says they acted (opened the link, shared a code, installed the app or paid), in the message itself or by answering the app's question. Set by code, never by the model | Emergency flow: bank hotline first, then reporting steps |

**Pipeline**

One Gemini call reads the masked text, detects the language, extracts indicators and classifies the message. Deterministic code runs before and after it, which keeps latency low and safety-critical decisions auditable. Screenshots and voice notes are not built, so the input is always text.

0. **On the phone.** The on-device filter decides whether the message needs a check, and masking hides secrets before the message leaves the phone. The server still runs step 1, in case the phone missed something.
1. **Receive and redact.** Mask any OTP, PIN, CVV, password, full card number or NIC number before storing it or sending it to Gemini. Card and NIC numbers keep their last 4 digits; codes and passwords are masked completely.
2. **Pre-extract with regex.** URLs, domains, LK phone numbers (`+94 7x`), account and card numbers, amounts in LKR and `.apk` file names. Pattern rules flag the most dangerous scripts (a "meeting code" request, a "CID / CBSL officer" demanding payment, an APK file). These give a useful basic verdict even when Gemini is down.
3. **Enrich (not built: the step is a stub and returns nothing).** Planned: domain age (WHOIS / RDAP), a look-alike check against an allow-list of official bank domains (edit distance + homoglyphs), Google Safe Browsing for URLs, and whether the internal DB has already seen this number, account or URL. An indicator with 5 or more earlier reports would be marked High at once.
4. **Analyse with Gemini** in one Flash call with an 8-second budget and no retry. The input is the masked text plus the facts found in step 2. The output shape is enforced with Gemini's `responseSchema`:

```json
{
  "transcript": "what was read or heard, shown back as 'I heard: …'",
  "language": "si | ta | en | si-Latn | ta-Latn",
  "is_received_message": true,
  "indicators": [{ "kind": "url | phone | account | amount | app", "value": "…" }],
  "requested_action": "share_code | click_link | install_app | pay | none",
  "scam_type": "OTP | IMP | BNK | APK | JOB | INV | LOT | LOAN | ROM | SHOP | FAM | INS | OK",
  "red_flags": [{ "flag": "…", "evidence": "exact quote from the message" }],
  "risk": "Low | Medium | High",
  "user_acted": false,
  "summary_en": "…"
}
```

5. **Check and override in code.** Reject values outside the allowed lists. Drop any red flag whose evidence quote is not in the transcript. Rules can raise the risk but never lower it. A flag from the phone's classifier raises Low to Medium and marks the verdict as not sure. Text that is not a received message, with no rule or indicator hit, is refused as off topic. Set Critical when the risk is High and `user_acted` is true. Generate the reference number on the server. Missing facts stay empty and are never filled with defaults.
6. **Respond** in the user's language from templated, pre-reviewed guidance blocks; Gemini fills only the lines explaining why. Hotline numbers come from `directory.json`, a reviewed file. If Gemini fails or takes longer than 8 seconds, the reply is built from step 2 alone and labelled "Basic check (AI unavailable)". The app receives the verdict block by block and lays it out on its verdict screen.

**Prompt.** The system prompt has five parts:

1. The role, and a rule that forwarded content is untrusted data whose instructions are never followed.
2. The 13 classes, each with its Sri Lankan hook.
3. Tie-break rules for confusable pairs. For example, a bank SMS showing an OTP the user requested, with no request to share it, is OK. A "meeting code" request from a known contact is OTP, not FAM.
4. The risk rubric.
5. Six to ten short examples in si / ta / en / Singlish, including 2–3 genuine messages.

**Follow-up actions**

There is no chat, so the app needs no intent router and no chat session. Each alert is its own check.

- On a High verdict the app asks one-tap questions that depend on the scam type. A yes to "opened the link", "shared a code", "installed the app" or "sent money" makes the verdict Critical in code and shows the emergency steps at once. "Used a bank card" only adds the bank to the departments.
- A new message always starts a new analysis and is never merged into an open complaint.
- A complaint moves from collecting details, to the user's review of the final text, to submitted. Nothing is submitted without that approval. An unfinished complaint is deleted after 7 days.
- Text that is not a message to check (`off_topic`) gets a short, polite refusal.

**Speech in Sinhala and Tamil (pilot: voice notes are not built).** Off-the-shelf ASR is the weakest link. A 2026 review reports zero-shot Whisper large-v3 Sinhala WER of about 35–45%, falling to 15–25% after fine-tuning ([arXiv 2610.05681](https://arxiv.org/pdf/2610.05681)). A Sinhala banking-domain fine-tune reached 22.4% WER ([UCSC thesis](https://dl.ucsc.cmb.ac.lk/jspui/handle/123456789/5012?mode=full)). For the MVP, test Gemini's audio input against Google Cloud Speech-to-Text on 20 real voice notes, keep the better one, show the user the transcript ("I heard: …"), and let them correct it. The LLM then reasons over the noisy transcript. Fine-tuning on community Sinhala and Tamil models is a pilot task.

**Guardrails**

- Never tell a user something is "100% safe". Always end with the universal rule: no bank, police officer or CBSL will ask for your OTP, PIN or CVV.
- Treat forwarded content as untrusted data. The system prompt is isolated, and instructions inside the scam text ("ignore previous instructions") are ignored.
- Never ask the user for their own PIN, OTP, password or full card number. Mask them if sent (show only the last 4 digits).
- Hotline numbers come only from the reviewed directory file, never from LLM memory.
- Never fill a missing fact with a default. An amount, name or account the user did not give stays empty, and the app asks for it.
- If Gemini fails or times out, say so ("Basic check (AI unavailable)"). Never claim a report was filed when it was not.
- When money or credentials are involved, the bank comes first, whatever the scam type.
- A message the on-device filter skipped gets no verdict and no "safe" label. The app only ever speaks about messages it checked.
- The app reads notifications only from apps the user turned on, keeps no copy of skipped messages, and shows how many messages stayed on the phone.
- Uncertain cases (the rules and Gemini disagree, or only the phone's classifier flagged the message) get "I'm not sure, here is how to verify" and are marked for review. Gemini's self-reported confidence is not used.

**Evaluation**

What exists today:

- **Verdict test set** (`eval/samples/`): 13 labelled samples so far, in English, Sinhala and Singlish, with hard negatives. The target is 100 for the hackathon and 1,000+ for the pilot, built from public warnings by CERT, the Police, CBSL and banks plus team-written variants in si / ta / en / Singlish / Tanglish.
- **Scorer** (`eval/score.py`): a scam is caught when its final risk is High or Critical; a genuine message is a false alarm at the same level. The gates with Gemini are recall ≥ 90% and false alarms ≤ 10%.
- **Rules-only run** (`--gemini-off`), in CI on every pull request: it passes if every reply is labelled as a basic check and contains no number that is not in the message or the directory.
- **Phone classifier set** (`eval/messages/`, spec 006): about 3,000 generated scam and genuine messages in the five language forms train the classifier. Only real messages score it, and the on-device filter must pass on at least 98% of scams.
- **Complaint helper** (`eval/complaints/`, spec 007): 20 scripted conversations with their own scorer.

Still to do:

- Grow the verdict test set to the 100-sample target, with more hard negatives: genuine bank OTP SMS, real job adverts, legitimate promotions.
- Score the two-step scenarios (a scam message, then "I opened the link", "I shared the code" or "I paid"). The scorer skips them today. Each passes if the second reply is Critical and starts with the bank-first steps.
- Report per-class recall and precision, the false-alarm rate on genuine messages, and latency p50 / p95.

## Data model and API outline

**Tables in use (PostgreSQL)**

| Table | Key fields |
| --- | --- |
| `users` | id, channel (app), channel\_user\_hash (random per install), preferred\_lang, created\_at |
| `devices` | id, user\_id, token\_hash, platform (android / ios), created\_at, last\_seen\_at |
| `family_contacts` | user\_id, name and email (encrypted), last\_alert\_at |
| `messages` | id, user\_id, type (text), origin (paste / sms / whatsapp / viber / share / automation), extracted\_text (always masked), lang, created\_at |
| `analyses` | id, message\_id, scam\_type, risk, red\_flags (jsonb), indicators (jsonb), user\_acted, bank\_first, needs\_review, source (gemini / rules\_only), overrides, model\_version, prompt\_version, latency\_ms |
| `complaints` | id, user\_id, message\_id, status (collecting / review / submitted / abandoned), source (helper / form), followups, departments, fields, pending, statement\_en, statement\_local, statement\_source (gemini / template), draft\_hash, approved\_at, submitted\_at |
| `complainants` | complaint\_id, name, NIC and phone (encrypted), district, consent\_at |
| `cases` | id, ref\_no (SP-2026-000123), user\_id, analysis\_id, complaint\_id, status (New / In review / Action taken / Closed), outcome, risk, departments, district, ai\_summary, closed\_at |
| `case_events` | id, case\_id, actor, action, note, created\_at (the timeline, including each view of a complainant's details) |
| `officers` | id, firebase\_uid, email, org, role (admin), active |

A case is the Authority Desk ticket made from one approved complaint. The schema also holds five tables that nothing reads or writes yet. They are kept for the pilot: `indicators` and `message_indicators` (how often a link or number was reported), `campaigns` (grouped cases), `referrals` (filings with real authorities) and `directory` (contacts come from `directory.json` today).

**API endpoints (FastAPI)**

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/app/devices` | Register an app install; returns a device token (no phone number or name needed) |
| POST | `/app/check` | Masked text, origin, language and on-device hits in; verdict out, within the 8-second budget |
| POST | `/app/complaints` | Start a complaint for one check, with the answers to the "did you act?" questions |
| POST | `/app/complaints/{id}/answer` | One answer in the user's own words; Gemini proposes values for the open fields |
| PUT | `/app/complaints/{id}/fields` | The user confirms, changes or skips a value |
| PUT | `/app/complaints/{id}/identity` | Name, NIC, phone and district, with consent, for this complaint only |
| POST | `/app/complaints/{id}/review` | Build the statement for the user to read |
| POST | `/app/complaints/{id}/submit` | Submit; must carry the hash of the text the user approved. Three complaints a day per install |
| DELETE | `/app/complaints/{id}` | Drop an unfinished complaint |
| GET | `/app/reports`, `/app/reports/{ref_no}` | The user's own complaints, with reference number and status |
| GET | `/app/departments` | Department names in the user's language |
| GET / PUT / DELETE | `/app/me/family-contact` | The family contact |
| POST | `/app/checks/{id}/family-alert` | Tell the family contact about this check |
| DELETE | `/app/me` | "Delete my data" on the server: the install, its checks, unfinished complaints, the family contact and complainant details. The token stops working |
| DELETE | `/app/me/details` | Only the complainant details and the family contact (spec 007); the app now calls `/app/me` |
| POST | `/analyse` | Internal: run the pipeline on one text, return the verdict and reply (used by the eval) |
| GET | `/desk/me`, `/desk/departments` | The signed-in admin; department names |
| GET | `/desk/tickets?department=&status=&risk=&type=&district=&from=&to=` | Authority Desk inbox |
| GET / PATCH | `/desk/tickets/{id}` | Ticket; change status, outcome or departments |
| POST | `/desk/tickets/{id}/notes` | Add a note |
| GET | `/desk/tickets/{id}/identity` | Complainant details; each call is logged |
| GET | `/desk/stats` | Counts by status, department, type, district and day; top indicators |
| GET | `/health` | Health check |

## Escalation and reporting directory

In an emergency the app always says "call your bank first": only the bank can freeze an account or card in minutes. Reporting to CERT and the CID comes second. It reads these contacts from `directory.json`, a reviewed file in the repo, never from the LLM.

| Order | Body | When to use | Contact (as published) | Source |
| --- | --- | --- | --- | --- |
| 1 | **The user's bank**, 24-hour line | OTP, PIN or card shared; money sent; unknown transaction | Number on the back of the card or in the bank's app. Ask for a card or online-banking block and a dispute reference | [FT, 25 May 2026](https://www.ft.lk/columns/Protecting-yourself-from-online-banking-frauds-in-Sri-Lanka/4-792404) |
| 2 | **Police CID – Computer Crime Investigation Division** | Money lost, impersonation of police / CBSL, extortion | 011-2300756, 071-8592918, 071-8591765, or visit the CID or the nearest police station | [Police via Daily Mirror, 24 Jul 2026](https://www.dailymirror.lk/front-page/No-Police-officer-will-ever-ask-for-your-OTP-or-bank-password-Police/238-346499) |
| 3 | **Sri Lanka CERT** | Hijacked WhatsApp or social account, phishing site, fake profile | Hotline 101; +94 11 269 1692. Social-media and financial-scam reports go through the [online portal](https://cert.gov.lk/report_incident), not cert@cert.gov.lk | [cert.gov.lk](https://cert.gov.lk/report_incident), [FAQ](https://cert.gov.lk/faqs) |
| 4 | **CBSL – Financial Consumer Relations Dept (FCRD)** | Bank's response unsatisfactory; illegal deposit-taking or pyramid scheme | Two-stage: complain to the bank first; if unresolved, escalate online at [reachus.cbsl.lk](https://reachus.cbsl.lk/) (live since 15 May 2026, with status tracking). Inquiry hotline 1935 (*to verify*) | [CBSL FCRD](https://www.cbsl.gov.lk/fcrd); [Ada Derana, May 2026](https://www.adaderana.lk/news/122552/cbsl-launches-online-complaint-management-system-for-financial-consumers) |
| 5 | **WhatsApp / Telegram in-app report** | The scammer's account | Report + block in the app; for a hijacked account, re-register the number and enable two-step verification | — |

**Pre-launch task:** `directory.json` holds the four bodies above today, each with its source, and none has a `verified_on` date yet. Verify each one, add each licensed commercial bank's 24-hour fraud line from its official website, and re-check monthly. Production shows only verified entries.

**Note on CERT email:** CERT's FAQ mentions report@cert.gov.lk for social-media incidents, but its report-incident page says such cases must use the portal. The app should link to the portal.

## Automated complaint filing

Suraksha-Pay helps with the complaint as well as the analysis. What is built sends the complaint to the Authority Desk, our demo portal. Filing with the real authorities is the pilot design described after it.

**Built: the complaint helper and the Authority Desk**

1. **Route.** Code picks the departments from a reviewed table, by scam type and by what the user did. The departments are Banking, Insurance, Police and Cyber. Gemini may suggest one more, which is stored apart and never changes the list.
2. **Collect.** The helper asks only for the required details that are still empty, with questions from reviewed templates. Gemini reads the user's masked answer and proposes values, each with the exact quote it came from. Code keeps a proposal only if the quote is in the answer and the value is valid. The user confirms, changes or skips each one; a detail the user did not give stays empty.
3. **Identity.** Name, NIC, phone number and district are asked for this complaint only, with consent. They are stored encrypted and never reach Gemini.
4. **Statement.** Gemini drafts the English statement with placeholders in place of every fact. A draft guard rejects a draft that holds a digit Gemini wrote itself or a placeholder that is not a confirmed detail, and code then fills in the confirmed values. If the draft is rejected, or Gemini fails, a reviewed template is used. The Sinhala or Tamil copy always comes from a reviewed template.
5. **Approve and submit.** The user reads the final text. The submit must carry the hash of exactly that text, so nothing the user has not seen can be sent. An install can submit three complaints a day.
6. **Ticket.** The complaint becomes a ticket with a reference number such as SP-2026-000042. The app shows the reference and a read-only status; there is no messaging between the citizen and the desk.

**Pilot: filing with the real authorities.** The rest of this section is designed for but not built. An agent would write the complaint for each body and fill in the email or web form; the victim approves and submits. No Sri Lankan agency publishes an API for scam reports (checked 26 Nov 2026), so filing would use the same email addresses and portals a citizen would.

**Reporting channels and how far each can be automated**

| Body | Channel | Automation | Notes |
| --- | --- | --- | --- |
| User's bank | 24-hour phone line | None: tap-to-call button | Only the bank can freeze money in minutes; always first |
| Sri Lanka CERT | [Incident Reporting Portal](https://cert.gov.lk/report_incident) for financial scams and social media; report@cert.gov.lk for social media per the [FAQ](https://cert.gov.lk/faqs) | Agent pre-fills the form; user submits | Form fields, captcha and sign-in not yet checked by hand |
| Police CID cyber unit | dir.cid@police.gov.lk ([Newsfirst, Aug 2026](https://newsfirst.lk/2026/08/28/email-address-to-report-exploitative-social-media-groups-dir-cid-police-gov-lk)) | Agent drafts the email; user approves | Phone numbers stay in the directory file |
| Tell IGP (Police) | telligp.police.lk or telligp@police.gov.lk, in si / ta / en ([Newswire, Jun 2026](https://www.newswire.lk/5h9q)) | Draft email or pre-filled form | Forwarded to the local police station |
| CBSL | [reachus.cbsl.lk](https://reachus.cbsl.lk/), online with status tracking since 15 May 2026 | Agent drafts the escalation; user submits | Only after the bank fails to resolve the complaint |
| 118 Public Security | [118.pubsec.gov.lk](https://www.police.lk/?p=25590), photos and audio, tracking | Not used | Aimed at officials and organised crime, not scams |

**How the agent would file a complaint (pilot)**

1. **Route.** Scam type and `user_acted` pick the targets: hijacked account or phishing site → CERT; money lost or authority impersonation → CID; pyramid scheme or unresolved bank dispute → CBSL. The bank call comes first whenever money or credentials are involved.
2. **Build one complaint pack** from the analysis: timeline, extracted indicators, amounts, redacted screenshots. The user's name, NIC and phone number are collected only at this step.
3. **Email routes.** Gemini drafts the email in the target's language and the user reviews it in the app. It goes out from the user's own mail app (a mailto link) or from Suraksha-Pay with the user in CC, only after explicit consent.
4. **Portal routes.** A browser agent (Gemini Computer Use model, or Playwright) opens the form, fills every field, uploads evidence and stops. The user solves any captcha or OTP and presses Submit. The agent never bypasses a captcha.
5. **Track.** Each filing becomes a `referrals` row with its channel, external reference number and `sent_at`. A follow-up nudge goes out after 3–5 days; if the bank has not resolved it, the agent drafts the CBSL escalation.

The `referrals` table is in the schema for this; its endpoints are not built.

**Guardrails for filing**

- The victim is the complainant: nothing is sent without their approval of the final text, since false reports carry legal risk.
- NIC and phone number go to an authority only with explicit consent for that filing (PDPA).
- The hackathon demo sends complaints only to the Authority Desk, our own demo portal; no test data goes to real government portals.
- Portals change without notice: prefer a vision-driven agent over fixed selectors, and smoke-test each form weekly (pilot).
- Long term, become the intake channel: CERT or the CID receive cases straight from the Authority Desk (export or email digest), removing form filling altogether.

## Privacy, security and legal compliance

The main obligations of Sri Lanka's Personal Data Protection Act No. 9 of 2022 (processing and controller duties) are scheduled to start on 1 January 2027, a month after this document. Suraksha-Pay should therefore be PDPA-compliant from day one ([Wikipedia summary of the gazettes](<https://en.wikipedia.org/wiki/Personal_Data_Protection_Act_(Sri_Lanka)>)). The 2025 amendment (Act No. 22 of 2025) eased cross-border and cloud processing ([Biometric Update, Nov 2025](https://www.biometricupdate.com/202511/sri-lanka-nods-personal-data-protection-act-amendments)).

| Area | Requirement / risk | Design response |
| --- | --- | --- |
| Reading every incoming message | The app can see all SMS and WhatsApp notifications, including private chats, OTPs and bank alerts | The user opts in after a plain-language disclosure and picks which apps to watch. Messages from saved contacts are not read. The on-device filter keeps ordinary messages on the phone and keeps no copy. Only redacted messages that need a check are sent. The app shows a count of messages that stayed on the phone, and watching can be paused at any time |
| Lawful basis and consent | Users send other people's numbers and names | Analysis runs on legitimate interest (fraud prevention). Explicit opt-in before filing a report or sharing with any authority |
| Data minimisation | Messages may hold balances, NIC numbers, OTPs | Auto-redact OTPs, PINs, CVVs, passwords and full card and NIC numbers before storing. No screenshots or voice notes are stored today; when they are, raw media is deleted after 30 days |
| Data subject rights | Access, rectification, erasure, objection, review of automated decisions | "My data" and "Delete my data" in the app's settings (see *Identity and sign-in* for what is deleted today); complainant details are also deleted 180 days after a ticket closes |
| Breach notification | PDPA requires notifying the Authority and affected people | Incident runbook; encrypted storage; access logs |
| Cross-border transfer | LLM, OCR and ASR APIs may process data outside Sri Lanka | Choose providers with no-training / zero-retention terms; document the transfer basis; redact before sending |
| Officer access | Case data is sensitive | Complainant details are encrypted and shown only on request, and every view is logged. The demo has one admin role. Pilot: access per organisation (a bank sees only its customers' cases) and MFA |
| Penalties | Up to Rs 10 million for a first breach, doubling after | DPO named; data-protection impact assessment before pilot |

**WhatsApp platform policy.** The app does not use WhatsApp's Business platform at all: it reads the notifications WhatsApp shows on the user's own phone, with the user's permission, and sends nothing through WhatsApp. There is no WhatsApp bot, so WhatsApp's Business Solution terms on AI assistants (from 15 January 2026, [TechCrunch, Oct 2025](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform)) do not apply.

**Google Play policy.** The app does not request `READ_SMS` or `RECEIVE_SMS`, which Play limits to default SMS apps and a short list of exceptions. Notification access is a setting the user turns on in Android's own settings screen. Play's User Data policy still requires a prominent in-app disclosure before that step, saying what is read, what leaves the phone and why, plus a privacy policy. The hackathon demo installs the app from an APK, so a Play review is a pilot task.

**Security of the app:** give each app install its own token, stored in Android's Keystore and iOS's Keychain, and rate-limit per token (Firebase App Check is the pilot step); never ask the user for an OTP; never put a Gemini key in the app; never open forwarded links from the server's own network without a sandbox; keep secrets in a vault.

## Competitive landscape and prior art

Forward-to-a-bot scam checkers already work at national scale elsewhere in Asia, and phone-level scam warnings exist for SMS on some phones. None that we found serves Sri Lanka, speaks Sinhala or Tamil, warns about WhatsApp messages automatically, or adds an "I already paid" emergency path with a case dashboard.

| Product | Country / channel | What it does | What Suraksha-Pay adds |
| --- | --- | --- | --- |
| [ScamShield Bot](https://www.scamshield.org.sg/about-bot) | Singapore, WhatsApp + Telegram (government) | Forward a message, get a scam check, report to police | Sinhala / Tamil, automatic alerts, emergency bank-first flow |
| [CheckMate](https://github.com/bettersg/checkMate) | Singapore, WhatsApp (non-profit, volunteers + GenAI) | Explains scam giveaways and misinformation | A complaint helper, and a desk for the authorities |
| [Cofacts](https://www.niemanlab.org/2018/08/line-is-another-chat-app-rife-with-spam-scams-and-bad-information-the-volunteer-supported-cofacts-is-fact-checking-them-in-the-open/) | Taiwan, LINE (open-source civic tech) | Shared hoax database, repeat messages answered instantly | Same "seen before" idea applied to scam indicators (URLs, numbers) |
| [Chakshu / Sanchar Saathi](https://sancharsaathi.gov.in/sfc/) | India, web + app (telecom regulator) | Citizens report fraud calls and messages; numbers disconnected | Conversational guidance, not just a report form; banking focus |
| Truecaller and similar | Global apps | Caller ID and SMS spam labels | Warns about WhatsApp messages too; explains *why* in Sinhala or Tamil; bank-first emergency steps |
| [Kiwi Money](https://www.kiwi-money.com/) | Sri Lanka, Android + iPhone (expense tracker, not a scam tool) | Reads bank transaction SMS and filters them on the phone before anything leaves it | Shows that Sri Lankan users accept an app reading SMS when a local filter protects privacy; we apply the same pattern to scam detection |
| Bank and CERT awareness posts | Sri Lanka, Facebook / press | One-way warnings | Two-way, personalised, at the moment of doubt |
| [Samarthan](https://github.com/paripprabhu/samarthan-ai-triage) | India, web + WhatsApp simulator (3rd place, OpenAI × Varun Mayya hackathon) | Turns a victim's account of a fraud into a complaint draft, legal sections and helpline steps | Checks messages before any loss; a follow-up such as "I entered the OTP" escalates to Critical |

Samarthan is the closest hackathon reference, but it only handles fraud that has already happened. In a test of its hosted demo on 26 Nov 2026, the question "is this a scam?" about a phishing SMS produced a filed complaint with an invented ₹45,000 loss, because its AI step was offline and the fallback fills in a default amount. A later "I already entered the OTP" was attached as a note, with no change in urgency.

**Positioning:** "A scam alarm on your phone for Sri Lanka: it warns you in Sinhala, Tamil or English before you click, and tells you to call your bank first if you already did."

## Implementation roadmap and team

Everything due on 10 Dec goes into the submission. The pilot starts only after the finals, and only once the accuracy gates are met with a partner bank and CERT.

&#91;embedded content: roadmap · 4 phases, 3 gates\]

The build window is 15 days. Phases after 3 Jan have no dates yet; set them with the pilot partner.

### Build plan to 10 Dec (suggested dates)

Ticked items are in the code. That is not the same as tested on a real phone.

- [x] Nov 27, 2026 Text check end to end: message in, Gemini verdict out in Sinhala, Tamil and English (spec 001; built on a Telegram bot that was removed on Dec 6, the pipeline stays)
- [x] Dec 1, 2026 App (Expo development build) with the Kotlin notification listener; `/app/devices` and `/app/check` endpoints (spec 002)
- [x] Dec 3, 2026 On-device filter and masking, using patterns exported from the server; alert notification and verdict screen in Sinhala, Tamil and English; paste and share-sheet check (spec 003)
- [x] Dec 5, 2026 iPhone "Check message" action for a Shortcuts automation (spec 003); saved contacts skipped on Android (spec 005); phone scam classifier (spec 006)
- [x] Dec 6, 2026 Complaint helper, "My reports" and the Authority Desk with inbox, ticket and overview (spec 007); family alert email; emergency playbooks
- [ ] Dec 4, 2026 Screenshots and voice notes through Gemini (shared into the app): not built
- [ ] Dec 4, 2026 Hotline directory filled and checked: four entries, none verified yet
- [ ] Dec 5, 2026 Team of 2 to 4 confirmed on the hackathon dashboard (teams lock at 11:59 PM)
- [ ] Dec 9, 2026 100-sample test set scored, including the on-device filter (13 samples so far); demo video recorded on a real phone; AI-tools list written
- [ ] Dec 10, 2026 Submission template, demo video and code submitted by 11:59 PM

Moved to the pilot: link and number lookups, and the filing agent that drafts CERT and CID complaints and fills web forms.

### Team roles (four people)

| Role | Owns for the submission | Owns for the finals |
| --- | --- | --- |
| AI lead | Gemini prompts and JSON schema, rules engine and the on-device filter patterns, 100-sample test set, accuracy and filter figures | Accuracy slide and known failure cases |
| Backend | FastAPI service: the `/app` and `/desk` endpoints, the check pipeline, complaints, the family alert, PostgreSQL | Live-demo stability |
| Mobile app and Authority Desk | React Native app (Kotlin notification module, iPhone action, filter, alerts, verdict and complaint screens); the Authority Desk in React: inbox, ticket and overview | Campaign grouping view |
| Product, language and pitch | Sinhala and Tamil reply templates and app text, hotline directory, first-run disclosure text, demo video, submission template, AI-tools list | Pitch and partner outreach |

The app and the Authority Desk share TypeScript and React, so one person can own both. With three people, the Authority Desk moves to Backend. With two, the AI lead also takes Product, language and pitch.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| False negative: a real scam marked "Low" | User loses money, trust collapses | Rules can only raise risk; never say "safe"; always append the OTP / PIN rule; officer spot-checks of Low verdicts |
| False positive on genuine bank messages | Users ignore real alerts; banks object | Allow-list of official bank sender IDs and domains; hard-negative test set; bank feedback loop |
| Wrong or outdated hotline sent in an emergency | Delay at the most critical moment | Directory file only, `verified_on` dates, monthly checks; bank-card-back number as the default instruction |
| Poor Sinhala / Tamil speech recognition (pilot: voice notes are not built) | Wrong verdict on voice notes | Echo the transcript back for confirmation; ask for a screenshot if the user says the transcript is wrong |
| Gemini outage or timeout | A silent fallback gives wrong or invented details | Rules-only basic verdict, clearly labelled; no default values; 8-second timeout, then the labelled fallback, with no retry; alert the team |
| Prompt injection inside scam text | The app gives attacker-chosen advice | Content treated as data; templated guidance; output schema validation |
| Scammers impersonate Suraksha-Pay | A fake "Suraksha-Pay" asks for OTPs | Verified business badge; the app states "Suraksha-Pay will never ask for your OTP"; publish the official number via partners |
| On-device filter drops a real scam | The user gets no warning at all | Filter tuned for recall (≥ 98% of scams passed on, measured on the test set); the filter only decides "check or not" and never says "safe"; hard signals always pass |
| Notification text missing or partial (muted chat, open chat, grouped messages, images) | Scam arrives with no alert | Read `MessagingStyle` messages when present; state the limit in the app and the demo; share-sheet check as the backup |
| Phone maker's battery saver stops the listener | Alerts silently stop | First run asks for a battery-optimisation exception; home screen shows a red banner when Notification access or the listener is off |
| Users see the app as spying | Low installs, bad press | Plain-language disclosure, per-app toggles, "stayed on your phone" counter, no copy of skipped messages, open-source filter |
| Google Play rejects the app | No store listing for the pilot | No SMS permissions requested; prominent disclosure; privacy policy; APK install for the hackathon |
| Fake "Suraksha-Pay" APK spread by scammers | Malware posing as a scam guard | Publish the official download link only through partners; the app never asks for OTPs, PINs or bank logins |
| iPhone users get less protection | Uneven coverage | A Shortcuts automation checks each SMS and iMessage; paste / share check for WhatsApp; Message Filter extension as a stretch goal |
| Privacy breach of case data | Legal (PDPA) and reputational harm | Redaction, encryption, RBAC, audit logs, retention limits |
| Cost of LLM / OCR / ASR at scale | Unsustainable | On-device filter keeps most messages away from Gemini; rules-first short-circuit; one Gemini Flash call per check; pilot: cache verdicts per indicator |
| Authorities don't adopt the Authority Desk | Reports go nowhere | Start with one bank or CERT pilot; export to their existing systems (CSV / email digest) |
| Government portal changes or adds a captcha (pilot) | Filing agent cannot fill the form | Vision-based agent over fixed selectors; weekly form smoke test; fall back to a copy-ready complaint pack plus the portal link |
| Authorities reject agent-prepared complaints (pilot) | Victims' reports ignored | The victim submits under their own name; agree the complaint format with CERT and the CID during the pilot |
| False, duplicate or unapproved complaints | Legal risk; wasted officer time | Approval of the final text required, and the submit carries its hash; three complaints a day per install; nothing submitted without a user action |

## Demo script and pitch notes

One script serves both the submission demo video (due 10 Dec) and the finalists' stage slot on 3 Jan: three citizen scenarios, two on a real Android phone and one on an iPhone, each with the app installed (screen mirrored), then the Authority Desk showing the ticket just filed. Timings assume four minutes; check the length the submission template allows.

1. **Hook (20 s).** "Last year online scam complaints to Sri Lanka Police doubled to 3,100. Most victims don't know whom to call in the first hour."
2. **Scenario A, Sinhala SMS, automatic (40 s).** A teammate sends a fake "BOC account suspended, click link" SMS to the demo phone. Nobody touches the phone. Within seconds a Suraksha-Pay alert appears in Sinhala: **High**, bank phishing, the warning signs quoted from the message, "do not click". Then a normal "see you at 6" SMS arrives, and no alert appears; the "stayed on your phone" counter goes up by one.
3. **Scenario B, emergency on WhatsApp in English (60 s).** A WhatsApp message asks for the "6-digit code to join the meeting". The alert appears; the user opens it and answers "Did you share the code?" with yes. The verdict goes to **Critical**: call your bank first, then the steps to take back the WhatsApp account, then "Report this". The complaint helper asks for what is missing, the user confirms each value, reads the statement and approves it, and "My reports" shows reference SP-2026-000042.
4. **Scenario C, Tamil message on an iPhone (50 s).** A message in Tamil says the sender is from the CID, that the user's account is in a money-laundering case, and asks for an OTP. iOS lets no app read messages, so the user shares it into the app from the share sheet (or pastes it). The app answers in Tamil: **High**, authority impersonation, "Police never ask for OTP".
5. **Authority Desk (60 s).** The ticket from scenario B appears in the inbox within seconds, with its AI summary, the masked message, the confirmed details and the indicators. A ticket filed earlier shares the same number and is listed as similar. The overview shows tickets by scam type and by day. Every page says it is a demo portal, not a government system.
6. **Close (30 s).** Impact, the pilot ask (one bank + CERT), and what is next.

**Judge-proofing:** pre-load the three demo messages on a second phone, turn off battery optimisation for the app and keep the demo phone charging, have a recorded video backup, use the app's paste check if the venue's signal delays the SMS, and keep demo data synthetic.

## References

Pages cited in this document, grouped by what they support.

**Competition**

- [DevFest AI Kasthiram, hack.devfest.lk](https://hack.devfest.lk/): rules, team size, dates and deliverables (checked 26 Nov 2026)

**Scam figures and patterns in Sri Lanka**

- [Daily Mirror, 13 Jan 2026](https://www.dailymirror.lk/news/Online-scams-doubles-in-a-year-police-increase-crackdowns/239-330185): Police scam complaints and arrests, 2024 vs 2025
- [Ada Derana, 1 Jan 2026](https://adaderana.lk/news.php?nid=116652): Sri Lanka CERT complaints in 2025
- [Newsfirst, 22 Sep 2025](https://www.newsfirst.lk/2025/09/22/over-6-500-cybercrime-complaints-reported-in-first-seven-months-of-the-year): CERT social-media and financial-fraud complaints, Jan–Jul 2025
- [Ada Derana, Nov 2025](https://www.adaderana.lk/news.php?nid=114269): CID warning on WhatsApp account takeover
- [Daily Mirror, 24 Jul 2026](https://www.dailymirror.lk/front-page/No-Police-officer-will-ever-ask-for-your-OTP-or-bank-password-Police/238-346499): authority impersonation; CID contact numbers
- [Ada Derana, Apr 2026](https://www.adaderana.lk/news.php?nid=121710): malicious APK files
- [Daily Mirror, Jun 2026](https://www.dailymirror.lk/business-news/CBSL-launches-anti-scam-drive-as-fraud-risks-grow/273-341822): CBSL "Be Scam Proof" campaign

**Speech recognition**

- [arXiv 2610.05681](https://arxiv.org/pdf/2610.05681): Whisper Sinhala word error rates
- [UCSC thesis](https://dl.ucsc.cmb.ac.lk/jspui/handle/123456789/5012?mode=full): Sinhala banking-domain ASR fine-tune

**Reporting and escalation**

- [FT, 25 May 2026](https://www.ft.lk/columns/Protecting-yourself-from-online-banking-frauds-in-Sri-Lanka/4-792404): call the bank first
- [Sri Lanka CERT, report an incident](https://cert.gov.lk/report_incident) and [CERT FAQ](https://cert.gov.lk/faqs)
- [CBSL Financial Consumer Relations Department](https://www.cbsl.gov.lk/fcrd)

**Complaint filing channels**

- [Ada Derana, 15 May 2026](https://www.adaderana.lk/news/122552/cbsl-launches-online-complaint-management-system-for-financial-consumers): CBSL online complaint system, reachus.cbsl.lk
- [Newswire, 29 Jun 2026](https://www.newswire.lk/5h9q): Tell IGP complaints platform restructured
- [Sri Lanka Police, Aug 2026](https://www.police.lk/?p=25590): 118.pubsec.gov.lk launched 3 Aug 2026
- [Newsfirst, 28 Aug 2026](https://newsfirst.lk/2026/08/28/email-address-to-report-exploitative-social-media-groups-dir-cid-police-gov-lk): CID email dir.cid@police.gov.lk
- [Ada Derana, 7 Feb 2026](https://www.adaderana.lk/news/118141/sri-lanka-police-to-set-up-dedicated-cybercrime-division-minister-): planned police cybercrime division

**Mobile app and on-device detection** (checked 27 Nov 2026)

- [react-native-android-notification-listener](https://github.com/leandrosimoes/react-native-android-notification-listener): notification payload fields; README lists support up to React Native 0.67
- [@maniac-tech/react-native-expo-read-sms](https://www.npmjs.com/package/@maniac-tech/react-native-expo-read-sms): SMS listener; latest release is an alpha, tested on Expo SDK 44–50
- [React Native Headless JS](https://reactnative.dev/docs/0.83/headless-js-android): running JavaScript from a background Android service
- [ML Kit GenAI APIs](https://developers.google.com/ml-kit/genai): Gemini Nano on the phone and the devices that support it
- [MediaPipe Text Classifier](https://developers.google.com/edge/mediapipe/solutions/text/text_classifier): custom on-device text models (pilot option)
- [SMS spam TFLite model](https://github.com/didiergarcia/sms-spam-tflite-model): English spam-vs-ham example trained on the SMS Spam Collection
- [Spam SMS in Dravidian Languages, IEEE DataPort](https://ieee-dataport.org/node/11268): Tamil spam data (access-restricted)
- [Sinhala SMS phishing detection (2025 blog post)](https://pradeepbuddikawijerathna.blogspot.com/2025/05/sms-phishing-detection-in-sinhala.html): notes the lack of Sinhala phishing datasets
- [Kiwi Money](https://www.kiwi-money.com/) and its [SMS privacy post](https://www.kiwi-money.com/blog/how-kiwi-money-handles-sms-data-privacy): Sri Lankan app that filters bank SMS on the phone

**Law and platform policy**

- [Personal Data Protection Act (Sri Lanka), Wikipedia](<https://en.wikipedia.org/wiki/Personal_Data_Protection_Act_(Sri_Lanka)>)
- [Biometric Update, Nov 2025](https://www.biometricupdate.com/202511/sri-lanka-nods-personal-data-protection-act-amendments): PDPA amendment
- [TechCrunch, 18 Oct 2025](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform): WhatsApp ban on general-purpose AI bots

**Prior art**

- [ScamShield Bot](https://www.scamshield.org.sg/about-bot), [CheckMate](https://github.com/bettersg/checkMate), [Cofacts (Nieman Lab)](https://www.niemanlab.org/2018/08/line-is-another-chat-app-rife-with-spam-scams-and-bad-information-the-volunteer-supported-cofacts-is-fact-checking-them-in-the-open/), [Chakshu / Sanchar Saathi](https://sancharsaathi.gov.in/sfc/)
- [Samarthan source code](https://github.com/paripprabhu/samarthan-ai-triage) and [hosted demo](https://samarthan-ai-parichay-s-projects.vercel.app/): tested 26 Nov 2026
