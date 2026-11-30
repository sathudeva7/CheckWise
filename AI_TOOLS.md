# AI tools used

The DevFest AI Kasthiram submission must list every AI tool used and how it helped. Add a row when a
new tool helps; add detail to an existing row when its use changes.

| Tool | Used for | Where |
| --- | --- | --- |
| Gemini API (via Google AI Studio) | The product's core AI: reads screenshots and voice notes, classifies scams, routes chat intents, drafts complaints | `backend/app/pipeline/analyse.py`, `backend/app/conversation/router.py`, filing agent |
| Claude (Claude Code) | Researching and writing the project document, including the 27 Nov mobile-app revision and the architecture diagram; designing the app prototype and its PDF walkthrough (draft Sinhala and Tamil text); setting up the repo, backend skeleton, safety tests, CI and agent instructions; writing spec 001 (spec, plan, tasks) and implementing its code and tests; setting up a teammate's Windows machine (Android SDK, emulator, Docker) and scaffolding the Expo app with its Kotlin notification-listener module, and building the app's screens from the prototype (navigation, three languages, Android alerts); writing spec 002 (spec, plan, tasks) and implementing the app API (`/app/devices`, `/app/check`), its tests, and the app's real check screen; writing spec 003 and implementing automatic scam alerts (on-device filter exported from the server's patterns, masking on the phone, the background task in Kotlin and TypeScript, storage on the phone, and their tests); writing spec 005 (spec, plan, tasks) and implementing the skip of messages from saved contacts (the contact check in Kotlin, the setup screen, draft Sinhala and Tamil text, and their tests) | `docs/`, initial scaffold, `specs/001-telegram-text-check/`, spec 001 code, `mobile/`, `specs/002-app-check/`, `specs/003-auto-alerts/`, `specs/005-skip-saved-contacts/`, spec 002, 003 and 005 code |
| GitHub Spec Kit | Spec-driven workflow for coding agents (spec → plan → tasks → implement) | `.specify/`, `.claude/skills/speckit-*` |
