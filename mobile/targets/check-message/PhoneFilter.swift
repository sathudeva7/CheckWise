// Runs the phone's filter (spec 003 FR-009, FR-010, FR-014; research R13): the same TypeScript the
// Android app runs (mobile/src/filter/), packed into filter.js at build time by
// scripts/build-ios-filter.mjs and run here in JavaScriptCore. Nothing is ported to Swift, so the
// patterns, masking and classifier cannot drift between the two phones.

import Foundation
import JavaScriptCore

/// What the filter decided for one message (`Decision` in mobile/src/filter/decide.ts).
struct FilterDecision {
  /// Device hits sent as `device_hits`, the classifier's first.
  let hits: [String]
  /// The message with codes, passwords, cards and NICs masked: the only text that is sent.
  let masked: String
  /// The phone is sure enough to warn before the server answers.
  let warnNow: Bool
}

enum PhoneFilter {
  /// `nil` = keep the message back: nothing found, or the filter could not run. A missing or broken
  /// filter must never send everything, so every failure here means "send nothing".
  static func decide(_ text: String) -> FilterDecision? {
    guard
      let url = Bundle.main.url(forResource: "filter", withExtension: "js"),
      let source = try? String(contentsOf: url, encoding: .utf8),
      let context = JSContext()
    else { return nil }

    // With no exception handler set, JavaScriptCore keeps an uncaught error in `exception`.
    context.evaluateScript(source)
    guard
      context.exception == nil,
      let filter = context.objectForKeyedSubscript("SurakshaFilter"), filter.isObject,
      let result = filter.invokeMethod("check", withArguments: [text]),
      context.exception == nil,
      result.isString,
      let data = result.toString().data(using: .utf8),
      let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
      json["send"] as? Bool == true,
      let hits = json["hits"] as? [String], !hits.isEmpty,
      let masked = json["masked"] as? String,
      let warnNow = json["warnNow"] as? Bool
    else { return nil }
    return FilterDecision(hits: hits, masked: masked, warnNow: warnNow)
  }
}
