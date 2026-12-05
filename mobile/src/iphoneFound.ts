// iPhone (spec 003 User Story 2): the scams the "Check message" action found, read from the App
// Group (key `found`, data-model.md "App Group"). The action writes an entry only for a flagged
// message whose verdict was Medium or above, or "not sure"; it holds the server's reply (masked
// text and wording), never the message as received. Home lists them like Android's found scams and
// an alert tap opens one. Pure TypeScript (no React Native imports) so `pnpm test` can run it.
import type { FoundScam } from './alerts/store.ts';
import { checkOutcome } from './verdictView.ts';

/** Same limits as the Swift action (targets/check-message/SharedStore.swift). */
export const MAX_FOUND = 20;
export const MAX_FOUND_AGE_MS = 7 * 24 * 60 * 60 * 1000;

/** The `app` of every iPhone entry; `appNameFor` maps it to "Messages". */
export const IOS_MESSAGES_SOURCE = 'ios.messages';

function toFound(value: unknown, now: number): FoundScam | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  if (typeof v.id !== 'string' || v.id === '' || typeof v.received_at !== 'string') return null;
  const receivedAt = Date.parse(v.received_at);
  if (Number.isNaN(receivedAt) || now - receivedAt > MAX_FOUND_AGE_MS) return null;
  // The same shape check as a reply the app gets itself, so a bad entry can never show a risk.
  const outcome = checkOutcome({ status: 200, body: v.reply });
  if (outcome.kind !== 'ok') return null;
  return { id: v.id, app: IOS_MESSAGES_SOURCE, sender: null, receivedAt, check: outcome.response };
}

/** Found scams, newest first: at most `MAX_FOUND`, none older than 7 days, malformed ones skipped. */
export function parseFound(raw: string | null, now: number): FoundScam[] {
  if (!raw) return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(parsed)) return [];
  return parsed
    .map((v) => toFound(v, now))
    .filter((f): f is FoundScam => f !== null)
    .sort((a, b) => b.receivedAt - a.receivedAt)
    .slice(0, MAX_FOUND);
}

/** The verdict id an alert tap carries (`userInfo` set by Alerts.swift), or null. */
export function verdictIdOf(data: unknown): string | null {
  if (typeof data !== 'object' || data === null) return null;
  const d = data as Record<string, unknown>;
  if (typeof d.verdict === 'string' && d.verdict) return d.verdict;
  return verdictIdOf(d.body);
}
