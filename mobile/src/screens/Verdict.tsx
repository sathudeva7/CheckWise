import { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet, Text, TextInput, View } from 'react-native';

import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, Label, Lead, Note, NumBadge, Screen, Small } from '../components/ui';
import { SAMPLE_PASTE, scenario } from '../data/samples';
import { useApp } from '../state';
import { colors, riskStyle } from '../theme';

/** Screen 14: paste a message (the main path on iPhone; share-sheet comes later). */
export function PasteScreen() {
  const { t, go, state, set } = useApp();
  const text = state.pasteText || (__DEV__ ? SAMPLE_PASTE : '');
  return (
    <Screen
      footer={
        <Button
          label={t.paste_btn}
          onPress={() => (text.trim() ? go('checking', { pasteText: text }) : undefined)}
        />
      }
    >
      <H1>{t.paste_title}</H1>
      <View style={{ gap: 6 }}>
        <Text style={styles.fieldLabel}>{t.paste_label}</Text>
        <TextInput
          accessibilityLabel={t.paste_label}
          value={text}
          onChangeText={(pasteText) => set({ pasteText })}
          placeholder={t.paste_ph}
          placeholderTextColor={colors.textFaint}
          multiline
          textAlignVertical="top"
          style={[styles.input, { minHeight: 180, lineHeight: 25 }]}
        />
      </View>
      <View style={styles.row}>
        <Icon name="lock" size={20} color={colors.textMuted} />
        <Small style={{ flex: 1 }}>{t.paste_note}</Small>
      </View>
      <Note icon="share" text={t.paste_share} bg={colors.primaryTint} iconColor={colors.primary} textColor="#1D2939" />
    </Screen>
  );
}

/** Screen 15: checking. The verdict returns in the same request, within 8 seconds. */
export function CheckingScreen() {
  const { t, go } = useApp();
  const spin = useRef(new Animated.Value(0)).current;
  const goRef = useRef(go);
  goRef.current = go;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.timing(spin, { toValue: 1, duration: 1000, easing: Easing.linear, useNativeDriver: true })
    );
    loop.start();
    // SAMPLE: shows the prototype's pasted-message verdict. The real check will mask the message on
    // the phone and call /app/check (8 s budget, then the labelled basic check).
    const timer = setTimeout(() => goRef.current('verdict', { scen: 'paste' }), 1400);
    return () => {
      loop.stop();
      clearTimeout(timer);
    };
  }, [spin]);

  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  return (
    <View style={styles.center}>
      <Animated.View style={{ transform: [{ rotate }] }}>
        <Icon name="spinner" size={56} color={colors.primary} />
      </Animated.View>
      <H1 style={{ textAlign: 'center' }}>{t.chk_title}</H1>
      <Lead style={{ textAlign: 'center' }}>{t.chk_sub}</Lead>
    </View>
  );
}

