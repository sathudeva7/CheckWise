// The iPhone "Check message" action (spec 003 User Story 2; contracts/check-message-action.md). A
// Shortcuts automation runs it for each SMS and iMessage (wake-up word: a single space).
//
//   message ── filter.js (same code as Android) ── nothing found ──▶ stop: nothing sent, kept or shown
//                    │
//                    └─ flagged ──▶ (strong flag: "looks like a scam" now)
//                                   ──▶ masked text to /app/check ──▶ Medium+ or "not sure": verdict
//                                                                    │   alert, kept for Home
//                                                                    ├─ Low / off-topic: nothing
//                                                                    └─ failed: "could not check",
//                                                                        masked copy kept 24 h for a retry
//
// The message text itself is never stored, logged or sent; only the masked text of a flagged
// message leaves the phone. Saved contacts are not skipped yet (constitution v1.5.0 exception;
// spec 005 User Story 5), so `sender` is accepted from the automation but not used.

import AppIntents
import Foundation

@main
struct CheckMessageExtension: AppIntentsExtension {}

struct CheckMessageIntent: AppIntent {
  static let title: LocalizedStringResource = "Check message"
  static let description = IntentDescription(
    "Suraksha-Pay looks at a message on this phone and warns you if it looks like a scam. Only messages that look suspicious are sent, with codes hidden, to be checked."
  )
  static let openAppWhenRun = false

  @Parameter(title: "Message")
  var message: String

  @Parameter(title: "Sender")
  var sender: String?

  /// Retries of earlier failed checks per run, so one run stays short.
  static let maxRetries = 3

  func perform() async throws -> some IntentResult {
    let text = message.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !text.isEmpty, !SharedStore.paused else { return .result() }
    let lang = SharedStore.lang
    var serverAnswered = true

    if let decision = PhoneFilter.decide(text) {
      let id = UUID().uuidString
      if decision.warnNow { await Alerts.warnNow(id: id, lang: lang) }
      let pending = SharedStore.Waiting(
        id: id, receivedAt: Date(), masked: decision.masked, hits: decision.hits, warned: decision.warnNow)
      let checked = await Self.check(pending, lang: lang)
      if !checked, !Task.isCancelled {
        serverAnswered = false
        if !decision.warnNow { await Alerts.couldNotCheck(id: id, lang: lang) }
        SharedStore.addWaiting(pending)
      }
    }

    // Older failed checks get another try only while the server is answering, so a run with no
    // connection ends after one timeout.
    if serverAnswered { await Self.retryWaiting(lang: lang) }
    return .result()
  }

  /// One masked message to the server. True when the server answered (whatever the risk).
  private static func check(_ m: SharedStore.Waiting, lang: String) async -> Bool {
    let result = await SurakshaApi.check(masked: m.masked, hits: m.hits, lang: lang)
    guard case .verdict(let reply) = result, !Task.isCancelled else { return false }
    if Alerts.shouldShow(reply) {
      // Saved before the alert, so a quick tap always finds it.
      SharedStore.addFound(id: m.id, receivedAt: m.receivedAt, reply: reply)
      _ = await Alerts.verdict(id: m.id, reply: reply)
    } else {
      // Low or off-topic: take back the early warning and the "could not check" notice. The server
      // raises a phone-flagged Low to Medium (spec 006 R6), so this is rare. Never says "safe".
      Alerts.remove([m.id, Alerts.waitId(m.id)])
    }
    return true
  }

  /// Messages whose check failed earlier get another try; older than 24 hours are dropped.
  private static func retryWaiting(lang: String) async {
    let (fresh, expired) = SharedStore.takeWaiting()
    Alerts.remove(expired.map(Alerts.waitId))
    for m in fresh.prefix(maxRetries) {
      guard !Task.isCancelled, await check(m, lang: lang) else { return }
      SharedStore.removeWaiting([m.id])
    }
  }
}

struct CheckMessageShortcuts: AppShortcutsProvider {
  static var appShortcuts: [AppShortcut] {
    AppShortcut(
      intent: CheckMessageIntent(),
      phrases: ["Check message with \(.applicationName)"],
      shortTitle: "Check message",
      systemImageName: "checkmark.shield"
    )
  }
}
