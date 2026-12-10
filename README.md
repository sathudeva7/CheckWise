# CheckWise

**A scam alarm on your phone for Sri Lanka.** CheckWise warns you, in Sinhala, Tamil or English,
when an SMS or WhatsApp message you just received is a scam, and tells you what to do next. If you
have already clicked, shared a code or paid, it tells you to call your bank first, then helps you
file a complaint that lands in a desk for the authorities.

Built with the **Gemini API** (Google AI Studio) by team404 for
[DevFest AI Kasthiram](https://hack.devfest.lk/) (DevFest Sri Lanka 2026).

- **Demo video:** https://drive.google.com/file/d/1ChiQhZsDxKi3evTz97TwhvAG4AxoCr1h/view?usp=drive_link
- **APK Link:** https://drive.google.com/file/d/1AfAMiXWtKoLwe4l4R35BxsI7hrVU68Dh/view?usp=drive_link
- **Gov Portal:** https://preeminent-zuccutto-2fc5ff.netlify.app/signin
- **Architecture:** [`docs/architecture.png`](docs/architecture.png)
- **Full design:** [`docs/project-document.md`](docs/project-document.md)
- **AI tools we used to build it:** [`AI_TOOLS.md`](AI_TOOLS.md)

## The problem

Online scam complaints to Sri Lanka Police doubled in a year, from 1,528 in 2024 to 3,100 in 2025
([Daily Mirror](https://www.dailymirror.lk/news/Online-scams-doubles-in-a-year-police-increase-crackdowns/239-330185)),
and Sri Lanka CERT logged more than 12,650 cyber complaints in 2025
([Ada Derana](https://adaderana.lk/news.php?nid=116652)). The common scams are fake bank links,
"share the 6-digit code" WhatsApp takeovers, fake police officers and malicious `.apk` files.

People usually ask "is this a scam?" only after they have clicked. Warnings come out mostly in
English, and victims lose hours working out whom to call while the money moves. Reports go
separately to the police, CERT, the central bank and each bank, so nobody sees a campaign forming.

## What it does

1. **A message arrives.** On Android the app reads the notification from the SMS, WhatsApp and
   Viber apps the user turned on. It skips saved contacts, and needs no SMS permission. On iPhone,
   where no app can read messages, a Shortcuts automation runs the app's "Check message" action for
   each SMS. On any phone you can also paste a message or share it into the app.
2. **The phone filters first.** A filter on the phone (the server's own patterns plus a small
   classifier) decides whether the message needs a check. Ordinary messages never leave the phone.
   Suspicious ones are masked on the phone (one-time codes, passwords, card and NIC numbers) before
   they are sent.
3. **Gemini checks it.** The server masks the message again, pulls out links, numbers and amounts,
   runs our scam rules, and asks Gemini for the scam type, risk and warning signs (one call, 8 s
   limit). Code then checks Gemini's answer before anyone sees it.
4. **The alert.** High or Critical risk gives a pop-up alert. The verdict is in the user's
   language and shows the risk (Low to Critical), the scam type, the warning signs and the next
   step.
5. **"I already did it."** The verdict becomes Critical. The app gives the bank's 24-hour number
   first, then steps for that scam type. It can also email one family member the user chose.
6. **Complaint.** An AI helper asks only for what is missing, and the user confirms every value
   and approves the final statement. The complaint becomes a ticket in the **Authority Desk**, a
   web portal where an admin sees the statement, an AI summary and other tickets that share a link
   or number. The citizen follows the status in "My reports".

## How we use Google AI

| Product | What it does | Where |
| --- | --- | --- |
| **Gemini API** (Flash model, via Google AI Studio) | Reads the masked message in Sinhala, Tamil, English, Singlish or Tanglish and returns the scam type, risk, warning signs and language as JSON held to a fixed schema (`responseSchema`) | [`backend/app/pipeline/analyse.py`](backend/app/pipeline/analyse.py), prompt in [`backend/app/prompts/`](backend/app/prompts/) |
| Gemini API | In a complaint: proposes field values from the user's answers (each with the quote it came from), drafts the statement with placeholders only, and writes a short summary for the desk admin | [`backend/app/complaints/`](backend/app/complaints/) |
| Gemini API | Generated and labelled the practice messages the phone classifier was trained on | [`eval/classifier/generate.py`](eval/classifier/generate.py) |
| Google AI Studio | API keys and prompt testing; the free tier runs the prototype | |
| TensorFlow / Keras | Trains the phone classifier (character n-grams), exported as plain weights that run in TypeScript on the phone | [`eval/classifier/train.py`](eval/classifier/train.py), [Colab notebook](eval/classifier/train_colab.ipynb) |

**Why Gemini:** one call reads all three languages and mixed scripts, and gives JSON that code can
check. **How we keep it honest:** Gemini never decides alone.
[`pipeline/guard.py`](backend/app/pipeline/guard.py) stops the model from setting Critical or
lowering a risk our rules raised, and drops any warning sign that is not in the message. Phone
numbers and links in replies come only from a reviewed directory
([`data/directory.json`](backend/app/data/directory.json)), never from the model. We score each
part on its own test set: see [How we test it](#how-we-test-it).

## Architecture

![Architecture](docs/architecture.png)

- **Mobile app** ([`mobile/`](mobile/)): React Native (Expo dev build), TypeScript. One small Kotlin
  module reads notifications on Android; small Swift pieces add the share target and the Shortcuts
  action on iPhone. The filter, masking and classifier run on the phone.
- **Backend** ([`backend/`](backend/)): Python FastAPI, one service. The check pipeline is
  redact → extract + rules → analyse (Gemini) → guard → reply. It also serves the complaint API,
  the family alert and the Authority Desk API. PostgreSQL (SQLAlchemy, Alembic), Redis for rate
  limits. It runs on Cloud Run.
- **Authority Desk** ([`dashboard/`](dashboard/)): React, Vite and TypeScript, with Firebase
  Authentication for sign-in. It is a demo portal and shows a demo notice on every page.
- **Data** ([`backend/app/data/`](backend/app/data/)): reviewed contacts, bank domains, scam
  types, reply templates in three languages, complaint routing and next-step playbooks.

## What works today, and what does not

**Works end to end:** automatic alerts on Android (SMS, WhatsApp, Viber; also when the app is
closed); paste and share on Android and iPhone; the iPhone Shortcuts automation; the on-device
filter, masking and classifier; the Gemini check with rules and guard, in three languages; the
"I already did it" path with bank-first steps; the AI complaint helper; Authority Desk tickets,
status, notes and the AI summary; "My reports"; the family alert email; "Delete my data".

**Not built, or mocked:**
- Nothing is sent to a real bank, CERT or the police. The Authority Desk plays their role for the
  competition, and the real filing worker is a stub.
- No domain-age, Safe Browsing or "seen before" lookups yet (the `enrich` step is a stub).
- Text only: screenshots and voice notes are not checked.
- The Sinhala and Tamil app text is a draft that still needs review by native speakers.
- Our test messages are written by us or generated, not collected from real phones, and the set
  for the full Gemini check is small (see [How we test it](#how-we-test-it)).
- Android 15 and later hide one-time-code messages from other apps, so some "share the code"
  scams arrive unseen.

## How we test it

Each part has its own test set. The Gemini figures are from 9 Dec 2026; the phone figures are for
the model shipped on 7 Dec 2026.

| What is tested | Test set | Result |
| --- | --- | --- |
| The full check: Gemini, rules and guard | 19 labelled samples in [`eval/samples/`](eval/samples/): 11 scams, 7 genuine messages that look risky, and 1 two-message "I already did it" case | 91–100% of scams caught and 0–14% false alarms on the 18 single messages, over three runs |
| The phone's filter and classifier, as shipped | 150 cross-check messages in [`eval/crosscheck/`](eval/crosscheck/): 75 scams and 75 genuine, in English, Sinhala, Tamil, Singlish and Tanglish, never used in training | 75 of 75 scams are sent for a check, and 50 of them get the instant warning. 64 of 75 genuine messages stay on the phone; 3 genuine ones get a wrong instant warning |
| The phone classifier's training | 3,084 practice messages in [`eval/messages/`](eval/messages/), generated and labelled by Gemini | On 602 practice messages held out of training: 98% of scams caught, 11% false alarms. A practice score, not a real one |
| The complaint helper | 20 scripted conversations in [`eval/complaints/`](eval/complaints/) | Checks the facts captured, and that nothing is invented in the statement |
| The code | Over 400 backend tests, plus app and dashboard tests | Pass; CI runs the backend tests on every pull request |

What these numbers do not show: none of the messages are real ones from people's phones. The 150
cross-check messages were written with an AI assistant, and the phone's 0.20 send threshold was
picked on those same 150, so its result there is on the generous side. The next step is a test on
real, labelled messages.

## Risks and safeguards

| Risk | What we do |
| --- | --- |
| Privacy: the app reads messages | Ordinary messages never leave the phone; suspicious ones are masked on the phone and again on the server before Gemini or the database. Contacts are only checked with a yes or a no, never copied. Complainants' name, NIC and phone are encrypted, and every view is logged |
| The AI gets it wrong | Rules and code checks (the guard) sit around Gemini; the model cannot set Critical or lower a risk. When Gemini fails or is slow, the reply is the rules-only check, labelled "Basic check (AI unavailable)" |
| A scam is missed | The phone never says a message is "safe" because the filter skipped it. The filter is tuned to send anything doubtful for a check |
| Invented facts in a complaint | Gemini only proposes values with a quote; the user confirms each one and approves the final text. The submit must carry the approved text's hash. Code, not the model, picks the departments |
| Wrong phone number in advice | All numbers and links come from a reviewed directory with a source for each entry |
| Prompt injection in a forwarded message | The message is treated as data, never as instructions |

## What makes it different

Scam checkers such as Singapore's ScamShield bot need you to suspect a message and forward it.
CheckWise warns **before** you click, **without** you forwarding anything, in **Sinhala and
Tamil**. It also covers WhatsApp, and adds the "I already paid" bank-first path and a complaint
desk for the authorities. More in
[`docs/project-document.md`](docs/project-document.md#competitive-landscape-and-prior-art).

## Run it

You need [uv](https://docs.astral.sh/uv/), Node.js 22 with [pnpm](https://pnpm.io/), and Docker.
For the app: JDK 17 and the Android SDK with an emulator or a phone with USB debugging
([Expo's Android setup](https://docs.expo.dev/get-started/set-up-your-environment/)).

### 1. Backend

```bash
git clone https://github.com/sathudeva7/hackfest.git && cd hackfest
cp .env.example .env        # add GEMINI_API_KEY and GEMINI_FLASH_MODEL from Google AI Studio
docker compose up -d        # Postgres on 5432, Redis on 6380
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload       # API on http://localhost:8000
```

Without a Gemini key the API still answers, with the labelled rules-only check. Try it:

```bash
curl -s localhost:8000/analyse -H 'content-type: application/json' \
  -d '{"text":"BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"}'
```

For complaints and the family alert, also set `IDENTITY_KEY` (the command to make one is in
`.env.example`), and set `SMTP_*` and `MAIL_FROM` for the email.

### 2. Authority Desk

For a local sign-in without Firebase, set `DESK_AUTH=dev` in `.env` and restart the API, then:

```bash
cd backend && uv run python scripts/seed_desk.py      # fake admins and sample tickets
cd ../dashboard
cp .env.example .env.local                            # set VITE_DESK_AUTH=dev
pnpm install
pnpm dev                                              # http://localhost:5173, sign in as dev-admin-1
```

### 3. Mobile app (Android)

```bash
cd mobile
pnpm install
adb reverse tcp:8000 tcp:8000      # the phone or emulator reaches the local API
adb reverse tcp:8081 tcp:8081      # and the dev server
pnpm android                       # builds and installs the app (the first build is slow)
```

In the app, finish setup: choose a language, turn on Notification access, pick Messages or
WhatsApp, and allow Contacts and alerts. Then send a test SMS to the emulator:

```bash
adb emu sms send 0779876543 "BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top"
```

A scam alert pops up within seconds. More tests are in [`mobile/README.md`](mobile/README.md).

To get an APK to install on any Android phone, run
`npx eas-cli@latest build --platform android --profile preview` from `mobile/` (needs an Expo
account). Set `EXPO_PUBLIC_API_URL` to an HTTPS API address first.

### 4. iPhone

iPhone builds need Xcode 26, so we build them in the cloud with EAS:
`npx eas-cli@latest build --platform ios --profile preview` (from `mobile/`, with an HTTPS
`EXPO_PUBLIC_API_URL`). For the Shortcuts automation setup, see
[`specs/003-iphone-message-checks/quickstart.md`](specs/003-iphone-message-checks/quickstart.md).

## Tests and checks

```bash
cd backend && uv run pytest && uv run ruff check . && uv run pyright
cd dashboard && pnpm lint && pnpm test && pnpm build
cd mobile && pnpm typecheck && pnpm test
uv run --project backend python eval/score.py              # accuracy on the labelled set (repo root)
uv run --project backend python eval/complaints/score.py   # the complaint helper (repo root)
```

Add `--gemini-off` to either `eval` command to score the rules-only check without a key. CI runs
the backend tests, linters and type checks, the rules-only eval and the dashboard build on every
pull request.

## Repo map

```
backend/app/pipeline/    redact → extract + rules → enrich (stub) → analyse (Gemini) → guard → respond
backend/app/complaints/  routing, the AI complaint helper, statement guard, encrypted identity
backend/app/family/      family alert email
backend/app/api/         FastAPI routes: /app (phone), /complaints, /desk, /analyse
backend/app/data/        reviewed contacts, templates (si, ta, en), scam types, playbooks
dashboard/               Authority Desk (React + Vite)
mobile/                  the app (React Native); mobile/modules (Kotlin), mobile/targets (Swift)
eval/                    labelled test set and scorers; eval/classifier trains the phone classifier
specs/                   feature specs (GitHub Spec Kit)
```

We build each feature with [GitHub Spec Kit](https://github.com/github/spec-kit) (spec → plan →
tasks → code) on its own branch, merged by pull request. The rules the code must follow are in
[`.specify/memory/constitution.md`](.specify/memory/constitution.md); the working guide for
teammates and coding agents is [`AGENTS.md`](AGENTS.md).
