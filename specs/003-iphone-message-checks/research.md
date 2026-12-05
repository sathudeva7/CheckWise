# Research: iPhone message checks (spec 003)

Decisions for the plan. Each has the decision, why, and what else was considered. Facts about this
repo were checked in the code on 2026-11-29. Facts about iOS that could not be checked here are
marked **verify in R1** and are the first task of the build.

## R1. Device spike first (day 1)

**Decision**: Before any feature work, build a throwaway iPhone build with the three native
targets and check on a real iPhone:

1. A Shortcuts "Message" automation accepts a single space as "Message Contains"; if not, a single
   "."; it runs for English, Sinhala-script and Tamil-script messages.
2. "Run Immediately" with "Notify When Run" off runs the action with no prompt.
3. An action from an App Intents extension appears in the Shortcuts app without importing
   anything, runs in the background, can make an HTTPS request and post a local notification
   within the time iOS allows.
4. WhatsApp's Forward → share icon offers Suraksha-Pay and passes the message text.
5. Tapping a notification posted by the extension reaches the app's notification-response handler.
6. `@bacons/apple-targets` includes files from a symlinked folder (R10).

**Why**: Stories 1 and 2 rest on iOS behaviour nobody on the team has tried. Checking it costs
half a day; finding out on 8 Dec would cost the iPhone demo.

