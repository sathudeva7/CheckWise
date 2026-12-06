# Suraksha-Pay — Project Document

AI-powered bank & WhatsApp scam responder for Sri Lanka

Nov 26, 2026 · @Sabiq · revised Nov 27, 2026: mobile app with automatic alerts

## Executive summary

Suraksha-Pay is a mobile app that warns a Sri Lankan citizen, in Sinhala, Tamil or English and within seconds, when an SMS or WhatsApp message they just received is a scam, and tells them exactly what to do next. They don't have to forward anything. On Android the app reads each new SMS and WhatsApp notification. A filter on the phone sets aside ordinary messages, and those never leave the device. Suspicious ones are redacted on the phone, then checked by Gemini. If a message is a scam, the app shows its own alert ("⚠️ This looks like a scam. Don't click the link.") before the person acts on it.

An AI pipeline pulls out the text, links, phone numbers and account numbers. It then classifies the scam type and returns a risk level (Low / Medium / High / Critical) with step-by-step guidance. People can also paste or share a message into the app, which is the main path on iPhone, where apps cannot read WhatsApp. The existing Telegram bot stays as a second channel for screenshots and voice notes, and for people who don't install the app.

If the person has already shared an OTP, card details or sent money, the app switches to an emergency flow. It tells them to call their bank's 24-hour hotline to block the card or account, then report to Sri Lanka CERT, the Police CID and, where relevant, CBSL. It also writes a ready-to-send incident summary for them, and the person can follow each complaint's status in the app.

Every report also becomes a structured case in an officer dashboard. Authorised staff at a bank's fraud desk, CERT or the police can triage cases, read AI summaries, follow referrals and spot campaigns early, such as one phishing domain hitting 200 people in a day.

**Why it wins:** it warns people before they click, without them having to suspect anything first, in their own language. Ordinary messages never leave the phone. The scam data that is scattered today becomes intelligence that authorities can act on.

## Fit with DevFest AI Kasthiram

