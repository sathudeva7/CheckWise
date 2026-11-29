// TEMPORARY (spec 003 FR-027; constitution v1.3.0 exception to principle V): on iPhone, the
// "Check message" action saves each message the Shortcuts automation passes to it in the App
// Group (key `inbox`, data-model.md App Group.inbox). This turns that list into the rows Home
// already shows for Android's captured messages: "not checked yet", never with a risk level.
// Pure TypeScript (no React Native imports) so `pnpm test` can run it. Removed when the on-device
// filter is built and only flagged messages are kept.
import type { CapturedNotification } from '../modules/notification-listener';

/** Same limits as the Swift action (targets/check-message/CheckMessageIntent.swift). */
export const MAX_ENTRIES = 20;
export const MAX_AGE_MS = 24 * 60 * 60 * 1000;

/** Source shown under each row; `appNameFor` maps it to "Messages". */
export const IOS_MESSAGES_SOURCE = 'ios.messages';

type Entry = { id: string; text: string; sender: string | null; receivedAt: number };

function toEntry(value: unknown): Entry | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  if (typeof v.id !== 'string' || v.id === '') return null;
  if (typeof v.text !== 'string' || v.text.trim() === '') return null;
  if (typeof v.received_at !== 'string') return null;
  const receivedAt = Date.parse(v.received_at);
  if (Number.isNaN(receivedAt)) return null;
  const sender = typeof v.sender === 'string' && v.sender.trim() !== '' ? v.sender.trim() : null;
  return { id: v.id, text: v.text, sender, receivedAt };
}

/**
 * The saved inbox as Home rows, newest first: at most `MAX_ENTRIES`, none older than 24 hours.
 * Anything malformed is skipped, so a broken entry can never break Home.
 */
export function parseInbox(raw: string | null, now: number): CapturedNotification[] {
  if (!raw) return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(parsed)) return [];
  return parsed
    .map(toEntry)
    .filter((e): e is Entry => e !== null && now - e.receivedAt <= MAX_AGE_MS)
    .sort((a, b) => b.receivedAt - a.receivedAt)
    .slice(0, MAX_ENTRIES)
    .map((e) => ({
      key: e.id,
      packageName: IOS_MESSAGES_SOURCE,
      sender: e.sender,
      text: e.text,
      conversation: null,
      postedAt: e.receivedAt,
    }));
}
