// The check the "Check message" action makes (spec 003 FR-011, FR-016; contracts/
// check-message-action.md): `POST /app/check` with the install's device token, which the app saved
// in a keychain item shared with this extension (data-model.md "Keychain item").

import Foundation
import Security

enum CheckResult {
  /// The server's reply (spec 002 `/app/check` response), as JSON.
  case verdict([String: Any])
  /// No token yet, no API address, refused, over the limit, timed out or any other failure.
  case couldNotCheck
}

enum SurakshaApi {
  /// spec 002 contract: at most 4,000 characters of text.
  static let maxText = 4000
  static let timeout: TimeInterval = 15

  static func check(masked: String, hits: [String], lang: String) async -> CheckResult {
    guard let base = apiUrl(), let url = URL(string: "\(base)/app/check"), let token = deviceToken()
    else { return .couldNotCheck }

    var request = URLRequest(url: url, timeoutInterval: timeout)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "content-type")
    request.setValue("Bearer \(token)", forHTTPHeaderField: "authorization")
    let body: [String: Any] = [
      "text": String(masked.prefix(maxText)),
      "origin": "automation",
      "lang": lang,
      "device_hits": hits,
    ]
    guard let data = try? JSONSerialization.data(withJSONObject: body) else { return .couldNotCheck }
    request.httpBody = data

    do {
      let (reply, response) = try await URLSession.shared.data(for: request)
      guard
        (response as? HTTPURLResponse)?.statusCode == 200,
        let json = try? JSONSerialization.jsonObject(with: reply) as? [String: Any],
        isCheckResponse(json)
      else { return .couldNotCheck }
      return .verdict(json)
    } catch {
      return .couldNotCheck
    }
  }

  /// The same shape check as `isCheckResponse` in mobile/src/verdictView.ts.
  static func isCheckResponse(_ r: [String: Any]) -> Bool {
    guard
      let risk = r["risk"] as? String, ["Low", "Medium", "High", "Critical"].contains(risk),
      let source = r["source"] as? String, ["gemini", "rules_only"].contains(source),
      r["off_topic"] is Bool,
      r["redacted_text"] is String,
      let w = r["wording"] as? [String: Any],
      w["universal_rule"] is String, w["flags"] is [Any], w["contacts"] is [Any], w["offer_report"] is Bool
    else { return false }
    return true
  }

  /// HTTPS address written into api.json at build time (scripts/sync-ios-resources.mjs).
  private static func apiUrl() -> String? {
    guard
      let url = Bundle.main.url(forResource: "api", withExtension: "json"),
      let data = try? Data(contentsOf: url),
      let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
      let base = json["url"] as? String, base.hasPrefix("https://")
    else { return nil }
    return base
  }

  /// The token `expo-secure-store` saved for `keychainService: "suraksha"` (mobile/src/api.ts).
  /// The action never registers a device itself: the app does that on the setup page, so one
  /// install stays one device. No token → "could not check".
  private static func deviceToken() -> String? {
    let query: [String: Any] = [
      kSecClass as String: kSecClassGenericPassword,
      kSecAttrService as String: "suraksha:no-auth",
      kSecAttrAccount as String: Data("suraksha_device_token".utf8),
      kSecReturnData as String: true,
      kSecMatchLimit as String: kSecMatchLimitOne,
    ]
    var item: CFTypeRef?
    guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
      let data = item as? Data, let token = String(data: data, encoding: .utf8), !token.isEmpty
    else { return nil }
    return token
  }
}
