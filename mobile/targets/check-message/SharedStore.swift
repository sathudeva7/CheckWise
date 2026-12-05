// What the "Check message" action and the app share through the App Group
// `group.lk.surakshapay.app` (spec 003 data-model.md "App Group"). Only flagged messages are ever
// written here, and only masked: found scams for Home and the alert tap, and masked messages
// waiting for a retry. A message the filter keeps back leaves nothing behind (constitution V).

import Foundation

enum SharedStore {
  static let appGroup = "group.lk.surakshapay.app"
  static let maxFound = 20
  static let foundMaxAge: TimeInterval = 7 * 24 * 60 * 60
  static let maxWaiting = 20
  static let waitingMaxAge: TimeInterval = 24 * 60 * 60

  private static var defaults: UserDefaults? { UserDefaults(suiteName: appGroup) }
  private static let iso = ISO8601DateFormatter()

  /// The app's language (`setSharedSettings` in mobile/src/shared.ts); English until the app sets it.
  static var lang: String {
    let value = defaults?.string(forKey: "lang") ?? "en"
    return ["en", "si", "ta"].contains(value) ? value : "en"
  }

  /// "Pause warnings" in the app's settings: the action then checks nothing.
  static var paused: Bool { defaults?.string(forKey: "paused") == "true" }

  // MARK: Found scams (key `found`): Home lists them; an alert tap opens one.

  static func addFound(id: String, receivedAt: Date, reply: [String: Any], now: Date = Date()) {
    var entries = readArray("found").filter { entry in
      guard let at = (entry["received_at"] as? String).flatMap(iso.date(from:)) else { return false }
      return now.timeIntervalSince(at) <= foundMaxAge && entry["id"] as? String != id
    }
    entries.insert(["id": id, "received_at": iso.string(from: receivedAt), "reply": reply], at: 0)
    writeArray("found", Array(entries.prefix(maxFound)))
  }

  // MARK: Waiting (key `waiting`): masked messages whose check failed, retried on later runs.

  struct Waiting {
    let id: String
    let receivedAt: Date
    let masked: String
    let hits: [String]
    let warned: Bool
  }

  static func addWaiting(_ w: Waiting) {
    var entries = readArray("waiting").filter { $0["id"] as? String != w.id }
    entries.append([
      "id": w.id, "received_at": iso.string(from: w.receivedAt), "masked": w.masked, "hits": w.hits,
      "warned": w.warned,
    ])
    writeArray("waiting", Array(entries.suffix(maxWaiting)))
  }

  /// Waiting messages, oldest first; those older than 24 hours are dropped (spec 003 FR-016).
  static func takeWaiting(now: Date = Date()) -> (fresh: [Waiting], expired: [String]) {
    var fresh: [Waiting] = []
    var expired: [String] = []
    for entry in readArray("waiting") {
      guard let id = entry["id"] as? String else { continue }
      guard
        let at = (entry["received_at"] as? String).flatMap(iso.date(from:)),
        now.timeIntervalSince(at) <= waitingMaxAge,
        let masked = entry["masked"] as? String,
        let hits = entry["hits"] as? [String]
      else {
        expired.append(id)
        continue
      }
      fresh.append(
        Waiting(id: id, receivedAt: at, masked: masked, hits: hits, warned: entry["warned"] as? Bool ?? false))
    }
    if !expired.isEmpty { removeWaiting(Set(expired)) }
    return (fresh, expired)
  }

  static func removeWaiting(_ ids: Set<String>) {
    writeArray("waiting", readArray("waiting").filter { !ids.contains($0["id"] as? String ?? "") })
  }

  // MARK: JSON strings in UserDefaults (the app reads them with ExtensionStorage.get).

  private static func readArray(_ key: String) -> [[String: Any]] {
    guard
      let raw = defaults?.string(forKey: key), let data = raw.data(using: .utf8),
      let array = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]]
    else { return [] }
    return array
  }

  private static func writeArray(_ key: String, _ array: [[String: Any]]) {
    guard
      let data = try? JSONSerialization.data(withJSONObject: array),
      let raw = String(data: data, encoding: .utf8)
    else { return }
    defaults?.set(raw, forKey: key)
  }
}
