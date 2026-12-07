import { useEffect, useState } from 'react';
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { putIdentity, reviewComplaint, startComplaint, submitComplaint, tellFamily } from '../api';
import { DISTRICTS, type Identity, identityProblems, isReviewView } from '../complaint';
import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, Lead, Note, NumBadge, Pill, Screen, Small, Switch } from '../components/ui';
import { draftComplaint, scenario } from '../data/samples';
import { planFor } from '../playbook';
import { stringsFor } from '../i18n';
import { useApp } from '../state';
import { colors } from '../theme';

/** Screen 17: "I clicked / shared a code / paid" makes it Critical. The bank call comes first. */
export function EmergencyScreen() {
  const { t, go, state, set } = useApp();
  // Family alert: after a real check, tell the server what the user said they did, so it can
  // email their family contact if they chose one. Nothing here waits for it.
  useEffect(() => {
    const checkId = state.lastCheck?.check_id;
    if (state.scen === 'server' && checkId != null && state.acted) {
      void tellFamily(state.lang, checkId, state.acted);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // The bank's 24-hour number will come from the checked directory (backend data/directory.json).
  // Until the app knows the user's bank, open the dialer empty: never a number we made up.
  const callBank = () => void Linking.openURL('tel:');
  // Spec 007: after a real check, "Prepare my report" starts the complaint with what the user
  // said they did; the server decides Critical. Sample (demo) verdicts keep the prototype flow.
  const report = async () => {
    const checkId = state.lastCheck?.check_id;
    if (state.scen !== 'server' || checkId == null) {
      go('details', { reportFrom: 'emergency' });
      return;
    }
    const answers: Record<string, boolean> = { ...state.followups };
    const allowed = new Set((state.lastCheck?.wording.followups ?? []).map((f) => f.key));
    if (state.acted === 'paid' && allowed.has('sent_money')) answers.sent_money = true;
    if (state.acted === 'shared' && allowed.has('shared_code')) answers.shared_code = true;
    if (state.acted === 'clicked' && allowed.has('opened_link')) answers.opened_link = true;
    const res = await startComplaint(state.lang, checkId, answers);
    if (res.ok) go('complaint', { complaint: res.data, review: null, reviewChanged: false });
  };
  // After a real check, the steps for this scam type and for what the user said they did come
  // with the verdict. A sample verdict, or a scam type or language with no playbook yet, has
  // none: the general steps further down are shown instead.
  const plan = state.scen === 'server' ? planFor(state.lastCheck?.wording.playbook, state.followups, state.acted) : null;
  if (plan) {
    return (
      <Screen>
        <View style={[styles.banner, !plan.urgent && styles.bannerCalm]}>
          <Icon name="warning" size={40} color={colors.white} />
          <H1 style={{ color: colors.white, fontSize: 30, lineHeight: 39 }}>{plan.title}</H1>
          <Text style={styles.bannerSub}>{plan.sub}</Text>
        </View>

        {plan.steps.map((s, i) => {
          const first = i === 0 && plan.urgent;
          return (
            <Card key={s.key} style={first ? styles.firstStep : undefined}>
              <Step n={i + 1} color={first ? colors.danger : undefined} title={s.title} body={s.body} />
              {s.action === 'call_bank' ? (
                <>
                  {/* Opens the dialer empty: the step says where the user's own bank number is. */}
                  <Button label={t.em_call} kind="danger" icon="call" onPress={callBank} style={{ minHeight: 64 }} textStyle={{ fontSize: 19 }} />
                  <View style={styles.calledRow}>
                    <Text style={styles.calledText}>{t.em_called}</Text>
                    <Switch value={state.called} onChange={(called) => set({ called })} label={t.em_called} />
                  </View>
                </>
              ) : null}
              {s.action === 'report' ? <Button label={t.em_report} onPress={() => void report()} /> : null}
            </Card>
          );
        })}

        <Small style={{ fontWeight: '600', color: colors.text }}>{t.v_rule}</Small>
      </Screen>
    );
  }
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
        <Button label={t.em_report} onPress={() => void report()} />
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

/** The shape of a phone number the form accepts, shown as a hint. Not a real number. */
const PHONE_FORMAT = '07XXXXXXXX';

/** Spec 007: who the complainant is, given for this complaint only, with consent (FR-015, FR-016). */
export function DetailsScreen() {
  const { state } = useApp();
  return state.complaint ? <IdentityScreen /> : <SampleDetailsScreen />;
}

function IdentityScreen() {
  const { t, go, state, set } = useApp();
  const [problems, setProblems] = useState<(keyof Identity)[]>([]);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const complaint = state.complaint;
  const identity: Identity = {
    name: state.name,
    nic: state.nic,
    phone: state.phone,
    district: state.district,
    consent: state.consent,
  };

  const next = async () => {
    if (!complaint || busy) return;
    const found = identityProblems(identity);
    setProblems(found);
    if (found.length > 0) return;
    setBusy(true);
    setFailed(false);
    const saved = await putIdentity(state.lang, complaint.complaint_id, identity);
    const review = saved.ok ? await reviewComplaint(state.lang, complaint.complaint_id) : null;
    setBusy(false);
    if (review?.ok) go('draft', { review: review.data, reviewChanged: false });
    else setFailed(true);
  };

  const bad = (k: keyof Identity) => problems.includes(k);
  return (
    <Screen footer={<Button label={busy ? t.chk_title : t.det_btn} onPress={() => void next()} />}>
      <H1>{t.det_title}</H1>
      <Lead>{t.det_sub}</Lead>
      {problems.length > 0 ? (
        <Note icon="info" text={t.det_fix} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
      {failed ? (
        <Note icon="info" text={t.c_fail} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
      <Field label={t.det_name} value={state.name} onChange={(name) => set({ name })} autoComplete="name" invalid={bad('name')} />
      <Field label={t.det_nic} value={state.nic} onChange={(nic) => set({ nic })} invalid={bad('nic')} />
      <Field
        label={t.det_phone}
        value={state.phone}
        onChange={(phone) => set({ phone })}
        autoComplete="tel"
        keyboardType="phone-pad"
        placeholder={PHONE_FORMAT}
        invalid={bad('phone')}
      />
      <View style={{ gap: 6 }}>
        <Text style={[styles.fieldLabel, bad('district') && { color: colors.danger }]}>{t.det_district}</Text>
        <View style={styles.wrap}>
          {DISTRICTS.map((d) => (
            <Pressable
              key={d}
              accessibilityRole="button"
              onPress={() => set({ district: d })}
              style={[styles.chip, state.district === d && styles.chipOn]}
            >
              <Text style={[styles.chipText, state.district === d && { color: colors.white }]}>{d}</Text>
            </Pressable>
          ))}
        </View>
      </View>
      <View style={styles.calledRow}>
        <Text style={[styles.calledText, { fontSize: 16, flex: 1 }, bad('consent') && { color: colors.danger }]}>
          {t.det_consent}
        </Text>
        <Switch value={state.consent} onChange={(consent) => set({ consent })} label={t.det_consent} />
      </View>
    </Screen>
  );
}

/** The design prototype's details screen, for sample (demo) verdicts only. */
function SampleDetailsScreen() {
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
  placeholder,
  invalid,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete?: 'name' | 'tel';
  keyboardType?: 'phone-pad';
  placeholder?: string;
  invalid?: boolean;
}) {
  return (
    <View style={{ gap: 6 }}>
      <Text style={[styles.fieldLabel, invalid && { color: colors.danger }]}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        onChangeText={onChange}
        autoComplete={autoComplete}
        keyboardType={keyboardType}
        placeholder={placeholder}
        placeholderTextColor={colors.textFaint}
        style={[styles.input, invalid && { borderColor: colors.danger }]}
      />
    </View>
  );
}

/** Spec 007: the statement the user reads and approves. Nothing is sent before "Approve and send". */
export function DraftScreen() {
  const { state } = useApp();
  return state.review ? <ReviewScreen /> : <SampleDraftScreen />;
}

function ReviewScreen() {
  const { t, go, state, set } = useApp();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const review = state.review;
  if (!review) return null;

  const send = async () => {
    if (busy) return;
    setBusy(true);
    setProblem(null);
    const res = await submitComplaint(state.lang, review.complaint_id, review.draft_hash);
    setBusy(false);
    if (res.ok) {
      const filed = {
        ref: res.data.ref_no,
        at: Date.now(),
        departments: review.departments.map((d) => d.name),
        statusText: res.data.status_text,
      };
      go('sent', { filed: true, filedReports: [filed, ...state.filedReports] });
    } else if (res.status === 409 && isReviewView(res.body)) {
      // The text changed since the user read it: show the new text to approve (FR-018).
      set({ review: res.body, reviewChanged: true });
    } else {
      setProblem(res.notice ?? t.c_fail);
    }
  };

  return (
    <Screen
      footer={
        <>
          <Button label={busy ? t.chk_title : t.dr_approve} icon="check" onPress={() => void send()} />
          <Button label={t.dr_edit} kind="secondary" onPress={() => go('complaint')} />
        </>
      }
    >
      <H1>{t.dr_title}</H1>
      <Lead>{t.dr_sub}</Lead>
      {state.reviewChanged ? (
        <Note icon="info" text={t.rv_changed} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} bold />
      ) : null}
      {problem ? (
        <Note icon="info" text={problem} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
      <View style={styles.wrap}>
        <Small>{t.rv_to}</Small>
        {review.departments.map((d) => (
          <Pill key={d.code} text={d.name} bg={colors.primaryTint} fg={colors.primary} />
        ))}
      </View>
      {review.statement_local ? (
        <Card>
          <Text style={styles.draft}>{review.statement_local}</Text>
        </Card>
      ) : null}
      <Card>
        <Small>{t.rv_en}</Small>
        <Text style={styles.draft}>{review.statement_en}</Text>
      </Card>
    </Screen>
  );
}

/** Shown only after the server returned a reference: the complaint really was sent. */
export function SentScreen() {
  const { t, go, state } = useApp();
  const last = state.filedReports[0];
  const done = { complaint: null, review: null, followups: {}, reviewChanged: false };
  return (
    <Screen
      footer={
        <>
          <Button label={t.rep_title} onPress={() => go('reports', done)} />
          <Button label={t.done} kind="ghost" onPress={() => go('home', done)} />
        </>
      }
    >
      <View style={[styles.banner, { backgroundColor: colors.primary }]}>
        <Icon name="check" size={40} color={colors.white} />
        <H1 style={{ color: colors.white }}>{t.sent_title}</H1>
      </View>
      {last ? (
        <Card>
          <Small>{t.rep_ref}</Small>
          <Text style={styles.ref}>{last.ref}</Text>
          <Small>{last.departments.join(' · ')}</Small>
        </Card>
      ) : null}
      <Lead>{t.sent_sub}</Lead>
      <Note icon="info" text={t.rep_note} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
    </Screen>
  );
}

/** The design prototype's draft, for sample (demo) verdicts only: nothing is sent. */
function SampleDraftScreen() {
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
  bannerCalm: { backgroundColor: colors.primary },
  bannerSub: { color: colors.white, fontSize: 17, lineHeight: 25 },
  firstStep: { borderWidth: 2, borderColor: colors.danger },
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
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' },
  chip: { borderWidth: 1.5, borderColor: colors.primary, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 8 },
  chipOn: { backgroundColor: colors.primary },
  chipText: { fontSize: 15, color: colors.primary, fontWeight: '600' },
  ref: { fontSize: 24, fontWeight: '800', color: colors.text, letterSpacing: 0.5 },
});
