# Research: Automatic scam alerts

Decisions made while planning spec 003 (2026-11-29). Spec 002's decisions still hold.

## R1. Running the check while the app is closed (FR-017)

- **Decision**: the Kotlin `SurakshaNotificationListenerService` starts a React Native headless
  task for every message it accepts: a new `IncomingMessageTaskService` (a `HeadlessJsTaskService`)
  with the message in its extras, task name `SurakshaIncoming`, `allowedInForeground = true`,
  timeout 30 s. JavaScript registers the task in `index.ts` with `AppRegistry.registerHeadlessTask`.
  The same path runs whether the app is open, in the background or swiped away: one pipeline,
  no second copy for the foreground.
- **Checked**: RN 0.88's `HeadlessJsTaskService` (`node_modules/react-native/ReactAndroid/.../
  HeadlessJsTaskService.kt`) uses `ReactApplication.reactHost`, which the app's `MainApplication`
  provides, and starts the React host if the app is not running. `HeadlessJsTaskContext` refuses a
  task in the foreground unless `isAllowedInForeground` is true.
- **Why it can start**: Android binds the notification listener itself, which keeps the app's
  process in a state that may start services. The listener survives the app being swiped away and
  is rebound after a phone restart while access is on. To verify on the emulator (SC-006).
- **Alternatives**: doing the filter, masking, HTTP and alert in Kotlin (rejected: a second copy of
  the filter and masking logic in another language; the app's verdict view and storage would be
  duplicated); a foreground service with a permanent notification (rejected: not needed while the
  listener is bound; adds a permanent icon).

## R2. Retrying when the server comes back (FR-016)

- **Decision**: waiting messages are retried (a) at the start of every headless task, (b) when the
  app comes to the foreground, and (c) when Android reports a working network again: the listener
  service registers `ConnectivityManager.registerDefaultNetworkCallback` and starts the headless
  task with `{ kind: "retry" }` on `onAvailable`. Messages older than 24 h are dropped instead.
- **Alternatives**: WorkManager / expo-background-task (rejected: another native dependency and
  minimum intervals of 15 minutes; the listener is already running).

## R3. The filter and masking patterns on the phone (FR-001, FR-002, FR-005)

- **Decision**: a new backend module `app/pipeline/device_filter.py` defines the filter from the
  server's own compiled patterns: every pattern in `extract.py` (link, bare domain, phone, account,
  amount, `.apk`), every pattern of every rule in `rules.py`, and the secret-word patterns of
  `redact.py`. A message "needs a check" when any of them matches. A script,
  `backend/scripts/export_mobile_patterns.py`, writes `mobile/src/filter/patterns.ts`: the filter
  patterns and the masking patterns, translated from Python to JavaScript syntax (`(?i)` prefix →
  `i` flag, `(?P<name>` → `(?<name>`), plus parity samples (each sample text with the filter
  decision and the masked text Python produces). A backend test fails when the JSON in the repo is
  out of date; a Node test fails when JavaScript disagrees with Python on any sample.
- **Masking**: the redaction algorithm (Luhn check on card numbers, secret before / after a code
  word, passwords) is ported to `mobile/src/filter/redact.ts` using the exported patterns; parity
  is enforced by the same samples. The masking gap found on 2026-11-28 (a bare code far from a code
  word) is therefore the same on both sides until `redact.py` is fixed, and the fix will reach the
  phone by re-exporting.
- **Rationale**: constitution V ("the same patterns ... exported at build time, never a
  hand-copied list"). Regex dialect differences are caught by the parity test, not by hope.
- **Alternatives**: calling the server for every message (rejected: every private message would
  leave the phone); a hand-written TypeScript list (rejected by the constitution).

## R4. Measuring the filter (FR-003, SC-003)

- **Decision**: `eval/score.py` also reports, for every sample, whether `device_filter.needs_check`
  passes it on: the share of scams passed on (gate ≥ 98%) and of genuine messages kept back (gate
  ≥ 70%, reported; a failing keep-back rate prints a warning but does not fail the run while the
  test set has only one genuine sample). The Python and JavaScript filters agree by construction
  (R3), so the eval needs no phone.

## R5. Storage on the phone (FR-018)

- **Decision**: one JSON file in the app's private document folder, written with
  `expo-file-system` (`File` in `Paths.document`), already part of Expo SDK 58 (no new native
  library). Contents: settings (language, chosen apps, pause, finished setup), found scams, waiting
  messages, the weekly counter and recently handled notification keys. Writes go through one
  queue so the headless task and the screens never overwrite each other; the UI subscribes to
  changes. Found scams are capped at 50, waiting messages at 20, handled keys at 200 (24 h).
- **Alternatives**: AsyncStorage (rejected: another native library and rebuild); SecureStore
  (rejected: meant for small secrets; the token stays there).

## R6. Duplicates (FR-007)

- **Decision**: a message is identified by its notification key plus a short hash of its text.
  The task skips any message whose id was handled in the last 24 h. WhatsApp re-posts with a new
  last message get a new id and are judged on their own (edge case).

## R7. Alert wording and ids

- **Decision**: alert title = the server's `wording.headline`; body = the server's
  `wording.type_label` and the sender label (from the notification, never stored on the server).
  The "could not check" notice is app text (`auto_wait_title`, `auto_wait_body` in
  `strings.json`), because it is not a verdict. Alert id = the message id from R6; the deep link is
  `suraksha-pay://alert/<id>`; demo links (`alert/demo-high`) keep working. The waiting notice uses
  `wait-<id>` and is cancelled (new `cancelAlert` in the Kotlin module) when the message is checked
  or dropped.

## R8. Removing the "Not checked yet" list (FR-011, FR-012)

- **Decision**: PR #9's in-memory `captured` list and its app-wide `onNotification` subscription
  are removed; Home lists found scams (from storage) and pasted checks. The Developer listener test
  shows the last 20 decisions (time, app, "kept back" / "checked: High" / "could not check") with
  no message text. The native `onNotification` event stays in the module but nothing subscribes.

## R9. Testing

- **Backend**: `tests/test_device_filter.py` (decisions on real-looking scam and genuine samples in
  four languages; the exported JSON is up to date).
- **App** (`pnpm test`, Node): `filter/filter.test.ts` (parity with Python on every sample),
  `alerts/store.test.ts` (caps, 24 h expiry, weekly counter, delete), `alerts/process.test.ts`
  (orchestration with fake check, alert and storage: kept-back messages never reach the check or
  storage; Low → nothing kept; High → pop-up; Medium → quiet; failure → quiet notice and waiting;
  retry → alert and notice cancelled; no "safe" anywhere).
- **Emulator**: quickstart.md (SMS via `adb emu sms send`, WhatsApp-style via
  `cmd notification post`, app swiped away, server cut with `adb reverse --remove`).
