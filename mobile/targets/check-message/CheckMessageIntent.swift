// The iPhone "Check message" action (spec 003). A Shortcuts automation runs it for each SMS and
// iMessage (wake-up word: a single space).
//
// TEMPORARY (FR-027, constitution v1.3.0 exception to principle V): until the on-device filter is
// built (spec 003 US2), the action only saves each message on the phone so the app's Home can list
// it as "not checked yet", like Android's list. It sends nothing anywhere. It keeps the newest 20
// messages for at most 24 hours (data-model.md App Group.inbox). When the filter lands, this file
// runs the filter first and keeps only flagged messages.

import AppIntents
import Foundation

@main
struct CheckMessageExtension: AppIntentsExtension {}

struct CheckMessageIntent: AppIntent {
  static let title: LocalizedStringResource = "Check message"
  static let description = IntentDescription(
    "Suraksha-Pay looks at a message you received. It stays on this phone."
  )
  static let openAppWhenRun = false

  @Parameter(title: "Message")
  var message: String

  @Parameter(title: "Sender")
  var sender: String?

  func perform() async throws -> some IntentResult {
    let text = message.trimmingCharacters(in: .whitespacesAndNewlines)
    if text.isEmpty { return .result() }
    let from = sender?.trimmingCharacters(in: .whitespacesAndNewlines)
    Inbox.add(text: text, sender: (from?.isEmpty ?? true) ? nil : from, at: Date())
    return .result()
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

/// The temporary on-phone list the app's Home reads (App Group UserDefaults key `inbox`).
enum Inbox {
  static let appGroup = "group.lk.surakshapay.app"
  static let key = "inbox"
  static let maxEntries = 20
  static let maxAge: TimeInterval = 24 * 60 * 60

  struct Entry: Codable {
    let id: String
    let text: String
    let sender: String?
    let received_at: String
  }

  static func add(text: String, sender: String?, at now: Date) {
    guard let defaults = UserDefaults(suiteName: appGroup) else { return }
    let iso = ISO8601DateFormatter()
    var entries: [Entry] = []
    if let raw = defaults.string(forKey: key), let data = raw.data(using: .utf8) {
      entries = (try? JSONDecoder().decode([Entry].self, from: data)) ?? []
    }
    entries.insert(
      Entry(id: UUID().uuidString, text: text, sender: sender, received_at: iso.string(from: now)),
      at: 0
    )
    entries = entries.filter { entry in
      guard let at = iso.date(from: entry.received_at) else { return false }
      return now.timeIntervalSince(at) <= maxAge
    }
    if entries.count > maxEntries { entries = Array(entries.prefix(maxEntries)) }
    if let data = try? JSONEncoder().encode(entries), let raw = String(data: data, encoding: .utf8) {
      defaults.set(raw, forKey: key)
    }
  }
}
