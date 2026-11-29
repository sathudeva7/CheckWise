import { PermissionsAndroid, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, InfoRow, Label, Note, Pill, Screen, Small, SwitchRow } from '../components/ui';
import { SAMPLE_STAYED, scenario, type ScenarioKey } from '../data/samples';
import { languages } from '../i18n';
import { openAccessSettings, postAlert } from '../../modules/notification-listener';
import { APP_LABELS, type AppKey, appNameFor, useApp } from '../state';
import { colors, riskStyle, type } from '../theme';
import { toVerdictView } from '../verdictView';
import { AppSwitches } from './Onboarding';

/** Screen 7 (and 22): watching status, messages kept on the phone, manual check, recent checks. */
export function HomeScreen() {
  const { t, go, state, set } = useApp();
  const watching = state.accessGranted && !state.paused;
  const appNames = (Object.keys(APP_LABELS) as AppKey[])
    .filter((k) => state.apps[k])
    .map((k) => APP_LABELS[k].short)
    .join(', ');

  const titleFor = (k: ScenarioKey) => {
    const r = scenario(k, t).risk;
    return r === 'high' ? t.v_high : r === 'medium' ? t.v_med : t.v_low;
  };
  const recent: ScenarioKey[] = [...(state.seenHigh ? (['high'] as const) : []), 'medium', 'low'];
  // Sample rows (prototype) only in development, and only until there is a real check.
  const sampleRecent: ScenarioKey[] = __DEV__ && state.recentChecks.length === 0 ? recent : [];

  const turnOn = () => {
    if (!state.accessGranted) openAccessSettings();
    else set({ paused: false });
  };

  return (
    <Screen>
      {/* Android only: iOS lets no app read notifications, so there is no access to turn on. */}
      {Platform.OS !== 'android' ? null : watching ? (
        <View style={styles.watching}>
          <Icon name="shield" size={32} color={colors.okText} />
          <View style={{ flex: 1, gap: 2 }}>
            <H2 style={{ color: colors.okDark }}>{t.home_on}</H2>
            <Small style={{ color: colors.okSub, fontSize: 15 }}>{appNames}</Small>
          </View>
        </View>
      ) : (
        <View style={styles.off}>
          <View style={styles.offRow}>
            <Icon name="warning" size={28} color={colors.danger} />
            <View style={{ flex: 1, gap: 2 }}>
              <H2 style={{ color: colors.dangerDark }}>{t.home_off}</H2>
              <Small style={{ color: colors.offSub, fontSize: 15 }}>
                {state.paused && state.accessGranted ? t.home_paused_sub : t.home_off_sub}
              </Small>
            </View>
          </View>
          <Button label={t.home_off_btn} kind="danger" onPress={turnOn} style={{ minHeight: 48 }} textStyle={{ fontSize: 16 }} />
        </View>
      )}

      <Card style={{ gap: 6 }}>
        <View style={styles.stayedRow}>
          <Text style={styles.bigNum}>{SAMPLE_STAYED}</Text>
          <Text style={[type.lead, { color: colors.text, fontWeight: '600', flex: 1 }]}>{t.home_stayed}</Text>
        </View>
        <Small>{t.home_stayed_sub}</Small>
        <View style={styles.counts}>
          <Small style={{ fontSize: 15 }}>
            <Text style={styles.bold}>{state.seenHigh ? 4 : 3}</Text> {t.home_checked}
          </Small>
          <Small style={{ fontSize: 15 }}>
            <Text style={styles.bold}>{state.seenHigh ? 2 : 1}</Text> {t.home_warned}
          </Small>
        </View>
      </Card>

      <Button label={t.home_check_btn} icon="clipboard" onPress={() => go('paste')} style={{ minHeight: 64 }} textStyle={{ fontSize: 19 }} />
      <Small style={{ textAlign: 'center', marginTop: -8 }}>{t.home_check_sub}</Small>

      {state.captured.length + state.recentChecks.length + sampleRecent.length > 0 ? (
        <>
          <Label style={{ marginTop: 8 }}>{t.home_recent}</Label>
          <Card style={{ gap: 0, paddingVertical: 4, paddingHorizontal: 12 }}>
            {/* Messages read while the app was open. Not checked: never shown with a risk level. */}
            {state.captured.map((m, i) => {
              const last =
                i === state.captured.length - 1 &&
                state.recentChecks.length + sampleRecent.length === 0;
              return (
                <View key={`cap-${m.key}-${m.postedAt}`} style={[styles.rowBtn, !last && styles.rowDivider]}>
                  <View style={{ flex: 1, gap: 4 }}>
                    <Pill text={t.home_unchecked} bg={colors.primaryTint} fg={colors.primary} />
                    <Text style={styles.capSender} numberOfLines={1}>
                      {m.sender || t.home_unknown_sender}
                      {m.conversation ? ` · ${m.conversation}` : ''}
                    </Text>
                    <Text style={styles.capText} numberOfLines={2}>
                      {m.text}
                    </Text>
                    <Small>
                      {appNameFor(m.packageName)} ·{' '}
                      {new Date(m.postedAt).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}
                    </Small>
                  </View>
                </View>
              );
            })}
            {/* Real checks from this session (spec 002); not saved on the phone or the server yet. */}
            {state.recentChecks.map((c, i) => {
              const v = toVerdictView(c, t.v_basic);
              const rs = riskStyle[v.tone];
              const last = i === state.recentChecks.length - 1;
              return (
                <Pressable
                  key={`check-${c.check_id ?? i}-${i}`}
                  accessibilityRole="button"
                  onPress={() => go('verdict', { scen: 'server', lastCheck: c })}
                  style={[styles.rowBtn, !last && styles.rowDivider]}
                >
                  <View style={{ flex: 1, gap: 4 }}>
                    <Pill text={v.typeLabel ?? v.notice ?? ''} bg={rs.pillBg} fg={rs.pillFg} />
                    <Small>
                      {t.pasted} · {t.r_today}
                    </Small>
                  </View>
                  <Icon name="chevron" color={colors.textFaint} />
                </Pressable>
              );
            })}
            {sampleRecent.map((k, i) => {
              const sc = scenario(k, t);
              const rs = riskStyle[sc.risk];
              return (
                <Pressable
                  key={k}
                  accessibilityRole="button"
                  onPress={() => go('verdict', { scen: k })}
                  style={[styles.rowBtn, i < sampleRecent.length - 1 && styles.rowDivider]}
                >
                  {/* Label above, source below: Sinhala and Tamil labels are too long to sit side by side. */}
                  <View style={{ flex: 1, gap: 4 }}>
                    <Pill text={titleFor(k)} bg={rs.pillBg} fg={rs.pillFg} />
                    <Small>
                      {sc.app} · {k === 'high' ? t.r_today : sc.time}
                    </Small>
                  </View>
                  <Icon name="chevron" color={colors.textFaint} />
                </Pressable>
              );
            })}
          </Card>
          {/* iPhone (spec 003 FR-027, temporary): where the listed messages are kept. */}
          {Platform.OS === 'ios' && state.captured.length > 0 ? <Small>{t.home_ios_kept}</Small> : null}
        </>
      ) : null}

      <Button label={t.home_reports} kind="secondary" icon="file" onPress={() => go('reports')} />
    </Screen>
  );
}

