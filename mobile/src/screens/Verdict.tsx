import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, StyleSheet, Text, TextInput, View } from 'react-native';

import { checkText, startComplaint } from '../api';
import { bankFirst } from '../complaint';
import { buttonFor, openLabel, planFor } from '../playbook';
import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, Label, Lead, Note, NumBadge, Pill, Screen, Small } from '../components/ui';
import { MAX_TEXT_LENGTH } from '../config';
import { scenario } from '../data/samples';
import { useApp } from '../state';
import { colors, riskStyle } from '../theme';
import { type CheckOutcome, type CheckResponse, toVerdictView } from '../verdictView';

/** Screen 14: paste a message (the main path on iPhone; share-sheet comes later). */
export function PasteScreen() {
  const { t, go, state, set } = useApp();
  const text = state.pasteText;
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
          maxLength={MAX_TEXT_LENGTH}
        />
        {text.length >= MAX_TEXT_LENGTH ? <Small style={{ color: colors.noteText }}>{t.paste_limit}</Small> : null}
      </View>
      <View style={styles.row}>
        <Icon name="lock" size={20} color={colors.textMuted} />
        <Small style={{ flex: 1 }}>{t.paste_note}</Small>
      </View>
      <Note icon="share" text={t.paste_share} bg={colors.primaryTint} iconColor={colors.primary} textColor="#1D2939" />
    </Screen>
  );
}

/** Screen 15: checking. Calls /app/check; the verdict returns in the same request (spec 002). */
export function CheckingScreen() {
  const { t, go, state, set } = useApp();
  const spin = useRef(new Animated.Value(0)).current;
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState<Exclude<CheckOutcome, { kind: 'ok' }> | null>(null);
  const latest = useRef({ go, set, state });
  latest.current = { go, set, state };

  useEffect(() => {
    const loop = Animated.loop(
      Animated.timing(spin, { toValue: 1, duration: 1000, easing: Easing.linear, useNativeDriver: true })
    );
    loop.start();
    let live = true;
    const { pasteText, lang } = latest.current.state;
    void checkText(pasteText, lang, { origin: 'paste' }).then((outcome) => {
      if (!live) return;
      if (outcome.kind === 'ok') {
        const recent = latest.current.state.recentChecks;
        latest.current.go('verdict', {
          scen: 'server',
          lastCheck: outcome.response,
          verdictFrom: null,
          followups: {}, // answers belong to one check: never carry them to the next
          recentChecks: [outcome.response, ...recent].slice(0, 10),
        });
      } else {
        setFailed(outcome);
      }
    });
    return () => {
      live = false;
      loop.stop();
    };
  }, [spin, attempt]);

  if (failed) {
    // Never a risk level here: nothing was decided about the message (FR-018).
    return (
      <Screen
        footer={
          <>
            <Button
              label={t.chk_retry}
              onPress={() => {
                setFailed(null);
                setAttempt((n) => n + 1);
              }}
            />
            <Button label={t.back} kind="ghost" onPress={() => go('paste')} />
          </>
        }
      >
        <View style={styles.failIcon}>
          <Icon name="info" size={40} color={colors.textBody} />
        </View>
        <H1>{failed.kind === 'wait' ? t.chk_wait_title : t.chk_fail_title}</H1>
        <Lead>{failed.kind === 'wait' ? failed.notice : t.chk_fail_sub}</Lead>
        <Small style={styles.rule}>{t.v_rule}</Small>
      </Screen>
    );
  }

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
  const { state } = useApp();
  if (state.scen === 'server' && state.lastCheck) return <ServerVerdict check={state.lastCheck} />;
  return <SampleVerdict />;
}

