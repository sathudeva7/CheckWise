/// <reference types="node" />
// The steps shown after the user says they acted: the app looks a plan up, nothing more.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { buttonFor, openLabel, planFor, type Plan, type Playbook } from './playbook.ts';

const step = (key: string, action: 'call_bank' | 'report' | null = null) => ({ key, title: key, body: `${key} body`, action });

const plan = (when: string[], steps: string[], urgent = true): Plan => ({
  when,
  urgent,
  title: urgent ? 'Act now' : 'A few steps to take',
  sub: 'Do these in order.',
  steps: steps.map((k) => step(k, k.startsWith('bank') ? 'call_bank' : k === 'report' ? 'report' : null)),
});

// A bank-link scam: the three answers the server asks about, and every combination of them.
const BOOK: Playbook = {
  open: 'See what to do now',
  plans: [
    plan(['sent_money'], ['bank_stop', 'keep', 'report']),
    plan(['shared_code'], ['bank_block', 'password', 'report']),
    plan(['opened_link'], ['close_page', 'leave_link'], false),
    plan(['sent_money', 'shared_code'], ['bank_stop', 'keep', 'password', 'report']),
    plan(['sent_money', 'opened_link'], ['bank_stop', 'keep', 'report']),
    plan(['shared_code', 'opened_link'], ['bank_block', 'password', 'report']),
    plan(['sent_money', 'shared_code', 'opened_link'], ['bank_stop', 'keep', 'password', 'report']),
  ],
};

const keys = (p: Plan | null) => p?.steps.map((s) => s.key) ?? null;

test('the steps differ by what the user said they did', () => {
  assert.deepEqual(keys(planFor(BOOK, { opened_link: true }, null)), ['close_page', 'leave_link']);
  assert.deepEqual(keys(planFor(BOOK, { shared_code: true }, null)), ['bank_block', 'password', 'report']);
  assert.deepEqual(keys(planFor(BOOK, { sent_money: true }, null)), ['bank_stop', 'keep', 'report']);
  assert.equal(planFor(BOOK, { opened_link: true }, null)?.urgent, false);
});

test('several yes answers get the plan for exactly those answers', () => {
  const p = planFor(BOOK, { sent_money: true, shared_code: true, opened_link: false }, null);
  assert.deepEqual(p?.when, ['sent_money', 'shared_code']);
  assert.equal(p?.steps[0].action, 'call_bank');
});

test('a "no" answer and an answer the plans do not cover are not counted', () => {
  assert.equal(planFor(BOOK, { opened_link: false, shared_code: false }, null), null);
  assert.deepEqual(planFor(BOOK, { used_bank_card: true, shared_code: true }, null)?.when, ['shared_code']);
  assert.equal(planFor(BOOK, { used_bank_card: true }, null), null);
});

test('an emergency button counts as its answer', () => {
  assert.deepEqual(planFor(BOOK, {}, 'clicked')?.when, ['opened_link']);
  assert.deepEqual(planFor(BOOK, {}, 'shared')?.when, ['shared_code']);
  assert.deepEqual(planFor(BOOK, {}, 'paid')?.when, ['sent_money']);
  assert.deepEqual(planFor(BOOK, { shared_code: true }, 'paid')?.when, ['sent_money', 'shared_code']);
});

test('a button the scam type has no plan for falls back to the general screen', () => {
  const whatsapp: Playbook = { open: 'See', plans: [plan(['shared_code'], ['bank_block', 'whatsapp', 'report'])] };
  assert.equal(planFor(whatsapp, {}, 'clicked'), null);
  assert.deepEqual(planFor(whatsapp, {}, 'shared')?.when, ['shared_code']);
});

test('no playbook, or one the app cannot read, gives no plan', () => {
  for (const bad of [undefined, null, 'x', {}, { plans: 'x' }, { open: 'See', plans: [] }]) {
    assert.equal(planFor(bad, { shared_code: true }, 'shared'), null);
  }
  const broken = { open: 'See', plans: [{ when: ['shared_code'], urgent: true, title: 'T', sub: 'S', steps: [{ key: 'a' }] }] };
  assert.equal(planFor(broken, { shared_code: true }, null), null);
  const empty = { open: 'See', plans: [{ when: ['shared_code'], urgent: true, title: 'T', sub: 'S', steps: [] }] };
  assert.equal(planFor(empty, { shared_code: true }, null), null);
  const odd = { open: 'See', plans: [plan(['shared_code'], ['x']), { ...plan(['sent_money'], ['y']), steps: [{ ...step('y'), action: 'wire_money' }] }] };
  assert.equal(planFor(odd, { sent_money: true }, null), null);
});

test('the app never joins plans: a combination the server did not send has no plan', () => {
  const partial: Playbook = { open: 'See', plans: [plan(['sent_money'], ['bank_stop']), plan(['shared_code'], ['bank_block'])] };
  assert.equal(planFor(partial, { sent_money: true, shared_code: true }, null), null);
});

test('the open label comes from the server', () => {
  assert.equal(openLabel(BOOK), 'See what to do now');
  for (const bad of [undefined, null, {}, { open: '' }, { open: 3 }]) assert.equal(openLabel(bad), null);
});

test('the emergency button stands only for an answer the user gave', () => {
  assert.equal(buttonFor({ sent_money: true, shared_code: true }), 'paid');
  assert.equal(buttonFor({ shared_code: true }), 'shared');
  assert.equal(buttonFor({ opened_link: true }), 'clicked');
  // Paying by card, or installing an app, is not "I shared a code".
  assert.equal(buttonFor({ used_bank_card: true, shared_code: false }), null);
  assert.equal(buttonFor({ installed_app: true }), null);
  assert.equal(buttonFor({}), null);
});