**Fallbacks** (recorded in the spec's Assumptions):
- 1 fails → a few wake-up words exported from rules.py (R6) with ≥ 80% of scams containing one.
- 3 fails in an extension → move the intent into the main app target (`_shared` folder, R2).
- 3 fails entirely → the shortcut uses "Get Contents of URL" and "Show Notification" only for the
  demo, with the on-device filter skipped. This breaks constitution V, so it needs the owner's
  decision first; it is not planned.
- 5 fails → the notification opens the app on Home with the latest stored verdict (R7).

### R1 results (29 Nov 2026, iPhone on iOS 26.6.1, EAS cloud build)

The spike ran on branch `spike/ios-targets` (never merged; test sheet `mobile/SPIKE.md`). The
build Mac has Xcode 16.4, which cannot build Expo SDK 58 (it needs Swift 6.2 / Xcode 26), so the
spike was built with EAS Build in Expo's cloud.

| Item | Result | Notes |
| --- | --- | --- |
| 1. Space as "Message Contains" | **Pass** | Accepted; runs for English, Sinhala-script and Tamil-script messages; "Ok" (no space) does not run, as expected |
| 2. Run Immediately, no prompt | **Pass** | iOS asks only while the automation is set to "Run After Confirmation"; the setup steps must say "Run Immediately" clearly |
| 3. Action listed without import, background run, HTTPS, notification | **Pass** | HTTPS 200; 0.2–1.3 s per run; works and notifies with the phone locked |
| 4. WhatsApp share passes text | Not tested | Covered by the US1 device check (T019) |
| 5. Notification tap reaches the app | **Pass** | `expo-notifications` receives the extension's `userInfo` (`verdict`) |
| 6. Symlinked shared folder | **Fail on EAS** | Compiles with Xcode 16.4 locally, but the EAS (Xcode 26) build of MessageFilter could not see a symlinked folder: "cannot find 'SpikeShared' in scope" |
| SMS filter listed, Junk test | Not tested | Covered by the US4 device check (T051) |

**Decisions**:
- The broad wake-up word stands (FR-008); the keyword fallback (T029) is skipped.
- R10 uses its fallback: `scripts/sync-ios-resources.mjs` copies the shared Swift core into each
  target folder before prebuild (generated, gitignored), instead of a symlink. It must also run
  on EAS (an `eas-build-post-install` script in `mobile/package.json`).
- iPhone builds use EAS Build (`mobile/eas.json`) until the build Mac has Xcode 26; local
  `pnpm ios --device` needs Xcode 26.
- The `@bacons/apple-targets` EAS signing worked for all four bundle IDs and the App Group,
  after the Apple Developer Program License Agreement was accepted.

## R2. How native iPhone code gets into an Expo project

**Decision**: keep Continuous Native Generation (both `mobile/android` and `mobile/ios` are
gitignored, `mobile/.gitignore` lines 40–41). Add native targets with `@bacons/apple-targets`
5.0.0 (peer `expo >= 52`), which supports the `app-intent`, `share` and `message-filter` target
types, from folders under `mobile/targets/`. Use `expo-share-intent` 9.0.0 (peer `expo ^58`) for
the share extension, with `disableAndroid: true`.

**Why**: CNG is how the Android side already works; generated folders stay out of git. One
library covers the action and the filter; the share library already handles text, the App Group
and the hand-off to JavaScript.

**Alternatives**: committing `mobile/ios` (rejected: two styles in one app, prebuild would
overwrite edits); hand-written config plugins (more code for the same result);
`expo-share-extension` (only needed for a custom share UI, which the spec does not ask for).
`expo-share-intent` on Android (rejected for now: FR-003 keeps Android unchanged; Android share
is its own later slice).

## R3. Where the automated check runs

**Decision**: an App Intents extension target `mobile/targets/check-message/` with one intent,
`CheckMessageIntent` ("Check message"), that takes the message text as a parameter, does not open
the app, and registers an App Shortcut so it appears in the Shortcuts app on install. The intent
is pure Swift: on-device filter → mask → `POST /app/check` → local notification → store the
reply for the app (R7).

**Why**: an intent in the main app target would start the React Native app in the background for
every message, which is slow and heavy for a check that usually ends in "filter found nothing".
An extension is a small process with no JavaScript.

**Alternatives**: main-target intent (fallback in R1); a shortcut that calls the API directly
(rejected by the 29 Nov clarification: masking must happen on the phone).

## R4. Sharing the device token, language and API address with the extension

**Decision**:
- **Token**: the app saves the device token with `expo-secure-store` using
  `keychainService: "suraksha"` and `accessGroup: "<TeamID>.lk.surakshapay.shared"`. On iOS,
  expo-secure-store saves under the keychain service `"<service>:no-auth"` with the key as
  `kSecAttrAccount` (checked in `node_modules/expo-secure-store/ios/SecureStoreModule.swift`,
  lines 98 and 186–198), so the extension reads service `suraksha:no-auth`, account
  `suraksha_device_token`, in the same access group. If there is no token, the extension
  registers (`platform: "ios"`) and saves it the same way, so the app and the extension share one
  install.
- **Language**: the app writes the chosen language to the App Group
  `group.lk.surakshapay.app` (UserDefaults key `lang`) whenever it changes; the extension reads
  it, defaulting to `en`.
- **API address**: written into each target's Info.plist at build time from
  `EXPO_PUBLIC_API_URL`; it must be HTTPS (App Transport Security), so the demo uses a deployed
  backend or an HTTPS tunnel.

**Why**: the keychain keeps the token out of plain files; the shared access group is the standard
way for an app and its extensions to share a secret. Language is not secret, so the App Group is
enough.

**Alternatives**: token in App Group UserDefaults (rejected: a secret in a plain file); a
separate check-only key (dropped by the 29 Nov clarification).

## R5. One export of the on-device patterns for both platforms

**Decision**: a new module `backend/app/device_patterns.py` builds a JSON document from
`rules.RULES`, the "do not share" exception, the new `rules.DEVICE_SIGNALS` (R6) and the masking
patterns in `redact.py`, and writes it to `mobile/assets/device-patterns.json` (committed). It also
writes `mobile/assets/device-patterns.vectors.json`: sample inputs with the Python results (which
rules and signals match, the masked text). A pytest test fails if either committed file differs
from a fresh export, so a rules change without a re-export cannot be merged.

The export converts Python-only syntax to the shared dialect (`(?P<name>` → `(?<name>`; flags as a
separate field) and refuses patterns that use features outside the subset both Python `re` and
ICU (`NSRegularExpression`) support. Swift tests run every vector (R11), so a pattern that behaves
differently on iOS fails CI.

**Why**: constitution V ("exported at build time, never a hand-copied list") and one export for
Android and iPhone. Card masking keeps its Luhn check in code on each side (it is logic, not a
pattern list).

**Alternatives**: the app downloads patterns from the server at run time (rejected: the SMS
filter must work offline from first install, FR-025; build time is what the constitution says);
writing Swift regexes by hand (forbidden).

## R6. Making the on-device filter catch ≥ 98% of scams

**Decision**: today's `RULES` are six high-precision risk rules for the basic verdict; as a
pre-filter they would miss plain link phishing. Add `DEVICE_SIGNALS` to `rules.py`: broad "this
needs a check" signals that never set a risk: links and short links, `.apk`, OTP / PIN / CVV /
password words in the three languages, money words and amounts (Rs, LKR, රු, ரூ), bank and
authority names, prize and parcel words, and the urgency words. A message is flagged if any
signal or any rule matches. Add `eval/score.py --device-filter`, which applies the export (in
Python) to every sample and reports the share of scams flagged (gate ≥ 98%) and the share of
genuine messages flagged (reported, no gate).

**Why**: the constitution gate is about what the filter lets through to the server; missing a
scam on the phone means the user never hears about it. Signals live in rules.py so they are
reviewed and exported like the rules.

**Risk**: `eval/samples/examples.jsonl` has 7 samples (6 scams) today, so 98% is not yet a
meaningful figure. Growing the set to the project's 100-sample target is separate work (shared
with the Android filter, Dec 3); this plan only adds the measurement.