/** Screen 20: complaints with reference numbers and status. */
export function ReportsScreen() {
  const { t, state } = useApp();
  // SAMPLE until the filing agent is built (Dec 7): nothing has been sent, and the screen says so
  // (spec 002 FR-021).
  const reports = [
    ...(state.filed ? [{ ref: 'SP-2026-000123', date: t.r_today }] : []),
    { ref: 'SP-2026-000098', date: '12 Nov' },
  ];
  return (
    <Screen>
      <H1>{t.rep_title}</H1>
      <Note
        icon="info"
        text={t.demo_not_sent}
        bg={colors.quoteBg}
        border={colors.border}
        iconColor={colors.textBody}
        textColor={colors.text}
      />
      {reports.map((r) => (
        <Card key={r.ref} style={{ gap: 8 }}>
          <View style={styles.spaceBetween}>
            <Label>{t.rep_ref}</Label>
            <Small>{r.date}</Small>
          </View>
          <Text style={styles.ref}>{r.ref}</Text>
          <Small style={{ fontSize: 16, color: colors.text }}>Sri Lanka CERT</Small>
          <Pill text={t.rep_demo} bg={colors.quoteBg} fg={colors.textBody} />
        </Card>
      ))}
      <Note
        icon="info"
        text={t.rep_note}
        bg={colors.noteBg}
        border={colors.noteBorder}
        iconColor={colors.noteIcon}
        textColor={colors.noteText}
      />
    </Screen>
  );
}

