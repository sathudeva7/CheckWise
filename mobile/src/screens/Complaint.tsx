// Spec 007: the complaint helper (US1) and the department picker for Low checks (FR-022).
// Everything the user reads here comes from the server's templates or the app's strings; the app
// never decides a value itself. Free text is masked before it is sent (src/api.ts).
import { useEffect, useState } from 'react';
import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import {
  answerComplaint,
  type ComplaintResult,
  listDepartments,
  putComplaintFields,
  startComplaint,
} from '../api';
import {
  canContinue,
  type ComplaintField,
  type ComplaintView,
  type Department,
  dayFromIso,
  earliestLossDay,
  editableFields,
  isoDay,
  knownFields,
  nextStep,
  pendingFields,
  savedInput,
} from '../complaint';
import { Icon } from '../components/Icon';
import { Button, Card, H1, H2, Label, Lead, Note, Pill, Screen, Small } from '../components/ui';
import { useApp } from '../state';
import { colors } from '../theme';

const INPUT_KINDS = new Set(['text', 'amount', 'date', 'last4']);

/** The complaint form, filled with the AI helper one question at a time. */
export function ComplaintScreen() {
  const { t, go, state, set } = useApp();
  const view = state.complaint;
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [edit, setEdit] = useState('');
  const [values, setValues] = useState<Record<string, string>>({});

  if (!view) {
    return (
      <Screen footer={<Button label={t.done} kind="ghost" onPress={() => go('home')} />}>
        <Lead>{t.c_fail}</Lead>
      </Screen>
    );
  }

  const apply = async (call: Promise<ComplaintResult<ComplaintView>>): Promise<boolean> => {
    setBusy(true);
    setProblem(null);
    const res = await call;
    setBusy(false);
    if (res.ok) set({ complaint: res.data });
    else setProblem(res.notice ?? t.c_fail);
    return res.ok;
  };

  const step = nextStep(view);
  const formMode = view.mode === 'form';
  const known = knownFields(view);
  const pending = pendingFields(view);
  const questionField = view.question ? view.fields.find((f) => f.key === view.question?.field) : undefined;

  const send = async () => {
    if (!text.trim() || busy) return;
    if (await apply(answerComplaint(state.lang, view, { text }))) setText('');
  };

  const saveAll = async () => {
    const filled = Object.fromEntries(Object.entries(values).filter(([, v]) => v.trim()));
    if (Object.keys(filled).length === 0) return true;
    const ok = await apply(putComplaintFields(state.lang, view, filled));
    if (ok) setValues({});
    return ok;
  };

  const next = async () => {
    // Values typed in the list are saved even when the list was hidden again.
    if (!(await saveAll())) {
      setShowAll(true);
      return;
    }
    go('details');
  };

  return (
    <Screen
      footer={
        canContinue(view) ? (
          <Button label={busy ? t.chk_title : t.c_continue} onPress={() => void next()} />
        ) : undefined
      }
    >
      <H1>{t.c_title}</H1>
      {view.mode_label ? (
        <View style={styles.basic}>
          <Icon name="info" color={colors.textBody} />
          <Small style={{ flex: 1, fontSize: 15, color: '#1D2939', fontWeight: '600' }}>{view.mode_label}</Small>
        </View>
      ) : (
        <Lead>{t.c_sub}</Lead>
      )}

      <View style={styles.wrap}>
        {view.departments.map((d) => (
          <Pill key={d.code} text={d.name} bg={d.lead ? colors.primary : colors.primaryTint} fg={d.lead ? colors.white : colors.primary} />
        ))}
      </View>

      {problem ? (
        <Note icon="info" text={problem} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}

      <Card style={{ gap: 6 }}>
        <Label>{t.c_known}</Label>
        {known.map((f) => (
          <View key={f.key} style={{ gap: 2 }}>
            <Small>{f.label}</Small>
            <Text style={styles.value}>{f.display}</Text>
          </View>
        ))}
      </Card>

      {pending.map((f) => (
        <Card key={f.key} style={{ borderWidth: 2, borderColor: colors.primary }}>
          <Label>{t.c_check}</Label>
          <Small>{f.label}</Small>
          <Text style={styles.value}>{f.display}</Text>
          {editing === f.key ? (
            <FieldInput field={f} value={edit} onChange={setEdit} placeholder={t.c_placeholder} />
          ) : null}
          <View style={styles.wrap}>
            {editing === f.key ? (
              <Button
                label={t.c_save}
                style={styles.small}
                onPress={() =>
                  void apply(answerComplaint(state.lang, view, { change: { field: f.key, value: edit } })).then(
                    (ok) => ok && setEditing(null)
                  )
                }
              />
            ) : (
              <>
                <Button label={t.c_yes} style={styles.small} onPress={() => void apply(answerComplaint(state.lang, view, { confirm: { field: f.key } }))} />
                <Button
                  label={t.c_change}
                  kind="secondary"
                  style={styles.small}
                  onPress={() => {
                    setEditing(f.key);
                    setEdit(f.kind === 'text' || f.kind === 'amount' || f.kind === 'date' ? String(f.value ?? '') : '');
                  }}
                />
              </>
            )}
            <Button label={t.c_skip} kind="ghost" style={styles.small} onPress={() => void apply(answerComplaint(state.lang, view, { skip: { field: f.key } }))} />
          </View>
        </Card>
      ))}

      {!formMode && step === 'question' && view.question ? (
        <Card>
          <H2>{view.question.text}</H2>
          {questionField?.options?.length ? (
            <View style={styles.wrap}>
              {questionField.options.map((o) => (
                <Pressable
                  key={o.value}
                  accessibilityRole="button"
                  onPress={() =>
                    void apply(answerComplaint(state.lang, view, { change: { field: questionField.key, value: o.value } }))
                  }
                  style={styles.chip}
                >
                  <Text style={styles.chipText}>{o.label}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
          <TextInput
            accessibilityLabel={view.question.text}
            value={text}
            onChangeText={setText}
            placeholder={t.c_placeholder}
            placeholderTextColor={colors.textFaint}
            multiline
            textAlignVertical="top"
            maxLength={1000}
            style={[styles.input, { minHeight: 110 }]}
          />
          <View style={styles.row}>
            <Icon name="info" size={18} color={colors.textMuted} />
            <Small style={{ flex: 1 }}>{t.c_mic}</Small>
          </View>
          <View style={styles.wrap}>
            <Button label={busy ? t.chk_title : t.c_send} style={styles.small} onPress={() => void send()} />
            <Button
              label={t.c_skip}
              kind="ghost"
              style={styles.small}
              onPress={() => view.question && void apply(answerComplaint(state.lang, view, { skip: { field: view.question.field } }))}
            />
          </View>
        </Card>
      ) : null}

      {!formMode ? (
        <Button label={showAll ? t.c_less : t.c_all} kind="ghost" onPress={() => setShowAll(!showAll)} />
      ) : null}

      {showAll || formMode ? (
        <Card>
          {editableFields(view).map((f) => {
            // The control shows the saved value until the user types or picks another one.
            const saved = savedInput(f);
            const chips = !INPUT_KINDS.has(f.kind) && Boolean(f.options?.length);
            const shown = !chips || f.options?.some((o) => o.value === saved);
            return (
              <View key={f.key} style={{ gap: 6 }}>
                {/* No field is mandatory, so none is marked with an asterisk. */}
                <Text style={styles.label}>{f.label}</Text>
                {f.state === 'confirmed' && !shown ? <Small>{f.display}</Small> : null}
                <FieldInput
                  field={f}
                  value={values[f.key] ?? saved}
                  onChange={(v) => setValues({ ...values, [f.key]: v })}
                  placeholder={f.kind === 'date' ? 'YYYY-MM-DD' : t.c_placeholder}
                />
              </View>
            );
          })}
          <Button label={t.c_save} kind="secondary" onPress={() => void saveAll()} />
        </Card>
      ) : null}
    </Screen>
  );
}

/** A text box for typed kinds, or a list of choices for choice, bank and insurer fields. */
function FieldInput({
  field,
  value,
  onChange,
  placeholder,
}: {
  field: ComplaintField;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
}) {
  if (field.kind === 'date') {
    return <DateField label={field.label} value={value} onChange={onChange} placeholder={placeholder} />;
  }
  if (!INPUT_KINDS.has(field.kind) && field.options?.length) {
    return (
      <View style={styles.wrap}>
        {field.options.map((o) => (
          <Pressable
            key={o.value}
            accessibilityRole="button"
            onPress={() => onChange(o.value)}
            style={[styles.chip, value === o.value && styles.chipOn]}
          >
            <Text style={[styles.chipText, value === o.value && { color: colors.white }]}>{o.label}</Text>
          </Pressable>
        ))}
      </View>
    );
  }
  return (
    <TextInput
      accessibilityLabel={field.label}
      value={value}
      onChangeText={onChange}
      placeholder={placeholder}
      placeholderTextColor={colors.textFaint}
      keyboardType={field.kind === 'amount' || field.kind === 'last4' ? 'number-pad' : 'default'}
      maxLength={field.kind === 'last4' ? 4 : 1000}
      style={styles.input}
    />
  );
}

/**
 * A date picked from the phone's calendar and kept as YYYY-MM-DD. Nothing is filled in until the
 * user picks a day: the calendar only opens on today. Days after today, and days further back
 * than the server accepts, cannot be picked.
 */
function DateField({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
}) {
  const [open, setOpen] = useState(false);
  const today = new Date();
  const limits = { mode: 'date' as const, minimumDate: earliestLossDay(today), maximumDate: today };
  const shown = dayFromIso(value) ?? today;
  const pick = (_event: unknown, day: Date) => onChange(isoDay(day));
  const press = () => {
    if (Platform.OS === 'android') DateTimePickerAndroid.open({ ...limits, value: shown, onValueChange: pick });
    else setOpen(!open);
  };
  return (
    <View style={{ gap: 8 }}>
      <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={press} style={[styles.input, styles.dateBox]}>
        <Text style={[styles.dateText, !value && { color: colors.textFaint }]}>{value || placeholder}</Text>
        <Icon name="chevron" size={20} color={colors.textMuted} />
      </Pressable>
      {open && Platform.OS === 'ios' ? (
        <DateTimePicker {...limits} display="inline" value={shown} onValueChange={pick} />
      ) : null}
    </View>
  );
}

/** Spec 007 FR-022: a Low or "not a scam" check can still be reported; the user picks who gets it. */
export function PickScreen() {
  const { t, go, state } = useApp();
  const [departments, setDepartments] = useState<Department[] | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    void listDepartments(state.lang).then((res) => {
      if (!live) return;
      if (res.ok) setDepartments(res.data);
      else setProblem(t.c_fail);
    });
    return () => {
      live = false;
    };
  }, [state.lang, t.c_fail]);

  const start = async () => {
    const checkId = state.lastCheck?.check_id;
    if (checkId == null || chosen.length === 0) return;
    const res = await startComplaint(state.lang, checkId, {}, chosen);
    if (res.ok) go('complaint', { complaint: res.data, review: null, reviewChanged: false });
    else setProblem(res.notice ?? t.c_fail);
  };

  return (
    <Screen footer={chosen.length > 0 ? <Button label={t.c_continue} onPress={() => void start()} /> : undefined}>
      <H1>{t.pick_title}</H1>
      <Lead>{t.pick_sub}</Lead>
      {problem ? (
        <Note icon="info" text={problem} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : null}
      {(departments ?? []).map((d) => {
        const on = chosen.includes(d.code);
        return (
          <Pressable
            key={d.code}
            accessibilityRole="checkbox"
            accessibilityState={{ checked: on }}
            onPress={() => setChosen(on ? chosen.filter((c) => c !== d.code) : chosen.length < 4 ? [...chosen, d.code] : chosen)}
            style={[styles.option, on && styles.optionOn]}
          >
            <Icon name={on ? 'check' : 'shield'} color={on ? colors.white : colors.primary} />
            <Text style={[styles.optionText, on && { color: colors.white }]}>{d.name}</Text>
          </Pressable>
        );
      })}
    </Screen>
  );
}

const styles = StyleSheet.create({
  basic: { flexDirection: 'row', gap: 10, backgroundColor: colors.quoteBg, borderRadius: 12, padding: 12, alignItems: 'center' },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  value: { fontSize: 17, fontWeight: '600', color: colors.text },
  label: { fontSize: 16, fontWeight: '600', color: colors.text },
  small: { minHeight: 44, paddingHorizontal: 16 },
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
  dateBox: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  dateText: { fontSize: 17, color: colors.text },
  chip: { borderWidth: 1.5, borderColor: colors.primary, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 8 },
  chipOn: { backgroundColor: colors.primary },
  chipText: { fontSize: 15, color: colors.primary, fontWeight: '600' },
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 60,
    borderWidth: 2,
    borderColor: colors.primary,
    borderRadius: 14,
    paddingHorizontal: 16,
  },
  optionOn: { backgroundColor: colors.primary },
  optionText: { fontSize: 17, fontWeight: '600', color: colors.primary },
});
