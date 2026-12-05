// The action's notifications (spec 003 FR-012, FR-013; spec 006 SC-003; contracts/
// check-message-action.md). No wording is written in Swift: verdict text comes from the server's
// reply, and the texts shown before or without a reply come from notice-strings.json, written at
// build time from the app's reviewed strings. Every notification ends with the reminder that no
// bank, police officer or CBSL will ever ask for an OTP, PIN or CVV. Nothing here says "safe".

import Foundation
import UserNotifications

enum Alerts {
  /// "This looks like a scam": the phone's own early warning, replaced by the verdict (same id).
  static func warnNow(id: String, lang: String) async {
    guard let t = texts(lang) else { return }
    await post(id: id, title: t["auto_flag_title"], body: t["auto_flag_body"], rule: t["v_rule"], verdictId: nil)
  }

  /// "Could not check a message": no risk level, ever (FR-013).
  static func couldNotCheck(id: String, lang: String) async {
    guard let t = texts(lang) else { return }
    await post(
      id: waitId(id), title: t["auto_wait_title"], body: t["auto_wait_body"], rule: t["v_rule"], verdictId: nil)
  }

  /// The server's verdict. Returns true when it is shown (Medium or above, or "not sure").
  static func verdict(id: String, reply: [String: Any]) async -> Bool {
    remove([waitId(id)])
    guard shouldShow(reply), let w = reply["wording"] as? [String: Any] else { return false }
    let title = [w["basic_label"] as? String, w["headline"] as? String]
      .compactMap { $0?.isEmpty == false ? $0 : nil }
      .joined(separator: " · ")
    let flags = w["flags"] as? [[String: Any]]
    let body = nonEmpty(w["bank_step"]) ?? nonEmpty(w["advice"]) ?? nonEmpty(flags?.first?["text"])
    await post(id: id, title: title, body: body, rule: w["universal_rule"] as? String, verdictId: id)
    return true
  }

  /// Medium, High or Critical, or the server was not sure; never for an off-topic or Low reply.
  static func shouldShow(_ reply: [String: Any]) -> Bool {
    if reply["off_topic"] as? Bool == true { return false }
    let risk = reply["risk"] as? String ?? "Low"
    return risk != "Low" || reply["uncertain"] as? Bool == true
  }

  static func remove(_ ids: [String]) {
    UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: ids)
  }

  static func waitId(_ id: String) -> String { "wait-\(id)" }

  private static func post(id: String, title: String?, body: String?, rule: String?, verdictId: String?) async {
    let content = UNMutableNotificationContent()
    content.title = title ?? ""
    content.body = [body, rule].compactMap { $0?.isEmpty == false ? $0 : nil }.joined(separator: "\n")
    content.sound = .default
    if let verdictId {
      // expo-notifications passes `body` to the app as the notification's data (research R1.5).
      content.userInfo = ["verdict": verdictId, "body": ["verdict": verdictId]]
    }
    try? await UNUserNotificationCenter.current().add(
      UNNotificationRequest(identifier: id, content: content, trigger: nil))
  }

  /// notice-strings.json (scripts/sync-ios-resources.mjs): { lang: { key: text } }.
  private static func texts(_ lang: String) -> [String: String]? {
    guard
      let url = Bundle.main.url(forResource: "notice-strings", withExtension: "json"),
      let data = try? Data(contentsOf: url),
      let all = try? JSONSerialization.jsonObject(with: data) as? [String: [String: String]]
    else { return nil }
    return all[lang] ?? all["en"]
  }

  private static func nonEmpty(_ value: Any?) -> String? {
    guard let s = value as? String, !s.isEmpty else { return nil }
    return s
  }
}
