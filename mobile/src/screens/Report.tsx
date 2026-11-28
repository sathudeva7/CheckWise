import { Linking, StyleSheet, Text, TextInput, View } from 'react-native';

import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, Lead, Note, NumBadge, Pill, Screen, Small, Switch } from '../components/ui';
import { draftComplaint, scenario } from '../data/samples';
import { stringsFor } from '../i18n';
import { useApp } from '../state';
import { colors } from '../theme';

/** Screen 17: "I clicked / shared a code / paid" makes it Critical. The bank call comes first. */
export function EmergencyScreen() {
  const { t, go, state, set } = useApp();
  // The bank's 24-hour number will come from the checked directory (backend data/directory.json).
  // Until the app knows the user's bank, open the dialer empty: never a number we made up.
  const callBank = () => void Linking.openURL('tel:');
  return (
    <Screen>
      <View style={styles.banner}>
        <Icon name="warning" size={40} color={colors.white} />
        <H1 style={{ color: colors.white, fontSize: 30, lineHeight: 39 }}>{t.em_title}</H1>
        <Text style={styles.bannerSub}>{t.em_sub}</Text>
      </View>

      <Card style={{ borderWidth: 2, borderColor: colors.danger }}>
        <Step n={1} color={colors.danger} title={t.em_s1} body={t.em_s1_b} />
        <Button label={t.em_call} kind="danger" icon="call" onPress={callBank} style={{ minHeight: 64 }} textStyle={{ fontSize: 19 }} />
        <Small style={{ textAlign: 'center' }}>{t.em_call_note}</Small>
        <View style={styles.calledRow}>
          <Text style={styles.calledText}>{t.em_called}</Text>
          <Switch value={state.called} onChange={(called) => set({ called })} label={t.em_called} />
        </View>
      </Card>

      <Card>
        <Step n={2} title={t.em_s2} body={t.em_s2_b} />
        <Button label={t.em_report} onPress={() => go('details', { reportFrom: 'emergency' })} />
      </Card>

      <Card>
        <Step n={3} title={t.em_s3} body={t.em_s3_b} />
      </Card>

      <Small style={{ fontWeight: '600', color: colors.text }}>{t.v_rule}</Small>
    </Screen>
  );
}

function Step({ n, title, body, color }: { n: number; title: string; body: string; color?: string }) {
  return (
    <View style={styles.step}>
      <NumBadge n={n} color={color} />
      <View style={{ flex: 1, gap: 4 }}>
        <H2>{title}</H2>
        <Small style={{ fontSize: 16, lineHeight: 24 }}>{body}</Small>
      </View>
    </View>
  );
}

/** Screen 18: complaint details, asked for only when filing. No account, no sign-in. */
export function DetailsScreen() {
  const { t, go, state, set } = useApp();
  return (
    <Screen footer={<Button label={t.det_btn} onPress={() => go('draft')} />}>
      <H1>{t.det_title}</H1>
      <Lead>{t.det_sub}</Lead>
      <Field label={t.det_name} value={state.name} onChange={(name) => set({ name })} autoComplete="name" />
      <Field label={t.det_nic} value={state.nic} onChange={(nic) => set({ nic })} />
      <Field
        label={t.det_phone}
        value={state.phone}
        onChange={(phone) => set({ phone })}
        autoComplete="tel"
        keyboardType="phone-pad"
      />
      <View style={styles.calledRow}>
        <Text style={[styles.calledText, { fontSize: 16, flex: 1 }]}>{t.det_keep}</Text>
        <Switch value={state.keep} onChange={(keep) => set({ keep })} label={t.det_keep} />
      </View>
    </Screen>
  );
}

function Field({
  label,
  value,
  onChange,
  autoComplete,
  keyboardType,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete?: 'name' | 'tel';
  keyboardType?: 'phone-pad';
}) {
  return (
    <View style={{ gap: 6 }}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        onChangeText={onChange}
        autoComplete={autoComplete}
        keyboardType={keyboardType}
        style={styles.input}
      />
    </View>
  );
}

/** Screen 19: the drafted complaint. Nothing is sent until the user approves. */
export function DraftScreen() {
  const { t, go, state } = useApp();
  // The complaint is always written in English (for CERT and the CID).
  const key = state.scen === 'low' ? 'high' : state.scen === 'server' ? 'paste' : state.scen;
  const sample = scenario(key, stringsFor('en'));
  // After a real check, describe the message the user actually checked (already redacted).
  const sc =
    state.scen === 'server' && state.lastCheck
      ? { ...sample, kind: 'Suspected scam message', summary: `this message: "${state.lastCheck.redacted_text}"` }
      : sample;
  const body = draftComplaint({
    sc,
    fromEmergency: state.reportFrom === 'emergency',
    acted: state.acted,
    called: state.called,
    name: state.name,
    nic: state.nic,
    phone: state.phone,
  });
  return (
    <Screen
      footer={
        <>
          {/* SAMPLE: the filing agent and its approval gate are not built yet; nothing is sent. */}
          <Button label={t.dr_approve} icon="check" onPress={() => go('reports', { filed: true })} />
          <Button label={t.dr_edit} kind="secondary" onPress={() => go('details')} />
        </>
      }
    >
      <H1>{t.dr_title}</H1>
      <Note
        icon="info"
        text={t.demo_not_sent}
        bg={colors.quoteBg}
        border={colors.border}
        iconColor={colors.textBody}
        textColor={colors.text}
      />
      <Pill text={t.dr_to} bg={colors.primaryTint} fg={colors.primary} />
      <Lead>{t.dr_sub}</Lead>
      <Card>
        <Small>{t.dr_lang}</Small>
        <Text style={styles.draft}>{body}</Text>
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  banner: { backgroundColor: colors.emergency, borderRadius: 20, padding: 20, gap: 8 },
  bannerSub: { color: colors.white, fontSize: 17, lineHeight: 25 },
  step: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  calledRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: 52,
    gap: 12,
    borderTopWidth: 1,
    borderTopColor: colors.divider,
    paddingTop: 8,
  },
  calledText: { fontSize: 17, fontWeight: '600', color: colors.text, flexShrink: 1 },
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
  draft: { fontSize: 15, lineHeight: 24, color: colors.text },
});
