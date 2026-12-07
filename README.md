# CheckWise

An AI scam checker for Sri Lanka. The mobile app checks an SMS or WhatsApp message you receive and
gives a verdict in Sinhala, Tamil or English within seconds, with clear next steps. If you have
already shared an OTP or sent money, it tells you to call your bank first, then helps you report it.
Every report becomes a case on an officer dashboard.
Demo: https://drive.google.com/file/d/1JTWx1mh3c5UqUXK-g-9SBgFV7vWfzWly/view?usp=sharing
Built with the **Gemini API** for [DevFest AI Kasthiram](https://hack.devfest.lk/) (DevFest Sri Lanka 2026).

- Project document: [`docs/project-document.md`](docs/project-document.md) (the `.pdf` copy may be
  older; the `.md` is the latest)
- Architecture: [`docs/architecture.png`](docs/architecture.png)
- Rules for the code: [`.specify/memory/constitution.md`](.specify/memory/constitution.md)
- Working guide for agents and teammates: [`AGENTS.md`](AGENTS.md)

## Status

Working now: the mobile app checks a message (automatically on Android; by paste, share or a
Shortcuts automation on iPhone). The message is masked, checked by Gemini (one call, 8 s limit) plus
our own rules, and answered in Sinhala, Tamil or English with the risk, scam type, warning signs and
next step; "I already did it" gets the bank-first steps; when Gemini is unavailable the reply is a
labelled basic check. Each check is stored without personal identifiers. A scam can be filed as a
complaint with an AI helper, and becomes a ticket in the Authority Desk, a demo portal. There is no
Telegram or WhatsApp bot. For what is not built yet, see "Stubs" in `AGENTS.md`.

## Set up (once)

You need [uv](https://docs.astral.sh/uv/), Node.js with [pnpm](https://pnpm.io/), and Docker.

```bash
git clone https://github.com/sathudeva7/hackfest.git && cd hackfest
cp .env.example .env               # then fill in your keys
docker compose up -d               # Postgres on 5432, Redis on 6380
cd backend && uv sync && uv run alembic upgrade head && cd ..
cd dashboard && pnpm install && cd ..
uvx pre-commit install             # runs the linters before each commit
```

## Run

```bash
cd backend && uv run uvicorn app.main:app --reload     # API on http://localhost:8000
cd dashboard && pnpm dev                                # dashboard on http://localhost:5173
```

Try it without any keys (rules-only mode):

```bash
curl -s localhost:8000/analyse -H 'content-type: application/json' \
  -d '{"text":"Please share the 6-digit code to join the Zoom meeting"}'
```

## Check

```bash
cd backend && uv run pytest && uv run ruff check . && uv run pyright
cd dashboard && pnpm lint && pnpm build
uv run --project backend python eval/score.py --gemini-off
```

## How we build features

We use [GitHub Spec Kit](https://github.com/github/spec-kit). In Claude Code, run
`/speckit-specify` with a feature description, then `/speckit-clarify`, `/speckit-plan`,
`/speckit-tasks`, `/speckit-analyze` and `/speckit-implement`. Each task goes on its own branch and
is merged by pull request. CI runs on every PR.

## Team roles

| Role | Owns |
| --- | --- |
| AI lead | Gemini prompt and schema, rules, test set, accuracy figures |
| Backend | API, workers, database, filing agent |
| Dashboard | React dashboard, case workflow, charts, Firebase sign-in |
| Product, language and pitch | Sinhala and Tamil templates, contact directory, demo video, submission |

## Key dates

| Date | What |
| --- | --- |
| 5 Dec 2026 | Team locked (2–4 people) |
| 10 Dec 2026, 11:59 PM | Submission: template, demo video, code |
| 21 Dec 2026 | Finalists announced |
| 3 Jan 2027 | Finals at Monarch Imperial |
