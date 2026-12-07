/// <reference types="node" />
// Spec 003 research R13: the iPhone action runs the filter bundle built by
// scripts/build-ios-filter.mjs. Run that bundle in a bare JavaScript context (no Node, no React
// Native) and check it decides exactly as the TypeScript the Android app runs.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';

import { buildFilterBundle } from '../../scripts/build-ios-filter.mjs';
import classifier from './classifier.ts';
import { decide } from './decide.ts';
import { classifierLevel } from './model.ts';
import patterns from './patterns.ts';

type Filter = { check(text: string): string; modelVersion: string | null };

function loadBundle(): Filter {
  const context = vm.createContext({});
  vm.runInContext(buildFilterBundle(), context);
  return (context as { SurakshaFilter: Filter }).SurakshaFilter;
}

const filter = loadBundle();
const texts = [
  ...(patterns as unknown as { samples: { text: string }[] }).samples.map((s) => s.text),
  ...(classifier as unknown as { samples: { text: string }[] }).samples.map((s) => s.text),
];

test('the bundle runs without Node or React Native', () => {
  assert.equal(typeof filter.check, 'function');
  assert.equal(filter.modelVersion, (classifier as { version: string }).version);
});

test('the bundle decides every sample exactly as the app does', () => {
  assert.ok(texts.length >= 40);
  for (const text of texts) {
    assert.deepEqual(JSON.parse(filter.check(text)), decide(text, classifierLevel(text)), text.slice(0, 60));
  }
});

test('an ordinary message is kept back', () => {
  assert.deepEqual(JSON.parse(filter.check('See you at 7')), { send: false });
});

test('a flagged message is sent masked, never in the clear', () => {
  const text = 'BOC Alert: your account is suspended. Your OTP is 482913. Verify now at http://bank-verify.xyz/login';
  const d = JSON.parse(filter.check(text)) as { send: boolean; masked?: string };
  assert.equal(d.send, true);
  assert.ok(d.masked && !d.masked.includes('482913'), d.masked);
});