/** A real verdict from /app/check. All verdict wording comes from the server (FR-017). */
function ServerVerdict({ check }: { check: CheckResponse }) {
  const { t, go, state, set } = useApp();
  const from = state.verdictFrom;
  const v = toVerdictView(check, t.v_basic);
  const rs = riskStyle[v.tone];
  const followups = check.wording.followups ?? [];
  const answers = state.followups;
  // Steps for this scam type and these answers, sent with the verdict; null keeps the old button.
  const steps = planFor(check.wording.playbook, answers, null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  // Spec 007: a complaint can be started from High, Critical and Medium verdicts; Low and
  // "not a scam" checks can still be reported from "Report this message anyway" (FR-022).
  const canReport = check.check_id !== null && !check.off_topic;
  const routed = canReport && (v.offerReport || check.risk === 'Medium');

  const report = async () => {
    if (check.check_id === null || busy) return;
    setBusy(true);
    setProblem(null);
    const res = await startComplaint(state.lang, check.check_id, answers);
    setBusy(false);
    if (res.ok) go('complaint', { complaint: res.data, review: null, reviewChanged: false });
    else setProblem(res.notice ?? t.c_fail);
  };

  return (
    <Screen
      footer={
        <>
          {/* Why the report could not start (for example the daily limit), right above the
              button that was tapped: at the top of the page it was scrolled out of view. */}
          {problem ? (
            <Note icon="info" text={problem} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
          ) : null}
          {routed ? <Button label={busy ? t.chk_title : t.v_report} onPress={() => void report()} /> : null}
          {canReport && !routed ? (
            <Button label={t.report_anyway} kind="secondary" onPress={() => go('pick', { followups: {} })} />
          ) : null}
          <Button label={t.done} kind="ghost" onPress={() => go('home', { followups: {} })} />
        </>
      }
    >
      {v.basicLabel ? (
        <View style={styles.basic}>
          <Icon name="info" color={colors.textBody} />
          <Small style={{ flex: 1, fontSize: 15, color: '#1D2939', fontWeight: '600' }}>{v.basicLabel}</Small>
        </View>
      ) : null}

      {v.notice ? (
        <Card>
          <Lead style={{ color: colors.text }}>{v.notice}</Lead>
        </Card>
      ) : (
        <View style={[styles.banner, { backgroundColor: rs.bg }]}>
          <Icon name="warning" size={40} color={rs.fg} />
          {v.headline ? <Text style={[styles.headline, { color: rs.fg }]}>{v.headline}</Text> : null}
          {v.typeLabel ? <Text style={[styles.bannerType, { color: rs.fg }]}>{v.typeLabel}</Text> : null}
        </View>
      )}

      {v.bankStep ? (
        <Card style={{ borderWidth: 2, borderColor: colors.danger }}>
          <View style={[styles.row, { alignItems: 'flex-start' }]}>
            <NumBadge n={1} color={colors.danger} />
            <Lead style={styles.todo}>{v.bankStep}</Lead>
          </View>
        </Card>
      ) : null}

      {check.wording.todo ? (
        <Card>
          <Lead style={styles.todo}>{check.wording.todo}</Lead>
        </Card>
      ) : null}

      {(check.wording.report_to ?? []).length > 0 ? (
        <Card>
          <H2>{t.rt_title}</H2>
          <View style={[styles.row, { flexWrap: 'wrap', gap: 8 }]}>
            {(check.wording.report_to ?? []).map((d, i) => (
              <Pill key={d.code} text={d.name} bg={i === 0 ? colors.primary : colors.primaryTint} fg={i === 0 ? colors.white : colors.primary} />
            ))}
          </View>
        </Card>
      ) : null}

      <Card>
        <Label>
          {t.v_msg} · {from ? from.app : t.pasted}
        </Label>
        {from?.sender ? (
          <Small>
            {t.v_from}: <Text style={{ fontWeight: '700', color: colors.text }}>{from.sender}</Text>
          </Small>
        ) : null}
        <Text style={styles.message}>{v.message}</Text>
      </Card>

      {v.flags.length > 0 ? (
        <Card>
          {v.flagsHeading ? <H2>{v.flagsHeading}</H2> : null}
          {v.flags.map((f, i) => (
            <View key={i} style={{ gap: 6 }}>
              <View style={[styles.row, { alignItems: 'flex-start', gap: 10 }]}>
                <View style={{ marginTop: 2 }}>
                  <Icon name="warning" size={22} color={colors.danger} />
                </View>
                <Lead style={{ color: colors.text, fontSize: 16, lineHeight: 25, flex: 1 }}>{f.text}</Lead>
              </View>
              <Text style={styles.quote}>“{f.evidence}”</Text>
            </View>
          ))}
        </Card>
      ) : null}

      {v.contacts.length > 0 ? (
        <Card>
          {v.reportHeading ? <H2>{v.reportHeading}</H2> : null}
          {v.contacts.map((c) => (
            <View key={c.org} style={{ gap: 2 }}>
              <Text style={{ fontSize: 16, fontWeight: '700', color: colors.text }}>{c.org}</Text>
              {[...c.phones, c.url, c.email]
                .filter((line): line is string => Boolean(line))
                .map((line) => (
                  <Small key={line} style={{ fontSize: 15 }}>
                    {line}
                  </Small>
                ))}
            </View>
          ))}
        </Card>
      ) : null}

      <Card>
        {v.advice ? <Lead style={styles.todo}>{v.advice}</Lead> : null}
        <Small style={[styles.rule, !v.advice && styles.ruleAlone]}>{v.universalRule}</Small>
      </Card>

      {followups.length > 0 ? (
        <Card>
          <H2>{t.fu_title}</H2>
          <Small>{t.fu_sub}</Small>
          {followups.map((q) => (
            <View key={q.key} style={{ gap: 8 }}>
              <Text style={styles.question}>{q.text}</Text>
              <View style={[styles.row, { gap: 10 }]}>
                <Button
                  label={t.fu_yes}
                  kind={answers[q.key] === true ? 'danger' : 'secondary'}
                  style={{ flex: 1 }}
                  onPress={() => set({ followups: { ...answers, [q.key]: true } })}
                />
                <Button
                  label={t.fu_no}
                  kind={answers[q.key] === false ? 'primary' : 'secondary'}
                  style={{ flex: 1 }}
                  onPress={() => set({ followups: { ...answers, [q.key]: false } })}
                />
              </View>
            </View>
          ))}
          {bankFirst(answers) ? (
            <Note icon="call" text={t.fu_bank} bg={colors.dangerTint} border={colors.danger} iconColor={colors.danger} textColor={colors.text} bold />
          ) : null}
          {steps || bankFirst(answers) ? (
            <Button
              label={steps ? (openLabel(check.wording.playbook) ?? t.em_call) : t.em_call}
              kind="danger"
              icon={steps ? undefined : 'call'}
              onPress={() => go('emergency', { acted: buttonFor(answers) })}
            />
          ) : null}
        </Card>
      ) : v.showActed ? (
        <>
          {/* Opens the local emergency screen; the server is told from Dec 4 (FR-020). */}
          <Label style={{ marginTop: 4 }}>{t.v_acted}</Label>
          <Button kind="acted" label={t.v_clicked} onPress={() => go('emergency', { acted: 'clicked' })} />
          <Button kind="acted" label={t.v_shared} onPress={() => go('emergency', { acted: 'shared' })} />
          <Button kind="acted" label={t.v_paid} onPress={() => go('emergency', { acted: 'paid' })} />
        </>
      ) : null}
    </Screen>
  );
}

/** The design prototype's sample verdicts, used by the demo alerts (FR-019). */
function SampleVerdict() {
  const { t, go, state } = useApp();
  const sc = scenario(state.scen === 'server' ? 'paste' : state.scen, t);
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
            Development build: sample verdict from the design prototype (demo alert). Pasted messages get a real check.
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
  question: { fontSize: 17, fontWeight: '600', color: colors.text },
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
  headline: { fontSize: 24, lineHeight: 33, fontWeight: '700' },
  ruleAlone: { borderTopWidth: 0, paddingTop: 0 },
  failIcon: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: colors.quoteBg,
    alignItems: 'center',
    justifyContent: 'center',
  },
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
