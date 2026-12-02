# Spec 007: check results (task T086)

Run on 2026-12-01 on `feat/007-complaint-desk`, Windows 11, Postgres and Redis in Docker. Paste
this into the pull request.

| Area | Command | Result |
| --- | --- | --- |
| Backend tests | `uv run pytest` | 631 passed (no database tests skipped) |
| Backend lint and format | `uv run ruff check . && uv run ruff format --check .` | clean |
| Backend types | `uv run pyright` | 0 errors |
| Migrations | `uv run alembic check` | no drift; upgrade, downgrade and upgrade again tested |
| Mobile | `pnpm typecheck && pnpm test` | clean; 203/203 |
| Dashboard | `pnpm lint && pnpm format:check && pnpm test && pnpm build` | clean; 5/5 (demo notice on every page); build OK |
| Check eval, rules only | `python eval/score.py --gemini-off` | PASS (filter passes 100% of scams) |
| Complaint helper, AI off | `python eval/complaints/score.py --gemini-off` | PASS: 20/20 end in the labelled basic form |
| Complaint helper, real Gemini | `python eval/complaints/score.py --timeout 20` | PASS: 93% of facts (64/69; 100% where Gemini answered), 0 wrong or invented, 0 invented numbers, median 2.5 questions |

## Checked by hand

- **Android emulator, end to end:**
  - paste check → follow-up questions → "Call your bank first";
  - complaint helper: date, amount and bank proposed and confirmed; choice buttons;
  - identity with consent → review → "Approve and send" → SP-2026-000027;
  - in the Authority Desk: viewed (logged) and marked In review;
  - the app's My reports then showed "Being looked at".
- **Verdict screen:** the "what to do" and "Report to" cards on a fresh check.
- **Authority Desk in the browser (dev sign-in):** inbox, ticket page, identity view, status change and overview. No console errors.
- **Sinhala and Tamil (2026-12-02):** the reviewed text from the native speakers' review sheet is in
  `si.json`, `ta.json` and the app's strings. Every reviewed line keeps the English placeholders and
  numbers. On the emulator, Home and a High check showed in Sinhala and in Tamil (verdict, type,
  what to do, Report to).

## Not yet checked

- Firebase sign-in (no Firebase project yet).
- "Delete my data" and the Low-check department picker on the emulator (covered by backend tests).
- A real Android phone, and the timed test with 5 people (SC-001), task T087.
- The full check eval with Gemini today: Gemini was overloaded (503) and over the free per-minute
  quota (429), so many checks used the labelled rules-only fallback. When Gemini answered, all 6
  new insurance samples were classified correctly.
