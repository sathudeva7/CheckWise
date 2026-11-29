import { createContext, type ReactNode, useContext, useEffect, useMemo, useReducer } from 'react';
import { Platform } from 'react-native';

import {
  addNotificationListener,
  type CapturedNotification,
} from '../modules/notification-listener';
import type { Acted, ScenarioKey } from './data/samples';
import { type Lang, type Strings, stringsFor } from './i18n';
import type { CheckResponse } from './verdictView';

// App state, kept in memory for now (settings persistence comes with spec 002).

export type ScreenName =
  | 'lang'
  | 'privacy'
  | 'access'
  | 'apps'
  | 'battery'
  | 'home'
  | 'paste'
  | 'checking'
  | 'verdict'
  | 'emergency'
  | 'details'
  | 'draft'
  | 'reports'
  | 'settings'
  | 'delete'
  | 'deleted'
  | 'developer';

export type AppKey = 'sms' | 'wa' | 'wab' | 'viber';

export type State = {
  screen: ScreenName;
  lang: Lang;
  onboarded: boolean;
  /** Which verdict the verdict screen shows: a sample, or `server` for `lastCheck`. */
  scen: ScenarioKey | 'server';
  /** Demo: show the "Basic check (AI unavailable)" label on verdicts. */
  basic: boolean;
  paused: boolean;
  accessGranted: boolean;
  /** In-app banner while the app is open (the Android alert is posted as well). */
  banner: 'high' | 'medium' | null;
  apps: Record<AppKey, boolean>;
  seenHigh: boolean;
  acted: Acted | null;
  called: boolean;
  reportFrom: 'verdict' | 'emergency';
  filed: boolean;
  name: string;
  nic: string;
  phone: string;
  keep: boolean;
  pasteText: string;
  /**
   * Messages the listener read while the app was open, newest first. Held in memory only and
   * not checked yet: automatic checks of notifications and the on-device filter come next.
   */
  captured: CapturedNotification[];
  /** The server's verdict for the last pasted message (spec 002). */
  lastCheck: CheckResponse | null;
  /** Why the last check did not give a verdict: never shown with a risk level. */
  checkError: { kind: 'could_not_check' } | { kind: 'wait'; notice: string } | null;
  /** Real checks made since the app opened (not saved anywhere in spec 002). Newest first. */
  recentChecks: CheckResponse[];
};

/** How many captured messages to keep in memory. */
const MAX_CAPTURED = 20;

export const initialState: State = {
  screen: 'lang',
  lang: 'en',
  onboarded: false,
  scen: 'high',
  basic: false,
  paused: false,
  accessGranted: false,
  banner: null,
  apps: { sms: true, wa: true, wab: false, viber: false },
  seenHigh: false,
  acted: null,
  called: false,
  reportFrom: 'verdict',
  filed: false,
  name: '',
  nic: '',
  phone: '',
  keep: true,
  pasteText: '',
  captured: [],
  lastCheck: null,
  checkError: null,
  recentChecks: [],
};

type Action =
  | { type: 'go'; screen: ScreenName; patch?: Partial<State> }
  | { type: 'set'; patch: Partial<State> }
  | { type: 'captured'; message: CapturedNotification }
  | { type: 'reset' };

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'go':
      // Moving screen hides the in-app banner unless the move is the one that shows it.
      return { ...state, ...action.patch, screen: action.screen, banner: action.patch?.banner ?? null };
    case 'set':
      return { ...state, ...action.patch };
    case 'captured': {
      // Android re-posts a notification when it is updated: keep the first row for the same key
      // and text, so a re-post does not move an older message above newer ones.
      const m = action.message;
      if (state.captured.some((p) => p.key === m.key && p.text === m.text)) return state;
      return { ...state, captured: [m, ...state.captured].slice(0, MAX_CAPTURED) };
    }
    case 'reset':
      return { ...initialState };
  }
}

type Ctx = {
  state: State;
  t: Strings;
  go: (screen: ScreenName, patch?: Partial<State>) => void;
  set: (patch: Partial<State>) => void;
  reset: () => void;
};

const AppContext = createContext<Ctx | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);

  // One subscription for the whole app, so messages are caught on every screen while it is open.
  // Android only: iOS lets no app read notifications (spec 003).
  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const sub = addNotificationListener((message) => dispatch({ type: 'captured', message }));
    return () => sub.remove();
  }, []);

  const value = useMemo<Ctx>(
    () => ({
      state,
      t: stringsFor(state.lang),
      go: (screen, patch) => dispatch({ type: 'go', screen, patch }),
      set: (patch) => dispatch({ type: 'set', patch }),
      reset: () => dispatch({ type: 'reset' }),
    }),
    [state]
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): Ctx {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}

/** Android packages for each app choice (prototype screen 5). */
export const APP_PACKAGES: Record<AppKey, string[]> = {
  sms: ['com.google.android.apps.messaging', 'com.samsung.android.messaging', 'com.android.mms'],
  wa: ['com.whatsapp'],
  wab: ['com.whatsapp.w4b'],
  viber: ['com.viber.voip'],
};

export const APP_LABELS: Record<AppKey, { label: string; short: string }> = {
  sms: { label: 'Messages (SMS)', short: 'Messages' },
  wa: { label: 'WhatsApp', short: 'WhatsApp' },
  wab: { label: 'WhatsApp Business', short: 'WhatsApp Business' },
  viber: { label: 'Viber', short: 'Viber' },
};

/** Short app name for a captured message's Android package, e.g. "Messages" or "WhatsApp". */
export function appNameFor(packageName: string): string {
  const key = (Object.keys(APP_PACKAGES) as AppKey[]).find((k) =>
    APP_PACKAGES[k].includes(packageName)
  );
  if (key) return APP_LABELS[key].short;
  // Development builds also read notifications posted with `adb shell cmd notification post`.
  if (packageName === 'com.android.shell') return 'adb test';
  return packageName;
}
