import { createContext, type ReactNode, useContext, useEffect, useMemo, useReducer } from 'react';
import { AppState, Platform } from 'react-native';

import { appStore } from './alerts/appStore';
import { type Decision, type FoundScam, type StoredState, weekStartOf } from './alerts/store';
import type { Acted, ScenarioKey } from './data/samples';
import { type Lang, type Strings, stringsFor } from './i18n';
import { IOS_MESSAGES_SOURCE } from './iphoneFound';
import { readIphoneFound, setSharedSettings } from './shared';
import type { ComplaintView, ReviewView } from './complaint';
import type { FamilyView } from './family';
import type { SeenReports } from './reports';
import type { CheckResponse } from './verdictView';

/** A complaint this install filed (spec 007); kept in memory until "My reports" reads the server. */
export type FiledReport = { ref: string; at: number; departments: string[]; statusText: string };

// App state. Settings, found scams and the counter live in the phone's storage (spec 003,
// src/alerts/store.ts) and are mirrored here; the rest is kept in memory.

export type ScreenName =
  | 'lang'
  | 'privacy'
  | 'access'
  | 'contacts'
  | 'apps'
  | 'battery'
  | 'home'
  | 'paste'
  | 'checking'
  | 'verdict'
  | 'emergency'
  | 'complaint'
  | 'pick'
  | 'details'
  | 'draft'
  | 'sent'
  | 'reports'
  | 'reportDetail'
  | 'settings'
  | 'family'
  | 'delete'
  | 'deleted'
  | 'developer'
  | 'iphoneSetup';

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
  /** May the app ask the phone whether a sender is a saved contact? Without it nothing is checked automatically (spec 005). */
  contactLookup: boolean;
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
   * iPhone only (spec 003 User Story 2): scams the "Check message" action found, read from the
   * App Group. Always empty on Android, where `found` holds them.
   */
  iosFound: FoundScam[];
  /** Messages the background check found to be scams, newest first (from storage, spec 003). */
  found: FoundScam[];
  /** Messages the on-device filter kept back this week (FR-014). */
  kept: number;
  /** Masked messages waiting for a retry. */
  waitingCount: number;
  /** The background check's recent decisions, for the developer test (no message text). */
  decisions: Decision[];
  /** True once storage has been read; settings are saved only after that. */
  storeReady: boolean;
  /** The server's verdict shown on the verdict screen (spec 002). */
  lastCheck: CheckResponse | null;
  /** Where that message came from, for found scams (spec 003); null for a pasted message. */
  verdictFrom: { app: string; sender: string | null } | null;
  /** Why the last check did not give a verdict: never shown with a risk level. */
  checkError: { kind: 'could_not_check' } | { kind: 'wait'; notice: string } | null;
  /** Real checks made since the app opened (not saved anywhere in spec 002). Newest first. */
  recentChecks: CheckResponse[];
  /** Spec 007: answers to the verdict's follow-up questions (key -> yes/no). */
  followups: Record<string, boolean>;
  /** Spec 007: the complaint being filled, as the server returned it. */
  complaint: ComplaintView | null;
  /** Spec 007: the statement the user reads and approves. */
  review: ReviewView | null;
  /** True when the server answered 409: the statement changed, read it again. */
  reviewChanged: boolean;
  district: string;
  consent: boolean;
  /** Complaints filed from this install since the app opened, newest first. */
  filedReports: FiledReport[];
  /** The report "My reports" opened (its reference). */
  reportRef: string | null;
  /** Reference -> status the user last opened (from storage), for the "Updated" badge. */
  reportsSeen: SeenReports;
  /** Family alert: the server's view of this install's contact; null until it has been read. */
  family: FamilyView | null;
};

/** How often Home re-reads the iPhone action's found scams while the app is open (spec 003). */
const IOS_FOUND_POLL_MS = 3000;

export const initialState: State = {
  screen: 'lang',
  lang: 'en',
  onboarded: false,
  scen: 'high',
  basic: false,
  paused: false,
  accessGranted: false,
  contactLookup: false,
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
  iosFound: [],
  found: [],
  kept: 0,
  waitingCount: 0,
  decisions: [],
  storeReady: false,
  lastCheck: null,
  verdictFrom: null,
  checkError: null,
  recentChecks: [],
  followups: {},
  complaint: null,
  review: null,
  reviewChanged: false,
  district: '',
  consent: false,
  filedReports: [],
  reportRef: null,
  reportsSeen: {},
  family: null,
};