**Alternatives**: flag every message (rejected: every message would leave the phone, breaking
constitution V); an on-device classifier (a pilot feature, constitution VIII).

## R7. The notification and opening the verdict

**Decision**: the extension posts a local notification (UserNotifications) when the verdict is
Medium, High, Critical or uncertain:
- title: `wording.headline`, with `wording.basic_label` before it when present;
- body: `wording.bank_step`, else `wording.advice`, else the first warning sign's `text`, then
  `wording.universal_rule` on its own line (constitution III: every reply ends with it);
- `userInfo`: `{ "verdict": "<file name>" }`.

The extension saves the full `/app/check` reply as a file in the App Group
(UserDefaults key `verdict.<check_id or uuid>`, a JSON string `{ saved_at, reply }`; newest 20 kept,
entries older than 7 days deleted). React Native reads it with `ExtensionStorage.get` from
`@bacons/apple-targets`, which reads App Group UserDefaults, not files. When the
user taps the notification, the app reads that file and shows it on the existing Verdict screen,
so no new server endpoint is needed and the message text never goes into a link (FR-015). The app
deletes the entry after showing it. On failure the extension posts the fixed "could not check"
notice in the user's language, also ending with the reminder; the translations (`ios_could_not_check`
and `v_rule`) are copied into the target from `mobile/src/i18n/strings.json` by
`mobile/scripts/sync-ios-resources.mjs` before each prebuild.

Notification permission and tap handling use `expo-notifications` 58.1 in the app (asked on the
automation setup page, not at first run).

**Why**: reuses the Verdict screen and the reply shape the app already renders (spec 002). Only
flagged messages, which the user will want to read, are kept, and only until shown.

**Alternatives**: a `GET /app/checks/{id}` endpoint (rejected for this slice: more server work and
a new read path for stored messages); putting the verdict in a deep link (rejected: FR-015).

## R8. React Native side on iPhone

**Decision**:
- `modules/notification-listener` uses `requireNativeModule`, which throws on iPhone. Switch to
  `requireOptionalNativeModule` and make every exported function a safe no-op (returning
  "not available") when the module is missing; `state.tsx` skips the listener off Android.
- First run on iPhone replaces the notification-access and battery steps with one iPhone page
  (share tip, optional automation setup, optional SMS filter when built). Home hides the
  watched-apps list and notification-access status.
- New screen `IphoneSetup.tsx`: the wake-up word with a copy button, the steps, "Open Shortcuts"
  (`Linking.openURL('shortcuts://')`), and the notification permission request.
- `App.tsx` wraps the app in `ShareIntentProvider`; shared text goes to the Checking screen with
  `origin: "share"`; a share with no text shows the "text only for now" note.
- `api.ts` takes the origin as an argument, registers with `platform: Platform.OS`, and uses the
  keychain options from R4 on iPhone.
- All new text in `strings.json` (en, si, ta). Sinhala and Tamil drafts are marked for native
  review before the demo.

**Why**: smallest change to the existing screens; Android keeps its current paths.

## R9. Backend changes

