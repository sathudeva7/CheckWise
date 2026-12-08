import assert from 'node:assert/strict';
import { test } from 'node:test';

import { keyboardPadding, topInset } from './layout.ts';

test('a status bar height measured as 0 falls back to the system value', () => {
  assert.equal(topInset(0, 52), 52);
  assert.equal(topInset(undefined, 52), 52);
});

test('the larger status bar height wins', () => {
  assert.equal(topInset(52, 24), 52);
});

test('with no status bar height at all, a usual one is used', () => {
  assert.equal(topInset(0, 0), 24);
  assert.equal(topInset(undefined, undefined), 24);
});

test('a screen the keyboard covers is padded by the keyboard height', () => {
  assert.equal(keyboardPadding(300, 800, 800), 300);
});

test('a screen Android already shrank is not padded twice', () => {
  assert.equal(keyboardPadding(300, 800, 500), 0);
  assert.equal(keyboardPadding(300, 800, 700), 200);
});

test('no keyboard, no padding', () => {
  assert.equal(keyboardPadding(0, 800, 800), 0);
});
