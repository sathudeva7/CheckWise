/// <reference types="node" />
// Spec 006 T021: the phone scores every exported sample exactly as Python did, fast enough for the
// background check, and falls back (null) when the model is broken.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import exported from './classifier.ts';
import { fnv1a32, levelWith, normalise, scoreMessage, scoreWith } from './model.ts';

type Sample = { text: string; probability: number };
const samples = (exported as unknown as { samples: Sample[] }).samples;

test('FNV-1a matches the Python constants', () => {
  assert.equal(fnv1a32(''), 0x811c9dc5);
  assert.equal(fnv1a32('a'), 0xe40c292c);
  assert.equal(fnv1a32('foobar'), 0xbf9cf968);
});

test('normalise matches features.py', () => {
  assert.equal(normalise('Pay Rs\t5,000'), ' pay rs 0,000 ');
  assert.equal(normalise('෨෩'), ' ෨෩ ');
});

test('there are samples to compare', () => {
  assert.ok(samples.length >= 20);
});

for (const s of samples) {
  test(`same probability as Python: ${s.text.slice(0, 40)}`, () => {
    const p = scoreMessage(s.text);
    assert.ok(p !== null);
    assert.ok(Math.abs(p - s.probability) < 1e-6, `${p} vs ${s.probability}`);
  });
}

test('a broken or missing model gives null, so the patterns carry on alone', () => {
  assert.equal(scoreWith(null, 'x'), null);
  assert.equal(scoreWith({ bias: 0 }, 'x'), null);
  assert.equal(scoreWith({ ...(exported as object), mode: 'guess' }, 'x'), null);
});

test('two thresholds: a strong score is a scam alert, a weaker one is only worth checking', () => {
  const text = samples[0].text;
  const p = samples[0].probability;
  const model = (threshold: number, alert_threshold: number) => ({ ...(exported as object), threshold, alert_threshold });
  assert.equal(levelWith(model(p - 0.1, p), text), 'scam');
  assert.equal(levelWith(model(p - 0.1, p + 0.05), text), 'check');
  assert.equal(levelWith(model(p + 0.01, p + 0.05), text), 'none');
  assert.equal(levelWith(null, text), 'none');
});

test('the exported model has an alert threshold at or above the send threshold', () => {
  const m = exported as unknown as { threshold: number; alert_threshold: number };
  assert.equal(typeof m.alert_threshold, 'number');
  assert.ok(m.alert_threshold >= m.threshold);
});

test('a model without a valid alert threshold counts as broken', () => {
  const { alert_threshold: _drop, ...old } = exported as unknown as Record<string, unknown>;
  assert.equal(scoreWith(old, 'x'), null);
  assert.equal(scoreWith({ ...old, alert_threshold: 0 }, 'x'), null); // below the send threshold
});

test('a 4,000-character message scores in under 50 ms', () => {
  const long = 'Your BOC account is suspended. Verify now at http://boc-verify-lk.top '.repeat(60).slice(0, 4000);
  scoreMessage(long); // warm up
  const start = performance.now();
  scoreMessage(long);
  assert.ok(performance.now() - start < 50, `${performance.now() - start} ms`);
});
