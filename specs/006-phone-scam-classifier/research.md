# Research: The phone decides what is a scam

Decisions made while planning spec 006 (2026-11-30). Specs 002, 003 and 005 still hold unless a
decision below says otherwise.

## R1. The model

- **Decision**: a linear classifier over **hashed character n-grams** (2 to 5 characters) of the
  normalised message, one model for all languages. It is trained with **TensorFlow / Keras** (a
  single `Dense(1, sigmoid)` layer with L2 regularisation and class weights, which is logistic
  regression) in a **Google Colab** notebook the team can share; the same notebook runs locally.
  Chosen with the team on 2026-11-30 so the build shows Google's tools end to end: Gemini writes
  and labels data, Colab and TensorFlow train, the phone decides.
- **Normalisation** (identical in Python and TypeScript): Unicode NFC; lowercase; every digit
  becomes `0`; every run of whitespace becomes one space; the text is padded with one space at
  each end. Digits are folded so the model learns "a 6-digit code" or "077 000 0000" as a shape,
  not specific numbers.
- **Hashing**: FNV-1a 32-bit over the n-gram's UTF-16 code units, modulo 2^18 buckets; the same
  function in Python and TypeScript, so no vocabulary file is needed.
- **Rationale**: character n-grams work across Sinhala, Tamil, Latin script, mixed script and
  misspellings without a tokenizer or a word list per language; a linear model is milliseconds on
  any phone, needs no native code, and its weights are plain numbers that both platforms can load
  (FR-002, FR-003, FR-012). It is also explainable: the top-weighted n-grams can be listed.
- **Why the trained weights are exported to TypeScript, not run with LiteRT**: a LiteRT
  (TensorFlow Lite) or MediaPipe Text Classifier model would need a native module and an app
  rebuild for every change, and their ready-made text models are mostly English. A linear model's
  weights are plain numbers, so the phone needs no runtime. Moving to LiteRT or MediaPipe stays a
  later option; EmbeddingGemma plus a small head is the candidate upgrade for Sinhala and Tamil,
  to be tried on real messages if time allows.
- **Alternatives**: scikit-learn (same model, but the team chose Google's TensorFlow); multilingual transformer on the phone (MuRIL, IndicBERT, MiniLM through TFLite /
  ONNX) — better with lots of data, but 30–120 MB, a native runtime, and too little data to train
  it now; a word-level TF-IDF — fails on Sinhala and Tamil inflection and mixed script; on-phone
  LLMs and Gemini Nano — ruled out by the teammate's research (size, speed, flagship-only).

## R2. Size and export

- **Decision**: after training, keep only buckets whose weight magnitude is above a cut-off chosen
  so the export stays under 1.5 MB (target ≤ 60,000 buckets), store weights rounded to 4 decimals,
  and write `mobile/src/filter/classifier.ts` with `{ version, buckets, ngram: [2,5], weights:
  {bucket: weight}, bias, threshold, mode, scores, samples }` — plain data, no code (contract:
  contracts/phone-model.md). `samples` holds texts with Python's probability so the app's test
  proves TypeScript gives the same numbers (as `patterns.ts` does for the filter).
- **Alternatives**: shipping the full 2^18 dense vector (1 MB of mostly zeros, slower to load);
  quantising to int8 (smaller, but the parity test gets fragile; not needed at this size).

## R3. Threshold and the switch-over (FR-005, SC-001, SC-002)

- **Decision**: the scorer picks the lowest probability threshold that keeps the false-alarm rate
  on the real genuine messages at or under 10%, then reports the scam catch rate at that threshold,
  overall and per language. The export carries `mode`:
  - `"assist"` (default): the phone sends a message when today's filter (spec 003: indicators, rule
    words, card numbers) OR the classifier flags it. The phone's immediate "looks like a scam"
    alert fires only when the classifier or a full scam rule (`rule.*`) flags it; a message flagged
    only for a link or number is sent quietly and alerts only on Gemini's verdict, as today.
  - `"decide"`: the phone sends only messages the classifier or a full scam rule flags; indicator-only
    hits (a link, a number) stay on the phone.
  The exporter refuses `--mode decide` unless the scorer's latest report meets SC-001 and SC-006.