/** Screen 21: watched apps, pause, language, my data. Plus demo controls while developing. */
export function SettingsScreen() {
  const { t, go, state, set } = useApp();
  const toggle = (key: AppKey, on: boolean) => set({ apps: { ...state.apps, [key]: on } });

  const simulate = async (risk: 'high' | 'medium') => {
    // Demo: post the alert a real check would post. Real checks need the filter and /app/check.
    const high = risk === 'high';
    postAlert(
      `demo-${risk}`,
      high ? t.notif_high_t : t.notif_med_t,
      high ? t.notif_high_b : t.notif_med_b,
      high
    );
    // Android shows the alert itself; the in-app banner is only a fallback when notifications
    // are blocked for the app.
    const allowed =
      Platform.OS !== 'android' ||
      Platform.Version < 33 ||
      (await PermissionsAndroid.check(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS));
    go('home', { banner: allowed ? null : risk, scen: risk });
  };

  return (
    <Screen>
      <Label>{t.set_watch}</Label>
      <AppSwitches values={state.apps} onToggle={toggle} />
      <Card style={{ gap: 6 }}>
        <SwitchRow
          label={t.set_pause}
          sub={t.set_pause_sub}
          value={state.paused}
          onChange={(paused) => set({ paused })}
        />
        <Small style={styles.topDivider}>
          {t.set_stayed}: <Text style={styles.bold}>{SAMPLE_STAYED}</Text>
        </Small>
      </Card>

      <Label>{t.set_lang}</Label>
      <View style={styles.langRow}>
        {languages.map((l) => {
          const on = state.lang === l.code;
          return (
            <Pressable
              key={l.code}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              onPress={() => set({ lang: l.code })}
              style={[styles.langBtn, on && styles.langBtnOn]}
            >
              <Text style={[styles.langText, on && { color: colors.white }]}>{l.native}</Text>
            </Pressable>
          );
        })}
      </View>

      <Card style={{ gap: 0, paddingVertical: 4, paddingHorizontal: 12 }}>
        <Pressable accessibilityRole="button" style={[styles.rowBtn, styles.rowDivider]}>
          <Icon name="file" color={colors.textMuted} />
          <Text style={[styles.rowText, { flex: 1 }]}>{t.set_data}</Text>
        </Pressable>
        <Pressable accessibilityRole="button" onPress={() => go('delete')} style={styles.rowBtn}>
          <Icon name="trash" color={colors.danger} />
          <Text style={[styles.rowText, { flex: 1, color: colors.danger, fontWeight: '600' }]}>
            {t.set_delete}
          </Text>
        </Pressable>
      </Card>

      {__DEV__ ? (
        <Card style={{ borderStyle: 'dashed', gap: 10 }}>
          <Label>DEMO CONTROLS (DEVELOPMENT BUILD ONLY)</Label>
          <Small>Sample scenarios from the design prototype. Not shown in release builds.</Small>
          <DemoButton label="Scam SMS arrives (High, heads-up alert)" onPress={() => void simulate('high')} />
          <DemoButton label="WhatsApp job offer (Medium, quiet)" onPress={() => void simulate('medium')} />
          <DemoButton
            label={`AI unavailable label: ${state.basic ? 'ON' : 'OFF'}`}
            onPress={() => set({ basic: !state.basic })}
          />
          <DemoButton label="Notification listener test" onPress={() => go('developer')} />
          <DemoButton label="Start first-run setup again" onPress={() => go('lang', { onboarded: false })} />
        </Card>
      ) : null}
    </Screen>
  );
}

