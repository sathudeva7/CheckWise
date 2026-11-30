import { useEffect } from 'react';
import { Linking, PermissionsAndroid, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { Icon, type IconName } from '../components/Icon';
import {
  Button,
  Card,
  H1,
  InfoRow,
  Lead,
  Note,
  NumBadge,
  Screen,
  Small,
  SwitchRow,
} from '../components/ui';
import { languages } from '../i18n';
import {
  isContactLookupAllowed,
  openAccessSettings,
  openBatterySettings,
} from '../../modules/notification-listener';
import { APP_LABELS, type AppKey, useApp } from '../state';
import { colors, type } from '../theme';

/** Screen 2: choose language, written in all three scripts. */
export function LanguageScreen() {
  const { go } = useApp();
  return (
    <Screen bodyStyle={{ paddingTop: 72, gap: 20 }}>
      <View style={styles.brand}>
        <Icon name="shield" size={40} color={colors.primary} />
        <Text style={styles.brandText}>Suraksha-Pay</Text>
      </View>
      <H1 style={{ marginTop: 24 }}>
        {'ඔබේ භාෂාව තෝරන්න\nஉங்கள் மொழியைத் தேர்ந்தெடுக்கவும்\nChoose your language'}
      </H1>
      <View style={{ gap: 12, marginTop: 8 }}>
        {languages.map((l) => (
          <Pressable
            key={l.code}
            accessibilityRole="button"
            onPress={() => go('privacy', { lang: l.code })}
            style={({ pressed }) => [styles.langBtn, pressed && { opacity: 0.85 }]}
          >
            <Text style={styles.langNative}>{l.native}</Text>
            <Text style={styles.langLatin}>{l.latin}</Text>
          </Pressable>
        ))}
      </View>
      <Small>You can change this later in Settings.</Small>
    </Screen>
  );
}

/** Screen 3: plain-language disclosure before any permission. */
export function PrivacyScreen() {
  const { t, go } = useApp();
  // iOS lets no app read notifications, so iPhone skips the Android access, apps and battery
  // steps. The iPhone setup page replaces them in spec 003 US3 (T043).
  const next = () => (Platform.OS === 'ios' ? go('home', { onboarded: true }) : go('access'));
  return (
    <Screen footer={<Button label={t.continue} onPress={next} />}>
      <H1>{t.priv_title}</H1>
      <Lead>{t.priv_lead}</Lead>
      <Card>
        <InfoRow icon="bell" title={t.priv_1_t} body={t.priv_1_b} />
        <InfoRow icon="phone" title={t.priv_2_t} body={t.priv_2_b} />
        <InfoRow icon="cloud" title={t.priv_3_t} body={t.priv_3_b} />
      </Card>
      <Note icon="lock" text={t.priv_never} bg={colors.text} iconColor={colors.white} textColor={colors.white} bold />
      {/* The privacy policy is not written yet; the link is shown as in the design. */}
      <Button label={t.priv_more} kind="ghost" textStyle={{ fontSize: 16, textDecorationLine: 'underline' }} />
    </Screen>
  );
}

/** Screen 4: turn on Notification access. Android's own settings screen does the switching. */
export function AccessScreen() {
  const { t, go, state } = useApp();

  // Coming back from Android's settings with access on: move to the next step.
  useEffect(() => {
    if (state.accessGranted) go('contacts');
    // Only react to access changing while this screen is open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.accessGranted]);

  return (
    <Screen footer={<Button label={t.acc_btn} onPress={openAccessSettings} />}>
      <H1>{t.acc_title}</H1>
      <Lead>{t.acc_body}</Lead>
      <Card style={{ gap: 16 }}>
        {[t.acc_step1, t.acc_step2, t.acc_step3].map((step, i) => (
          <View key={step} style={styles.stepRow}>
            <NumBadge n={i + 1} />
            <Lead style={{ color: colors.text, flex: 1 }}>{step}</Lead>
          </View>
        ))}
      </Card>
      <Note icon="info" text={t.acc_warn} bg={colors.primaryTint} iconColor={colors.primary} textColor="#1D2939" />
    </Screen>
  );
}

/**
 * Asks Android for the contact lookup. Returns true when it is allowed afterwards. When Android
 * no longer shows its prompt, `openSettings` sends the user to the app's settings page instead.
 */
export async function requestContactLookup(openSettings: boolean): Promise<boolean> {
  if (Platform.OS !== 'android') return false;
  const result = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.READ_CONTACTS);
  if (result === PermissionsAndroid.RESULTS.NEVER_ASK_AGAIN && openSettings) void Linking.openSettings();
  return isContactLookupAllowed();
}

/**
 * Spec 005: explains the contact lookup before Android's permission prompt. Messages from saved
 * contacts are not read; without the permission nothing is checked automatically.
 */
export function ContactsScreen() {
  const { t, go } = useApp();
  const next = async () => {
    const contactLookup = await requestContactLookup(false);
    go('apps', { contactLookup });
  };
  const points: [IconName, string][] = [
    ['shield', t.contacts_point1],
    ['lock', t.contacts_point2],
    ['info', t.contacts_point3],
  ];
  return (
    <Screen footer={<Button label={t.contacts_btn} onPress={() => void next()} />}>
      <H1>{t.contacts_title}</H1>
      <Lead>{t.contacts_body}</Lead>
      <Card style={{ gap: 16 }}>
        {points.map(([icon, text]) => (
          <View key={text} style={styles.stepRow}>
            <Icon name={icon} color={colors.primary} />
            <Lead style={{ color: colors.text, flex: 1 }}>{text}</Lead>
          </View>
        ))}
      </Card>
      <Note icon="warning" text={t.contacts_limit} bg={colors.primaryTint} iconColor={colors.primary} textColor="#1D2939" />
    </Screen>
  );
}

/** Screen 5: choose which apps to watch. */
export function AppsScreen() {
  const { t, go, state, set } = useApp();
  const toggle = (key: AppKey, on: boolean) => set({ apps: { ...state.apps, [key]: on } });
  return (
    <Screen footer={<Button label={t.continue} onPress={() => go('battery')} />}>
      <H1>{t.apps_title}</H1>
      <Lead>{t.apps_sub}</Lead>
      <AppSwitches values={state.apps} onToggle={toggle} />
      <Small>{t.apps_note}</Small>
    </Screen>
  );
}

export function AppSwitches({
  values,
  onToggle,
}: {
  values: Record<AppKey, boolean>;
  onToggle: (key: AppKey, on: boolean) => void;
}) {
  return (
    <Card style={{ gap: 4, paddingVertical: 8 }}>
      {(Object.keys(APP_LABELS) as AppKey[]).map((key) => (
        <SwitchRow
          key={key}
          label={APP_LABELS[key].label}
          value={values[key]}
          onChange={(on) => onToggle(key, on)}
        />
      ))}
    </Card>
  );
}

/** Screen 6: ask to be left out of battery optimisation. */
export function BatteryScreen() {
  const { t, go } = useApp();

  const finish = async (openSettings: boolean) => {
    // The app's scam alerts need notification permission on Android 13+.
    if (Platform.OS === 'android' && Platform.Version >= 33) {
      await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS);
    }
    if (openSettings) openBatterySettings();
    go('home', { onboarded: true });
  };

  return (
    <Screen
      footer={
        <>
          <Button label={t.bat_btn} onPress={() => void finish(true)} />
          <Button label={t.skip} kind="ghost" onPress={() => void finish(false)} />
        </>
      }
    >
      <View style={styles.bigTile}>
        <Icon name="battery" size={36} color={colors.primary} />
      </View>
      <H1>{t.bat_title}</H1>
      <Lead>{t.bat_body}</Lead>
      <Small>{t.bat_note}</Small>
    </Screen>
  );
}

const styles = StyleSheet.create({
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  brandText: { fontSize: 24, fontWeight: '700', color: colors.text },
  langBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: 76,
    paddingHorizontal: 20,
    borderRadius: 14,
    borderWidth: 2,
    borderColor: colors.primary,
    backgroundColor: colors.white,
  },
  langNative: { fontSize: 24, fontWeight: '700', color: colors.primary },
  langLatin: { ...type.small, fontSize: 15, fontWeight: '600' },
  stepRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  bigTile: {
    width: 72,
    height: 72,
    borderRadius: 20,
    backgroundColor: colors.primaryTint,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 16,
  },
});
