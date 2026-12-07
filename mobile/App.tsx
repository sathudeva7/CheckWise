import * as Notifications from 'expo-notifications';
import { StatusBar } from 'expo-status-bar';
import { type JSX, useEffect, useRef, useState } from 'react';
import {
  AppState,
  BackHandler,
  Keyboard,
  Linking,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import {
  isAccessGranted,
  isContactLookupAllowed,
  setWatchedPackages,
} from './modules/notification-listener';
import { appStore } from './src/alerts/appStore';
import { retryWaiting } from './src/alerts/process';
import { liveDeps } from './src/alerts/task';
import { Icon } from './src/components/Icon';
import { OpeningAnimation } from './src/components/OpeningAnimation';
import { TopBar } from './src/components/ui';
import { fill } from './src/i18n';
import { useInsets } from './src/insets';
import { verdictIdOf } from './src/iphoneFound';
import { getFamilyContact } from './src/api';
import { DeveloperScreen } from './src/screens/Developer';
import { FamilyScreen } from './src/screens/Family';
import { IphoneSetupScreen } from './src/screens/IphoneSetup';
import { ReportDetailScreen } from './src/screens/ReportDetail';
import { readIphoneFound } from './src/shared';
import {
  DeleteScreen,
  DeletedScreen,
  HomeScreen,
  ReportsScreen,
  SettingsScreen,
} from './src/screens/Main';
import {
  AccessScreen,
  AppsScreen,
  BatteryScreen,
  ContactsScreen,
  LanguageScreen,
  PrivacyScreen,
} from './src/screens/Onboarding';
import { ComplaintScreen, PickScreen } from './src/screens/Complaint';
import { DetailsScreen, DraftScreen, EmergencyScreen, SentScreen } from './src/screens/Report';
import { CheckingScreen, PasteScreen, VerdictScreen } from './src/screens/Verdict';
import {
  APP_PACKAGES,
  type AppKey,
  AppProvider,
  appNameFor,
  type ScreenName,
  type State,
  useApp,
} from './src/state';
import { colors } from './src/theme';

// iPhone: the "Check message" action's alerts also show while the app is open (iOS hides an app's
// own notifications in the foreground unless the app says otherwise). Android posts its own.
if (Platform.OS === 'ios') {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowBanner: true,
      shouldShowList: true,
      shouldPlaySound: true,
      shouldSetBadge: false,
    }),
  });
}

/** In development, also read test notifications posted with `adb shell cmd notification post`. */
const DEV_PACKAGES = __DEV__ ? ['com.android.shell'] : [];

export default function App() {
  // The opening animation covers the app once, each time the app is started.
  const [opening, setOpening] = useState(true);
  return (
    <>
      <AppProvider>
        <Router />
        <StatusBar style="dark" />
      </AppProvider>
      {opening && <OpeningAnimation onDone={() => setOpening(false)} />}
    </>
  );
}

const SCREENS: Record<ScreenName, () => JSX.Element> = {
  lang: LanguageScreen,
  privacy: PrivacyScreen,
  access: AccessScreen,
  contacts: ContactsScreen,
  apps: AppsScreen,
  battery: BatteryScreen,
  home: HomeScreen,
  paste: PasteScreen,
  checking: CheckingScreen,
  verdict: VerdictScreen,
  emergency: EmergencyScreen,
  complaint: ComplaintScreen,
  pick: PickScreen,
  details: DetailsScreen,
  draft: DraftScreen,
  sent: SentScreen,
  reports: ReportsScreen,
  reportDetail: ReportDetailScreen,
  settings: SettingsScreen,
  family: FamilyScreen,
  delete: DeleteScreen,
  deleted: DeletedScreen,
  developer: DeveloperScreen,
  iphoneSetup: IphoneSetupScreen,
};

const ONBOARDING_STEP: Partial<Record<ScreenName, number>> = {
  privacy: 1,
  access: 2,
  contacts: 3,
  apps: 4,
  battery: 5,
};
const NO_BAR: ScreenName[] = ['lang', 'checking', 'deleted'];

