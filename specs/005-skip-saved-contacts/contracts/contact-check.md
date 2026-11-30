# Contracts: the contact check

The server API (`/app/check`, spec 002) is unchanged. These are the contracts inside the app.

## 1. Kotlin: `ContactCheck`, `ContactLookup` and `MessageGate` (new files in the notification-listener module)

```text
interface ContactLookup                      (the only way to the contacts provider)
    numberSaved(number): Boolean
    nameSaved(displayName): Boolean
    linkResolves(uri): Boolean
    The real one, AndroidContactLookup, asks the provider for the id column only
    (AndroidContactLookup.PROJECTION). No function returns a name, a number or a list.

ContactCheck.allowed(context): Boolean
    True when READ_CONTACTS is granted.

ContactCheck.decide(allowed, lookup, packageName, sender, personUri): Decision
    Decision = NOT_ALLOWED | SAVED_CONTACT | UNKNOWN
    Order (research R3): permission → contact link → number lookup → name rule → UNKNOWN.
    The name rule applies only to apps in ContactCheck.NAME_RULE_APPS (empty by default; never an
    SMS app). A name starting with "~" is always UNKNOWN.
    Any error from the lookup → UNKNOWN (the message is then filtered as in spec 003).
    Has no logging and returns nothing but the Decision.

ContactCheck.classify(sender): NUMBER | CHOSEN_NAME | NAME | NONE      (pure, unit-tested)
ContactCheck.normalise(number): String                                 (pure, unit-tested)

MessageGate.handle(decision, startTask: () -> Unit, countSkip: () -> Unit)     (pure, unit-tested)
    NOT_ALLOWED   → neither callback
    SAVED_CONTACT → countSkip() only
    UNKNOWN       → startTask() only
```

`SurakshaNotificationListenerService.onNotificationPosted` calls `decide`, then
`MessageGate.handle`, after its existing skips. The bundle with the message's text and sender is
built inside the `startTask` callback, so for a saved contact it is never created:

| Decision | Listener does |
| --- | --- |
| `NOT_ALLOWED` | returns; no task |
| `SAVED_CONTACT` | adds 1 to `contact_skips`; returns; no task |
| `UNKNOWN` | starts the `SurakshaIncoming` task exactly as in spec 003 contracts §1 |

The network callback's `{ "kind": "retry" }` task is started only when `allowed` is true.

## 2. JavaScript ↔ Kotlin: module functions (additions)

| Function | Returns | Purpose |
| --- | --- | --- |
| `isContactLookupAllowed()` | boolean | Home banner, Settings row, and `retryWaiting` |
| `isSavedContact(packageName: string, sender: string \| null)` | boolean | Judges a stored sender again before a retry (steps 2 to 4 of R3, with the name-rule list for that app; no contact link is stored). False when the lookup is not allowed |
| `getContactSkips()` | number | Developer screen |
| `resetContactSkips()` | void | "Delete my data" |

Asking for the permission uses React Native's `PermissionsAndroid.request(READ_CONTACTS)` from
the setup screen and from Settings; no module function is needed for it.

## 3. JavaScript: `Deps` in `src/alerts/process.ts` (addition)

```ts
contacts: { allowed(): boolean; isSaved(app: string, sender: string | null): boolean };
```

- `retryWaiting`: returns at once when `allowed()` is false. Before each retry, when
  `isSaved(w.app, w.sender)` is true, the message is removed and `alerts.cancel("wait-<id>")` is
  called; no check request is made.
- `handleIncoming`: unchanged. It only ever receives messages the listener judged `UNKNOWN`.

## 4. Manifest and build

- `<uses-permission android:name="android.permission.READ_CONTACTS" />` in the module's
  `AndroidManifest.xml`, with a comment naming this spec and the "lookup only" rule.
- The app must be rebuilt (`pnpm android`) because the module and the manifest change.

## 5. App strings (new keys in `src/i18n/strings.json`, en final; si and ta reviewed by a native speaker)

| Key | Used for |
| --- | --- |
| `contacts_title`, `contacts_body`, `contacts_point1..3`, `contacts_btn`, `contacts_limit` | Setup screen: what is looked up, that nothing is copied or sent, that contacts' messages are not checked, and the known limit with the paste advice (FR-008, FR-012) |
| `contacts_off_title`, `contacts_off_body`, `contacts_off_btn` | Home banner and Settings row when the lookup is not allowed (FR-009) |
| `contacts_on_row` | Settings row when it is allowed (FR-010) |
| `contacts_dev_skips` | Developer screen counter (FR-014) |

No key may contain "safe" as a judgement or call a skipped message "checked" (FR-011).
