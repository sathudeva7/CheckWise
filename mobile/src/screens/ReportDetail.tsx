import * as Clipboard from 'expo-clipboard';
import { useEffect, useState } from 'react';
import { AppState, StyleSheet, Text, View } from 'react-native';

import { appStore } from '../alerts/appStore';
import { getReport, type ReportDetail, type ReportStep } from '../api';
import { Icon } from '../components/Icon';
import { Button, Card, H2, Label, Lead, Note, Pill, Screen, Small } from '../components/ui';
import { markSeen } from '../reports';
import { useApp } from '../state';
import { colors } from '../theme';

/**
 * Screen 20b: one report from "My reports" (spec 007 FR-035). Read-only: the steps the
 * departments reached, the statement the user approved, and what to do while waiting. There is
 * no messaging with the departments (FR-034), and the screen says so.
 */
export function ReportDetailScreen() {
  const { t, state } = useApp();
  const ref = state.reportRef;
  const [report, setReport] = useState<ReportDetail | null>(null);
  const [failed, setFailed] = useState(false);
  const [copied, setCopied] = useState(false);

  // Read again whenever the app comes back: there is no push in the MVP.
  useEffect(() => {
    if (ref == null) return;
    let live = true;
    const load = () =>
      void getReport(state.lang, ref).then((res) => {
        if (!live) return;
        if (res.ok) {
          setReport(res.data);
          setFailed(false);
          void appStore.update((s) => ({ ...s, reportsSeen: markSeen(s.reportsSeen, res.data) }));
        } else setFailed(true);
      });
    load();
    const sub = AppState.addEventListener('change', (s) => s === 'active' && load());
    return () => {
      live = false;
      sub.remove();
    };
  }, [ref, state.lang]);

  const copy = async () => {
    if (ref == null) return;
    await Clipboard.setStringAsync(ref);
    setCopied(true);
  };

  const statement = report?.statement_local ?? report?.statement_en ?? null;
  return (
    <Screen>
      <Card style={{ gap: 8 }}>
        <Label>{t.rep_ref}</Label>
        <Text style={styles.ref} selectable>
          {ref}
        </Text>
        {report ? (
          <View style={styles.row}>
            <Pill text={report.status_text} bg={colors.primaryTint} fg={colors.primary} />
            <Small>{new Date(report.submitted_at).toLocaleDateString()}</Small>
          </View>
        ) : null}
        <Button
          label={copied ? t.rd_copied : t.rd_copy}
          icon={copied ? 'check' : 'clipboard'}
          kind="secondary"
          onPress={() => void copy()}
        />
      </Card>

      {failed ? (
        <Note icon="info" text={t.c_fail} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}

      {report ? (
        <>
          <Card style={{ gap: 0 }}>
            <H2 style={{ marginBottom: 12 }}>{t.rd_progress}</H2>
            {report.steps.map((s, i) => (
              <StepRow key={s.status} step={s} last={i === report.steps.length - 1} waiting={t.rd_waiting} />
            ))}
          </Card>

          <Card>
            <H2>{t.rd_wait}</H2>
            {report.advice ? <Lead>{report.advice}</Lead> : null}
            <Lead>{report.wait_advice}</Lead>
          </Card>

          <Card>
            <H2>{t.rd_what}</H2>
            {report.scam_type_label ? <Lead style={{ fontWeight: '700' }}>{report.scam_type_label}</Lead> : null}
            <View style={{ gap: 4 }}>
              <Label>{t.rd_sent_to}</Label>
              <Small style={styles.body}>{report.departments.join(' · ')}</Small>
            </View>
            {statement ? (
              <View style={styles.quote}>
                <Text style={styles.body} selectable>
                  {statement}
                </Text>
              </View>
            ) : null}
            {report.details_deleted ? <Small>{t.rd_deleted}</Small> : null}
          </Card>
        </>
      ) : null}

      <Note
        icon="info"
        text={t.rd_no_messages}
        bg={colors.noteBg}
        border={colors.noteBorder}
        iconColor={colors.noteIcon}
        textColor={colors.noteText}
      />
    </Screen>
  );
}

function StepRow({ step, last, waiting }: { step: ReportStep; last: boolean; waiting: string }) {
  const dot = step.done ? colors.primary : colors.switchOff;
  return (
    <View style={styles.step} accessible accessibilityLabel={`${step.text}. ${step.at ? new Date(step.at).toLocaleDateString() : waiting}`}>
      <View style={styles.rail}>
        <View style={[styles.dot, { backgroundColor: step.done ? dot : colors.card, borderColor: dot }]}>
          {step.done ? <Icon name="check" size={14} color={colors.white} /> : null}
        </View>
        {last ? null : <View style={[styles.line, { backgroundColor: step.done ? colors.primary : colors.divider }]} />}
      </View>
      <View style={styles.stepText}>
        <Text style={[styles.stepTitle, { color: step.done ? colors.text : colors.textFaint }, step.current && { fontWeight: '700' }]}>
          {step.text}
        </Text>
        <Small>{step.at ? new Date(step.at).toLocaleDateString() : step.done ? '' : waiting}</Small>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  ref: { fontSize: 22, fontWeight: '700', letterSpacing: 0.4, color: colors.text },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  body: { fontSize: 16, lineHeight: 24, color: colors.text },
  quote: { backgroundColor: colors.quoteBg, borderRadius: 12, padding: 12 },
  step: { flexDirection: 'row', gap: 12, minHeight: 56 },
  rail: { alignItems: 'center', width: 24 },
  dot: { width: 24, height: 24, borderRadius: 12, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  line: { width: 2, flex: 1, marginVertical: 2 },
  stepText: { flex: 1, paddingBottom: 12 },
  stepTitle: { fontSize: 17, lineHeight: 24, fontWeight: '600' },
});
