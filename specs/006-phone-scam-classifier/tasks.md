---
description: "Task list for spec 006: the phone decides what is a scam"
---

# Tasks: The phone decides what is a scam

**Input**: `specs/006-phone-scam-classifier/` (spec, plan, research, data-model, contracts,
quickstart)

**Tests**: Required (constitution VII). Write each test task first and see it fail.

**Organization**: US4 (the message set) comes first because every other story needs a trained
model. US1–US3 are the on-phone decision, Gemini's advice and privacy. The constitution amendment
(T020) blocks the phone and server changes but not the data and training work.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: US1–US4 from spec.md

---

## Phase 1: Setup

- [X] T001 Add `numpy` to the backend `dev` dependency group in `backend/pyproject.toml` (TensorFlow is not added; research R1, plan)
- [X] T002 [P] Create `eval/messages/README.md`: sources, licences, consent process, how to replace personal details, how to add messages (contracts/message-set.md)
- [X] T003 [P] Create `eval/classifier/__init__.py` and add `eval/classifier` to the ruff paths already used for `eval/` in `.github/workflows/ci.yml` (already covered: CI lints `../eval`; pytest finds `eval/` through `backend/tests/conftest.py`, pyright through `extraPaths`)

---

## Phase 2: User Story 4 — A labelled message set the team can trust (P1, foundational)

**Goal**: one labelled set in five language forms; generated messages train, real ones score.

**Independent Test**: `check_messages.py` passes; `split.json` keeps every real test message and
its near-copies out of training.

### Tests (write first)

- [X] T004 [P] [US4] Failing tests in `backend/tests/test_classifier_messages.py`: the checker rejects a missing field, a bad `label` / `lang` / `origin` / `scam_type` (data-model.md `LabelledMessage.label`, `.lang`, `.origin`, `.scam_type`), a duplicate `id` (`LabelledMessage.id`), and a text containing an unmasked phone, card or account number (`LabelledMessage.text`); accepts a valid file
- [X] T005 [P] [US4] Failing tests in `backend/tests/test_classifier_split.py`: generated messages are always `train` (data-model.md `LabelledMessage.origin`); real messages split by a stable hash of `id`; a training message with character 4-gram Jaccard ≥ 0.8 to any test message is removed; unreviewed Sinhala/Tamil generated messages are skipped (`LabelledMessage.reviewed_by`)

### Implementation

- [X] T006 [US4] Create `eval/classifier/check_messages.py` (contracts/message-set.md rules) so T004 passes; add it to the CI eval step in `.github/workflows/ci.yml`
- [X] T007 [US4] Create `eval/classifier/split.py` (split, near-duplicate removal, writes `eval/messages/split.json`) so T005 passes
- [ ] T008 [P] [US4] Import the teammate's 250 scam messages into `eval/messages/teammate-250.jsonl` with `origin` set per message (real or generated) and personal details replaced (needs the files from the teammate)
- [ ] T009 [P] [US4] Check the licences of the public English smishing set, the UCI SMS Spam Collection and the Tamil spam set; import the usable ones into `eval/messages/public-*.jsonl` with their `licence` (data-model.md `LabelledMessage.licence`), genuine "ham" messages included
- [ ] T010 [P] [US4] Collect real Sri Lankan scam quotes from public warnings (Sri Lanka CERT, CBSL, Police, banks, news) into `eval/messages/public-warnings.jsonl`, each with its URL in `source` (data-model.md `LabelledMessage.source`)
- [ ] T011 [P] [US4] Collect team and family messages (scam and genuine, all five language forms) with consent into `eval/messages/team-consent.jsonl`, personal details replaced and checked by a person
- [X] T012 [US4] Create `eval/classifier/generate.py`: asks Gemini (model from `app/config.py`) for scam messages per scam type × language form and genuine look-alikes per category (bank OTP and transaction alerts, operator promotions, delivery, family money requests), using real messages as style references; writes `eval/messages/generated-<lang>.jsonl` with `reviewed_by: null` (research R5)
- [ ] T013 [US4] (batch 1 generated 2026-11-30: 228 per language form, 1,140 in all; waiting for native review) Generate the first batch (target: 150 per language form, half scam, half genuine) and hand the Sinhala and Tamil files to the native reviewers; record `reviewed_by` when they finish

**Checkpoint**: `check_messages.py` passes; at least 300 real messages exist or the gap is reported
(SC-006).

---

## Phase 3: Foundational — features, training, scoring, export