- **Owner decision (2026-12-07)**: the shipped model is in `decide` mode with a send threshold of
  0.20, set by the owner with `export.py --mode decide --owner-override --send-threshold 0.2`,
  without the proof above (the score is still a practice score). Reason: in `assist` mode an
  amount or a link alone sent 29 of 75 genuine cross-check messages to the server. With this
  setting it is 10 of 75 (11 with the model retrained the same day), and 75 of 75 scams are
  still sent, but 0.20 was picked on those same 150
  messages, which are not real ones. Pick it again on real messages when there are some (T008).
- **Two thresholds** (added 2026-12-01, T038): `threshold` (false alarms at or under 10%) decides
  what is sent for checking; `alert_threshold` (at or under 1%, never below `threshold`) decides
  what gets the phone's instant alert and the `model.scam` device hit. A score between the two
  sends the message quietly with the device hit `model.check`, which the server's guard ignores.
  On the practice set the instant alert reaches 76% of scams at 1% false alarms (61% on the
  cross-check); the rest alert on Gemini's verdict.
- **Keeping the score honest** (added 2026-12-01, T037):
  - the scorer scores the model as exported (the kept weights, rounded; the threshold at its
    exported 6 decimals), and the exporter refuses a report that scored a different number of
    weights;
  - no message is judged by a threshold it helped to choose: the scoring messages are cut into
    five groups by a stable hash of the id, and each group is judged by the threshold picked on
    the other four. The threshold shipped is the one picked on all of them;
  - every rate carries its 95% range (Wilson). `decide` needs the catch rates to meet SC-001 at
    the low end of the range: about 73 real scams all caught, or 150 with at most 2 missed,
    for 95% overall; 35 all caught, or 54 with 1 missed, for 90% in a language. This asks for
    more real scams than SC-006's minimum; the false-alarm limit is checked on the rate itself.
- **Rationale**: no scam is lost while the model is weak (clarification 2); the switch is one
  reviewed change to a data file, backed by a report.

## R4. Data: the labelled message set (FR-009–FR-011, US4)

- **Format**: JSON Lines in `eval/messages/` (contracts/message-set.md): one file per source, one
  message per line.
- **Sources** (licence to be confirmed per source before use; each file records it):
  1. The teammate's 250 scam messages from three Sri Lankan open-source projects (mostly
     generated, about 35 real).
  2. Public English smishing data (for example the Mendeley "SMS Phishing Dataset", ~5,900 SMS
     labelled smishing / spam / ham) and the UCI SMS Spam Collection (spam ≠ scam: used only for
     genuine "ham" messages and as weak extra data).
  3. A Tamil spam SMS set (Dravidian NLP work; licence to check).
  4. Real Sri Lankan scam texts quoted in public warnings (Sri Lanka CERT, CBSL, Police, bank
     advisories, news articles), with the quote's source URL.
  5. Messages team members and families received, with their consent, personal details replaced.
  6. Generated messages (R5).
- **Genuine messages matter as much as scams**: bank OTP and transaction alerts, operator
  promotions, delivery and appointment messages, family money requests, government notices — in
  all five language forms — so the model does not learn "any bank word = scam".
- **Split**: every real message is assigned to `test` or `train` by a stable hash of its id (about
  60% test until 300 real messages exist, then 40%); generated messages are always `train`. Before
  training, any training message whose normalised character 4-gram Jaccard similarity to a test
  message is ≥ 0.8 is removed, so near-copies cannot inflate the score.
- **Privacy**: in real messages, phone, account and card numbers and received codes are masked
  with zeros keeping their shape (`077 000 0000`, `000000`), and names and addresses become
  `<NAME>` and `<ADDRESS>`; a person checks every message; the file records consent. Zeros, not
  tags, because the model turns every digit into `0`: the training text then looks like what the
  phone sees. Scam links, amounts and company sender names stay as written.

