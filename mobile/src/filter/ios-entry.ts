// Entry point of the filter bundle the iPhone "Check message" action runs in JavaScriptCore
// (spec 003 research R13). scripts/build-ios-filter.mjs packs this file and everything it imports
// into targets/check-message/filter.js; the Swift side calls `SurakshaFilter.check(text)`.
// Nothing here may use React Native, Node or network APIs: plain JavaScript only.
import { decide } from './decide.ts';
import { classifierLevel, MODEL_VERSION } from './model.ts';

/** The phone's decision for one message, as JSON (see `Decision` in decide.ts). */
export function check(text: string): string {
  return JSON.stringify(decide(text, classifierLevel(text)));
}

(globalThis as Record<string, unknown>).SurakshaFilter = { check, modelVersion: MODEL_VERSION };
