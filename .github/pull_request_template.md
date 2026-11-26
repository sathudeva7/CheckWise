## What changed

<!-- One or two sentences, from the user's or officer's point of view. Link the issue: Closes #… -->

## How I checked it

<!-- Tests added or run, and what you saw. Paste output for anything you tested by hand. -->

## Checklist

- [ ] Small and focused on one task
- [ ] Tests added for new behaviour; `uv run pytest` and dashboard checks pass locally
- [ ] Safety rules still hold (see `.specify/memory/constitution.md`): no hard-coded phone numbers, no invented values, Critical set only by code, fallback labelled
- [ ] No secrets, API keys or real user data
- [ ] `AI_TOOLS.md` updated if a new AI tool helped with this change
