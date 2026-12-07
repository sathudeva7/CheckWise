// What the phone does with one message before any network call (spec 003 FR-009, FR-010, FR-014;
// spec 006 research R3). Shared by Android's background task (src/alerts/process.ts)
// and the iPhone "Check message" action, which runs this same code in JavaScriptCore through
// src/filter/ios-entry.ts (spec 003 research R13). One copy, so both phones decide alike.
//
//   strong classifier flag ('scam') or a full   -> send, and warn at once ("looks like a scam");
//   scam rule (rule.*)                             the verdict then replaces that warning
//   weaker classifier flag ('check')            -> send quietly; warn only on the verdict
//   only an indicator (a link, a number,        -> `assist` mode: send quietly, as above
//   a rule word)                                   `decide` mode: keep back, as "nothing"
//   nothing                                     -> keep back: nothing is sent or kept
//
// The mode comes with the shipped model (classifier.ts). A missing or broken model means `assist`,
// so the patterns carry on alone.
import { filterHits } from './index.ts';
import { MODEL_MODE, type ModelLevel } from './model.ts';
import { mask } from './redact.ts';

/** Spec 002 contract: at most 20 `device_hits`. */
export const MAX_HITS = 20;
/** The device hit when the phone itself says "scam"; the server raises Low to Medium on it (spec 006 R6). */
export const MODEL_HIT = 'model.scam';
/** The device hit for a weaker classifier flag: worth checking, but the phone did not say "scam". */
export const MODEL_CHECK_HIT = 'model.check';

export type Decision =
  | { send: false }
  | {
      send: true;
      /** Sent as `device_hits`; the classifier's hit first, so the limit never drops it. */
      hits: string[];
      /** The text with OTPs, PINs, CVVs, passwords, cards and NICs masked: the only text sent. */
      masked: string;
      /** The phone is sure enough to warn before the server answers. */
      warnNow: boolean;
    };

export function decide(text: string, level: ModelLevel, mode: 'assist' | 'decide' = MODEL_MODE): Decision {
  const patternHits = filterHits(text);
  const fullRule = patternHits.some((h) => h.startsWith('rule.'));
  const modelHits = level === 'scam' ? [MODEL_HIT] : level === 'check' ? [MODEL_CHECK_HIT] : [];
  const hits = [...modelHits, ...patternHits].slice(0, MAX_HITS);
  if (hits.length === 0) return { send: false };
  if (mode === 'decide' && level === 'none' && !fullRule) return { send: false };
  const warnNow = level === 'scam' || fullRule;
  return { send: true, hits, masked: mask(text), warnNow };
}
