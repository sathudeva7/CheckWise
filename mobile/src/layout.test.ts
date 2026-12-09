import assert from 'node:assert/strict';
import { test } from 'node:test';

import { keyboardPadding, revealScroll, topInset } from './layout.ts';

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

test('a box under the keyboard is scrolled up to just above it, with room below', () => {
  assert.equal(revealScroll(0, 500, 620, 40), 160);
  assert.equal(revealScroll(100, 500, 520, 40), 160);
});

test('a box that already shows is not scrolled', () => {
  assert.equal(revealScroll(0, 500, 400, 40), null);
  assert.equal(revealScroll(0, 500, 460, 40), null);
});
