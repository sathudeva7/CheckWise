// Family alert: the one person this user wants told by email when a scam message is found
// (backend app/family/, routes in app/api/family.py). The server checks the name and address
// again and is the one that decides; these checks only catch typing mistakes before the call.
// Pure TypeScript with no React Native imports, so it is tested with Node (`pnpm test`).

export type FamilyContact = { name: string; email: string; last_alert_at: string | null };

/** `available` is false when the server cannot send email: nothing can be saved then. */
export type FamilyView = { available: boolean; contact: FamilyContact | null };

export type FamilyField = 'name' | 'email';

export function isFamilyView(v: unknown): v is FamilyView {
  if (typeof v !== 'object' || v === null) return false;
  const { available, contact } = v as { available?: unknown; contact?: unknown };
  if (typeof available !== 'boolean') return false;
  if (contact === null) return true;
  if (typeof contact !== 'object' || contact === undefined) return false;
  const c = contact as Record<string, unknown>;
  return (
    typeof c.name === 'string' &&
    typeof c.email === 'string' &&
    (c.last_alert_at === null || typeof c.last_alert_at === 'string')
  );
}

const EMAIL = /^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;
// Letters and marks in any script, spaces, apostrophes, hyphens and the Sinhala/Tamil joiners.
const NAME = /^[\p{L}\p{M} '\-‌‍]{1,40}$/u;

/** The first field that is clearly wrong, or null. */
export function familyProblem(name: string, email: string): FamilyField | null {
  const n = name.trim().replace(/\s+/g, ' ');
  if (!NAME.test(n) || !/\p{L}/u.test(n)) return 'name';
  const e = email.trim();
  if (e.length > 254 || !EMAIL.test(e) || e.includes('..')) return 'email';
  return null;
}

/** What a failed save means for the screen. `notice` is the server's own text (too many changes). */
export type SaveFailure =
  | { kind: 'field'; field: FamilyField }
  | { kind: 'notice'; notice: string }
  | { kind: 'unavailable' }
  | { kind: 'not_sent' };

export function saveFailure(status: number, body: unknown, notice: string | null): SaveFailure {
  const field = (body as { field?: unknown } | null)?.field;
  if (status === 422 && (field === 'name' || field === 'email')) return { kind: 'field', field };
  if (status === 429 && notice) return { kind: 'notice', notice };
  if (status === 503) return { kind: 'unavailable' };
  // 502 (the mail server refused the first email), no network, or anything else: nothing was saved.
  return { kind: 'not_sent' };
}
