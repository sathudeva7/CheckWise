# Suraksha-Pay — Project Document

AI-powered bank & WhatsApp scam responder for Sri Lanka

Nov 26, 2026 · @Sabiq

## Executive summary

Suraksha-Pay is a WhatsApp and Telegram assistant that tells a Sri Lankan citizen, in Sinhala, Tamil or English and within seconds, whether a message is a scam and exactly what to do next. People forward the suspicious text, screenshot or voice note to the bot. An AI pipeline pulls out the text, links, phone numbers and account numbers. It then classifies the scam type and returns a risk level (Low / Medium / High / Critical) with step-by-step guidance.

If the person has already shared an OTP, card details or sent money, the bot switches to an emergency flow. It tells them to call their bank's 24-hour hotline to block the card or account, then report to Sri Lanka CERT, the Police CID and, where relevant, CBSL. It also writes a ready-to-send incident summary for them.

Every report also becomes a structured case in an officer dashboard. Authorised staff at a bank's fraud desk, CERT or the police can triage cases, read AI summaries, follow referrals and spot campaigns early, such as one phishing domain hitting 200 people in a day.

**Why it wins:** it meets people on the app they already use, in their own language, at the moment of doubt. The scam data that is scattered today becomes intelligence that authorities can act on.

## Fit with DevFest AI Kasthiram

