import { useEffect, useState } from 'react';
import { AppState, Linking, PermissionsAndroid, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { deleteMyData, ensureDevice, listReports, type MyReport } from '../api';

import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, InfoRow, Label, Note, Pill, Screen, Small, SwitchRow } from '../components/ui';
import { appStore } from '../alerts/appStore';
import { deleteAll } from '../alerts/store';
import { scenario, type ScenarioKey } from '../data/samples';
import { fill, languages } from '../i18n';
import {
  areAlertsAllowed,
  openAccessSettings,
  postAlert,
  resetContactSkips,
} from '../../modules/notification-listener';
import { hasUpdate } from '../reports';
import { clearShared } from '../shared';
import { APP_LABELS, type AppKey, appNameFor, useApp } from '../state';
import { colors, riskStyle, type } from '../theme';
import { toVerdictView } from '../verdictView';
import { AppSwitches, requestContactLookup } from './Onboarding';

/**
 * Screen 7 (and 22): watching status, messages kept on the phone, manual check, and the scam
 * messages found (spec 003). Messages that were not found to be scams are never listed here.
 */
export function HomeScreen() {
  const { t, go, state, set } = useApp();
  // Without the contact lookup nothing is checked automatically, so this is not "watching" (spec 005 FR-009).
  const watching = state.accessGranted && !state.paused && state.contactLookup;
  const lookupOff = state.accessGranted && !state.paused && !state.contactLookup;
  const appNames = (Object.keys(APP_LABELS) as AppKey[])
    .filter((k) => state.apps[k])
    .map((k) => APP_LABELS[k].short)
    .join(', ');

  const titleFor = (k: ScenarioKey) => {
    const r = scenario(k, t).risk;
    return r === 'high' ? t.v_high : r === 'medium' ? t.v_med : t.v_low;
  };
  const recent: ScenarioKey[] = [...(state.seenHigh ? (['high'] as const) : []), 'medium', 'low'];
  // Sample rows (prototype) only in development, and only until there is a real verdict.
  const sampleRecent: ScenarioKey[] =
    __DEV__ && state.recentChecks.length + state.found.length + state.iosFound.length === 0 ? recent : [];
  // Android's background check keeps its found scams in `found`; the iPhone action in `iosFound`.
  const found = [...state.found, ...state.iosFound].sort((a, b) => b.receivedAt - a.receivedAt);
  const rows = found.length + state.recentChecks.length + sampleRecent.length;
  const alertsAllowed = areAlertsAllowed();

  const turnOn = () => {
    if (!state.accessGranted) openAccessSettings();
    else set({ paused: false });
  };

  return (
    <Screen>
      {/* Android only: iOS lets no app read notifications, so there is no access to turn on. */}
      {Platform.OS !== 'android' ? null : lookupOff ? (
        <View style={styles.off}>
          <View style={styles.offRow}>
            <Icon name="warning" size={28} color={colors.danger} />
            <View style={{ flex: 1, gap: 2 }}>
              <H2 style={{ color: colors.dangerDark }}>{t.contacts_off_title}</H2>
              <Small style={{ color: colors.offSub, fontSize: 15 }}>{t.contacts_off_body}</Small>
            </View>
          </View>
          <Button
            label={t.contacts_off_btn}
            kind="danger"
            onPress={() => void requestContactLookup(true).then((contactLookup) => set({ contactLookup }))}
            style={{ minHeight: 48 }}
            textStyle={{ fontSize: 16 }}
          />
        </View>
      ) : watching ? (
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

      {/* Android's own alerts; iPhone alerts do not go through this module. */}
      {Platform.OS === 'android' && !alertsAllowed ? (
        <View style={styles.off}>
          <Small style={{ color: colors.offSub, fontSize: 15 }}>{t.home_alerts_off}</Small>
          <Button
            label={t.home_alerts_btn}
            kind="danger"
            onPress={() => void Linking.openSettings()}
            style={{ minHeight: 48 }}
            textStyle={{ fontSize: 16 }}
          />
        </View>
      ) : null}

      <Card style={{ gap: 6 }}>
        {/* Android's count of messages the on-device filter kept back this week (FR-014). The
            iPhone action does not count them, so iPhone shows only the warnings. */}
        {Platform.OS === 'android' ? (
          <>
            <View style={styles.stayedRow}>
              <Text style={styles.bigNum}>{state.kept}</Text>
              <Text style={[type.lead, { color: colors.text, fontWeight: '600', flex: 1 }]}>{t.home_stayed}</Text>
            </View>
            <Small>{t.home_stayed_sub}</Small>
          </>
        ) : null}
        <View style={Platform.OS === 'android' ? styles.counts : undefined}>
          <Small style={{ fontSize: 15 }}>
            <Text style={styles.bold}>{found.length}</Text> {t.home_warned}
          </Small>
        </View>
      </Card>

      {/* The user always sees that someone else is told about scams found on this phone. */}
      {state.family?.contact ? (
        <Pressable accessibilityRole="button" onPress={() => go('family')}>
          <Note
            icon="bell"
            text={fill(t.fam_home, { email: state.family.contact.email })}
            bg={colors.primaryTint}
            iconColor={colors.primary}
          />
        </Pressable>
      ) : null}

      <Button label={t.home_check_btn} icon="clipboard" onPress={() => go('paste', { pasteText: '' })} style={{ minHeight: 64 }} textStyle={{ fontSize: 19 }} />
      <Small style={{ textAlign: 'center', marginTop: -8 }}>{t.home_check_sub}</Small>

      {rows > 0 ? (
        <>
          <Label style={{ marginTop: 8 }}>{t.home_recent}</Label>
          <Card style={{ gap: 0, paddingVertical: 4, paddingHorizontal: 12 }}>
            {/* Scam messages the background check (Android) or the "Check message" action (iPhone)
                found (spec 003), kept on the phone. */}
            {found.map((f, i) => {
              const v = toVerdictView(f.check, t.v_basic);
              const rs = riskStyle[v.tone];
              const last = i === rows - 1;
              return (
                <Pressable
                  key={`found-${f.id}`}
                  accessibilityRole="button"
                  onPress={() =>
                    go('verdict', {
                      scen: 'server',
                      lastCheck: f.check,
                      followups: {},
                      verdictFrom: { app: appNameFor(f.app), sender: f.sender },
                    })
                  }
                  style={[styles.rowBtn, !last && styles.rowDivider]}
                >
                  <View style={{ flex: 1, gap: 4 }}>
                    <Pill text={v.typeLabel ?? ''} bg={rs.pillBg} fg={rs.pillFg} />
                    {f.sender ? (
                      <Text style={styles.capSender} numberOfLines={1}>
                        {f.sender}
                      </Text>
                    ) : null}
                    <Text style={styles.capText} numberOfLines={2}>
                      {f.check.redacted_text}
                    </Text>
                    <Small>
                      {appNameFor(f.app)} ·{' '}
                      {new Date(f.receivedAt).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}
                    </Small>
                  </View>
                  <Icon name="chevron" color={colors.textFaint} />
                </Pressable>
              );
            })}
            {/* Real checks from this session (spec 002); not saved on the phone or the server yet. */}
            {state.recentChecks.map((c, i) => {
              const v = toVerdictView(c, t.v_basic);
              const rs = riskStyle[v.tone];
              const last = found.length + i === rows - 1;
              return (
                <Pressable
                  key={`check-${c.check_id ?? i}-${i}`}
                  accessibilityRole="button"
                  onPress={() => go('verdict', { scen: 'server', lastCheck: c, verdictFrom: null, followups: {} })}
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
        </>
      ) : (
        <Small style={{ textAlign: 'center', marginTop: 8 }}>{t.home_found_none}</Small>
      )}

      <Button label={t.home_reports} kind="secondary" icon="file" onPress={() => go('reports')} />
    </Screen>
  );
}

/** Screen 20: the citizen's complaints with their read-only status (spec 007 FR-035). */
export function ReportsScreen() {
  const { t, state, go } = useApp();
  const [reports, setReports] = useState<MyReport[] | null>(null);
  const [failed, setFailed] = useState(false);

  // Refreshed every time the screen opens and when the app comes back (no push in the MVP).
  useEffect(() => {
    let live = true;
    const load = () =>
      void listReports(state.lang).then((res) => {
        if (!live) return;
        if (res.ok) {
          setReports(res.data);
          setFailed(false);
        } else setFailed(true);
      });
    load();
    const sub = AppState.addEventListener('change', (s) => s === 'active' && load());
    return () => {
      live = false;
      sub.remove();
    };
  }, [state.lang]);

  // Until the server answers, show what this install filed since the app opened.
  const shown =
    reports ??
    state.filedReports.map((r) => ({
      ref_no: r.ref,
      submitted_at: new Date(r.at).toISOString(),
      departments: r.departments,
      status: 'received' as const,
      status_text: r.statusText,
      details_deleted: false,
    }));
  return (
    <Screen>
      <H1>{t.rep_title}</H1>
      {failed ? (
        <Note icon="info" text={t.c_fail} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
      {shown.map((r) => (
        <Pressable
          key={r.ref_no}
          accessibilityRole="button"
          accessibilityLabel={fill(t.rep_open, { ref: r.ref_no })}
          onPress={() => go('reportDetail', { reportRef: r.ref_no })}
          style={({ pressed }) => pressed && { opacity: 0.7 }}
        >
          <Card style={{ gap: 8 }}>
            <View style={styles.spaceBetween}>
              <Label>{t.rep_ref}</Label>
              <Small>{new Date(r.submitted_at).toLocaleDateString()}</Small>
            </View>
            <Text style={styles.ref}>{r.ref_no}</Text>
            <Small style={{ fontSize: 16, color: colors.text }}>{r.departments.join(' · ')}</Small>
            <View style={styles.spaceBetween}>
              <View style={{ flexDirection: 'row', gap: 8, flexShrink: 1, flexWrap: 'wrap' }}>
                <Pill text={r.status_text} bg={colors.primaryTint} fg={colors.primary} />
                {hasUpdate(r, state.reportsSeen) ? (
                  <Pill text={t.rep_updated} bg={colors.primary} fg={colors.white} />
                ) : null}
              </View>
              <Icon name="chevron" color={colors.textFaint} />
            </View>
          </Card>
        </Pressable>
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
          {t.set_stayed}: <Text style={styles.bold}>{state.kept}</Text>
        </Small>
      </Card>

      {/* Spec 005 (Android; the iPhone part is not built yet): are messages from saved contacts
          being skipped, and the known limit. */}
      {Platform.OS !== 'android' ? null : state.contactLookup ? (
        <Card style={{ gap: 6 }}>
          <Text style={styles.rowText}>{t.contacts_on_row}</Text>
          <Small>{t.contacts_limit}</Small>
        </Card>
      ) : (
        <Card style={{ gap: 10 }}>
          <Text style={[styles.rowText, { fontWeight: '600' }]}>{t.contacts_off_title}</Text>
          <Small>{t.contacts_off_body}</Small>
          <Button
            label={t.contacts_off_btn}
            kind="secondary"
            onPress={() => void requestContactLookup(true).then((contactLookup) => set({ contactLookup }))}
            style={{ minHeight: 48 }}
            textStyle={{ fontSize: 16 }}
          />
        </Card>
      )}

      {/* iPhone: the Shortcuts automation that runs the "Check message" action (spec 003). */}
      {Platform.OS === 'ios' ? (
        <Button
          label={t.ios_setup_row}
          icon="bell"
          kind="secondary"
          onPress={() => go('iphoneSetup')}
          style={{ minHeight: 48 }}
          textStyle={{ fontSize: 16 }}
        />
      ) : null}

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

      {/* Family alert: one person is emailed when a scam message is found (backend app/family/). */}
      <Card style={{ gap: 0, paddingVertical: 4, paddingHorizontal: 12 }}>
        <Pressable accessibilityRole="button" onPress={() => go('family')} style={styles.rowBtn}>
          <Icon name="bell" color={colors.textMuted} />
          <Text style={[styles.rowText, { flex: 1 }]}>{t.fam_row}</Text>
          {state.family ? (
            <Text style={[styles.rowText, { color: state.family.contact ? colors.okText : colors.textMuted }]}>
              {state.family.contact ? t.fam_row_on : t.fam_row_off}
            </Text>
          ) : null}
          <Icon name="chevron" color={colors.textMuted} />
        </Pressable>
      </Card>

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
  const { t, go, state } = useApp();
  const [failed, setFailed] = useState(false);
  const deleteEverything = async () => {
    // The server first: this install, its checks, and the name, NIC and phone on complaints
    // (spec 007 FR-036), so the phone never says "deleted" while the server still holds them.
    if (!(await deleteMyData())) {
      setFailed(true);
      return;
    }
    // "Delete my data" on the phone: found scams, waiting messages and the counter (FR-018).
    void appStore.update((s) => deleteAll(s, Date.now()));
    clearShared(); // iPhone: the action's found scams and waiting messages (spec 003)
    resetContactSkips(); // the count of skipped contact messages (spec 005)
    go('deleted', {
      // Closing the app here, before "Start again", must reopen on setup, not Home.
      onboarded: false,
      iosFound: [],
      recentChecks: [],
      lastCheck: null,
      filedReports: [],
      name: '',
      nic: '',
      phone: '',
      district: '',
      consent: false,
      // The server removed the family contact with the rest.
      family: state.family ? { available: state.family.available, contact: null } : null,
    });
  };
  return (
    <Screen
      footer={
        <>
          <Button label={t.del_btn} kind="danger" onPress={() => void deleteEverything()} />
          <Button label={t.del_cancel} kind="secondary" onPress={() => go('settings')} />
        </>
      }
    >
      <H1>{t.del_title}</H1>
      {failed ? (
        <Note icon="info" text={t.c_fail} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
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

/** After deleting. "Start again" resets the app on the phone. */
export function DeletedScreen() {
  const { t, reset, state } = useApp();
  const startAgain = () => {
    // A new, empty install. The iPhone "Check message" action cannot register by itself.
    void ensureDevice(state.lang).catch(() => undefined);
    reset();
  };
  return (
    <View style={styles.center}>
      <View style={styles.doneCircle}>
        <Icon name="check" size={36} color={colors.white} />
      </View>
      <H1 style={{ textAlign: 'center' }}>{t.del_done}</H1>
      <Button label={t.del_restart} kind="secondary" onPress={startAgain} style={{ alignSelf: 'stretch' }} />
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
