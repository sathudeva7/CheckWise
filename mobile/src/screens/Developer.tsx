import { FlatList, StyleSheet, Text, View } from 'react-native';

import { Card, Label, Small } from '../components/ui';
import { fill } from '../i18n';
import { getContactSkips } from '../../modules/notification-listener';
import { appNameFor, useApp } from '../state';
import { colors } from '../theme';

// DEVELOPMENT ONLY: what the background check decided for the last messages, to test it with
// `adb emu sms send` and `adb shell cmd notification post`. Never message text or sender
// (spec 003 FR-012): only the time, the app and the outcome.

const OUTCOME: Record<string, string> = {
  kept_back: 'kept back (stayed on the phone)',
  low: 'checked: not a scam, nothing kept',
  off_topic: 'checked: not a received message, nothing kept',
  medium: 'checked: Medium, quiet alert',
  high: 'checked: High, alert',
  critical: 'checked: Critical, alert',
  could_not_check: 'could not check, waiting to retry',
  duplicate: 'already handled',
  hidden: 'text hidden by Android',
};

export function DeveloperScreen() {
  const { state, t } = useApp();

  return (
    <View style={styles.screen}>
      <Card style={{ gap: 4 }}>
        <Label>BACKGROUND CHECK TEST</Label>
        <Small>
          Access: {state.accessGranted ? 'ON' : 'OFF'} · Watching: {state.paused ? 'paused' : 'yes'} · Waiting:{' '}
          {state.waitingCount}
        </Small>
        <Small>Decisions only. No message text is kept or shown here.</Small>
        {/* Spec 005: a count only; these messages never reach the background check. */}
        <Small>
          Contact lookup: {state.contactLookup ? 'allowed' : 'NOT allowed (nothing is checked)'} ·{' '}
          {fill(t.contacts_dev_skips, { n: getContactSkips() })}
        </Small>
      </Card>
      <FlatList
        data={state.decisions}
        keyExtractor={(item, i) => `${item.at}-${i}`}
        contentContainerStyle={{ gap: 8, paddingVertical: 12 }}
        ListEmptyComponent={
          <Small style={{ fontStyle: 'italic' }}>
            Nothing yet. Send a test SMS: adb emu sms send 0771234567 "your text"
          </Small>
        }
        renderItem={({ item }) => (
          <View style={styles.item}>
            <Small style={{ fontSize: 12 }}>
              {appNameFor(item.app)} · {new Date(item.at).toLocaleTimeString()}
            </Small>
            <Text style={styles.text}>{OUTCOME[item.outcome] ?? item.outcome}</Text>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg, paddingHorizontal: 20 },
  item: { backgroundColor: colors.white, borderRadius: 10, padding: 12 },
  text: { fontSize: 14, color: colors.text, marginTop: 4 },
});