**Purpose**: the trained model file the phone needs. Blocks US1–US3.

### Tests (write first)

- [X] T014 [P] Failing tests in `backend/tests/test_classifier_features.py`: normalisation (NFC, lowercase, digits → `0`, single spaces, padding) and FNV-1a bucket ids give fixed outputs for fixed strings in English, Sinhala, Tamil and mixed script (contracts/phone-model.md "Scoring a message"; data-model.md `PhoneModel.buckets`, `PhoneModel.ngram`)
- [X] T015 [P] Failing tests in `backend/tests/test_classifier_export.py`: the export has every field of data-model.md `PhoneModel` (`version`, `buckets`, `ngram`, `weights`, `bias`, `threshold`, `mode`, `scores`, `samples`); stays under 1.5 MB; `mode` is `assist` by default; `--mode decide` is refused unless the score report meets SC-001 and SC-006 (`PhoneModel.mode`, `PhoneModel.scores`)

### Implementation

- [X] T016 Create `eval/classifier/features.py` (normalise, n-grams 2–5, FNV-1a mod 2^18, L2-normalised counts) so T014 passes
- [X] T017 Create `eval/classifier/train.py` (Keras `Dense(1, sigmoid)`, L2, class weights; reads `split.json`; saves weights and bias) and `eval/classifier/train_colab.ipynb` (same steps for Google Colab, clones the repo, uploads nothing personal) (research R1)
- [X] T018 Create `eval/classifier/score.py`: on real test messages only, picks the threshold for ≤ 10% false alarms, reports catch and false-alarm rates overall and per language, the 20 top n-grams, and writes `eval/classifier/report.json` (research R3, R9)
- [X] T019 Create `eval/classifier/export.py` (keeps the strongest buckets under 1.5 MB, writes `mobile/src/filter/classifier.ts` with parity `samples`; contracts/phone-model.md) so T015 passes; run train → score → export and commit the first `classifier.ts` in `assist` mode

---

## Phase 4: Governance (blocks US1–US3)

- [ ] T020 (draft written 2026-12-01: `amendment-draft.md`; waiting for the owner) Draft the constitution amendment for principles I, II and V from research R8 in a pull request comment or `specs/006-phone-scam-classifier/amendment-draft.md`; the owner (Sathursan) edits and commits `.specify/memory/constitution.md` and bumps its version. Do not change the constitution file without the owner.

---

## Phase 5: User Story 1 — The phone recognises a scam by itself (P1) 🎯 MVP

**Goal**: offline on-phone judgement and an immediate "looks like a scam" alert.

**Independent Test**: quickstart row "Offline scam".

- [X] T021 [P] [US1] Failing parity tests in `mobile/src/filter/model.test.ts`: for every sample in `classifier.ts`, `scoreMessage(text)` equals Python's probability within 1e-6 (data-model.md `PhoneModel.samples`); a missing or broken model makes `scoreMessage` return null; a 4,000-character message scores in under 50 ms in Node (FR-002 budget; confirm on the emulator in T035)
- [X] T022 [US1] Create `mobile/src/filter/model.ts` (normalise, hash, score; contracts/phone-model.md) so T021 passes
- [X] T023 [US1] (built 2026-12-01 ahead of T020 on the local branch; not pushed until the owner commits the amendment) Failing tests in `mobile/src/alerts/process.test.ts`: in `assist` mode a classifier flag or a full `rule.*` hit posts the High alert titled `auto_flag_title` before the check is called and adds `model.scam` to the device hits; an indicator-only hit sends quietly with no early alert; model missing → patterns only; kept-back messages still leave no trace
- [X] T024 [US1] Implement the decision table and the early alert in `mobile/src/alerts/process.ts`; add `phoneAlerted` to `WaitingMessage` and outcome `flagged_offline` in `mobile/src/alerts/store.ts` (data-model.md "Phone: Decision.outcome and device hits") so T023 passes
- [X] T025 [P] [US1] (si and ta written by Claude; native review pending) Add `auto_flag_title` and `auto_flag_body` to `mobile/src/i18n/strings.json` (en final; si and ta drafts for native review), covered by `strings.test.ts`

**Checkpoint**: offline Sinhala, Tamil, English and Singlish scams alert within 2 s on the emulator.

---

## Phase 6: User Story 2 — Gemini explains a detected scam (P1)

**Goal**: Gemini's type, warning signs and steps update the early alert; disagreement keeps the
higher risk.

**Independent Test**: quickstart rows "Advice" and "Disagreement".

