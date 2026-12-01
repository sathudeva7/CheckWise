# Draft constitution amendment for spec 006 (T020, FR-013)

**For the owner (Sathursan) to edit and commit.** Nobody else changes
`.specify/memory/constitution.md`. This draft only proposes the text.

- Proposed version: 1.4.0 → **1.5.0** (MINOR: principles I, II, III and V are materially expanded,
  and none is removed).
- Why: the team wants the phone to recognise scams by itself and send only those to Gemini for
  advice (spec 006). The code for `assist` mode is ready on `feat/006-phone-scam-classifier` and
  waits for this amendment before it is pushed or merged.
- What `assist` mode does: the phone sends a message when the exported patterns **or** the
  classifier flag it. It shows "This looks like a scam" at once when the classifier or a full scam
  rule flags it. The server raises a Low verdict on a phone-flagged message to Medium and
  "not sure". `decide` mode (normal messages with only a link stay on the phone) is not switched
  on; the exporter refuses it until the score on real messages passes.

## I. Gemini at the core: add one sentence at the end

> The app's on-phone scam classifier (spec 006) is not a replacement for Gemini: it only decides
> which messages the phone flags and sends, and every flagged message is still analysed by
> Gemini. Gemini also generates and helps label the classifier's training messages.

## II. Code decides, the model advises: extend the third bullet

> - Deterministic rules, look-alike domains, frequently reported indicators **and the phone's
>   classifier flag** can **raise** the risk, never lower it. A phone-flagged message the server
>   finds Low becomes Medium and uncertain, with the "how to verify" steps, and is never
>   off-topic.

## III. Never invent, never pretend: add after the on-device filter bullet

> - When the phone's classifier or a full scam rule flags a message, the app may alert before the
>   server answers, with app text that says the message looks like a scam and is being checked.
>   That alert is never a verdict and never says "safe"; the server's verdict replaces it.

## V. Untrusted input, minimal data: two changes

1. In the third bullet, after "A message in which the on-device filter finds nothing never leaves
   the phone", add:

   > The on-device filter is the exported patterns plus the phone's scam classifier; the
   > classifier runs on the phone, on the message there, and sends nothing itself.

2. Replace the bullet "The on-device filter and on-phone masking use the same patterns as ..."
   with:

   > - The on-device filter and on-phone masking use the same patterns as
   >   `backend/app/pipeline/rules.py` and the server's redaction step, exported at build time as
   >   one export used by both platforms, never a hand-copied list. The classifier's weights are
   >   trained from the team's labelled message set (`eval/messages/`) and exported at build time
   >   by `eval/classifier/export.py`, never hand-edited. The message set holds no personal
   >   details. The phone may keep back messages with only a link or number (`decide` mode) only
   >   when the score report on real messages passes the spec 006 targets.

## Sync Impact Report line (top of the file)

> - Version: 1.4.0 -> 1.5.0 (MINOR, 2026-12-01): spec 006 (specs/006-phone-scam-classifier).
>   The phone's scam classifier joins the on-device filter: I says it only decides what is flagged
>   and Gemini still analyses every flagged message; II lets its flag raise, never lower; III
>   allows an early "looks like a scam" alert that is not a verdict; V names the classifier's
>   build-time export and allows `decide` mode only with a passing score on real messages.
> - Templates: no changes needed