function DemoButton({ label, onPress }: { label: string; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.demoBtn}>
      <Text style={{ fontSize: 14, color: colors.text }}>{label}</Text>
    </Pressable>
  );
}

/** Screen 23: what "Delete my data" deletes, and what it cannot take back. */
export function DeleteScreen() {
  const { t, go } = useApp();
  return (
    <Screen
      footer={
        <>
          <Button label={t.del_btn} kind="danger" onPress={() => go('deleted', { captured: [] })} />
          <Button label={t.del_cancel} kind="secondary" onPress={() => go('settings')} />
        </>
      }
    >
      <H1>{t.del_title}</H1>
      <Card>
        <InfoRow icon="phone" title={t.del_phone} body={t.del_phone_b} tile={false} color={colors.textMuted} />
      </Card>
      <Card>
        <InfoRow icon="cloud" title={t.del_server} body={t.del_server_b} tile={false} color={colors.textMuted} />
      </Card>
      <Card style={{ backgroundColor: colors.noteBg, borderColor: colors.noteBorder }}>
        <InfoRow
          icon="file"
          title={t.del_filed}
          body={t.del_filed_b}
          tile={false}
          color={colors.noteIcon}
          titleColor={colors.noteText}
          bodyColor={colors.noteText}
        />
      </Card>
    </Screen>
  );
}

/** After deleting. Nothing is stored on a server yet, so this resets the app on the phone. */
export function DeletedScreen() {
  const { t, reset } = useApp();
  return (
    <View style={styles.center}>
      <View style={styles.doneCircle}>
        <Icon name="check" size={36} color={colors.white} />
      </View>
      <H1 style={{ textAlign: 'center' }}>{t.del_done}</H1>
      <Button label={t.del_restart} kind="secondary" onPress={reset} style={{ alignSelf: 'stretch' }} />
    </View>
  );
}

const styles = StyleSheet.create({
  watching: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: colors.okBg,
    borderWidth: 1,
    borderColor: colors.okBorder,
    borderRadius: 16,
    padding: 16,
  },
  off: {
    backgroundColor: colors.offBg,
    borderWidth: 1,
    borderColor: colors.offBorder,
    borderRadius: 16,
    padding: 16,
    gap: 12,
  },
  offRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  stayedRow: { flexDirection: 'row', alignItems: 'baseline', gap: 10 },
  bigNum: { fontSize: 40, fontWeight: '700', color: colors.text, lineHeight: 46 },
  counts: {
    flexDirection: 'row',
    gap: 20,
    marginTop: 6,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: colors.divider,
  },
  bold: { fontWeight: '700', color: colors.text },
  rowBtn: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 56, paddingVertical: 12, paddingHorizontal: 4 },
  rowDivider: { borderBottomWidth: 1, borderBottomColor: colors.divider },
  capSender: { fontSize: 15, fontWeight: '600', color: colors.text },
  capText: { fontSize: 15, color: colors.text },
  rowText: { fontSize: 17, color: colors.text },
  spaceBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  ref: { fontSize: 22, fontWeight: '700', letterSpacing: 0.4, color: colors.text },
  topDivider: { paddingTop: 8, borderTopWidth: 1, borderTopColor: colors.divider },
  langRow: { flexDirection: 'row', gap: 8 },
  langBtn: {
    flex: 1,
    minHeight: 52,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  langBtnOn: { backgroundColor: colors.text, borderColor: colors.text },
  langText: { fontSize: 16, color: colors.text },
  demoBtn: {
    minHeight: 40,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
    justifyContent: 'center',
  },
  center: {
    flex: 1,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 20,
    padding: 24,
  },
  doneCircle: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: colors.text,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
