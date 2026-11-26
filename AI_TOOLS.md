# AI tools used

The DevFest AI Kasthiram submission must list every AI tool used and how it helped. Add a row when a
new tool helps; add detail to an existing row when its use changes.

| Tool | Used for | Where |
| --- | --- | --- |
| Gemini API (via Google AI Studio) | The product's core AI: reads screenshots and voice notes, classifies scams, routes chat intents, drafts complaints | `backend/app/pipeline/analyse.py`, `backend/app/conversation/router.py`, filing agent |
| Claude (Claude Code) | Researching and writing the project document; setting up the repo, backend skeleton, safety tests, CI and agent instructions | `docs/`, initial scaffold |
| GitHub Spec Kit | Spec-driven workflow for coding agents (spec → plan → tasks → implement) | `.specify/`, `.claude/skills/speckit-*` |
