// The phone's scam classifier (spec 006; contracts/phone-model.md). Scores a message with the
// weights exported by eval/classifier/export.py into classifier.ts. Every step must match
// eval/classifier/features.py; model.test.ts checks the exported samples to 1e-6.
import exported from './classifier.ts';
import { mask } from './redact.ts';

export type PhoneModel = {
  version: string;
  buckets: number;
  ngram: [number, number];
  bias: number;
  /** At or above: worth checking, so the message is sent (false alarms at or under 10%). */
  threshold: number;
  /** At or above: the phone says "looks like a scam" at once (false alarms at or under 1%). */
  alert_threshold: number;
  mode: 'assist' | 'decide';
  weights: Record<string, number>;
};

// The same whitespace as features.py (JavaScript's and Python's built-in classes differ outside
// ASCII): tab to carriage return, space, no-break space, Ogham space, the U+2000-U+200A spaces,
// line and paragraph separators, narrow no-break, medium mathematical and ideographic spaces, BOM.
function isSpace(c: number): boolean {
  return (
    c === 0x20 ||
    (c >= 0x09 && c <= 0x0d) ||
    c === 0xa0 ||
    c === 0x1680 ||
    (c >= 0x2000 && c <= 0x200a) ||
    c === 0x2028 ||
    c === 0x2029 ||
    c === 0x202f ||
    c === 0x205f ||
    c === 0x3000 ||
    c === 0xfeff
  );
}

export function normalise(text: string): string {
  const t = text.normalize('NFC').toLowerCase();
  let out = '';
  let pendingSpace = false;
  for (let i = 0; i < t.length; i++) {
    const c = t.charCodeAt(i);
    if (isSpace(c)) {
      pendingSpace = out.length > 0;
      continue;
    }
    if (pendingSpace) out += ' ';
    pendingSpace = false;
    out += c >= 0x30 && c <= 0x39 ? '0' : t[i];
  }
  return ` ${out} `;
}

/** FNV-1a, 32 bit, one step per UTF-16 code unit (as features.py). */
export function fnv1a32(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}

function vectorise(text: string, m: PhoneModel): Map<number, number> {
  const t = normalise(mask(text));
  const counts = new Map<number, number>();
  for (let n = m.ngram[0]; n <= m.ngram[1]; n++) {
    for (let i = 0; i + n <= t.length; i++) {
      const b = fnv1a32(t.slice(i, i + n)) % m.buckets;
      counts.set(b, (counts.get(b) ?? 0) + 1);
    }
  }
  let sq = 0;
  for (const c of counts.values()) sq += c * c;
  const norm = Math.sqrt(sq);
  if (norm > 0) for (const [b, c] of counts) counts.set(b, c / norm);
  return counts;
}

function isModel(m: unknown): m is PhoneModel {
  const x = m as Partial<PhoneModel> | null;
  return (
    !!x &&
    typeof x.bias === 'number' &&
    typeof x.threshold === 'number' &&
    typeof x.alert_threshold === 'number' &&
    x.alert_threshold >= x.threshold &&
    typeof x.buckets === 'number' &&
    x.buckets > 0 &&
    Array.isArray(x.ngram) &&
    x.ngram.length === 2 &&
    typeof x.weights === 'object' &&
    x.weights !== null &&
    (x.mode === 'assist' || x.mode === 'decide')
  );
}

/** Scam probability, or null when the model is missing or broken (the patterns still work). */
export function scoreWith(m: unknown, text: string): number | null {
  if (!isModel(m)) return null;
  let z = m.bias;
  for (const [b, x] of vectorise(text, m)) z += x * (m.weights[String(b)] ?? 0);
  return 1 / (1 + Math.exp(-z));
}

export function scoreMessage(text: string): number | null {
  return scoreWith(exported, text);
}

/**
 * What the classifier makes of a message (spec 006 T038):
 * 'scam'  = sure enough for the instant "looks like a scam" alert;
 * 'check' = not sure enough to alarm anyone, but worth sending for a check;
 * 'none'  = no flag, or the model is missing or broken.
 */
export type ModelLevel = 'scam' | 'check' | 'none';

export function levelWith(m: unknown, text: string): ModelLevel {
  const p = scoreWith(m, text);
  if (p === null || !isModel(m)) return 'none';
  if (p >= m.alert_threshold) return 'scam';
  return p >= m.threshold ? 'check' : 'none';
}

export function classifierLevel(text: string): ModelLevel {
  return levelWith(exported, text);
}

export const MODEL_MODE: 'assist' | 'decide' = isModel(exported) ? exported.mode : 'assist';
export const MODEL_VERSION: string | null = isModel(exported) ? exported.version : null;
