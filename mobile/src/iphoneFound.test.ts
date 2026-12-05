/// <reference types="node" />
// Spec 003 User Story 2: the scams the iPhone action found, as Home and an alert tap read them.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { IOS_MESSAGES_SOURCE, MAX_FOUND, MAX_FOUND_AGE_MS, parseFound, verdictIdOf } from './iphoneFound.ts';

const NOW = Date.parse('2026-12-05T12:00:00Z');
const at = (minutesAgo: number) => new Date(NOW - minutesAgo * 60_000).toISOString();

const reply = (risk = 'High') => ({
  check_id: 7,
  risk,
  source: 'gemini',
  uncertain: false,
  off_topic: false,
  scam_type: 'bank_phishing',
  bank_first: true,
  user_acted: false,
  redacted_text: 'Your OTP is [OTP REDACTED]',
  lang: 'en',
  indicators: [],
  wording: {
    basic_label: null,
    headline: 'This is a scam',
    type_label: null,
    bank_step: null,
    flags_heading: null,
    flags: [],
    report_heading: null,
    contacts: [],
    advice: null,
    offer_report: true,
    universal_rule: 'Remember: no bank will ask for your OTP.',
    notice: null,
  },
});

test('valid entries become found scams, newest first', () => {
  const raw = JSON.stringify([
    { id: 'a', received_at: at(30), reply: reply('Medium') },
    { id: 'b', received_at: at(5), reply: reply('High') },
  ]);
  const found = parseFound(raw, NOW);
  assert.deepEqual(
    found.map((f) => [f.id, f.check.risk, f.app, f.sender]),
    [
      ['b', 'High', IOS_MESSAGES_SOURCE, null],
      ['a', 'Medium', IOS_MESSAGES_SOURCE, null],
    ]
  );
});

test('nothing, broken JSON or a bad reply gives no rows and never a risk', () => {
  assert.deepEqual(parseFound(null, NOW), []);
  assert.deepEqual(parseFound('{not json', NOW), []);
  assert.deepEqual(parseFound('{"id":"a"}', NOW), []);
  const bad = JSON.stringify([{ id: 'x', received_at: at(1), reply: { ...reply(), risk: 'Safe' } }]);
  assert.deepEqual(parseFound(bad, NOW), []);
});

test('older than 7 days or beyond 20 are dropped', () => {
  const old = JSON.stringify([{ id: 'old', received_at: new Date(NOW - MAX_FOUND_AGE_MS - 1).toISOString(), reply: reply() }]);
  assert.deepEqual(parseFound(old, NOW), []);
  const many = Array.from({ length: MAX_FOUND + 5 }, (_, i) => ({ id: `m${i}`, received_at: at(i), reply: reply() }));
  assert.equal(parseFound(JSON.stringify(many), NOW).length, MAX_FOUND);
});

test('an alert tap carries the verdict id directly or under body', () => {
  assert.equal(verdictIdOf({ verdict: 'abc' }), 'abc');
  assert.equal(verdictIdOf({ body: { verdict: 'abc' } }), 'abc');
  assert.equal(verdictIdOf({}), null);
  assert.equal(verdictIdOf(null), null);
});