- [X] T026 [P] [US2] Failing tests in `backend/tests/test_guard.py`: with `device_flagged=True`, a Low model or rules-only verdict becomes Medium with `uncertain=True` and an override note (data-model.md "Server: Verdict.overrides"); High stays High; `device_flagged=False` changes nothing
- [X] T027 [P] [US2] Failing tests in `backend/tests/test_app_api.py`: `device_hits` containing `model.scam` passes `device_flagged=True`; the reply uses the uncertain and verify-steps wording; never "safe"
- [X] T028 [US2] Add `device_flagged` to `apply_guard` in `backend/app/pipeline/guard.py` and `check_text` in `backend/app/pipeline/check.py`; pass it from `backend/app/api/mobile.py` (research R6) so T026–T027 pass (CODEOWNERS: owner review)
- [X] T029 [US2] Failing tests then implementation in `mobile/src/alerts/process.ts` / `process.test.ts`: when the verdict returns, the early alert (same id) is updated with the server's headline and type; a retry after offline uses `phoneAlerted` so no second alert appears

**Checkpoint**: online, the alert updates with Gemini's advice within 10 s.

---

## Phase 7: User Story 3 — Normal messages never leave the phone (P1)

**Goal**: `decide` mode, unlocked only by the score.

**Independent Test**: quickstart rows "Normal message" in both modes.

- [ ] T030 [US3] Failing tests then implementation in `mobile/src/alerts/process.ts` / `process.test.ts`: in `decide` mode an indicator-only message is counted and forgotten (not sent); a classifier or full-rule flag is sent; a genuine bank OTP SMS with "do not share" is not flagged by the rules
- [ ] T031 [US3] Measure SC-005: run the genuine real messages through the phone decision in `assist` and `decide` (a Node script in `mobile/scripts/` or a test) and record how many would be sent in each

---

## Phase 8: Polish

- [X] T037 (2026-12-01) Honest score in `eval/classifier/score.py` and `export.py`, tests first in `backend/tests/test_classifier_score.py` and `test_classifier_export.py`: score the exported weights and rounded threshold; judge each message by a threshold picked without it (five groups); report 95% ranges; `decide` needs the catch rates at the low end of the range (research R3)
- [X] T038 (2026-12-01) Two thresholds, tests first: `score.py` picks and scores `alert_threshold` (false alarms ≤ 1%) beside `threshold`; `export.py` writes it; `mobile/src/filter/model.ts` returns `scam` / `check` / `none`; `mobile/src/alerts/process.ts` alerts at once only on `scam` or a full rule and sends `model.check` for the weaker flag; `backend/tests/test_app_api.py` pins that `model.check` does not raise a verdict (spec clarification 2026-12-01)
- [ ] T032 [P] Update `mobile/README.md` (how the phone decides, modes, retraining) and add the classifier commands to the Commands table in `AGENTS.md`
- [ ] T033 [P] Extend the Claude row in `AI_TOOLS.md` with spec 006 and add rows for TensorFlow / Keras and Google Colab if used
- [ ] T034 Run backend `uv run pytest`, `ruff check`, `ruff format --check`, `pyright`; `pnpm typecheck && pnpm test`; `check_messages.py`; `score.py`; record the report in the pull request
- [ ] T035 Walk through `specs/006-phone-scam-classifier/quickstart.md` on the emulator (offline alert timing, advice update, disagreement, both modes, saved contact) and record results
- [ ] T036 Decide with the team, from `report.json`, whether `decide` mode is ready for the 10 Dec demo; switch with `export.py --mode decide` only if it passes

## Dependencies

- Setup → US4 (T004–T013) → Foundational (T014–T019).
- T020 (amendment) blocks T023–T031. T021–T022 (model scoring) only need T019.
- US1 (T021–T025) before US2's app part (T029); US2's server part (T026–T028) can run beside US1.
- US3 needs US1. Polish last.
- T008, T009, T010, T011, T013 depend on people (teammate files, licences, consent, reviewers).

## Parallel examples

- T008, T009, T010, T011 together (different sources, different people).
- T014 and T015 together; T021 beside T026 and T027.
- T032 and T033 together.

## Implementation strategy

1. Start the data work today (T001–T013); it needs no approval.
2. Train and score as soon as data arrives (T014–T019); share the honest numbers with the team.
3. After the amendment, build US1 (offline alert) as the demo MVP, then US2, then US3.
4. Ship in `assist` mode for the demo unless the report clearly passes for `decide`.
