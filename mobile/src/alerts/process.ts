// One incoming message -> on-device filter -> masking -> /app/check -> alert, kept, or dropped
// (spec 003, data-model.md "Lifecycle of one message"). Runs in the background task, with the
// app open or closed. Dependencies are passed in, so this file is tested with Node.
//
// Privacy (FR-004, FR-012): a message the filter keeps back is only counted. A checked message
// that is not a scam leaves nothing behind. Only found scams, and masked messages waiting for a
// retry, are stored on the phone. Nothing here ever calls a message "safe" (FR-013).
//
// Spec 006, `assist` mode (research R3): the phone's scam classifier runs beside the patterns.
//   strong classifier flag ('scam') or a full   -> "looks like a scam" alert NOW, then the check;
//   scam rule (rule.*)                             the verdict updates the same alert
//   weaker classifier flag ('check'), or only   -> sent quietly; alert only on the verdict
//   an indicator (a link, a number)
//   nothing                                     -> counted, forgotten
// A missing or broken model never flags, so the patterns work alone.
import { filterHits } from '../filter/index.ts';
import type { ModelLevel } from '../filter/model.ts';
import { mask } from '../filter/redact.ts';
import type { CheckOutcome, CheckResponse } from '../verdictView.ts';
import {
  addFound,
  addWaiting,
  countKept,
  expireWaiting,
  isHandled,
  type Lang,
  logDecision,
  markHandled,
  type Outcome,
  removeWaiting,
  type StoredState,
  type WaitingMessage,
} from './store.ts';

/** What the Kotlin listener sends for one notification (contracts §1). */
export type Incoming = {
  kind: 'message';
  key: string;
  packageName: string;
  sender: string | null;
  conversation: string | null;
  text: string | null;
  postedAt: number;
  hidden?: boolean;
};

export type Origin = 'sms' | 'whatsapp' | 'viber';

export type CheckOptions = { origin: Origin; sender: string | null; hits: string[]; lang: Lang };

export type Deps = {
  store: { get(): StoredState; update(fn: (s: StoredState) => StoredState): Promise<StoredState> };
  check(masked: string, opts: CheckOptions): Promise<CheckOutcome>;
  alerts: { post(id: string, title: string, body: string, high: boolean): void; cancel(id: string): void };
  /** App text for the "could not check" notice and the early alert, in the given language. */
  strings(lang: Lang): { auto_wait_title: string; auto_wait_body: string; auto_flag_title: string; auto_flag_body: string };
  /** Spec 006: what the phone's classifier makes of this text. Runs on the phone; 'none' without a model. */
  classify(text: string): ModelLevel;
  appName(packageName: string): string;
  /**
   * Spec 005. The listener already drops messages from saved contacts before this file sees
   * them; this is for messages that waited for a retry. Yes or no only, never contact data.
   */
  contacts: { allowed(): boolean; isSaved(app: string, sender: string | null): boolean };
  now(): number;
};

const MAX_HITS = 20; // spec 002 contract: device_hits
const MAX_SENDER = 100; // spec 002 contract: sender
/** The device hit when the phone itself says "scam"; the server raises Low to Medium on it (spec 006 R6). */
export const MODEL_HIT = 'model.scam';
/** The device hit for a weaker classifier flag: worth checking, but the phone did not say "scam". */
export const MODEL_CHECK_HIT = 'model.check';

/** Same notification key and same text = the same message (research R6). FNV-1a, 32 bit. */
export function messageId(key: string, text: string): string {
  let h = 0x811c9dc5;
  const s = `${key}\n${text}`;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, '0');
}

export function originFor(packageName: string): Origin {
  if (packageName.includes('whatsapp') || packageName === 'com.android.shell') return 'whatsapp';
  if (packageName.includes('viber')) return 'viber';
  return 'sms';
}

const waitId = (id: string) => `wait-${id}`;

function outcomeOf(r: CheckResponse): Outcome {
  if (r.off_topic) return 'off_topic';
  return r.risk === 'Critical' ? 'critical' : r.risk === 'High' ? 'high' : r.risk === 'Medium' ? 'medium' : 'low';
}

type Meta = { id: string; app: string; sender: string | null; receivedAt: number };

/** A verdict came back: alert and keep it if it is a scam, otherwise leave nothing behind. */
async function applyVerdict(meta: Meta, r: CheckResponse, deps: Deps, phoneAlerted = false): Promise<Outcome> {
  const outcome = outcomeOf(r);
  deps.alerts.cancel(waitId(meta.id));
  if (outcome === 'high' || outcome === 'critical' || outcome === 'medium') {
    // Same id as the phone's early alert, so the verdict replaces it (spec 006 T029).
    const parts = [r.wording.type_label, deps.appName(meta.app), meta.sender].filter(Boolean);
    deps.alerts.post(meta.id, r.wording.headline ?? '', parts.join(' · '), outcome !== 'medium');
    await deps.store.update((s) => addFound(removeWaiting(s, meta.id), { ...meta, check: r }));
  } else {
    // The server raises a phone-flagged Low to Medium (guard rule 8), so this only removes an
    // early alert when an older server still answers Low or off-topic.
    if (phoneAlerted) deps.alerts.cancel(meta.id);
    await deps.store.update((s) => removeWaiting(s, meta.id));
  }
  return outcome;
}

