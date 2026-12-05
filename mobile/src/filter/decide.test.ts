/// <reference types="node" />
// Spec 003 FR-009, FR-010, FR-014 and spec 006 R3: what the phone does before any network call.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { decide, MAX_HITS, MODEL_CHECK_HIT, MODEL_HIT } from './decide.ts';

test('nothing found: keep back, nothing to send', () => {
  assert.deepEqual(decide('See you at 7', 'none'), { send: false });
});

test('a strong classifier flag alone: send, warn now, model hit first', () => {
  const d = decide('See you at 7', 'scam');
  assert.ok(d.send);
  assert.deepEqual(d.hits, [MODEL_HIT]);
  assert.equal(d.warnNow, true);
});

test('a weak classifier flag alone: send quietly', () => {
  const d = decide('See you at 7', 'check');
  assert.ok(d.send);
  assert.deepEqual(d.hits, [MODEL_CHECK_HIT]);
  assert.equal(d.warnNow, false);
});

test('only an indicator (a link): send quietly', () => {
  const d = decide('Photos are at https://example.com/album', 'none');
  assert.ok(d.send);
  assert.ok(d.hits.every((h) => !h.startsWith('rule.')));
  assert.equal(d.warnNow, false);
});

test('codes are masked in what is sent', () => {
  const d = decide('Your OTP is 482913. Verify now at http://bank-verify.xyz/login', 'none');
  assert.ok(d.send);
  assert.ok(!d.masked.includes('482913'), d.masked);
});

test('never more than the contract allows', () => {
  const d = decide('x', 'scam');
  assert.ok(d.send && d.hits.length <= MAX_HITS);
});
