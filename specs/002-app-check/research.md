# Research: App registration and real message checks

Decisions made while planning spec 002 (2026-11-28). Spec 001's decisions (R1–R12 in
`specs/001-telegram-text-check/research.md`) still hold unless a decision below says otherwise.

## R1. Device token

- **Decision**: `secrets.token_urlsafe(32)` (256 bits) made by the server at registration and
  returned once. The server stores `sha256(token)` as hex in `devices.token_hash` (unique). The app
  sends it as `Authorization: Bearer <token>`. Lookup is by hash; comparison is by the database's
  exact match on a fixed-length hash, so no timing-safe compare is needed.
- **Rationale**: a random 256-bit token cannot be guessed, so a plain SHA-256 (no secret, no slow
  hash) is enough: a leaked database does not reveal usable tokens. No personal data is involved.
- **Alternatives**: HMAC with `USER_ID_SECRET` (rejected: adds a secret dependency for no gain on a
  random token); JWT (rejected: nothing to put in it, and revocation needs a lookup anyway);
  Firebase Anonymous Auth (rejected for MVP: one more service; App Check is the pilot path).

## R2. The app user row

- **Decision**: registration inserts `users(channel="app", channel_user_hash=<64 random hex
  chars>, preferred_lang=<lang from the request>)` and `devices(user_id, token_hash, platform)`, in
  one transaction. The random `channel_user_hash` has no link to the token: it only fills the
  existing unique `(channel, channel_user_hash)` column.
- **Rationale**: keeps the `users` table shape from spec 001 (one row per person per channel); the
  only schema change is the new channel value, a `devices` table and a nullable `messages.origin`.
- **Alternatives**: reuse the token hash as `channel_user_hash` (rejected: rotating a token later
  would orphan the user); a new `app_users` table (rejected: cases and sessions already point at
  `users`).

## R3. Reply language and warning-sign language (spec FR-010)

- **Decision**: the request carries `lang` (`si`, `ta`, `en`). `check_text` gains an optional
  `reply_language` argument. When set: (a) `AnalysisInput.flag_language` is set, and
  `build_user_turn` adds the line `WRITE RED FLAGS IN: <language name>` above the hints; (b) the
  system prompt gets one rule: when that line is present, write each `flag` in that language, keep
  `evidence` as the exact quote; (c) after the guard, `check_text` sets
  `verdict.reply_language = reply_language`. Telegram passes nothing, so spec 001's behaviour
  (research R6 there) is unchanged.
- **Rationale**: the app user chose a language and the whole screen is in it. The guard (CODEOWNERS)
  is untouched; the prompt change is one rule and is a CODEOWNERS path, so it needs the owner's
  review.
- **Alternatives**: translate model flags in a second call (rejected: latency, constitution I says
  one call); show model flags in the message's language (rejected by the user, 2026-11-28).

## R4. Reply wording for the app

- **Decision**: split `respond.build_reply` into `build_reply_parts(verdict, directory)` returning a
  structured `ReplyParts` (basic label, headline, type label, bank step, flags heading, flag lines,
  report contacts, advice, universal rule, off-topic notice) and keep `build_reply` as
  `"\n\n".join(...)` of those parts. `/app/check` returns the parts; the app lays them out.
- **Rationale**: one place decides which template applies (headline, bank first, contacts), so the
  bot and the app can never disagree. The existing `test_respond.py` tests guard the refactor; new
  tests cover the parts. `respond.py` is a CODEOWNERS path: tests first, owner review.
- **Alternatives**: the app parses the joined reply string (rejected: fragile, language-dependent);
  the app maps `risk` to its own wording (rejected: AGENTS.md says user-facing verdict text comes
  from the backend templates; spec FR-017).

## R5. Rate limits (spec FR-015)