**Decision**: in `backend/app/api/mobile.py`, `RegisterRequest.platform` accepts `"android"` and
`"ios"`; `Origin` adds `"automation"`. `devices.platform` and `messages.origin` are already
`String(16)` columns, so no migration is needed. Tests in `test_app_api.py`. The contract file
for spec 002 gets the two new values.

**Why**: the smallest change that lets the server tell iPhone installs and automated checks apart
for measurement.

## R10. Swift code shared by the action and the SMS filter

**Decision**: the pure Swift core (pattern loading, filter, masking with Luhn, API client) lives
in `mobile/targets/check-message/Core/`. The SMS filter target links the same folder through a
symlink (verify in R1; fallback: a prebuild step copies it). A Swift package at
`mobile/targets/Package.swift` points at the same files so `swift test` runs on a Mac without a
simulator.

**Why**: one implementation for both targets; testable without Xcode UI.

## R11. Testing

**Decision**:
- Backend: pytest for the API changes, the export (freshness, dialect check), the new signals
  (test-first, CODEOWNERS), and `score.py --device-filter`.
- Swift: `swift test` in `mobile/targets/` runs every vector from
  `device-patterns.vectors.json` through the Swift filter and masking, and tests the notification
  text choice and the "send nothing when nothing matched" rule. New command in AGENTS.md:
  `pnpm test:ios-core`.
- JavaScript: `node --test` on pure modules (share text handling, the iPhone setup view model,
  strings in three languages).
- Device: the quickstart on a real iPhone (Stories 1, 2 and 4 cannot be tested on the
  simulator).

## R12. SMS filter (stretch)

**Decision**: a `message-filter` target using the same core and the bundled export. It files a
message under Junk only when a **rule** with risk High matches (after the "do not share"
exception), never on signals alone, and otherwise returns `.none`. No network deferral
(`ILMessageFilterExtensionNetworkURL` is not set), so nothing leaves the phone.

**Why**: signals are deliberately broad (R6); a genuine bank OTP SMS contains "OTP" and must not
land in Junk (FR-024). High-risk rules are precise enough to hide a message.

**Alternatives**: Junk on any signal (rejected: hides genuine bank messages); server deferral
(out of scope).

## R13. Running the Android filter on iPhone (added 2026-12-05)

**Question**: Android's filter (patterns and masking, `mobile/src/filter/`, from
`export_mobile_patterns.py`) and the spec 006 phone classifier are TypeScript, run in the
background JavaScript task. The iPhone action is a Swift App Intents extension with no React
Native. How does it run the same filter?

**Decision**: pack `mobile/src/filter/ios-entry.ts` and its imports into one plain JavaScript file
(`targets/check-message/filter.js`) at build time with the TypeScript compiler already in the
project (`scripts/build-ios-filter.mjs`), and run it in JavaScriptCore inside the action
(`PhoneFilter.swift`). The decision itself (`decide.ts`: hits, masking, "warn now") is shared with
Android's `process.ts`, so the two phones cannot drift.

**Evidence (5 Dec, this Mac)**:
- All 73 exported samples (33 pattern samples, 40 classifier samples) give exactly the same
  decision in JavaScriptCore (`osascript -l JavaScript`) as in Node; classifier scores match
  Python to 2e-16; 0.25–0.45 ms per message.
- From Swift on macOS (`JSContext`), loading the 1 MB bundle takes about 44 ms; a Sinhala-script
  message gets its OTP masked.
- JavaScriptCore on iOS 17+ supports the regex features the patterns use (named groups,
  look-behind, the `i` flag).

**Why**: one copy of the filter for both phones (constitution V: never a hand-copied list); the
existing Node tests cover it; retraining the classifier or changing `rules.py` reaches the iPhone
on the next build; no Swift port of the classifier's normalisation and hashing to keep in step.

**Alternatives**: a Swift port of the filter, masking and classifier with a separate Python export
and vector tests (the original T020–T036; rejected: twice the code and a drift risk, five days
before the deadline); opening the app for each message (rejected: intrusive); sending every
message to the server (rejected: constitution V).

**Limits**: the action loads the bundle once per run (tens of ms); the SMS filter extension
(stretch, R12) has tighter memory limits and is not covered by this decision.