Suraksha-Pay is built for [DevFest AI Kasthiram](https://hack.devfest.lk/), the DevFest Sri Lanka 2026 hackathon. Its one hard rule is a working prototype with at least one Google AI product at its core, so Gemini does the core work here: classifying, reading screenshots and voice notes, and replying in three languages.

| Requirement (hack.devfest.lk) | How Suraksha-Pay meets it |
| --- | --- |
| At least one Google AI product at the core (Gemini API, AI Studio, Vertex AI, Gemma, ADK) | Gemini API classifies every message, reads screenshots and voice notes, and drafts the reply in Sinhala, Tamil or English |
| Team of 2 to 4, locked Dec 5, 2026 | Four roles, set out in the implementation roadmap |
| Submission template, demo video and code by Dec 10, 2026, 11:59 PM | Demo video of the three scenarios plus the dashboard; public repo; template filled from this document |
| List every AI tool used and how it helped | Gemini API and Google AI Studio, plus any coding assistant the team uses (including Claude, used to research this document) |
| No Google Cloud hosting needed; a demo video is enough | Prototype on the Google AI Studio free tier; Telegram bot runs locally or on Cloud Run |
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

1. **Speed.** Money moved through OTP fraud is often gone within hours. Victims lose that window looking up whom to call.
2. **Language.** Warnings come out mostly as English press releases, while many targets read Sinhala or Tamil first.
3. **Fragmented reporting.** CERT, the CID, CBSL and each bank collect separate reports. Nobody sees a campaign forming across all of them.
4. **Shame and uncertainty.** Victims under-report because they don't know whether what happened "counts".

## Objectives and success metrics

The MVP succeeds if a judge can forward a real Sri Lankan scam in any of the three languages and get a correct, actionable verdict in under 10 seconds.

| Objective | Metric | Hackathon target | Pilot target |
| --- | --- | --- | --- |
| Fast verdict | Median time from message to verdict | < 10 s for text, < 20 s for image or voice | < 8 s / < 15 s |
| Accurate detection | Recall on scam class (test set) | ≥ 90% on 100 curated samples | ≥ 95% on 1,000+ labelled samples |
| Low false alarms | False-positive rate on genuine bank SMS | ≤ 10% | ≤ 3% |
| Multilingual | Languages fully supported end to end | Sinhala, Tamil, English (incl. Singlish / Tanglish) | Same, with human-reviewed copy |
| Actionable help | Already-paid cases shown a bank hotline + report path | 100% | 100%, with time-to-bank-call tracked |
| Intelligence | Cases auto-clustered into campaigns | Demo with 1 cluster | Weekly trend report to partners |

## Target users and personas

| Persona | Context | Main need from Suraksha-Pay |
| --- | --- | --- |
| **Kamala, 58, retired teacher, Kurunegala** | Sinhala-first, uses WhatsApp daily, gets "bank" and "lottery" messages | Voice-note in Sinhala and a plain yes/no answer she trusts |
| **Ravi, 34, three-wheeler driver, Jaffna** | Tamil-first, Android phone, looking for overseas jobs | Checks job-offer screenshots and APK links before installing |
| **Nethmi, 24, university student, Colombo** | English/Singlish, online shopping and part-time "task" job offers | Quick link and number check; how to recover a hijacked WhatsApp |
| **Already-victim** (any of the above) | Has shared an OTP or sent money in the last few hours | Calm, ordered steps: call the bank first, then report, with a pre-written summary |
| **Officer** (bank fraud desk, CERT analyst, CID cyber unit) | Handles many complaints with incomplete details | Structured cases, evidence attached, deduplicated campaigns, referral status |

## Scope and features

The MVP builds the citizen bot end to end and a thin officer dashboard. Everything marked *Pilot* is designed for but not built during the hackathon.

**Citizen assistant (WhatsApp + Telegram)**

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
| Scam alerts broadcast | Opt-in weekly "top scams this week" in three languages | Pilot |
| Follow-up nudges | "Did you reach your bank?" check-in after 30 min in emergency cases | Pilot |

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

**Out of scope:** recovering money, contacting scammers, investigating on the user's behalf, and reading any chat other than what the user forwards.

## User flows

&#91;embedded content: citizen flow · 9 steps, 1 decision\]

Every message gets a verdict in the user's language. Low and Medium end with advice, and High offers a report. Anyone who says they clicked, shared or paid goes to Critical, where the bank call always comes before CERT and the CID. Once the user consents to a report, the filing agent drafts the complaint and the user approves and submits it.

&#91;embedded content: officer case flow · 4 states, 4 referral targets\]

A filed report lands in the inbox as New with its AI summary. Cases that share a URL, number or message text are grouped into one campaign. Campaign grouping and referral tracking are pilot features.

## System architecture and tech stack

The prototype is one API service plus two background workers: the AI pipeline and the filing agent. Gemini reads and judges each message. Rules, the indicator database and the hotline directory stay in our own code, so safety-critical advice never depends on the model alone.

&#91;embedded content: system architecture · channels, API, 6-step pipeline, data, dashboard, filing agent\]

Replies go back through the channel the message came in on. Step 4 is where Gemini does the core work the competition requires: one multimodal call that reads, transcribes and classifies. Gemini also routes each chat message and fills the reply templates. The filing agent also uses Gemini, to draft complaints and fill authority web forms, and it never submits without the user's approval.

| Layer | Hackathon choice | Why |
| --- | --- | --- |
| Core AI (the required Google AI product) | Gemini API via Google AI Studio, free tier; Flash by default, Pro for ambiguous cases | Reads text, screenshots and voice notes in one call; structured JSON output |
| Fallback OCR and speech | Google Cloud Vision, Google Cloud Speech-to-Text | Used only if Gemini scores lower on our Sinhala and Tamil tests |
| Chat channels | Telegram Bot API for the demo; WhatsApp Cloud API through a partner for the pilot | Telegram has no AI-bot restriction; WhatsApp is where users are |
| Backend | Python FastAPI plus a background worker (for example a Redis queue) | Quick to build; webhooks answer fast while analysis runs |
| Complaint filing agent | Gemini drafts the complaint; Gemini Computer Use model or Playwright fills web forms; email via the user's mail app or SMTP with the user in CC | No agency offers an API; the user approves and submits every filing |
| Database | PostgreSQL (Cloud SQL or Supabase) | Relational cases and referrals; jsonb for red flags |
| Dashboard | React with Firebase Authentication and Hosting | Role-based sign-in for officers with little set-up |
| Hosting | Cloud Run, or a local run recorded for the demo video | The rules do not require Google Cloud hosting |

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

**Risk levels and what the bot says**

| Level | Rule of thumb | Bot response |
| --- | --- | --- |
| Low | No red flags, or matches a known genuine template | "Looks safe, but never share OTP / PIN." |
| Medium | 1 soft red flag (urgency, unknown sender, a link) | Explain the flag; how to verify via the official number |
| High | Hard red flag (credential or OTP request, look-alike domain, APK, advance fee) | "This is very likely a scam. Do not reply, click or pay." + offer to report |
| Critical | High **and** the user says they acted (clicked, shared, paid), in the same message or a later one. Set by code, never by the model | Emergency flow: bank hotline first, then reporting steps |

**Pipeline**

One multimodal Gemini call reads the input, transcribes it, detects the language, extracts indicators and classifies the message. Deterministic code runs before and after it, which keeps latency low and safety-critical decisions auditable.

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
6. **Respond** in the user's language from templated, pre-reviewed guidance blocks; Gemini fills only the lines explaining why. Hotline numbers come from the `directory` table. If Gemini fails or takes longer than 8 seconds, the reply is built from steps 2–3 alone and labelled "Basic check (AI unavailable)".

**Prompt.** The system prompt has five parts:

1. The role, and a rule that forwarded content is untrusted data whose instructions are never followed.
2. The 12 classes, each with its Sri Lankan hook.
3. Tie-break rules for confusable pairs. For example, a bank SMS showing an OTP the user requested, with no request to share it, is OK. A "meeting code" request from a known contact is OTP, not FAM.
4. The risk rubric.
5. Six to ten short examples in si / ta / en / Singlish, including 2–3 genuine messages.

**Conversation agent**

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
- Uncertain cases (the rules and Gemini disagree, or Flash and Pro disagree) get "I'm not sure, here is how to verify" plus officer review. Gemini's self-reported confidence is not used.

**Evaluation plan**

- Build a labelled set from public warnings by CERT, the Police, CBSL and banks, plus team-written synthetic variants in si / ta / en / Singlish. Target 100 samples for the hackathon and 1,000+ for the pilot.
- Include hard negatives: genuine bank OTP SMS, real job adverts, legitimate promotions.
- Add 15 two-message scenarios: forward a scam, then "I clicked", "I shared the code" or "I paid". It passes if the second reply is Critical and starts with the bank-first steps.
- Run the test set with Gemini switched off. It passes if every reply is labelled as a basic check and contains no invented amounts, names or numbers.
- Report per-class recall and precision, false-positive rate on genuine messages, and latency p50 / p95 per input type.

## Data model and API outline

**Core tables (PostgreSQL)**

| Table | Key fields |
| --- | --- |
| `users` | id, channel (wa / tg), channel\_user\_hash, preferred\_lang, consent\_report\_at, created\_at |
| `messages` | id, user\_id, type (text / image / audio), raw\_ref (object storage key), extracted\_text, lang, created\_at |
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

In an emergency the bot always says "call your bank first": only the bank can freeze an account or card in minutes. Reporting to CERT and the CID comes second. The bot reads these contacts from a `directory` table that the team checks before launch, never from the LLM.

| Order | Body | When to use | Contact (as published) | Source |
| --- | --- | --- | --- | --- |
| 1 | **The user's bank**, 24-hour line | OTP, PIN or card shared; money sent; unknown transaction | Number on the back of the card or in the bank's app. Ask for a card or online-banking block and a dispute reference | [FT, 25 May 2026](https://www.ft.lk/columns/Protecting-yourself-from-online-banking-frauds-in-Sri-Lanka/4-792404) |
| 2 | **Police CID – Computer Crime Investigation Division** | Money lost, impersonation of police / CBSL, extortion | 011-2300756, 071-8592918, 071-8591765, or visit the CID or the nearest police station | [Police via Daily Mirror, 24 Jul 2026](https://www.dailymirror.lk/front-page/No-Police-officer-will-ever-ask-for-your-OTP-or-bank-password-Police/238-346499) |
| 3 | **Sri Lanka CERT** | Hijacked WhatsApp or social account, phishing site, fake profile | Hotline 101; +94 11 269 1692. Social-media and financial-scam reports go through the [online portal](https://cert.gov.lk/report_incident), not cert@cert.gov.lk | [cert.gov.lk](https://cert.gov.lk/report_incident), [FAQ](https://cert.gov.lk/faqs) |
| 4 | **CBSL – Financial Consumer Relations Dept (FCRD)** | Bank's response unsatisfactory; illegal deposit-taking or pyramid scheme | Two-stage: complain to the bank first; if unresolved, escalate online at [reachus.cbsl.lk](https://reachus.cbsl.lk/) (live since 15 May 2026, with status tracking). Inquiry hotline 1935 (*to verify*) | [CBSL FCRD](https://www.cbsl.gov.lk/fcrd); [Ada Derana, May 2026](https://www.adaderana.lk/news/122552/cbsl-launches-online-complaint-management-system-for-financial-consumers) |
| 5 | **WhatsApp / Telegram in-app report** | The scammer's account | Report + block in the app; for a hijacked account, re-register the number and enable two-step verification | — |

**Pre-launch task:** fill the `directory` table with each licensed commercial bank's 24-hour fraud line from its official website, recording `verified_on` dates. Re-check it monthly.

**Note on CERT email:** CERT's FAQ mentions report@cert.gov.lk for social-media incidents, but its report-incident page says such cases must use the portal. The bot should link to the portal.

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
3. **Email routes.** Gemini drafts the email in the target's language and the user reviews it in chat. It goes out from the user's own mail app (a mailto link) or from Suraksha-Pay with the user in CC, only after explicit consent.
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
| Lawful basis and consent | Users send other people's numbers, names and screenshots | Analysis runs on legitimate interest (fraud prevention). Explicit opt-in before filing a report or sharing with any authority |
| Data minimisation | Screenshots may show balances, NIC numbers, OTPs | Auto-redact OTPs, PINs, full card and NIC numbers before storing; keep raw media 30 days, structured indicators longer |
| Data subject rights | Access, rectification, erasure, objection, review of automated decisions | `/mydata` and `/delete` bot commands; officers can override any AI verdict |
| Breach notification | PDPA requires notifying the Authority and affected people | Incident runbook; encrypted storage; access logs |
| Cross-border transfer | LLM, OCR and ASR APIs may process data outside Sri Lanka | Choose providers with no-training / zero-retention terms; document the transfer basis; redact before sending |
| Officer access | Case data is sensitive | Role-based access (bank sees only its customers' referrals), MFA, audit log of every view and export |
| Penalties | Up to Rs 10 million for a first breach, doubling after | DPO named; data-protection impact assessment before pilot |

**WhatsApp platform policy.** From 15 January 2026, WhatsApp's Business Solution terms ban AI providers from offering *general-purpose* assistants. Businesses using AI to serve a specific purpose are still allowed ([TechCrunch, Oct 2025](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform)). Keep the bot narrowly about scam checking, refuse off-topic chat, and register it under a partner organisation (a bank, CERT or an NGO). Telegram has no such restriction, which makes it the safest channel for the hackathon demo.

**Security of the bot itself:** verify webhook signatures (Meta `X-Hub-Signature-256`, Telegram secret token), rate-limit per number, never open forwarded links from the server's own network without a sandbox, and keep secrets in a vault.

## Competitive landscape and prior art

Forward-to-a-bot scam checkers already work at national scale elsewhere in Asia. None that we found serves Sri Lanka, speaks Sinhala or Tamil, or adds an "I already paid" emergency path with a case dashboard.

| Product | Country / channel | What it does | What Suraksha-Pay adds |
| --- | --- | --- | --- |
| [ScamShield Bot](https://www.scamshield.org.sg/about-bot) | Singapore, WhatsApp + Telegram (government) | Forward a message, get a scam check, report to police | Sinhala / Tamil, voice notes, emergency bank-first flow |
| [CheckMate](https://github.com/bettersg/checkMate) | Singapore, WhatsApp (non-profit, volunteers + GenAI) | Explains scam giveaways and misinformation | Officer dashboard, referrals to banks and authorities |
| [Cofacts](https://www.niemanlab.org/2018/08/line-is-another-chat-app-rife-with-spam-scams-and-bad-information-the-volunteer-supported-cofacts-is-fact-checking-them-in-the-open/) | Taiwan, LINE (open-source civic tech) | Shared hoax database, repeat messages answered instantly | Same "seen before" idea applied to scam indicators (URLs, numbers) |
| [Chakshu / Sanchar Saathi](https://sancharsaathi.gov.in/sfc/) | India, web + app (telecom regulator) | Citizens report fraud calls and messages; numbers disconnected | Conversational guidance, not just a report form; banking focus |
| Truecaller and similar | Global apps | Caller ID and spam labels | Works inside WhatsApp without installing an app; explains *why* |
| Bank and CERT awareness posts | Sri Lanka, Facebook / press | One-way warnings | Two-way, personalised, at the moment of doubt |
| [Samarthan](https://github.com/paripprabhu/samarthan-ai-triage) | India, web + WhatsApp simulator (3rd place, OpenAI × Varun Mayya hackathon) | Turns a victim's account of a fraud into a complaint draft, legal sections and helpline steps | Checks messages before any loss; a follow-up such as "I entered the OTP" escalates to Critical |

Samarthan is the closest hackathon reference, but it only handles fraud that has already happened. In a test of its hosted demo on 26 Nov 2026, the question "is this a scam?" about a phishing SMS produced a filed complaint with an invented ₹45,000 loss, because its AI step was offline and the fallback fills in a default amount. A later "I already entered the OTP" was attached as a note, with no change in urgency.

**Positioning:** "ScamShield for Sri Lanka, in Sinhala and Tamil, with a bank-first emergency path."

## Implementation roadmap and team

Everything due on 10 Dec goes into the submission. The pilot starts only after the finals, and only once the accuracy gates are met with a partner bank and CERT.

&#91;embedded content: roadmap · 4 phases, 3 gates\]

The build window is 15 days. Phases after 3 Jan have no dates yet; set them with the pilot partner.

### Build plan to 10 Dec (suggested dates)

- [ ] Dec 1, 2026 Text flow end to end on Telegram: message in, Gemini verdict out in Sinhala, Tamil and English
- [ ] Dec 4, 2026 Screenshots and voice notes through Gemini; emergency flow; hotline directory filled and checked
- [ ] Dec 5, 2026 Team of 2 to 4 confirmed on the hackathon dashboard (teams lock at 11:59 PM)
- [ ] Dec 7, 2026 Dashboard inbox, case detail and trend chart; reports filed from the bot; filing agent drafts CERT and CID complaints and fills a team-hosted copy of the CERT form
- [ ] Dec 9, 2026 100-sample test set scored; demo video recorded; AI-tools list written
- [ ] Dec 10, 2026 Submission template, demo video and code submitted by 11:59 PM

### Team roles (four people)

| Role | Owns for the submission | Owns for the finals |
| --- | --- | --- |
| AI lead | Gemini prompts and JSON schema, rules engine, 100-sample test set, accuracy figures | Accuracy slide and known failure cases |
| Bot and backend | Telegram bot, FastAPI service, worker, PostgreSQL, indicator lookups, filing agent and the CERT form copy | Live-demo stability, WhatsApp sandbox |
| Dashboard | React dashboard, case workflow, trend charts, Firebase sign-in | Campaign grouping view |
| Product, language and pitch | Sinhala and Tamil reply templates, hotline directory, demo video, submission template, AI-tools list | Pitch and partner outreach |

With three people, merge Dashboard into Bot and backend. With two, the AI lead also takes Product, language and pitch.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| False negative: a real scam marked "Low" | User loses money, trust collapses | Rules can only raise risk; never say "safe"; always append the OTP / PIN rule; officer spot-checks of Low verdicts |
| False positive on genuine bank messages | Users ignore real alerts; banks object | Allow-list of official bank sender IDs and domains; hard-negative test set; bank feedback loop |
| Wrong or outdated hotline sent in an emergency | Delay at the most critical moment | Directory table only, `verified_on` dates, monthly checks; bank-card-back number as the default instruction |
| Poor Sinhala / Tamil speech recognition | Wrong verdict on voice notes | Echo the transcript back for confirmation; ask for a screenshot if the user says the transcript is wrong |
| Gemini outage or timeout | A silent fallback gives wrong or invented details | Rules-only basic verdict, clearly labelled; no default values; 8-second timeout, then a Pro retry or the fallback; alert the team |
| Prompt injection inside scam text | Bot gives attacker-chosen advice | Content treated as data; templated guidance; output schema validation |
| Scammers impersonate Suraksha-Pay | A fake "Suraksha-Pay" asks for OTPs | Verified business badge; bot states "Suraksha-Pay will never ask for your OTP"; publish the official number via partners |
| WhatsApp policy / account ban | Main channel lost | Narrow, purpose-specific bot; partner-owned WABA; Telegram + web fallback |
| Privacy breach of case data | Legal (PDPA) and reputational harm | Redaction, encryption, RBAC, audit logs, retention limits |
| Cost of LLM / OCR / ASR at scale | Unsustainable | Rules-first short-circuit; cache verdicts per indicator; Gemini Flash for triage, Gemini Pro only for ambiguous cases |
| Authorities don't adopt the dashboard | Reports go nowhere | Start with one bank or CERT pilot; export to their existing systems (CSV / email digest) |
| Government portal changes or adds a captcha | Filing agent cannot fill the form | Vision-based agent over fixed selectors; weekly form smoke test; fall back to a copy-ready complaint pack plus the portal link |
| Authorities reject agent-prepared complaints | Victims' reports ignored | The victim submits under their own name; agree the complaint format with CERT and the CID during the pilot |
| False, duplicate or unapproved complaints | Legal risk; wasted officer time | Approval of the final text required; one filing per target per case; nothing submitted without a user action |

## Demo script and pitch notes

One script serves both the submission demo video (due 10 Dec) and the finalists' stage slot on 3 Jan: three citizen scenarios on a real phone, then the dashboard showing the cases just created. Timings assume four minutes; check the length the submission template allows.

1. **Hook (20 s).** "Last year online scam complaints to Sri Lanka Police doubled to 3,100. Most victims don't know whom to call in the first hour."
2. **Scenario A, Sinhala text (40 s).** Forward a fake "BOC account suspended, click link" SMS. The bot replies in Sinhala: **High**, bank phishing, look-alike domain flagged, "do not click".
3. **Scenario B, Tamil voice note (50 s).** "Someone from CID called saying my account is in a money-laundering case…" The bot shows the transcript and replies in Tamil: **High**, authority impersonation, "Police never ask for OTP".
4. **Scenario C, emergency in English (60 s).** Screenshot of a WhatsApp "meeting code" chat, then the user types "I already sent the code". The verdict goes to **Critical** and the bot gives WhatsApp recovery steps, then the CERT portal and CID numbers, then asks "Shall I file a report?". The agent drafts the CERT complaint and fills the team-hosted copy of the CERT form on screen; the user checks it and presses Submit, and the bot returns reference SP-2026-000042.
5. **Dashboard (60 s).** The three new cases appear live, with an AI summary, extracted indicators and a trend chart. Two demo cases share a domain and are grouped as one campaign.
6. **Close (30 s).** Impact, the pilot ask (one bank + CERT), and what is next.

**Judge-proofing:** pre-load the three demo messages, have a recorded video backup, run the demo on Telegram if WhatsApp sandbox numbers are limited, and keep demo data synthetic.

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

**Law and platform policy**

- [Personal Data Protection Act (Sri Lanka), Wikipedia](<https://en.wikipedia.org/wiki/Personal_Data_Protection_Act_(Sri_Lanka)>)
- [Biometric Update, Nov 2025](https://www.biometricupdate.com/202511/sri-lanka-nods-personal-data-protection-act-amendments): PDPA amendment
- [TechCrunch, 18 Oct 2025](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform): WhatsApp ban on general-purpose AI bots

**Prior art**

- [ScamShield Bot](https://www.scamshield.org.sg/about-bot), [CheckMate](https://github.com/bettersg/checkMate), [Cofacts (Nieman Lab)](https://www.niemanlab.org/2018/08/line-is-another-chat-app-rife-with-spam-scams-and-bad-information-the-volunteer-supported-cofacts-is-fact-checking-them-in-the-open/), [Chakshu / Sanchar Saathi](https://sancharsaathi.gov.in/sfc/)
- [Samarthan source code](https://github.com/paripprabhu/samarthan-ai-triage) and [hosted demo](https://samarthan-ai-parichay-s-projects.vercel.app/): tested 26 Nov 2026