- **Decision**: fixed one-minute and one-hour windows in Redis, same pattern as the Telegram worker:
  `INCR rl:app:dev:<device_id>:<minute>` (limit 10, expire 60 s) and
  `INCR rl:app:reg:<sha256(ip)[:16]>:<hour>` (limit 10, expire 3600 s). Over the limit:
  HTTP 429 with the `slow_down` notice in the requested language; the analyser is not called. The
  limit check runs after the token is verified (so unknown tokens do not burn a device's quota) and
  before the pipeline. The API gets Redis through a new `get_redis` dependency that reuses the arq
  pool on `app.state` (an `ArqRedis` is a `redis.asyncio.Redis`). Tests use `fakeredis`.
- **Rationale**: same mechanism and numbers as spec 001; the IP is hashed so Redis never holds it.
- **Alternatives**: slowapi middleware (rejected: one more dependency for two counters); in-memory
  counters (rejected: wrong with more than one API worker).

## R6. Origin, sender label and on-device rule hits (spec FR-006, FR-012, FR-013)

- **Decision**: `origin` is one of `paste`, `sms`, `whatsapp`, `share` and is stored on the new
  nullable `messages.origin` column (Telegram rows stay null). `sender` (≤ 100 chars) and
  `device_hits` (≤ 20 rule ids, ≤ 64 chars each) are accepted and validated, but in this slice they
  are neither stored nor sent to Gemini; the server only logs how many device hits came and how many
  of them its own rules confirmed. They can never lower a risk, because nothing reads them.
- **Rationale**: the app only pastes in this slice, so there is no sender and no device hits yet;
  accepting the fields now keeps the contract stable for Dec 3, and storing nothing keeps data
  minimal (constitution V).
- **Alternatives**: pass the sender to Gemini as a hint (deferred to Dec 3, with redaction and an
  eval run first); store device hits for filter metrics (deferred: the eval measures the filter
  offline, constitution VII).

## R7. Storing an app check

- **Decision**: `storage/checks.py` gets `save_app_check(session, user_id, origin, result,
  latency_ms) -> int`, sharing a private helper with `save_check` that inserts the `messages` and
  `analyses` rows. The endpoint saves after building the response; if saving fails it logs and
  still returns the verdict with `check_id: null` (the same rule as the bot: the user's answer comes
  first). `devices.last_seen_at` is updated in the same transaction.
- **Rationale**: one insert path for both channels; the redacted text is the only text stored.

## R8. Errors and limits on the request

- **Decision**: text is stripped; empty → 422, longer than 4,000 characters → 422, both without
  calling the analyser (pydantic validation). Missing or unknown token → 401. The app treats 401 as
  "register again once and retry once"; any other failure, or no answer within 15 s, is the "could
  not check" state.
- **Rationale**: matches spec 001's `/analyse` limits; 15 s covers the 8 s Gemini budget plus
  network and database time on a slow phone connection.

## R9. The app side

- **Decision**:
  - Token storage: `expo-secure-store` (Android Keystore-backed). It is a native module, so the
    app is rebuilt once (`pnpm android` / Gradle).
  - API address: `EXPO_PUBLIC_API_URL`, default `http://localhost:8000`, with
    `adb reverse tcp:8000 tcp:8000` so the same address works on the emulator and on a phone over
    USB. Debug builds already allow cleartext HTTP (`usesCleartextTraffic` in the debug manifest).
  - `src/api.ts`: `ensureDevice()`, `checkText()`, `fetch` with an `AbortController` 15 s timeout
    and the one-time re-register on 401.
  - State: `lastCheck` (the server's response), `checkError`, and an in-memory `recentChecks` list.
    The Checking screen calls the API instead of its 1.4 s timer; the Verdict screen renders
    `lastCheck` for pasted messages and keeps sample verdicts for the demo alerts (FR-019).
  - New UI strings (not verdict wording): "could not check", "Try again", "Demo: nothing is sent
    yet", the 4,000-character note. English is final; Sinhala and Tamil are drafts marked for
    native review.
- **Rationale**: the smallest change to the existing screens; verdict wording comes from the
  server (FR-017).
- **Alternatives**: `react-native-keychain` (rejected: another native library; SecureStore is
  first-party Expo); React Query (rejected: one request, no caching needed).

## R10. Testing

- **Backend** (`uv run pytest`): `tests/test_app_api.py` with `TestClient`, `FakeAnalyser`,
  `fakeredis`, and the database fixture pattern from `test_storage_checks.py` (skips without
  PostgreSQL). Covers: registration stores only the hash; check without/with bad token → 401;
  rules-only labelled verdict; language and flag-language handling; redaction before storage and
  before the analyser; 429 without calling the analyser; no sender label or raw token in the
  database; no non-directory contact and no "safe" wording in the parts. Plus additions to
  `test_respond.py` (parts equal the joined reply), `test_analyse.py` (flag-language line),
  `test_check.py` (reply_language override) and `test_storage_checks.py` (origin stored).
- **App**: Node 24's built-in runner (`node --test`, which runs TypeScript directly) on pure modules
  with no React Native imports: `verdictView.ts` (response and failures → what the screen shows) and
  `i18n/strings.json` (all keys in three languages, demo note). No Jest or extra dependency. Then
  `pnpm typecheck` and the quickstart run on the emulator. Added after /speckit-analyze (finding D1).