/** The check failed: say so quietly and keep the masked message for a retry (FR-016). */
async function wait(meta: Meta, masked: string, hits: string[], deps: Deps, phoneAlerted: boolean): Promise<Outcome> {
  // A phone-flagged message already has its alert up; a second notice would only add noise.
  if (!phoneAlerted) {
    const t = deps.strings(deps.store.get().settings.lang);
    deps.alerts.post(waitId(meta.id), t.auto_wait_title, t.auto_wait_body.replace('{app}', deps.appName(meta.app)), false);
  }
  await deps.store.update((s) => {
    const before = s.waiting.find((w) => w.id === meta.id);
    const w: WaitingMessage = { ...meta, masked, hits, attempts: before ? before.attempts + 1 : 0 };
    return addWaiting(s, phoneAlerted ? { ...w, phoneAlerted } : w);
  });
  return phoneAlerted ? 'flagged_offline' : 'could_not_check';
}

async function log(deps: Deps, app: string, outcome: Outcome): Promise<void> {
  await deps.store.update((s) => logDecision(s, { at: deps.now(), app, outcome }));
}

export async function handleIncoming(msg: Incoming, deps: Deps): Promise<Outcome | 'paused'> {
  const { settings } = deps.store.get();
  if (settings.paused) return 'paused';
  const app = msg.packageName;

  if (msg.hidden || !msg.text) {
    await log(deps, app, 'hidden');
    return 'hidden';
  }
  const text = msg.text;
  const id = messageId(msg.key, text);
  const now = deps.now();

  // Claim the message atomically, so two tasks for the same notification cannot both check it.
  let duplicate = false;
  await deps.store.update((s) => {
    duplicate = isHandled(s, id, now);
    return duplicate ? s : markHandled(s, id, now);
  });
  if (duplicate) {
    await log(deps, app, 'duplicate');
    return 'duplicate';
  }

  const patternHits = filterHits(text);
  const level = deps.classify(text);
  // The classifier's hit goes first so the 20-hit limit never drops it.
  const modelHits = level === 'scam' ? [MODEL_HIT] : level === 'check' ? [MODEL_CHECK_HIT] : [];
  const hits = [...modelHits, ...patternHits].slice(0, MAX_HITS);
  if (hits.length === 0) {
    // Stays on the phone: only counted (FR-004). The text goes no further than this function.
    await deps.store.update((s) => logDecision(countKept(s, now), { at: now, app, outcome: 'kept_back' }));
    return 'kept_back';
  }

  const masked = mask(text);
  const sender = msg.sender ? msg.sender.slice(0, MAX_SENDER) : null;
  const meta: Meta = { id, app, sender, receivedAt: msg.postedAt || now };

  // Spec 006: the phone is sure enough to warn before the network answers (SC-003).
  const phoneAlerted = level === 'scam' || patternHits.some((h) => h.startsWith('rule.'));
  if (phoneAlerted) {
    const t = deps.strings(settings.lang);
    deps.alerts.post(id, t.auto_flag_title, t.auto_flag_body.replace('{app}', deps.appName(app)), true);
  }

  const result = await deps.check(masked, { origin: originFor(app), sender, hits, lang: settings.lang });
  const outcome =
    result.kind === 'ok'
      ? await applyVerdict(meta, result.response, deps, phoneAlerted)
      : await wait(meta, masked, hits, deps, phoneAlerted);
  await log(deps, app, outcome);
  return outcome;
}

/**
 * Retries waiting messages; drops the ones older than 24 hours (FR-016) and the ones whose
 * sender has become a saved contact (spec 005).
 */
export async function retryWaiting(deps: Deps): Promise<void> {
  const now = deps.now();
  let expired: WaitingMessage[] = [];
  await deps.store.update((s) => {
    const r = expireWaiting(s, now);
    expired = r.expired;
    return r.state;
  });
  for (const w of expired) deps.alerts.cancel(waitId(w.id));

  // Without the contact lookup nothing is checked automatically (spec 005 FR-009).
  if (!deps.contacts.allowed()) return;

  const { lang } = deps.store.get().settings;
  for (const w of [...deps.store.get().waiting]) {
    // The sender was saved as a contact while the message waited: drop it unchecked.
    if (deps.contacts.isSaved(w.app, w.sender)) {
      deps.alerts.cancel(waitId(w.id));
      if (w.phoneAlerted) deps.alerts.cancel(w.id);
      await deps.store.update((s) => removeWaiting(s, w.id));
      continue;
    }
    const result = await deps.check(w.masked, { origin: originFor(w.app), sender: w.sender, hits: w.hits, lang });
    if (result.kind !== 'ok') {
      // Still unreachable: count the attempt and stop for now; the next trigger tries again.
      await deps.store.update((s) => ({
        ...s,
        waiting: s.waiting.map((x) => (x.id === w.id ? { ...x, attempts: x.attempts + 1 } : x)),
      }));
      return;
    }
    const outcome = await applyVerdict(w, result.response, deps, w.phoneAlerted ?? false);
    await log(deps, w.app, outcome);
  }
}
