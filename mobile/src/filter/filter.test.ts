/// <reference types="node" />
// Spec 003 FR-002, FR-005: the phone's filter and masking give Python's answers on every sample
// exported by backend/scripts/export_mobile_patterns.py.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { filterHits, needsCheck } from './index.ts';
import patterns from './patterns.ts';
import { mask } from './redact.ts';

type Sample = { text: string; needs_check: boolean; hits: string[]; masked: string };
const exported = patterns as unknown as { samples: Sample[] };

test('there are samples to compare', () => {
  assert.ok(exported.samples.length >= 20);
  assert.ok(exported.samples.some((s) => s.needs_check));
  assert.ok(exported.samples.some((s) => !s.needs_check));
});

for (const s of exported.samples) {
  test(`same decision as Python: ${s.text.slice(0, 50)}`, () => {
    assert.equal(needsCheck(s.text), s.needs_check);
    assert.deepEqual(filterHits(s.text), s.hits);
  });
  test(`same masking as Python: ${s.text.slice(0, 50)}`, () => {
    assert.equal(mask(s.text), s.masked);
  });
}

test('an ordinary message has no hits', () => {
  assert.deepEqual(filterHits('See you at 7'), []);
});
