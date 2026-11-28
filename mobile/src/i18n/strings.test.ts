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

test('no report status says a complaint was sent or received while filing is not built', () => {
  for (const lang of ['en', 'si', 'ta'] as const) {
    assert.equal(strings[lang].rep_sent, undefined, `${lang}.rep_sent must not exist yet`);
    assert.equal(strings[lang].rep_recv, undefined, `${lang}.rep_recv must not exist yet`);
  }
  assert.match(strings.en.rep_demo, /not sent/i);
  assert.match(strings.en.demo_not_sent, /nothing is sent/i);
});

test('the app never calls a message safe', () => {
  for (const lang of ['en'] as const) {
    for (const [key, value] of Object.entries(strings[lang])) {
      assert.doesNotMatch(value, /\b(is|looks|it's|100%) safe\b/i, `${lang}.${key}`);
    }
  }
});