type Action =
  | { type: 'go'; screen: ScreenName; patch?: Partial<State> }
  | { type: 'set'; patch: Partial<State> }
  | { type: 'stored'; stored: StoredState; first: boolean }
  | { type: 'iosFound'; found: FoundScam[] }
  | { type: 'reset' };

/** The parts of storage the screens show. */
function fromStore(s: StoredState): Partial<State> {
  return {
    found: s.found,
    kept: s.counter.weekStart === weekStartOf(Date.now()) ? s.counter.kept : 0,
    waitingCount: s.waiting.length,
    decisions: s.log,
    reportsSeen: s.reportsSeen,
  };
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'go':
      // Moving screen hides the in-app banner unless the move is the one that shows it.
      return { ...state, ...action.patch, screen: action.screen, banner: action.patch?.banner ?? null };
    case 'set':
      return { ...state, ...action.patch };
    case 'stored': {
      if (!action.first) return { ...state, ...fromStore(action.stored) };
      // First read: settings come from storage. A finished setup opens on Home, unless something
      // (an alert tapped on a cold start) already opened another screen.
      const { settings } = action.stored;
      const screen = state.screen === 'lang' && settings.onboarded ? 'home' : state.screen;
      return { ...state, ...fromStore(action.stored), ...settings, screen, storeReady: true };
    }
    case 'iosFound': {
      // iPhone: the action's found scams replace the list; skip identical updates so polling does
      // not re-render Home.
      const same =
        action.found.length === state.iosFound.length &&
        action.found.every((f, i) => f.id === state.iosFound[i]?.id);
      return same ? state : { ...state, iosFound: action.found };
    }
    case 'reset':
      // "Start again" after "Delete my data". Storage is still loaded, so the fresh settings are
      // saved (the background task reads them: a stale "paused" would silence it). Android still
      // holds the permissions, so setup does not ask for the ones already given.
      return {
        ...initialState,
        storeReady: state.storeReady,
        accessGranted: state.accessGranted,
        contactLookup: state.contactLookup,
      };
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

  // iPhone (spec 003 User Story 2): the "Check message" action saves the scams it finds in the App
  // Group; read them on start, when the app comes back, and every few seconds while it is open.
  useEffect(() => {
    if (Platform.OS !== 'ios') return;
    const refresh = () => dispatch({ type: 'iosFound', found: readIphoneFound() });
    refresh();
    const timer = setInterval(() => {
      if (AppState.currentState === 'active') refresh();
    }, IOS_FOUND_POLL_MS);
    const sub = AppState.addEventListener('change', (s) => s === 'active' && refresh());
    return () => {
      clearInterval(timer);
      sub.remove();
    };
  }, []);

  // Storage is shared with the background task: mirror every change it makes.
  useEffect(() => {
    let live = true;
    void appStore.load().then((stored) => live && dispatch({ type: 'stored', stored, first: true }));
    const off = appStore.subscribe((stored) => dispatch({ type: 'stored', stored, first: false }));
    return () => {
      live = false;
      off();
    };
  }, []);

  // Save the settings the background task needs (FR-018), once storage has been read.
  const { storeReady, lang, onboarded, apps, paused } = state;
  useEffect(() => {
    if (!storeReady) return;
    const settings = { lang, onboarded, apps, paused };
    if (JSON.stringify(appStore.get().settings) === JSON.stringify(settings)) return;
    void appStore.update((s) => ({ ...s, settings }));
  }, [storeReady, lang, onboarded, apps, paused]);

  // iPhone: the "Check message" action reads the language and "Pause warnings" from the App Group.
  useEffect(() => {
    if (storeReady) setSharedSettings(lang, paused);
  }, [storeReady, lang, paused]);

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
  // Scams the iPhone "Check message" action found (spec 003, src/iphoneFound.ts).
  if (packageName === IOS_MESSAGES_SOURCE) return APP_LABELS.sms.short;
  return packageName;
}
