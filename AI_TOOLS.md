# AI tools used

The DevFest AI Kasthiram submission must list every AI tool used and how it helped. Add a row when a
new tool helps; add detail to an existing row when its use changes.

| Tool | Used for | Where |
| --- | --- | --- |
| Gemini API (via Google AI Studio) | The product's core AI: reads screenshots and voice notes, classifies scams, routes chat intents, drafts complaints | `backend/app/pipeline/analyse.py`, `backend/app/conversation/router.py`, filing agent |
| Claude (Claude Code) | Researching and writing the project document, including the 27 Nov mobile-app revision and the architecture diagram; designing the app prototype and its PDF walkthrough (draft Sinhala and Tamil text); setting up the repo, backend skeleton, safety tests, CI and agent instructions; writing spec 001 (spec, plan, tasks) and implementing its code and tests | `docs/`, initial scaffold, `specs/001-telegram-text-check/`, spec 001 code |
| GitHub Spec Kit | Spec-driven workflow for coding agents (spec → plan → tasks → implement) | `.specify/`, `.claude/skills/speckit-*` |