Suraksha-Pay is built for [DevFest AI Kasthiram](https://hack.devfest.lk/), the DevFest Sri Lanka 2026 hackathon. Its one hard rule is a working prototype with at least one Google AI product at its core, so Gemini does the core work here: classifying, reading screenshots and voice notes, and replying in three languages.

| Requirement (hack.devfest.lk) | How Suraksha-Pay meets it |
| --- | --- |
| At least one Google AI product at the core (Gemini API, AI Studio, Vertex AI, Gemma, ADK) | Gemini API classifies every message, reads screenshots and voice notes, and drafts the reply in Sinhala, Tamil or English |
| Team of 2 to 4, locked Dec 5, 2026 | Four roles, set out in the implementation roadmap |
| Submission template, demo video and code by Dec 10, 2026, 11:59 PM | Demo video of the three scenarios (a scam SMS and a WhatsApp message arriving on a real Android phone, plus a voice note to the Telegram bot) and the dashboard; public repo; template filled from this document |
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
| Fast verdict | Median time from message to verdict (app: notification received → alert shown) | < 10 s for text, < 20 s for image or voice | < 8 s / < 15 s |
| Nothing missed on the phone | Share of scam messages in the test set that the on-device filter passes on to the AI check | ≥ 98% | ≥ 99% |
| Private by default | Share of genuine messages in the test set that the on-device filter keeps on the phone | ≥ 70% | ≥ 85% |
| Accurate detection | Recall on scam class (test set) | ≥ 90% on 100 curated samples | ≥ 95% on 1,000+ labelled samples |
| Low false alarms | False-positive rate on genuine bank SMS | ≤ 10% | ≤ 3% |
| Multilingual | Languages fully supported end to end | Sinhala, Tamil, English (incl. Singlish / Tanglish) | Same, with human-reviewed copy |
| Actionable help | Already-paid cases shown a bank hotline + report path | 100% | 100%, with time-to-bank-call tracked |
| Intelligence | Cases auto-clustered into campaigns | Demo with 1 cluster | Weekly trend report to partners |

## Target users and personas

| Persona | Context | Main need from Suraksha-Pay |
| --- | --- | --- |
| **Kamala, 58, retired teacher, Kurunegala** | Sinhala-first, Android phone, uses WhatsApp daily, gets "bank" and "lottery" messages; would not think to check a message | An automatic warning in Sinhala, a plain yes/no answer she trusts, no setup after the first day |
| **Ravi, 34, three-wheeler driver, Jaffna** | Tamil-first, Android phone, looking for overseas jobs | A warning when a job offer or APK link arrives; shares job-offer screenshots into the app before installing |
| **Nethmi, 24, university student, Colombo** | English/Singlish, iPhone, online shopping and part-time "task" job offers | Quick paste-in link and number check; how to recover a hijacked WhatsApp; track her complaint |
| **Already-victim** (any of the above) | Has shared an OTP or sent money in the last few hours | Calm, ordered steps: call the bank first, then report, with a pre-written summary |
| **Officer** (bank fraud desk, CERT analyst, CID cyber unit) | Handles many complaints with incomplete details | Structured cases, evidence attached, deduplicated campaigns, referral status |

## Scope and features

The MVP builds the Android app end to end, keeps the Telegram bot built in spec 001, and adds a thin officer dashboard. Everything marked *Pilot* is designed for but not built during the hackathon.

**Citizen mobile app (React Native; Android first)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Automatic SMS + WhatsApp watch (Android) | With the user's permission ("Notification access"), reads each new notification from the SMS and WhatsApp apps the user turned on | MVP |
| On-device filter | Rules on the phone decide whether a message needs checking (link, phone number, account number, money, OTP or "code" words, APK, urgency). Messages that need no check never leave the phone | MVP |
| Redact on the phone | Masks OTPs, PINs, passwords and full card or NIC numbers before anything is sent | MVP |
| Scam alert | High: a heads-up notification "⚠️ Likely scam. Don't click, reply or pay." Medium: a quiet notification. Low: no alert | MVP |
| Verdict screen | Risk, scam type, the 2–3 red flags with the quoted evidence, and what to do, in Sinhala, Tamil or English | MVP |
| "I clicked / I shared the code / I paid" buttons | Turns a High verdict into Critical and opens the emergency flow (bank first) | MVP |
| Paste or share a message | Paste text, or use Android's / iPhone's share sheet to send a message or screenshot to the app. The main path on iPhone | MVP |
| Report and track complaints | User consents, the filing agent drafts the complaint, the user approves it, and the app shows each complaint's reference number and status | MVP (status list) / Pilot (follow-up nudges) |
| Offline basic check | No connection or Gemini down: the phone's rules give a verdict labelled "Basic check (AI unavailable)" | MVP |
| Watch settings | Choose which apps to watch, pause watching, see how many messages stayed on the phone | MVP |
| iPhone SMS filter | iOS Message Filter extension: SMS from unknown senders that look like scams go to the Junk folder (iOS allows no custom alert) | Pilot |
| On-device classifier | A small model trained on our labelled set, added after the rules, to keep more genuine messages on the phone | Pilot |

**Chat bot (Telegram, built in spec 001)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Forward / paste a message | Analyses text, extracts URLs, phone numbers, account numbers, amounts | MVP |
| Screenshot upload | OCR (Sinhala, Tamil, English), then the same analysis | MVP |
| Voice message | Speech-to-text in si / ta / en, then analysis; replies in the same language (text, optional TTS) | MVP |
| Risk verdict | Low / Medium / High / Critical, scam type, the 2–3 red flags found, in plain words | MVP |
| Language auto-detect | Replies in the user's language, including Singlish and Tanglish | MVP |
| "I already paid / shared OTP" emergency flow | Bank hotline first, then CERT / CID / CBSL steps, plus an auto-drafted complaint summary | MVP |
| Link and number check | Domain age, look-alike bank domains, known-bad lists, previously reported numbers | MVP (basic) / Pilot (feeds) |
| Report to authorities | User consents; the case goes to the dashboard with a reference number, and the filing agent drafts the complaint to CERT, the CID or Tell IGP for the user to approve and submit | MVP (CERT form, CID email) / Pilot (Tell IGP, CBSL) |
| Complaint follow-up | Tracks each filing's reference number, nudges after 3–5 days, drafts the CBSL escalation if the bank has not resolved it | Pilot |
| WhatsApp hijack recovery guide | Step-by-step re-registration and two-step verification set-up | MVP |
| Scam alerts broadcast | Opt-in weekly "top scams this week" in three languages (app and bot) | Pilot |
| Follow-up nudges | "Did you reach your bank?" check-in after 30 min in emergency cases (app and bot) | Pilot |
| WhatsApp bot | The same bot on the WhatsApp Cloud API through a partner | Pilot |

The app and the bot share one backend pipeline, one set of reply templates and one directory, so a message gets the same verdict whichever way it arrives.

**Officer dashboard (web)**

| Feature | What it does | Phase |
| --- | --- | --- |
| Case inbox | List with filters for risk, type, language, district, status | MVP |
| Case detail | Original evidence, AI summary, extracted indicators (IOCs), timeline | MVP |
| Case workflow | Assign, change status (New → Triaged → Referred → Closed), add notes | MVP |
| Trend analytics | Cases by scam type and day, top domains and numbers, heat map by district | MVP (basic charts) |
| Campaign clustering | Groups cases sharing a URL, number, account or template text | Pilot |
| Referral tracking | Bank / CERT / CID referral status and SLA timers | Pilot |
| Role-based access + audit log | Bank officers see only their bank's cases; every view is logged | MVP (roles) / Pilot (full audit) |
| Indicator export | CSV / STIX export of bad URLs and numbers for banks and telcos | Pilot |

**Out of scope:** recovering money, contacting scammers, investigating on the user's behalf, blocking or deleting messages, reading chat history or messages the user has already opened, reading notifications from apps the user did not turn on, and sending a message off the phone when the on-device filter found nothing to check.

## User flows

**Automatic alert (Android app)**

1. **First run.** The app explains, in the user's language, what it reads and what never leaves the phone, then asks the user to turn on Notification access and pick which apps to watch (SMS and WhatsApp by default). It also asks to be excluded from battery optimisation, so the phone does not stop it.
2. **A message arrives.** The SMS or WhatsApp app shows its notification. Suraksha-Pay receives a copy of the notification's text and sender.
3. **On-device filter.** Rules on the phone look for a link, phone number, account or card number, amount, OTP or "code" words, an `.apk`, or urgency and authority words, in Sinhala, Tamil, English and Singlish. Nothing found: the message is dropped and only a counter goes up. Nothing is stored or sent.
4. **Redact and send.** Something found: the phone masks OTPs, PINs, passwords and full card or NIC numbers, then sends the redacted text, the source app and the rule hits to the backend.
5. **Verdict.** The backend runs the same pipeline as the bot and returns a verdict. High posts an alert at once; Medium posts a quiet notification; Low posts nothing.
6. **Alert tapped.** The verdict screen shows why, what to do, and three buttons: "I clicked the link", "I shared the code", "I paid". Any of them makes the verdict Critical and opens the emergency flow: call your bank first (tap to call), then report.
7. **Report.** On consent, the filing agent drafts the complaint; the user reads and approves the final text in the app; the complaint then appears under "My reports" with its reference number and status.

If the phone is offline or Gemini fails, step 5 uses the phone's rule hits alone and the alert says "Basic check (AI unavailable)".

**Manual check (iPhone, Android and Telegram)**

&#91;embedded content: citizen flow · 9 steps, 1 decision\]

The user pastes or shares a message into the app, or forwards it to the Telegram bot. Every message gets a verdict in the user's language. Low and Medium end with advice, and High offers a report. Anyone who says they clicked, shared or paid goes to Critical, where the bank call always comes before CERT and the CID. Once the user consents to a report, the filing agent drafts the complaint and the user approves and submits it.

&#91;embedded content: officer case flow · 4 states, 4 referral targets\]

A filed report lands in the inbox as New with its AI summary. Cases that share a URL, number or message text are grouped into one campaign. Campaign grouping and referral tracking are pilot features.

## System architecture and tech stack

The prototype is a React Native app, one API service and two background workers: the AI pipeline and the filing agent. The app filters and redacts on the phone; Gemini reads and judges each message that needs checking. Rules, the indicator database and the hotline directory stay in our own code, so safety-critical advice never depends on the model alone.

![System architecture](architecture.png)

The diagram's source is `docs/architecture.svg`; edit that file and export the PNG again.

Replies go back through the channel the message came in on: an app alert, or a Telegram message. Step 4 is where Gemini does the core work the competition requires: one multimodal call that reads, transcribes and classifies. Gemini also routes each Telegram chat message and fills the reply templates. The filing agent also uses Gemini, to draft complaints and fill authority web forms, and it never submits without the user's approval.

| Layer | Hackathon choice | Why |
| --- | --- | --- |
| Core AI (the required Google AI product) | Gemini API via Google AI Studio, free tier; Flash by default, Pro for ambiguous cases | Reads text, screenshots and voice notes in one call; structured JSON output |
| Fallback OCR and speech | Google Cloud Vision, Google Cloud Speech-to-Text | Used only if Gemini scores lower on our Sinhala and Tamil tests |
| Mobile app | React Native with Expo (development build, not Expo Go), TypeScript strict; Android first | One TypeScript codebase for Android and iPhone; shares types and lint set-up with the dashboard |
| Reading notifications (Android) | A small local Expo module in Kotlin wrapping `NotificationListenerService` (about 100 lines), which passes each notification to JavaScript | The existing React Native libraries are out of date (see below); our own module keeps the native code small and under our control |
| On-device filter | TypeScript rules on the phone, using the same patterns as `pipeline/rules.py`, exported to a JSON file at build time; redaction runs on the phone too | No library detects scams in Sinhala or Tamil (see below); shared patterns mean the phone and the server never disagree |
| App alerts | Local notifications posted by the app itself; Firebase Cloud Messaging only if a verdict takes too long to return in the same request | A local notification needs no push server for the demo |
| iPhone (pilot) | Paste and share-sheet checks in the same app; iOS Message Filter extension for SMS | iOS lets no app read WhatsApp or show its own alert for an SMS |
| Chat channels | Telegram Bot API (built); WhatsApp Cloud API through a partner for the pilot | Second channel for voice notes, screenshots and people without the app |
| Backend | Python FastAPI plus a background worker (Redis queue, arq) | Quick to build; webhooks answer fast while analysis runs |
| Complaint filing agent | Gemini drafts the complaint; Gemini Computer Use model or Playwright fills web forms; email via the user's mail app or SMTP with the user in CC | No agency offers an API; the user approves and submits every filing |
| Database | PostgreSQL (Cloud SQL or Supabase) | Relational cases and referrals; jsonb for red flags |
| Dashboard | React with Firebase Authentication and Hosting | Role-based sign-in for officers with little set-up |
| Hosting | Cloud Run, or a local run recorded for the demo video; the app is installed from an APK | The rules do not require Google Cloud hosting |

### How the app sees messages

| Source | Android | iPhone |
| --- | --- | --- |
| SMS | Automatic: the SMS app's notification, read through Notification access | Paste or share into the app. Pilot: Message Filter extension sorts scam SMS from unknown senders into Junk |
| WhatsApp | Automatic: WhatsApp's notification, read through Notification access | Paste or share into the app, or forward to the Telegram bot. No iPhone app can read WhatsApp |
| Screenshot, voice note | Share into the app, or send to the Telegram bot | Same |

Reading notifications instead of the SMS inbox means the app needs no `READ_SMS` permission, which Google Play reserves for default SMS apps and a short list of exceptions. One listener covers SMS and WhatsApp.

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
| Our own small classifier (pilot) | Trained on our labelled set; character n-grams handle Sinhala, Tamil and mixed script | Added after the rules to keep more genuine messages on the phone. It may keep back a message with only soft signals (for example, just a link) that it is confident is genuine, but never one with a hard rule hit (OTP or "code" request, APK, look-alike bank domain) |

### Identity and sign-in

Citizens never sign in; officers always do.

| Who | How |
| --- | --- |
| App user | No account and no sign-in screen. On first run the app calls `POST /app/devices`, which creates one `users` row (channel `app`) and one `devices` row, and returns a device token. The phone keeps the token in Android's Keystore or iOS's Keychain and sends it with every request; the server stores only its hash. One install is one user. No phone number, name or email is asked for, with one optional exception: the family alert below |
| Telegram user | Telegram user ID hashed with `USER_ID_SECRET` (spec 001). App and bot identities are not linked |
| Officer | Firebase Authentication with roles and MFA on the dashboard |

Why there is no citizen sign-in:

- **Protection starts at once.** Every sign-up step loses users like Kamala before the app has warned them of anything.
- **No phone-OTP login, ever.** The app teaches "never type a code you received into anything". A sign-in that asks for an SMS code would teach the opposite, and a fake Suraksha-Pay APK could copy the screen.
- **Less personal data on the server.** Nothing ties a check to a real name until the user files a report.

**Details for a complaint.** A complaint goes in the victim's own name, so the report screen asks for name, NIC and phone number at that point, for that filing only, with explicit consent. The phone keeps them in secure storage so the user need not retype them; they reach the server only inside a referral the user has approved, and never on the `users` row.

**Family alert (optional, added 6 Dec).** In Settings the user can add one person they trust, with the name that person knows them by and an email address. We email that person when a message is judged High or Critical, and when the user says they clicked, shared a code or paid, so that someone can call them. The email holds the scam type and the time, never the message. Only the user's own phone can add or remove the person; the details are stored encrypted and "Delete my data" removes them. For the demo the person is not asked to confirm: their first email says who added them and how to stop. A confirm step comes before any pilot.

**Reinstall or new phone.** The token is lost, and "My reports" starts empty on the new install. For the MVP this is accepted: the app shows each case's reference number prominently, and the authority's own reference number is what matters for follow-up. Restoring history through an optional Google Sign-In link is a pilot.

**Abuse of `/app/devices`.** Anyone can call it, so the MVP rate-limits checks per device token and new registrations per IP address. Pilot: Firebase App Check with Play Integrity (Android) and App Attest (iPhone), so only our real app gets a token; it also makes a fake APK useless against our backend.

**"Delete my data".**

| Where | What is deleted |
| --- | --- |
| Phone | Device token, settings, saved complaint details, the "stayed on the phone" counter |
| Server | The `users` and `devices` rows, sessions, messages, analyses and stored media |
| Cases already filed | The dashboard copy is anonymised: the link to the user and the complainant details are removed; the scam indicators (links, numbers) stay as intelligence. A complaint already sent to CERT, the CID or a bank cannot be withdrawn by us, and the delete screen says so before the user confirms |

## AI design

The classifier combines deterministic rules with LLM reasoning. Rules catch the obvious, auditable signals, such as an OTP request or a look-alike bank domain. The LLM handles context, language mixing and new scripts, and must quote the evidence for each red flag it found. Gemini never outputs "Critical": code sets it when the risk is High and the user says they acted.

**Scam taxonomy (v1, 12 classes)**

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
| OK | Not a scam / genuine | Real bank SMS alert, genuine OTP *you* requested |

**Risk levels and what the app and bot say**

| Level | Rule of thumb | Bot response |
| --- | --- | --- |
| Low | No red flags, or matches a known genuine template | "Looks safe, but never share OTP / PIN." |
| Medium | 1 soft red flag (urgency, unknown sender, a link) | Explain the flag; how to verify via the official number |
| High | Hard red flag (credential or OTP request, look-alike domain, APK, advance fee) | "This is very likely a scam. Do not reply, click or pay." + offer to report |
| Critical | High **and** the user says they acted (clicked, shared, paid), in the same message or a later one. Set by code, never by the model | Emergency flow: bank hotline first, then reporting steps |

**Pipeline**

One multimodal Gemini call reads the input, transcribes it, detects the language, extracts indicators and classifies the message. Deterministic code runs before and after it, which keeps latency low and safety-critical decisions auditable.

0. **On the phone (app only).** The on-device filter decides whether the message needs a check, and redaction masks secrets before the message leaves the phone. The server still runs step 1, in case the phone missed something.
1. **Receive and redact.** Mask any OTP, PIN, password or full card number the user sent (keep the last 4 digits) before storing it or sending it to Gemini.
2. **Pre-extract with regex.** URLs, domains, LK phone numbers (`+94 7x`), account and card numbers, amounts in LKR and `.apk` file names. Pattern rules flag the most dangerous scripts (a "meeting code" request, a "CID / CBSL officer" demanding payment, an APK file). These give a useful basic verdict even when Gemini is down.
3. **Enrich.** Domain age (WHOIS / RDAP), look-alike check against an allow-list of official bank domains (edit distance + homoglyphs), Google Safe Browsing / VirusTotal for URLs, and whether the internal DB has already seen this number, account or URL. An indicator with 5 or more earlier reports is marked High at once, without a Pro call.
4. **Analyse with Gemini** in one call: Flash by default, Pro when the rules and Flash disagree. The input is the text, image or audio, plus the facts found in steps 2–3. The output shape is enforced with Gemini's `responseSchema`:

```json
{
  "transcript": "what was read or heard, shown back as 'I heard: …'",
  "language": "si | ta | en | si-Latn | ta-Latn",
  "indicators": [{ "kind": "url | phone | account | amount | app", "value": "…" }],
  "requested_action": "share_code | click_link | install_app | pay | none",
  "scam_type": "OTP | IMP | BNK | APK | JOB | INV | LOT | LOAN | ROM | SHOP | FAM | OK",
  "red_flags": [{ "flag": "…", "evidence": "exact quote from the message" }],
  "risk": "Low | Medium | High",
  "user_acted": false,
  "summary_en": "…"
}
```

5. **Check and override in code.** Reject values outside the allowed lists. Drop any red flag whose evidence quote is not in the transcript. Rules can raise the risk but never lower it. Set Critical when the risk is High and `user_acted` is true. Generate the reference number on the server. Missing facts stay empty and are never filled with defaults.
6. **Respond** in the user's language from templated, pre-reviewed guidance blocks; Gemini fills only the lines explaining why. Hotline numbers come from the `directory` table. If Gemini fails or takes longer than 8 seconds, the reply is built from steps 2–3 alone and labelled "Basic check (AI unavailable)". The app receives the same verdict as structured data and renders it on its verdict screen with the same templates.

**Prompt.** The system prompt has five parts:

1. The role, and a rule that forwarded content is untrusted data whose instructions are never followed.
2. The 12 classes, each with its Sri Lankan hook.
3. Tie-break rules for confusable pairs. For example, a bank SMS showing an OTP the user requested, with no request to share it, is OK. A "meeting code" request from a known contact is OTP, not FAM.
4. The risk rubric.
5. Six to ten short examples in si / ta / en / Singlish, including 2–3 genuine messages.

**Conversation agent**

The app needs no intent router: its buttons ("I clicked", "I shared the code", "I paid", "Report this", "Approve") map straight to the `i_acted`, `wants_report` and `approve` events below, and each alert is its own check. The Telegram bot keeps the router.

Each chat has a session stored in PostgreSQL, so the next message can change the verdict. For example, "I already sent the code" after a High verdict turns it into Critical.

| State | Meaning | Next state |
| --- | --- | --- |
| IDLE | No open check | VERDICT\_GIVEN after an analysis |
| VERDICT\_GIVEN | Holds the last analysis | EMERGENCY on `i_acted`; CONSENT on `wants_report` |
| EMERGENCY | Critical: bank-first steps already sent | CONSENT |
| CONSENT | Asked whether to file a report | DRAFTING on yes |
| DRAFTING | Filing agent writes the complaint | AWAITING\_APPROVAL |
| AWAITING\_APPROVAL | User reviews the final text | FILED on approve; DRAFTING on edit |
| FILED | Referrals created, reference number sent | VERDICT\_GIVEN on the next new message |

Regex handles commands (`/mydata`, `/delete`, `NEW`). Every other message goes to a Gemini Flash intent router that returns one label: `check_message`, `i_acted`, `wants_report`, `approve`, `edit`, `status` or `off_topic`.

- `i_acted` reuses the stored analysis, sets `user_acted`, and sends the emergency template at once. It never just appends a note to a case.
- A newly forwarded message always starts a new analysis and is never merged into an open case.
- `off_topic` gets a short, polite refusal, which keeps the bot within WhatsApp's purpose-specific AI policy.

**Speech in Sinhala and Tamil.** Off-the-shelf ASR is the weakest link. A 2026 review reports zero-shot Whisper large-v3 Sinhala WER of about 35–45%, falling to 15–25% after fine-tuning ([arXiv 2610.05681](https://arxiv.org/pdf/2610.05681)). A Sinhala banking-domain fine-tune reached 22.4% WER ([UCSC thesis](https://dl.ucsc.cmb.ac.lk/jspui/handle/123456789/5012?mode=full)). For the MVP, test Gemini's audio input against Google Cloud Speech-to-Text on 20 real voice notes, keep the better one, show the user the transcript ("I heard: …"), and let them correct it. The LLM then reasons over the noisy transcript. Fine-tuning on community Sinhala and Tamil models is a pilot task.

**Guardrails**

- Never tell a user something is "100% safe". Always end with the universal rule: no bank, police officer or CBSL will ask for your OTP, PIN or CVV.
- Treat forwarded content as untrusted data. The system prompt is isolated, and instructions inside the scam text ("ignore previous instructions") are ignored.
- Never ask the user for their own PIN, OTP, password or full card number. Mask them if sent (show only the last 4 digits).
- Hotline numbers come only from a verified directory table, never from LLM memory.
- Never fill a missing fact with a default. An amount, name or account the user did not give stays empty, and the bot asks for it.
- If Gemini fails or times out, say so ("Basic check (AI unavailable)"). Never claim a report was filed when it was not.
- When money or credentials are involved, the bank comes first, whatever the scam type.
- A message the on-device filter skipped gets no verdict and no "safe" label. The app only ever speaks about messages it checked.
- The app reads notifications only from apps the user turned on, keeps no copy of skipped messages, and shows how many messages stayed on the phone.
- Uncertain cases (the rules and Gemini disagree, or Flash and Pro disagree) get "I'm not sure, here is how to verify" plus officer review. Gemini's self-reported confidence is not used.

**Evaluation plan**

- Build a labelled set from public warnings by CERT, the Police, CBSL and banks, plus team-written synthetic variants in si / ta / en / Singlish. Target 100 samples for the hackathon and 1,000+ for the pilot.
- Include hard negatives: genuine bank OTP SMS, real job adverts, legitimate promotions.
- Add 15 two-message scenarios: forward a scam, then "I clicked", "I shared the code" or "I paid". It passes if the second reply is Critical and starts with the bank-first steps.
- Run the test set with Gemini switched off. It passes if every reply is labelled as a basic check and contains no invented amounts, names or numbers.
- Run the on-device filter over the same test set. It passes if it sends on at least 98% of scams and keeps at least 70% of genuine messages on the phone. The filter's patterns come from the same JSON file as the server's rules, so the eval runs it in Python without a phone.
- Report per-class recall and precision, false-positive rate on genuine messages, and latency p50 / p95 per input type.

## Data model and API outline

**Core tables (PostgreSQL)**

| Table | Key fields |
| --- | --- |
| `users` | id, channel (app / tg / wa), channel\_user\_hash, preferred\_lang, consent\_report\_at, created\_at |
| `devices` | id, user\_id, platform (android / ios), app\_version, token\_hash, notification\_access, created\_at, last\_seen\_at |
| `messages` | id, user\_id, type (text / image / audio), origin (auto\_sms / auto\_whatsapp / pasted / shared / bot), device\_rule\_hits (jsonb), raw\_ref (object storage key), extracted\_text, lang, created\_at |
| `sessions` | id, user\_id, state, last\_analysis\_id, open\_case\_id, updated\_at |
| `analyses` | id, message\_id, scam\_type, risk, red\_flags (jsonb), user\_acted, source (gemini / rules\_only), model\_version, latency\_ms |
| `indicators` | id, kind (url / domain / phone / account / app), value\_normalised, first\_seen, report\_count, verdict |
| `message_indicators` | message\_id, indicator\_id |
| `cases` | id, ref\_no (SP-2026-000123), user\_id, analysis\_id, status, priority, district, assigned\_to, ai\_summary |
| `case_events` | id, case\_id, actor, action, note, created\_at (the timeline and audit trail) |
| `referrals` | id, case\_id, target (bank / CERT / CID / CBSL), target\_org, channel (email / portal / phone), draft\_text, approved\_at, external\_ref, status, sent\_at, ack\_at |
| `campaigns` | id, label, first\_seen, case\_count (cases linked by shared indicators or template similarity) |
| `directory` | id, org, purpose, phone, url, lang, verified\_on |
| `officers` | id, org, role (admin / analyst / bank\_officer), mfa\_enabled |

**API endpoints (FastAPI or Node / NestJS)**

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/webhooks/whatsapp` | Receive WhatsApp Cloud API events; verify signature; enqueue |
| POST | `/webhooks/telegram` | Receive Telegram Bot API updates |
| POST | `/app/devices` | Register an app install; returns a device token (no phone number or name needed) |
| POST | `/app/check` | App: redacted text (or a shared image), origin, sender label and on-device rule hits in; verdict out, within the 8-second budget |
| POST | `/app/checks/{id}/events` | App buttons: `i_acted`, `wants_report`, `approve` |
| GET | `/app/reports` | The user's own complaints, with reference numbers and status |
| POST | `/analyse` | Internal: run the pipeline on a message, return an analysis |
| POST | `/cases` | Create a case from an analysis (after user consent) |
| GET | `/cases?status=&risk=&type=&from=` | Dashboard inbox |
| GET / PATCH | `/cases/{id}` | Detail; update status, assignment, notes |
| POST | `/cases/{id}/referrals` | Refer to a bank, CERT, CID or CBSL |
| POST | `/referrals/{id}/draft` | Filing agent drafts the complaint for one target: email text or form fields |
| POST | `/referrals/{id}/approve` | Record the user's approval of the final text; required before anything is sent |
| POST | `/referrals/{id}/submit` | Send the email, or open the pre-filled form for the user to finish and submit |
| GET | `/referrals/{id}` | Filing status and the authority's reference number |
| GET | `/stats/trends` | Counts by type, day, district; top indicators |
| GET | `/indicators/{value}` | Has this URL or number been reported before? |

## Escalation and reporting directory

In an emergency the app and the bot always say "call your bank first": only the bank can freeze an account or card in minutes. Reporting to CERT and the CID comes second. Both read these contacts from a `directory` table that the team checks before launch, never from the LLM.

| Order | Body | When to use | Contact (as published) | Source |
| --- | --- | --- | --- | --- |
| 1 | **The user's bank**, 24-hour line | OTP, PIN or card shared; money sent; unknown transaction | Number on the back of the card or in the bank's app. Ask for a card or online-banking block and a dispute reference | [FT, 25 May 2026](https://www.ft.lk/columns/Protecting-yourself-from-online-banking-frauds-in-Sri-Lanka/4-792404) |
| 2 | **Police CID – Computer Crime Investigation Division** | Money lost, impersonation of police / CBSL, extortion | 011-2300756, 071-8592918, 071-8591765, or visit the CID or the nearest police station | [Police via Daily Mirror, 24 Jul 2026](https://www.dailymirror.lk/front-page/No-Police-officer-will-ever-ask-for-your-OTP-or-bank-password-Police/238-346499) |
| 3 | **Sri Lanka CERT** | Hijacked WhatsApp or social account, phishing site, fake profile | Hotline 101; +94 11 269 1692. Social-media and financial-scam reports go through the [online portal](https://cert.gov.lk/report_incident), not cert@cert.gov.lk | [cert.gov.lk](https://cert.gov.lk/report_incident), [FAQ](https://cert.gov.lk/faqs) |
| 4 | **CBSL – Financial Consumer Relations Dept (FCRD)** | Bank's response unsatisfactory; illegal deposit-taking or pyramid scheme | Two-stage: complain to the bank first; if unresolved, escalate online at [reachus.cbsl.lk](https://reachus.cbsl.lk/) (live since 15 May 2026, with status tracking). Inquiry hotline 1935 (*to verify*) | [CBSL FCRD](https://www.cbsl.gov.lk/fcrd); [Ada Derana, May 2026](https://www.adaderana.lk/news/122552/cbsl-launches-online-complaint-management-system-for-financial-consumers) |
| 5 | **WhatsApp / Telegram in-app report** | The scammer's account | Report + block in the app; for a hijacked account, re-register the number and enable two-step verification | — |

**Pre-launch task:** fill the `directory` table with each licensed commercial bank's 24-hour fraud line from its official website, recording `verified_on` dates. Re-check it monthly.

**Note on CERT email:** CERT's FAQ mentions report@cert.gov.lk for social-media incidents, but its report-incident page says such cases must use the portal. The app and the bot should link to the portal.

## Automated complaint filing

Suraksha-Pay automates the complaint as well as the analysis. An agent picks the right body, writes the complaint and fills in the email or web form; the victim approves and submits. No Sri Lankan agency publishes an API for scam reports (checked 26 Nov 2026), so filing uses the same email addresses and portals a citizen would.

**Reporting channels and how far each can be automated**

| Body | Channel | Automation | Notes |
| --- | --- | --- | --- |
| User's bank | 24-hour phone line | None: tap-to-call button | Only the bank can freeze money in minutes; always first |
| Sri Lanka CERT | [Incident Reporting Portal](https://cert.gov.lk/report_incident) for financial scams and social media; report@cert.gov.lk for social media per the [FAQ](https://cert.gov.lk/faqs) | Agent pre-fills the form; user submits | Form fields, captcha and sign-in not yet checked by hand |
| Police CID cyber unit | dir.cid@police.gov.lk ([Newsfirst, Aug 2026](https://newsfirst.lk/2026/08/28/email-address-to-report-exploitative-social-media-groups-dir-cid-police-gov-lk)) | Agent drafts the email; user approves | Phone numbers stay in the directory table |
| Tell IGP (Police) | telligp.police.lk or telligp@police.gov.lk, in si / ta / en ([Newswire, Jun 2026](https://www.newswire.lk/5h9q)) | Draft email or pre-filled form | Forwarded to the local police station |
| CBSL | [reachus.cbsl.lk](https://reachus.cbsl.lk/), online with status tracking since 15 May 2026 | Agent drafts the escalation; user submits | Only after the bank fails to resolve the complaint |
| 118 Public Security | [118.pubsec.gov.lk](https://www.police.lk/?p=25590), photos and audio, tracking | Not used | Aimed at officials and organised crime, not scams |

**How the agent files a complaint**

1. **Route.** Scam type and `user_acted` pick the targets: hijacked account or phishing site → CERT; money lost or authority impersonation → CID; pyramid scheme or unresolved bank dispute → CBSL. The bank call comes first whenever money or credentials are involved.
2. **Build one complaint pack** from the analysis: timeline, extracted indicators, amounts, redacted screenshots. The user's name, NIC and phone number are collected only at this step.
3. **Email routes.** Gemini drafts the email in the target's language and the user reviews it in the app (or in the Telegram chat). It goes out from the user's own mail app (a mailto link) or from Suraksha-Pay with the user in CC, only after explicit consent.
4. **Portal routes.** A browser agent (Gemini Computer Use model, or Playwright) opens the form, fills every field, uploads evidence and stops. The user solves any captcha or OTP and presses Submit. The agent never bypasses a captcha.
5. **Track.** Each filing becomes a `referrals` row with its channel, external reference number and `sent_at`. A follow-up nudge goes out after 3–5 days; if the bank has not resolved it, the agent drafts the CBSL escalation.

The new `referrals` fields and the draft / approve / submit endpoints are in the data model and API tables.

**Guardrails for filing**

- The victim is the complainant: nothing is sent without their approval of the final text, since false reports carry legal risk.
- NIC and phone number go to an authority only with explicit consent for that filing (PDPA).
- The hackathon demo uses a team-hosted copy of the CERT form; no test data goes to real government portals.
- Portals change without notice: prefer a vision-driven agent over fixed selectors, and smoke-test each form weekly (pilot).
- Long term, become the intake channel: CERT or the CID receive cases straight from the officer dashboard (export or email digest), removing form filling altogether.

## Privacy, security and legal compliance

The main obligations of Sri Lanka's Personal Data Protection Act No. 9 of 2022 (processing and controller duties) are scheduled to start on 1 January 2027, a month after this document. Suraksha-Pay should therefore be PDPA-compliant from day one ([Wikipedia summary of the gazettes](<https://en.wikipedia.org/wiki/Personal_Data_Protection_Act_(Sri_Lanka)>)). The 2025 amendment (Act No. 22 of 2025) eased cross-border and cloud processing ([Biometric Update, Nov 2025](https://www.biometricupdate.com/202511/sri-lanka-nods-personal-data-protection-act-amendments)).

| Area | Requirement / risk | Design response |
| --- | --- | --- |
| Reading every incoming message | The app can see all SMS and WhatsApp notifications, including private chats, OTPs and bank alerts | The user opts in after a plain-language disclosure and picks which apps to watch. The on-device filter keeps ordinary messages on the phone and keeps no copy. Only redacted messages that need a check are sent. The app shows a count of messages that stayed on the phone, and watching can be paused at any time |
| Lawful basis and consent | Users send other people's numbers, names and screenshots | Analysis runs on legitimate interest (fraud prevention). Explicit opt-in before filing a report or sharing with any authority |
| Data minimisation | Screenshots may show balances, NIC numbers, OTPs | Auto-redact OTPs, PINs, full card and NIC numbers before storing; keep raw media 30 days, structured indicators longer |
| Data subject rights | Access, rectification, erasure, objection, review of automated decisions | "My data" and "Delete my data" in the app's settings (see *Identity and sign-in* for what is deleted); `/mydata` and `/delete` bot commands; officers can override any AI verdict |
| Breach notification | PDPA requires notifying the Authority and affected people | Incident runbook; encrypted storage; access logs |
| Cross-border transfer | LLM, OCR and ASR APIs may process data outside Sri Lanka | Choose providers with no-training / zero-retention terms; document the transfer basis; redact before sending |
| Officer access | Case data is sensitive | Role-based access (bank sees only its customers' referrals), MFA, audit log of every view and export |
| Penalties | Up to Rs 10 million for a first breach, doubling after | DPO named; data-protection impact assessment before pilot |

**WhatsApp platform policy.** From 15 January 2026, WhatsApp's Business Solution terms ban AI providers from offering *general-purpose* assistants. Businesses using AI to serve a specific purpose are still allowed ([TechCrunch, Oct 2025](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform)). Keep the bot narrowly about scam checking, refuse off-topic chat, and register it under a partner organisation (a bank, CERT or an NGO). Telegram has no such restriction. The app does not use WhatsApp's Business platform at all: it reads the notifications WhatsApp shows on the user's own phone, with the user's permission, and sends nothing through WhatsApp.

**Google Play policy.** The app does not request `READ_SMS` or `RECEIVE_SMS`, which Play limits to default SMS apps and a short list of exceptions. Notification access is a setting the user turns on in Android's own settings screen. Play's User Data policy still requires a prominent in-app disclosure before that step, saying what is read, what leaves the phone and why, plus a privacy policy. The hackathon demo installs the app from an APK, so a Play review is a pilot task.

**Security of the app and bot:** verify webhook signatures (Meta `X-Hub-Signature-256`, Telegram secret token); give each app install its own token, stored in Android's Keystore and iOS's Keychain, and rate-limit per token (Firebase App Check is the pilot step); never ask the user for an OTP; never put a Gemini key in the app; never open forwarded links from the server's own network without a sandbox; keep secrets in a vault.

## Competitive landscape and prior art

Forward-to-a-bot scam checkers already work at national scale elsewhere in Asia, and phone-level scam warnings exist for SMS on some phones. None that we found serves Sri Lanka, speaks Sinhala or Tamil, warns about WhatsApp messages automatically, or adds an "I already paid" emergency path with a case dashboard.

| Product | Country / channel | What it does | What Suraksha-Pay adds |
| --- | --- | --- | --- |
| [ScamShield Bot](https://www.scamshield.org.sg/about-bot) | Singapore, WhatsApp + Telegram (government) | Forward a message, get a scam check, report to police | Sinhala / Tamil, voice notes, emergency bank-first flow |
| [CheckMate](https://github.com/bettersg/checkMate) | Singapore, WhatsApp (non-profit, volunteers + GenAI) | Explains scam giveaways and misinformation | Officer dashboard, referrals to banks and authorities |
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

- [x] Nov 27, 2026 Text flow end to end on Telegram: message in, Gemini verdict out in Sinhala, Tamil and English (spec 001)
- [ ] Dec 1, 2026 App skeleton (Expo development build) on a real Android phone; Kotlin notification listener shows incoming SMS and WhatsApp text in the app; `/app/devices` and `/app/check` endpoints
- [ ] Dec 3, 2026 On-device filter and redaction, using patterns exported from `rules.py`; alert notification and verdict screen in Sinhala, Tamil and English; paste and share-sheet check
- [ ] Dec 4, 2026 Screenshots and voice notes through Gemini (bot, and shared into the app); emergency flow from the app's buttons and the bot; hotline directory filled and checked
- [ ] Dec 5, 2026 Team of 2 to 4 confirmed on the hackathon dashboard (teams lock at 11:59 PM)
- [ ] Dec 7, 2026 Dashboard inbox, case detail and trend chart; reports filed from the app and the bot; "My reports" list in the app; filing agent drafts CERT and CID complaints and fills a team-hosted copy of the CERT form
- [ ] Dec 9, 2026 100-sample test set scored, including the on-device filter; demo video recorded on a real phone; AI-tools list written
- [ ] Dec 10, 2026 Submission template, demo video and code submitted by 11:59 PM

### Team roles (four people)

| Role | Owns for the submission | Owns for the finals |
| --- | --- | --- |
| AI lead | Gemini prompts and JSON schema, rules engine and the on-device filter patterns, 100-sample test set, accuracy and filter figures | Accuracy slide and known failure cases |
| Backend | FastAPI service including the `/app` endpoints, Telegram bot, worker, PostgreSQL, indicator lookups, filing agent and the CERT form copy | Live-demo stability, WhatsApp sandbox |
| Mobile app and dashboard | React Native app (Kotlin notification module, filter, alerts, verdict and report screens); React dashboard kept to inbox, case detail and one trend chart | iPhone share-sheet path, campaign grouping view |
| Product, language and pitch | Sinhala and Tamil reply templates and app text, hotline directory, first-run disclosure text, demo video, submission template, AI-tools list | Pitch and partner outreach |

The app and the dashboard share TypeScript, React and the types in `src/lib/types.ts`, so one person can own both. With three people, the dashboard moves to Backend. With two, the AI lead also takes Product, language and pitch.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| False negative: a real scam marked "Low" | User loses money, trust collapses | Rules can only raise risk; never say "safe"; always append the OTP / PIN rule; officer spot-checks of Low verdicts |
| False positive on genuine bank messages | Users ignore real alerts; banks object | Allow-list of official bank sender IDs and domains; hard-negative test set; bank feedback loop |
| Wrong or outdated hotline sent in an emergency | Delay at the most critical moment | Directory table only, `verified_on` dates, monthly checks; bank-card-back number as the default instruction |
| Poor Sinhala / Tamil speech recognition | Wrong verdict on voice notes | Echo the transcript back for confirmation; ask for a screenshot if the user says the transcript is wrong |
| Gemini outage or timeout | A silent fallback gives wrong or invented details | Rules-only basic verdict, clearly labelled; no default values; 8-second timeout, then a Pro retry or the fallback; alert the team |
| Prompt injection inside scam text | Bot gives attacker-chosen advice | Content treated as data; templated guidance; output schema validation |
| Scammers impersonate Suraksha-Pay | A fake "Suraksha-Pay" asks for OTPs | Verified business badge; the app and the bot state "Suraksha-Pay will never ask for your OTP"; publish the official number via partners |
| On-device filter drops a real scam | The user gets no warning at all | Filter tuned for recall (≥ 98% of scams passed on, measured on the test set); the filter only decides "check or not" and never says "safe"; hard signals always pass |
| Notification text missing or partial (muted chat, open chat, grouped messages, images) | Scam arrives with no alert | Read `MessagingStyle` messages when present; state the limit in the app and the demo; share-sheet check as the backup |
| Phone maker's battery saver stops the listener | Alerts silently stop | First run asks for a battery-optimisation exception; home screen shows a red banner when Notification access or the listener is off |
| Users see the app as spying | Low installs, bad press | Plain-language disclosure, per-app toggles, "stayed on your phone" counter, no copy of skipped messages, open-source filter |
| Google Play rejects the app | No store listing for the pilot | No SMS permissions requested; prominent disclosure; privacy policy; APK install for the hackathon |
| Fake "Suraksha-Pay" APK spread by scammers | Malware posing as a scam guard | Publish the official download link only through partners; the app never asks for OTPs, PINs or bank logins |
| iPhone users get less protection | Uneven coverage | Paste / share check and the Telegram bot on iPhone; Message Filter extension in the pilot |
| WhatsApp policy / account ban (bot pilot) | Bot channel lost | Narrow, purpose-specific bot; partner-owned WABA; Telegram and the app as fallbacks |
| Privacy breach of case data | Legal (PDPA) and reputational harm | Redaction, encryption, RBAC, audit logs, retention limits |
| Cost of LLM / OCR / ASR at scale | Unsustainable | On-device filter keeps most messages away from Gemini; rules-first short-circuit; cache verdicts per indicator; Gemini Flash for triage, Gemini Pro only for ambiguous cases |
| Authorities don't adopt the dashboard | Reports go nowhere | Start with one bank or CERT pilot; export to their existing systems (CSV / email digest) |
| Government portal changes or adds a captcha | Filing agent cannot fill the form | Vision-based agent over fixed selectors; weekly form smoke test; fall back to a copy-ready complaint pack plus the portal link |
| Authorities reject agent-prepared complaints | Victims' reports ignored | The victim submits under their own name; agree the complaint format with CERT and the CID during the pilot |
| False, duplicate or unapproved complaints | Legal risk; wasted officer time | Approval of the final text required; one filing per target per case; nothing submitted without a user action |

## Demo script and pitch notes

One script serves both the submission demo video (due 10 Dec) and the finalists' stage slot on 3 Jan: three citizen scenarios on a real Android phone with the app installed (its screen mirrored), then the dashboard showing the cases just created. Timings assume four minutes; check the length the submission template allows.

1. **Hook (20 s).** "Last year online scam complaints to Sri Lanka Police doubled to 3,100. Most victims don't know whom to call in the first hour."
2. **Scenario A, Sinhala SMS, automatic (40 s).** A teammate sends a fake "BOC account suspended, click link" SMS to the demo phone. Nobody touches the phone. Within seconds a Suraksha-Pay alert appears in Sinhala: **High**, bank phishing, look-alike domain flagged, "do not click". Then a normal "see you at 6" SMS arrives, and no alert appears; the "stayed on your phone" counter goes up by one.
3. **Scenario B, emergency on WhatsApp in English (60 s).** A WhatsApp message asks for the "6-digit code to join the meeting". The alert appears; the user opens it and taps "I shared the code". The verdict goes to **Critical**: call your bank first (tap to call), then WhatsApp recovery steps, then the CERT portal and CID numbers, then "Report this?". The agent drafts the CERT complaint and fills the team-hosted copy of the CERT form; the user checks it, approves it and presses Submit, and "My reports" shows reference SP-2026-000042.
4. **Scenario C, Tamil voice note to the Telegram bot (50 s).** "Someone from CID called saying my account is in a money-laundering case…" Voice notes can't be read from notifications, so the user forwards it to the bot. The bot shows the transcript and replies in Tamil: **High**, authority impersonation, "Police never ask for OTP".
5. **Dashboard (60 s).** The three new cases appear live, with an AI summary, extracted indicators and a trend chart. Two demo cases share a domain and are grouped as one campaign.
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
