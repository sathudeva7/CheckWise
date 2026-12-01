/// <reference types="node" />
// Spec 002 FR-021 and constitution III: the app's own text never claims a complaint was sent.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const strings = JSON.parse(readFileSync(new URL('./strings.json', import.meta.url), 'utf8')) as Record<
  'en' | 'si' | 'ta',
  Record<string, string>
>;

const NEW_KEYS = ['chk_fail_title', 'chk_fail_sub', 'chk_retry', 'chk_wait_title', 'paste_limit', 'demo_not_sent', 'rep_demo'];

test('every key exists and is non-empty in English, Sinhala and Tamil', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    for (const key of Object.keys(strings.en)) {
      assert.ok(strings[lang][key]?.trim(), `${lang}.${key} is missing or empty`);
    }
    for (const key of Object.keys(strings[lang])) {
      assert.ok(key in strings.en, `${lang}.${key} has no English original`);
    }
  }
});

test('the spec 002 strings exist in all three languages', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    for (const key of NEW_KEYS) assert.ok(strings[lang][key]?.trim(), `${lang}.${key}`);
  }
});

// Spec 007: filing is built (complaints go to the team-hosted Authority Desk), so "sent" may be
// said, but only on the screen shown after the server returned a reference (Report.tsx).
const COMPLAINT_KEYS = [
  'fu_title', 'fu_yes', 'fu_no', 'fu_bank', 'rt_title', 'report_anyway', 'pick_title',
  'c_title', 'c_sub', 'c_mic', 'c_check', 'c_yes', 'c_change', 'c_skip', 'c_all', 'c_continue',
  'c_fail', 'det_district', 'det_consent', 'rv_en', 'rv_changed', 'rv_to', 'sent_title', 'sent_sub',
];

test('the spec 007 complaint strings exist in all three languages and never say safe', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    for (const key of COMPLAINT_KEYS) assert.ok(strings[lang][key]?.trim(), `${lang}.${key}`);
  }
  for (const key of COMPLAINT_KEYS) assert.doesNotMatch(strings.en[key] ?? '', /safe/i, `en.${key}`);
  assert.match(strings.en.det_consent, /NIC/);
});

test('the app never calls a message safe', () => {
  for (const lang of ['en'] as const) {
    for (const [key, value] of Object.entries(strings[lang])) {
      assert.doesNotMatch(value, /\b(is|looks|it's|100%) safe\b/i, `${lang}.${key}`);
    }
  }
});

// Spec 005: skipping messages from saved contacts.
const CONTACT_KEYS = [
  'contacts_title',
  'contacts_body',
  'contacts_point1',
  'contacts_point2',
  'contacts_point3',
  'contacts_limit',
  'contacts_btn',
  'contacts_off_title',
  'contacts_off_body',
  'contacts_off_btn',
  'contacts_on_row',
  'contacts_dev_skips',
];

test('the spec 005 strings exist in all three languages', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    for (const key of CONTACT_KEYS) assert.ok(strings[lang][key]?.trim(), `${lang}.${key}`);
  }
});

test('a skipped message is never called safe or checked (spec 005 FR-011)', () => {
  for (const key of CONTACT_KEYS) {
    const value = strings.en[key] ?? '';
    assert.doesNotMatch(value, /\bsafe\b/i, `en.${key}`);
    // "checked" may only appear as "not checked".
    assert.doesNotMatch(value.replace(/\bnot checked\b/gi, ''), /\bchecked\b/i, `en.${key}`);
  }
});

test('the setup text states the known limit and the paste advice (spec 005 FR-012)', () => {
  assert.match(strings.en.contacts_limit, /saved contact/i);
  assert.match(strings.en.contacts_limit, /paste/i);
  assert.match(strings.en.contacts_off_body, /paste/i);
});

// Spec 006: the phone's early alert, posted before the server's verdict.
test('the early scam alert exists in all three languages, names the app and never says safe', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    assert.ok(strings[lang].auto_flag_title?.trim(), `${lang}.auto_flag_title`);
    assert.ok(strings[lang].auto_flag_body?.includes('{app}'), `${lang}.auto_flag_body`);
  }
  assert.doesNotMatch(`${strings.en.auto_flag_title} ${strings.en.auto_flag_body}`, /safe/i);
});