## R5. Generating messages with Gemini (FR-010)

- **Decision**: `eval/classifier/generate.py` asks Gemini (model from `app/config.py`) for N
  messages per (scam type × language form), and for genuine look-alikes per category, with the
  real examples as style references. Output goes to `eval/messages/generated-*.jsonl` with
  `reviewed: false`. The trainer uses Sinhala and Tamil generated messages only when `reviewed:
  true` (native speaker), English ones after a quick team review.
- **Rationale**: there is no public Sinhala scam set; Gemini writing the training data keeps Gemini
  in the build (constitution I, entry rule) and is fast; human review keeps the language honest.
- **Limit**: generated data teaches the model the generator's style. Scoring only on real messages
  (R4) is what reveals this.

## R6. Disagreement on the server (clarification 1, constitution II)

- **Decision**: the phone sends `model.scam` in `device_hits` when the classifier flags a message.
  The server's guard treats it like a soft rule: if Gemini's risk is Low (or the message would be
  rated Low by rules alone), the final risk becomes Medium and `uncertain = true`. The reply then
  uses the existing reviewed templates `verdict_uncertain` + `verify_steps` + `universal_rule`
  ("I'm not sure about this message. Here is how to check it safely… no bank will ever ask for
  your OTP"). It can never lower a risk, so a forged `model.scam` can only make the sender's own
  verdict more cautious.
- **Wording**: the spec's sample sentence ("No strong warning signs were found, but be careful")
  is carried by the existing uncertain + verify-steps templates, which already exist in reviewed
  form; no new Sinhala or Tamil text is needed.
- **Where**: `pipeline/guard.py` (CODEOWNERS: tests first, owner review), as a new input
  `device_flagged: bool`, passed by `check_text` from `/app/check`.

## R7. The on-phone alert before Gemini answers (FR-004)

- **Decision**: when the classifier or a full scam rule flags a message, the background task posts
  the High alert at once with app text (`auto_flag_title`, `auto_flag_body` in `strings.json`:
  "This looks like a scam", "Do not click, reply or pay. Suraksha-Pay is checking it."), then sends
  the masked message; when the verdict arrives, the same alert id is updated with the server's
  headline and type (spec 003 R7). Offline: the alert stays and the message waits (spec 003 retry).
- **Rationale**: the alert must not wait for the network (SC-003). The text is app text because it
  is not a verdict; the verdict wording still comes from the server (spec 002 FR-017).

## R8. Constitution amendment (FR-013)

- **Decision**: a draft amendment for the owner, changing:
  - I: "Gemini analyses every message the phone flags as a scam, and generates and helps label the
    training data for the phone's classifier; the classifier only decides which messages are
    flagged."
  - V: "The on-device filter uses the server's exported patterns and a classifier trained from the
    team's labelled message set and exported at build time; never a hand-copied list or hand-edited
    weights."
  - II: the phone's flag counts as a rule that can raise, never lower, a risk.
  The draft is written in the plan's tasks; only the owner commits it.

## R9. Testing

- **Python**: featuriser and hash give fixed outputs for fixed strings (shared with the app test);
  splitter keeps real test messages out of training and removes near-duplicates; exporter refuses
  `decide` without a passing report; guard raises Low to Medium + uncertain on `model.scam` and
  never lowers.
- **App** (`pnpm test`): parity — for every exported sample, TypeScript's probability equals
  Python's within 1e-6; the decision table for `assist` and `decide`; a broken or missing model file
  falls back to the patterns; kept-back messages still leave no trace (spec 003 tests stay green).
- **Score**: `eval/classifier/score.py` prints, on real test messages, catch rate and false-alarm
  rate overall and per language, the threshold, and the 20 most important n-grams, and writes the
  report the exporter checks.
