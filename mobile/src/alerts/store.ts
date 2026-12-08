// What the phone keeps for automatic alerts (spec 003 data-model.md). Pure functions plus a small
// store that writes one JSON file through a queue, so the background task and the screens never
// overwrite each other. No React Native imports: tested with Node (`pnpm test`).
import type { SeenReports } from '../reports.ts';
import type { CheckResponse } from '../verdictView.ts';

export type Lang = 'en' | 'si' | 'ta';
export type AppKey = 'sms' | 'wa' | 'wab' | 'viber';

export type Settings = {
  lang: Lang;
  onboarded: boolean;
  apps: Record<AppKey, boolean>;
  paused: boolean;
};

/** A message found to be a scam (Medium, High or Critical). Kept on the phone only. */
export type FoundScam = {
  id: string;
  app: string;
  sender: string | null;
  receivedAt: number;
  check: CheckResponse;
};

/** A masked message whose check failed; retried until it works or 24 hours pass. */
export type WaitingMessage = {
  id: string;
  app: string;
  sender: string | null;
  receivedAt: number;
  masked: string;
  hits: string[];
  attempts: number;
  /** Spec 006: the phone already showed its "looks like a scam" alert (same id as `id`). */
  phoneAlerted?: boolean;
};

export type Outcome =
  | 'kept_back'
  | 'low'
  | 'medium'
  | 'high'
  | 'critical'
  | 'off_topic'
  | 'could_not_check'
  | 'flagged_offline'
  | 'duplicate'
  | 'hidden';

/** For the developer test only: never message text or sender. */
export type Decision = { at: number; app: string; outcome: Outcome };

export type StoredState = {
  version: 1;
  settings: Settings;
  found: FoundScam[];
  waiting: WaitingMessage[];
  counter: { weekStart: string; kept: number };
  handled: { id: string; at: number }[];
  log: Decision[];
  /** "My reports": reference -> citizen status last opened, for the "Updated" badge. No content. */
  reportsSeen: SeenReports;
};

export const MAX_FOUND = 50;
export const MAX_WAITING = 20;
export const MAX_HANDLED = 200;
export const MAX_LOG = 20;
export const KEEP_MS = 24 * 3600 * 1000;

export const DEFAULT_SETTINGS: Settings = {
  lang: 'en',
  onboarded: false,
  apps: { sms: true, wa: true, wab: false, viber: false },
  paused: false,
};

/** Monday of the week containing `now`, as YYYY-MM-DD (UTC; Sri Lanka has no daylight saving). */
export function weekStartOf(now: number): string {
  const d = new Date(now);
  const day = (d.getUTCDay() + 6) % 7; // Monday = 0
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - day)).toISOString().slice(0, 10);
}

export function emptyState(now: number, settings: Settings = DEFAULT_SETTINGS): StoredState {
  return {
    version: 1,
    settings,
    found: [],
    waiting: [],
    counter: { weekStart: weekStartOf(now), kept: 0 },
    handled: [],
    log: [],
    reportsSeen: {},
  };
}

export function addFound(s: StoredState, f: FoundScam): StoredState {
  return { ...s, found: [f, ...s.found.filter((x) => x.id !== f.id)].slice(0, MAX_FOUND) };
}

export function addWaiting(s: StoredState, w: WaitingMessage): StoredState {
  const waiting = [...s.waiting.filter((x) => x.id !== w.id), w];
  return { ...s, waiting: waiting.slice(Math.max(0, waiting.length - MAX_WAITING)) };
}

export function removeWaiting(s: StoredState, id: string): StoredState {
  return { ...s, waiting: s.waiting.filter((w) => w.id !== id) };
}

export function expireWaiting(s: StoredState, now: number): { state: StoredState; expired: WaitingMessage[] } {
  const expired = s.waiting.filter((w) => now - w.receivedAt > KEEP_MS);
  return { state: { ...s, waiting: s.waiting.filter((w) => now - w.receivedAt <= KEEP_MS) }, expired };
}

export function markHandled(s: StoredState, id: string, now: number): StoredState {
  const recent = s.handled.filter((h) => now - h.at <= KEEP_MS && h.id !== id);
  return { ...s, handled: [...recent, { id, at: now }].slice(-MAX_HANDLED) };
}

export function isHandled(s: StoredState, id: string, now: number): boolean {
  return s.handled.some((h) => h.id === id && now - h.at <= KEEP_MS);
}

export function countKept(s: StoredState, now: number): StoredState {
  const weekStart = weekStartOf(now);
  const kept = s.counter.weekStart === weekStart ? s.counter.kept + 1 : 1;
  return { ...s, counter: { weekStart, kept } };
}

export function logDecision(s: StoredState, d: Decision): StoredState {
  const entry: Decision = { at: d.at, app: d.app, outcome: d.outcome };
  return { ...s, log: [entry, ...s.log].slice(0, MAX_LOG) };
}

/** "Delete my data": everything except the settings. Setup counts as not done, so it runs again. */
export function deleteAll(s: StoredState, now: number): StoredState {
  return emptyState(now, { ...s.settings, onboarded: false });
}

// --- Persistence ------------------------------------------------------------------------------

export interface Storage {
  read(): Promise<string | null>;
  write(data: string): Promise<void>;
}

export type Store = {
  load(): Promise<StoredState>;
  get(): StoredState;
  /** Applies `fn` after every earlier update has been written, then writes and notifies. */
  update(fn: (s: StoredState) => StoredState): Promise<StoredState>;
  subscribe(listener: (s: StoredState) => void): () => void;
};

function parse(raw: string | null, now: number): StoredState {
  if (!raw) return emptyState(now);
  try {
    const data = JSON.parse(raw) as Partial<StoredState>;
    if (data.version !== 1) return emptyState(now);
    const fresh = emptyState(now);
    return { ...fresh, ...data, settings: { ...fresh.settings, ...data.settings } } as StoredState;
  } catch {
    return emptyState(now);
  }
}

export function createStore(storage: Storage, now: () => number = Date.now): Store {
  let state = emptyState(now());
  let loaded: Promise<StoredState> | null = null;
  let queue: Promise<unknown> = Promise.resolve();
  const listeners = new Set<(s: StoredState) => void>();

  const store: Store = {
    load() {
      loaded ??= storage.read().then(
        (raw) => (state = parse(raw, now())),
        () => state
      );
      // The file is read once; after that, always answer with the current state.
      return loaded.then(() => state);
    },
    get: () => state,
    update(fn) {
      const next = queue.then(async () => {
        await store.load();
        state = fn(state);
        await storage.write(JSON.stringify(state));
        for (const l of listeners) l(state);
        return state;
      });
      queue = next.catch(() => undefined);
      return next;
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
  return store;
}
