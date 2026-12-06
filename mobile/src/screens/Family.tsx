import { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { getFamilyContact, removeFamilyContact, saveFamilyContact } from '../api';
import { Button, Card, H2, InfoRow, Lead, Note, Screen, Small } from '../components/ui';
import { type FamilyField, familyProblem, saveFailure } from '../family';
import { fill } from '../i18n';
import { useApp } from '../state';
import { colors } from '../theme';

/** How often the open screen re-reads the contact, for the "Last email sent" line. */
const REFRESH_MS = 5000;

/**
 * Family alert: the user chooses one person who gets an email when a scam message is found on
 * this phone. Only this screen turns it on or off. The screen says "on" only when the server
 * holds the contact, which it saves only after the first email went out.
 */
export function FamilyScreen() {
  const { t, state, set } = useApp();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [bad, setBad] = useState<FamilyField | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  const load = async () => {
    setLoadFailed(false);
    const res = await getFamilyContact(state.lang);
    if (res.ok) set({ family: res.data });
    else setLoadFailed(true);
  };
  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // While the screen is open and the alert is on, read the contact again every few seconds, so
  // "Last email sent" shows an email that went out meanwhile. A read that started before a
  // save or removal is dropped, so it cannot put back what the user just changed.
  const hasContact = Boolean(state.family?.contact);
  const busyRef = useRef(false);
  busyRef.current = busy;
  useEffect(() => {
    if (!hasContact) return;
    let live = true;
    const timer = setInterval(() => {
      if (busyRef.current) return;
      void getFamilyContact(state.lang).then((res) => {
        if (live && !busyRef.current && res.ok) set({ family: res.data });
      });
    }, REFRESH_MS);
    return () => {
      live = false;
      clearInterval(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasContact, state.lang]);

  const save = async () => {
    const problem = familyProblem(name, email);
    setBad(problem);
    setError(null);
    if (problem || busy) return;
    setBusy(true);
    const res = await saveFamilyContact(state.lang, name.trim(), email.trim());
    setBusy(false);
    if (res.ok) {
      set({ family: res.data });
      setName('');
      setEmail('');
      return;
    }
    const failure = saveFailure(res.status, res.body, res.notice);
    if (failure.kind === 'field') setBad(failure.field);
    else if (failure.kind === 'notice') setError(failure.notice);
    else if (failure.kind === 'unavailable') set({ family: { available: false, contact: null } });
    else setError(t.fam_fail);
  };

  const remove = async () => {
    if (busy) return;
    setBusy(true);
    setError(null);
    const res = await removeFamilyContact(state.lang);
    setBusy(false);
    // Still "on" until the server confirms the removal.
    if (res.ok) set({ family: { available: true, contact: null } });
    else setError(t.fam_remove_fail);
  };

  const view = state.family;
  const contact = view?.contact ?? null;

  if (view === null) {
    return (
      <Screen>
        {loadFailed ? (
          <>
            <Lead>{t.fam_load_fail}</Lead>
            <Button label={t.chk_retry} kind="secondary" onPress={() => void load()} />
          </>
        ) : (
          <Lead>{t.fam_loading}</Lead>
        )}
      </Screen>
    );
  }

  if (contact) {
    return (
      <Screen>
        <View style={styles.on}>
          <H2 style={{ color: colors.okDark }}>{t.fam_on_title}</H2>
          <Text style={styles.onName}>{contact.name}</Text>
          <Text style={styles.onEmail}>{contact.email}</Text>
        </View>
        <Lead>{t.fam_on_body}</Lead>
        <Small>
          {contact.last_alert_at
            ? fill(t.fam_last, { when: new Date(contact.last_alert_at).toLocaleString() })
            : t.fam_never}
        </Small>
        {error ? <Note icon="warning" text={error} bg={colors.dangerTint} iconColor={colors.danger} /> : null}
        <Button label={t.fam_remove} kind="secondary" onPress={() => void remove()} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Lead>{t.fam_lead}</Lead>
      {!view.available ? (
        <Note icon="info" text={t.fam_unavailable} bg={colors.noteBg} border={colors.noteBorder} iconColor={colors.noteIcon} textColor={colors.noteText} />
      ) : (
        <>
          <Card style={{ gap: 14 }}>
            <InfoRow icon="bell" title={t.fam_what_t} body={t.fam_what_b} />
            <InfoRow icon="lock" title={t.fam_ctrl_t} body={t.fam_ctrl_b} />
          </Card>
          <View style={{ gap: 6 }}>
            <Text style={[styles.label, bad === 'name' && { color: colors.danger }]}>{t.fam_name}</Text>
            <TextInput
              accessibilityLabel={t.fam_name}
              value={name}
              onChangeText={setName}
              maxLength={40}
              autoComplete="name"
              style={[styles.input, bad === 'name' && { borderColor: colors.danger }]}
            />
            <Small style={bad === 'name' ? { color: colors.danger } : undefined}>
              {bad === 'name' ? t.fam_bad_name : t.fam_name_hint}
            </Small>
          </View>
          <View style={{ gap: 6 }}>
            <Text style={[styles.label, bad === 'email' && { color: colors.danger }]}>{t.fam_email}</Text>
            <TextInput
              accessibilityLabel={t.fam_email}
              value={email}
              onChangeText={setEmail}
              maxLength={254}
              autoComplete="email"
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="email-address"
              style={[styles.input, bad === 'email' && { borderColor: colors.danger }]}
            />
            {bad === 'email' ? <Small style={{ color: colors.danger }}>{t.fam_bad_email}</Small> : null}
          </View>
          {error ? <Note icon="warning" text={error} bg={colors.dangerTint} iconColor={colors.danger} /> : null}
          <Button label={busy ? t.fam_saving : t.fam_save} onPress={() => void save()} />
          <Small>{t.fam_first_email}</Small>
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  on: {
    backgroundColor: colors.okBg,
    borderWidth: 1,
    borderColor: colors.okBorder,
    borderRadius: 16,
    padding: 16,
    gap: 4,
  },
  onName: { fontSize: 19, fontWeight: '700', color: colors.text, marginTop: 6 },
  onEmail: { fontSize: 17, color: colors.textBody },
  label: { fontSize: 16, fontWeight: '600', color: colors.text },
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
});
