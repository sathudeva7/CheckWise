// iPhone: "Automatic SMS warnings" (spec 003 FR-007, FR-017; contracts/check-message-action.md).
// iOS lets no app read messages and gives apps no way to create an automation, so the user sets
// up a Shortcuts automation once by hand. This page says first what the action does with messages,
// then gets the phone ready (notification permission and the device token the action uses, kept
// in the shared keychain), then gives the steps. No token or key is ever shown.
import * as Clipboard from 'expo-clipboard';
import * as Notifications from 'expo-notifications';
import { useEffect, useState } from 'react';
import { Linking, StyleSheet, Text, View } from 'react-native';

import { ensureDevice } from '../api';
import { Button, Card, H1, Label, Note, Screen, Small } from '../components/ui';
import { useApp } from '../state';
import { colors } from '../theme';

/** The wake-up word: one space, found in almost every message in any language (FR-008). */
const WAKE_UP_WORD = ' ';

type Ready = 'unknown' | 'ready' | 'blocked' | 'failed';

export function IphoneSetupScreen() {
  const { t, state } = useApp();
  const [ready, setReady] = useState<Ready>('unknown');
  const [copied, setCopied] = useState(false);

  // Already allowed earlier: say so without asking again.
  useEffect(() => {
    void Notifications.getPermissionsAsync().then((p) => {
      if (p.granted) setReady('ready');
    });
  }, []);

  const allow = async () => {
    const p = await Notifications.requestPermissionsAsync();
    if (!p.granted) {
      setReady('blocked');
      return;
    }
    try {
      // Registers this install if it has no token yet; the action reads the same keychain item.
      await ensureDevice(state.lang);
      setReady('ready');
    } catch {
      setReady('failed');
    }
  };

  const copy = async () => {
    await Clipboard.setStringAsync(WAKE_UP_WORD);
    setCopied(true);
  };

  const status =
    ready === 'ready'
      ? { icon: 'check' as const, text: t.ios_setup_ready, bg: colors.primaryTint, fg: colors.primary }
      : ready === 'blocked'
        ? { icon: 'warning' as const, text: t.ios_setup_blocked, bg: '#FEF0C7', fg: '#93370D' }
        : ready === 'failed'
          ? { icon: 'warning' as const, text: t.ios_setup_failed, bg: '#FEF0C7', fg: '#93370D' }
          : null;

  const steps = [t.ios_setup_step1, t.ios_setup_step2, t.ios_setup_step3, t.ios_setup_step4, t.ios_setup_step5];

  return (
    <Screen>
      <H1>{t.ios_setup_title}</H1>
      {/* Disclosure before anything is turned on (FR-007). */}
      <Card style={{ gap: 6 }}>
        <Text style={styles.body}>{t.ios_setup_disclosure}</Text>
      </Card>

      {status ? (
        <Note icon={status.icon} text={status.text} bg={status.bg} iconColor={status.fg} textColor={colors.text} />
      ) : null}
      {ready !== 'ready' ? (
        <Button
          label={ready === 'blocked' ? t.acc_btn : t.ios_setup_turn_on}
          icon="bell"
          onPress={() => void (ready === 'blocked' ? Linking.openSettings() : allow())}
        />
      ) : null}

      <Label style={{ marginTop: 8 }}>{t.ios_setup_steps_title}</Label>
      <Card style={{ gap: 10 }}>
        {steps.map((step, i) => (
          <View key={i} style={styles.step}>
            <Text style={styles.num}>{i + 1}</Text>
            <Text style={[styles.body, { flex: 1 }]}>{step}</Text>
          </View>
        ))}
      </Card>
      <Button
        label={copied ? t.ios_setup_copied : t.ios_setup_copy}
        icon={copied ? 'check' : 'clipboard'}
        kind="secondary"
        onPress={() => void copy()}
      />
      <Button label={t.ios_setup_open} icon="share" onPress={() => void Linking.openURL('shortcuts://')} />

      <Small>{t.ios_setup_limits}</Small>
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { fontSize: 16, lineHeight: 23, color: colors.text },
  step: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  num: { width: 22, fontSize: 16, fontWeight: '700', color: colors.primary, lineHeight: 23 },
});