/** Screens 10–13 and 16: the verdict. Never says "safe". */
export function VerdictScreen() {
  const { t, go, state } = useApp();
  const sc = scenario(state.scen, t);
  const rs = riskStyle[sc.risk];
  const title = sc.risk === 'high' ? t.v_high : sc.risk === 'medium' ? t.v_med : t.v_low;
  const sub = sc.risk === 'high' ? t.v_high_sub : sc.risk === 'medium' ? t.v_med_sub : t.v_low_sub;
  const notLow = sc.risk !== 'low';

  return (
    <Screen
      footer={
        <>
          {sc.risk === 'high' ? (
            <Button label={t.v_report} onPress={() => go('details', { reportFrom: 'verdict' })} />
          ) : null}
          <Button label={t.done} kind="ghost" onPress={() => go('home')} />
        </>
      }
    >
      {__DEV__ ? (
        <View style={styles.sampleNote}>
          <Small style={{ color: colors.textMuted }}>
            Development build: sample verdict from the design prototype. Not connected to the backend yet.
          </Small>
        </View>
      ) : null}
      {state.basic ? (
        <View style={styles.basic}>
          <Icon name="info" color={colors.textBody} />
          <Small style={{ flex: 1, fontSize: 15, color: '#1D2939', fontWeight: '600' }}>{t.v_basic}</Small>
        </View>
      ) : null}

      <View style={[styles.banner, { backgroundColor: rs.bg }]}>
        <Icon name="warning" size={40} color={rs.fg} />
        <H1 style={{ color: rs.fg, fontSize: 28, lineHeight: 37 }}>{title}</H1>
        <Text style={[styles.bannerSub, { color: rs.fg }]}>{sub}</Text>
        <Text style={[styles.bannerType, { color: rs.fg }]}>{sc.typeText}</Text>
      </View>

      <Card>
        <Label>
          {t.v_msg} · {sc.app}
        </Label>
        {sc.from ? (
          <Small>
            {t.v_from}: <Text style={{ fontWeight: '700', color: colors.text }}>{sc.from}</Text>
          </Small>
        ) : null}
        <Text style={styles.message}>
          {sc.parts.map((p, i) =>
            p.removed ? (
              <Text key={i} style={styles.removed}>
                {' '}
                {p.s}{' '}
              </Text>
            ) : (
              <Text key={i}>{p.s}</Text>
            )
          )}
        </Text>
      </Card>

      {sc.flags.length > 0 ? (
        <Card>
          <H2>{t.v_flags}</H2>
          {sc.flags.map((f) => (
            <View key={f.text} style={{ gap: 6 }}>
              <View style={[styles.row, { alignItems: 'flex-start', gap: 10 }]}>
                <View style={{ marginTop: 2 }}>
                  <Icon name="warning" size={22} color={colors.danger} />
                </View>
                <Lead style={{ color: colors.text, fontSize: 16, lineHeight: 25, flex: 1 }}>{f.text}</Lead>
              </View>
              <Text style={styles.quote}>“{f.quote}”</Text>
            </View>
          ))}
        </Card>
      ) : null}

      <Card>
        <H2>{t.v_todo}</H2>
        {notLow ? (
          <View style={[styles.row, { alignItems: 'flex-start' }]}>
            <NumBadge n={1} />
            <Lead style={styles.todo}>{t.v_todo_1}</Lead>
          </View>
        ) : null}
        <View style={[styles.row, { alignItems: 'flex-start' }]}>
          <NumBadge n={notLow ? 2 : 1} />
          <Lead style={styles.todo}>{t.v_todo_2}</Lead>
        </View>
        <Small style={styles.rule}>{t.v_rule}</Small>
      </Card>

      {notLow ? (
        <>
          <Label style={{ marginTop: 4 }}>{t.v_acted}</Label>
          <Button kind="acted" label={t.v_clicked} onPress={() => go('emergency', { acted: 'clicked' })} />
          <Button kind="acted" label={t.v_shared} onPress={() => go('emergency', { acted: 'shared' })} />
          <Button kind="acted" label={t.v_paid} onPress={() => go('emergency', { acted: 'paid' })} />
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  fieldLabel: { fontSize: 16, fontWeight: '600', color: colors.text },
  input: {
    minHeight: 52,
    borderWidth: 1.5,
    borderColor: colors.textFaint,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 17,
    backgroundColor: colors.white,
    color: colors.text,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  center: {
    flex: 1,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 16,
    padding: 24,
  },
  sampleNote: {
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: colors.border,
    borderRadius: 10,
    padding: 8,
  },
  basic: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
    backgroundColor: colors.quoteBg,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: colors.textFaint,
    borderRadius: 12,
    padding: 12,
  },
  banner: { borderRadius: 20, padding: 20, gap: 8 },
  bannerSub: { fontSize: 18, lineHeight: 27, fontWeight: '600' },
  bannerType: { fontSize: 15, lineHeight: 22, marginTop: 4 },
  message: { fontSize: 16, lineHeight: 26, color: colors.text },
  removed: {
    backgroundColor: colors.text,
    color: colors.white,
    fontSize: 13,
    fontWeight: '700',
  },
  quote: {
    backgroundColor: colors.quoteBg,
    borderRadius: 10,
    paddingVertical: 8,
    paddingHorizontal: 12,
    fontSize: 15,
    lineHeight: 22,
    color: colors.textBody,
  },
  todo: { color: colors.text, fontSize: 16, lineHeight: 25, flex: 1 },
  rule: {
    fontWeight: '600',
    color: colors.text,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: colors.divider,
  },
});
