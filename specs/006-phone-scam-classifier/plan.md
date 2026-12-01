# Implementation Plan: The phone decides what is a scam

**Branch**: `feat/006-phone-scam-classifier` | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-phone-scam-classifier/spec.md`

## Summary

Add a small classifier that runs on the phone next to the exported patterns. It is a linear model
over hashed character n-grams, trained with TensorFlow / Keras in Google Colab on a labelled message set (real Sri Lankan
messages plus Gemini-generated, native-reviewed ones) and exported to the app as plain data, like
`patterns.ts`. When the classifier or a full scam rule flags a message, the phone alerts at once,
offline, and sends the masked message to `/app/check`, where Gemini explains it and the guard can
only raise the risk. Until the classifier proves itself on real messages, today's filter keeps
sending as well (`mode: "assist"`); a scored report unlocks `mode: "decide"`, where only
phone-detected scams leave the phone. Android now; the export is ready for the iPhone app.

## Technical Context

**Language/Version**: Python 3.12 (data, training, export, server guard); TypeScript 6 strict
(React Native 0.88 / Expo SDK 58) on the phone

**Primary Dependencies**: TensorFlow / Keras for training, run in Google Colab (or locally with
`uv run --with tensorflow`, so the backend never installs it); numpy for features and scoring
(backend `dev` group); existing google-genai for generating messages; no new app dependency

**Storage**: `eval/messages/*.jsonl` (labelled set, in git); `mobile/src/filter/classifier.ts`
(exported model, in git); no database change

**Testing**: pytest (featuriser, split, export guard, guard raise); Node `node --test` (parity with
Python on exported samples, decision table, fallback); scorer report on real messages; emulator
quickstart

**Target Platform**: Android 10+ (emulator Android 16); export usable by iPhone later

**Project Type**: mobile app + API + offline training scripts

**Performance Goals**: classifier ≤ 50 ms per message on a mid-range phone (budget 200 ms for the
whole on-phone judgement, FR-002); model file ≤ 1.5 MB

**Constraints**: no native code; kept-back messages never leave the phone; a phone flag can raise
but never lower a risk; Sinhala and Tamil generated text only after native review; scored only on
real messages

**Scale/Scope**: a few thousand training messages; ≥ 300 real scoring messages before the score is
final (SC-006)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Note |
| --- | --- | --- |
| I. Gemini at the core | **Needs amendment** | Gemini still analyses every phone-flagged message and generates training data, but no longer sees every filtered message once `decide` is on. Draft amendment: research R8 |
| II. Code decides, the model advises | Pass, small amendment | The phone flag is a rule that raises Low to Medium + uncertain, never lowers (R6) |
| III. Never invent, never pretend | Pass | Phone alert says "looks like a scam"; nothing says "safe"; disagreement says "I'm not sure, here is how to check" |
| IV. Bank first; directory only | Pass | Advice and contacts still come from the server |
| V. Untrusted input, minimal data | **Needs amendment** | The phone filter uses a trained model in addition to the exported patterns (R8). Fewer messages leave the phone; masking unchanged; message set stores no personal details |
| VI. User approves every filing | Pass | No change |
| VII. Tested safety, measured accuracy | Pass | Parity, split and guard tests; real-message score with per-language rates |
| VIII. Simple and on time | Pass | Linear model, no native code, no new runtime dependency; TensorFlow only for training, outside the app and the server |

**Gate result**: implementation of the phone decision waits for the owner's amendment (FR-013).
Data collection, training scripts and the scorer do not depend on it and can start at once.

## Project Structure

### Documentation (this feature)

```text
specs/006-phone-scam-classifier/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/message-set.md, contracts/phone-model.md
├── checklists/requirements.md
└── tasks.md                       # /speckit-tasks
```

### Source Code

```text
eval/
├── messages/                      # NEW: labelled message set (README, *.jsonl, split.json)
└── classifier/                    # NEW: offline tooling (never deployed)
    ├── features.py                # normalise, n-grams, FNV-1a hash (shared definition)
    ├── check_messages.py          # validate the set (CI)
    ├── generate.py                # Gemini-generated messages for review
    ├── train.py                   # split, near-duplicate removal, Keras logistic regression
    ├── train_colab.ipynb          # the same training in Google Colab, for the team
    ├── score.py                   # real-message report, threshold
    └── export.py                  # writes mobile/src/filter/classifier.ts
backend/
├── pyproject.toml                 # + numpy in the dev group (TensorFlow is not added)
├── app/pipeline/guard.py          # + device_flagged raises Low → Medium + uncertain   [CODEOWNERS]
├── app/pipeline/check.py          # + device_flagged argument
├── app/api/mobile.py              # pass device_flagged when device_hits has model.scam
└── tests/test_guard.py, test_check.py, test_app_api.py, test_classifier_features.py
mobile/
├── src/filter/classifier.ts       # NEW (generated)
├── src/filter/model.ts (+ .test.ts)  # NEW: score a message; parity with Python
├── src/alerts/process.ts (+ test) # decision table (assist / decide), alert before the check
├── src/alerts/store.ts            # WaitingMessage.phoneAlerted; outcome flagged_offline
└── src/i18n/strings.json          # auto_flag_title, auto_flag_body (si / ta drafts)
.specify/memory/constitution.md    # amendment drafted for the owner                   [CODEOWNERS]
```

**Structure Decision**: training lives in `eval/` beside the existing scorer, run with the
backend's environment; the app gets one generated data file and one small scoring module.

## Delivery order (for /speckit-tasks)

1. Message set: format, checker, README; import the teammate's 250, public sets (after licence
   check), CERT/CBSL quotes, team messages with consent. (Starts now; no amendment needed.)
2. Gemini generation for Sinhala, Tamil, Singlish, Tanglish and genuine look-alikes; native review.
3. Features, trainer, scorer, exporter (`assist`), with tests.
4. Constitution amendment by the owner (blocks 5–6).
5. Phone: `model.ts` with parity test; decision table in `process.ts`; immediate alert; strings.
6. Server: guard raise on `model.scam` (tests first, owner review).
7. Emulator quickstart; score report; decide whether `decide` mode is ready for the demo.

## Complexity Tracking

| Item | Why | Simpler alternative rejected because |
| --- | --- | --- |
| Constitution I and V amendments | The team's requirement moves the scam decision to the phone | Keeping the server as the decider does not meet the requirement |
| A second exported artefact (`classifier.ts`) | Model weights are not patterns | Hand-written keyword lists in the app are forbidden (V) and miss Sinhala/Tamil scams without keywords |
