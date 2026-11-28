import { FlatList, StyleSheet, Text, View } from 'react-native';

import { Card, Label, Small } from '../components/ui';
import { appNameFor, useApp } from '../state';
import { colors } from '../theme';

// DEVELOPMENT ONLY: shows what the Kotlin listener reads, to test it with
// `adb emu sms send` and `adb shell cmd notification post`. Held in memory; nothing is sent.

export function DeveloperScreen() {
  const { state } = useApp();

  return (
    <View style={styles.screen}>
      <Card style={{ gap: 4 }}>
        <Label>NOTIFICATION LISTENER TEST</Label>
        <Small>
          Access: {state.accessGranted ? 'ON' : 'OFF'} · Watching: {state.paused ? 'paused' : 'yes'}
        </Small>
        <Small>Held in memory only. Nothing is sent or saved.</Small>
      </Card>
      <FlatList
        data={state.captured}
        keyExtractor={(item) => `${item.key}-${item.postedAt}`}
        contentContainerStyle={{ gap: 8, paddingVertical: 12 }}
        ListEmptyComponent={
          <Small style={{ fontStyle: 'italic' }}>
            Nothing yet. Send a test SMS: adb emu sms send 0771234567 "your text"
          </Small>
        }
        renderItem={({ item }) => (
          <View style={styles.item}>
            <Small style={{ fontSize: 12 }}>
              {appNameFor(item.packageName)}
              {item.conversation ? ` · ${item.conversation}` : ''} ·{' '}
              {new Date(item.postedAt).toLocaleTimeString()}
            </Small>
            <Text style={styles.sender}>{item.sender || 'Unknown sender'}</Text>
            <Text style={styles.text}>{item.text}</Text>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg, paddingHorizontal: 20 },
  item: { backgroundColor: colors.white, borderRadius: 10, padding: 12 },
  sender: { fontSize: 14, fontWeight: '600', color: colors.text, marginTop: 2 },
  text: { fontSize: 14, color: colors.text, marginTop: 4 },
});