function backTarget(state: State): ScreenName | null {
  const back: Partial<Record<ScreenName, ScreenName>> = {
    privacy: 'lang',
    access: 'privacy',
    // With notification access on, the access step moves forward by itself: Back from the
    // next step would bounce, so it goes to the step before.
    contacts: state.accessGranted ? 'privacy' : 'access',
    apps: 'contacts',
    battery: 'apps',
    paste: 'home',
    verdict: 'home',
    emergency: 'verdict',
    complaint: 'verdict',
    pick: 'verdict',
    details: state.complaint ? 'complaint' : state.reportFrom,
    draft: 'details',
    sent: 'home',
    reports: 'home',
    reportDetail: 'reports',
    settings: 'home',
    family: 'settings',
    delete: 'settings',
    developer: 'settings',
    iphoneSetup: 'settings',
  };
  return back[state.screen] ?? null;
}

function Router() {
  const { state, t, go, set } = useApp();
  const insets = useInsets();
  const stateRef = useRef(state);
  stateRef.current = state;

  // Notification access can change in Android settings while the app is in the background.
  useEffect(() => {
    set({ accessGranted: isAccessGranted(), contactLookup: isContactLookupAllowed() });
    const sub = AppState.addEventListener('change', (s) => {
      if (s !== 'active') return;
      // The contact permission can also be changed in Android settings (spec 005).
      set({ accessGranted: isAccessGranted(), contactLookup: isContactLookupAllowed() });
      // Messages that could not be checked earlier get another try (spec 003 FR-016).
      void retryWaiting(liveDeps());
    });
    return () => sub.remove();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Family alert: read this install's contact once the app is set up, so Home and Settings can
  // say whether it is on. A failed read leaves it unknown; the Family alert screen reads again.
  useEffect(() => {
    if (!state.storeReady || !state.onboarded) return;
    void getFamilyContact(state.lang).then((res) => {
      if (res.ok) set({ family: res.data });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.storeReady, state.onboarded]);

  // The listener reads only the apps switched on, and nothing while warnings are paused.
  useEffect(() => {
    const packages = state.paused
      ? []
      : [
          ...(Object.keys(APP_PACKAGES) as AppKey[]).filter((k) => state.apps[k]).flatMap((k) => APP_PACKAGES[k]),
          ...DEV_PACKAGES,
        ];
    setWatchedPackages(packages);
  }, [state.apps, state.paused]);

  // Tapping one of our alerts opens suraksha-pay://alert/<id>: a found scam's verdict (spec 003),
  // Home for a "could not check" notice, or a sample verdict for the demo alerts.
  useEffect(() => {
    const open = async (url: string | null | undefined) => {
      const demo = url?.match(/^suraksha-pay:\/\/alert\/(?:demo-)?(high|medium)$/);
      if (demo) {
        const risk = demo[1] as 'high' | 'medium';
        go('verdict', { scen: risk, seenHigh: stateRef.current.seenHigh || risk === 'high' });
        return;
      }
      const id = url?.match(/^suraksha-pay:\/\/alert\/([\w-]+)$/)?.[1];
      if (!id) return;
      const stored = await appStore.load(); // the tap may have started the app
      const found = stored.found.find((f) => f.id === id);
      if (found) {
        go('verdict', {
          scen: 'server',
          lastCheck: found.check,
          verdictFrom: { app: appNameFor(found.app), sender: found.sender },
        });
      }
      else go('home');
    };
    void Linking.getInitialURL().then(open);
    const sub = Linking.addEventListener('url', (e) => void open(e.url));
    return () => sub.remove();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // iPhone: tapping an alert from the "Check message" action carries the verdict id in its data
  // (targets/check-message/Alerts.swift). Open that found scam; Home if it is gone. Alerts with
  // no verdict id ("looks like a scam", "could not check") just open the app.
  useEffect(() => {
    if (Platform.OS !== 'ios') return;
    const open = (response: Notifications.NotificationResponse | null) => {
      const id = verdictIdOf(response?.notification.request.content.data);
      if (!id) return;
      const found = readIphoneFound().find((f) => f.id === id);
      if (found) {
        go('verdict', {
          scen: 'server',
          lastCheck: found.check,
          verdictFrom: { app: appNameFor(found.app), sender: found.sender },
        });
      } else go('home');
    };
    void Notifications.getLastNotificationResponseAsync().then(open);
    const sub = Notifications.addNotificationResponseReceivedListener(open);
    return () => sub.remove();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Android back button follows the same back path as the top bar.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      // If the keyboard is still up, Back only hides it, so typed details are not lost.
      if (Keyboard.isVisible()) {
        Keyboard.dismiss();
        return true;
      }
      const target = backTarget(stateRef.current);
      if (!target) return false;
      go(target);
      return true;
    });
    return () => sub.remove();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const Current = SCREENS[state.screen];
  const step = ONBOARDING_STEP[state.screen];
  const back = backTarget(state);
  const title = step
    ? fill(t.step, { n: step })
    : state.screen === 'settings'
      ? t.set_title
      : state.screen === 'family'
        ? t.fam_row
        : state.screen === 'developer'
        ? 'Developer'
        : state.screen === 'iphoneSetup'
          ? t.ios_setup_row
          : state.screen === 'reportDetail'
            ? t.rep_title
            : undefined;

  return (
    <View style={[styles.root, { paddingTop: insets.top }]}>
      {NO_BAR.includes(state.screen) ? null : state.screen === 'home' ? (
        <View style={styles.homeBar}>
          <View style={styles.brand}>
            <Icon name="shield" size={28} color={colors.primary} />
            <Text style={styles.brandText}>CheckWise</Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t.home_settings}
            onPress={() => go('settings')}
            style={styles.iconBtn}
            hitSlop={8}
          >
            <Icon name="settings" />
          </Pressable>
        </View>
      ) : (
        <TopBar title={title} backLabel={t.back} onBack={back ? () => go(back) : undefined} />
      )}

      <View style={{ flex: 1 }}>
        <Current />
        {state.banner && state.screen === 'home' ? <AlertBanner risk={state.banner} /> : null}
      </View>
    </View>
  );
}

/** While the app is open, the alert also shows as a banner (prototype screens 8–9). */
function AlertBanner({ risk }: { risk: 'high' | 'medium' }) {
  const { t, go, state } = useApp();
  const high = risk === 'high';
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => go('verdict', { scen: risk, seenHigh: state.seenHigh || high })}
      style={styles.banner}
    >
      <View style={[styles.bannerIcon, { backgroundColor: high ? colors.danger : '#FEF0C7' }]}>
        <Icon name="warning" color={high ? colors.white : '#93370D'} />
      </View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={styles.bannerApp}>{t.notif_app}</Text>
        <Text style={styles.bannerTitle}>{high ? t.notif_high_t : t.notif_med_t}</Text>
        <Text style={styles.bannerBody}>{high ? t.notif_high_b : t.notif_med_b}</Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  homeBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 12,
    paddingTop: 4,
    minHeight: 56,
  },
  brand: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 10, paddingLeft: 8 },
  brandText: { fontSize: 20, fontWeight: '700', color: colors.text },
  iconBtn: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  banner: {
    position: 'absolute',
    top: 4,
    left: 10,
    right: 10,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 22,
    padding: 14,
    elevation: 12,
    shadowColor: colors.text,
    shadowOpacity: 0.22,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 12 },
  },
  bannerIcon: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  bannerApp: { fontSize: 13, color: colors.textMuted },
  bannerTitle: { fontSize: 16, fontWeight: '700', lineHeight: 22, color: colors.text },
  bannerBody: { fontSize: 15, lineHeight: 22, color: colors.textBody },
});
