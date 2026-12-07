/// <reference types="node" />
// Spec 007: the complaint flow's rules on the phone.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  actedAny,
  bankFirst,
  canContinue,
  dayFromIso,
  earliestLossDay,
  isoDay,
  type ComplaintField,
  type ComplaintView,
  identityProblems,
  isSubmitted,
  knownFields,
  maskAnswer,
  maskValues,
  nextStep,
  savedInput,
} from './complaint.ts';

const fields: ComplaintField[] = [
  { key: 'scam_type', label: 'Scam type', kind: 'prefill', required: false, value: 'Bank', display: 'Bank', state: 'confirmed', by: 'prefill' },
  { key: 'what_happened', label: 'What happened', kind: 'text', required: true, value: null, display: null, state: 'empty', by: null },
  { key: 'card_last4', label: 'Last 4', kind: 'last4', required: true, value: null, display: null, state: 'empty', by: null },
  { key: 'amount_lost', label: 'Amount', kind: 'amount', required: true, value: 25000, display: 'LKR 25,000', state: 'pending', by: 'helper' },
];

function view(over: Partial<ComplaintView> = {}): ComplaintView {
  return {
    complaint_id: 1,
    status: 'collecting',
    mode: 'helper',
    mode_label: null,
    risk: 'Critical',
    bank_first: true,
    departments: [{ code: 'BANK', name: 'Banking Fraud Desk', lead: true }],
    fields,
    question: { field: 'what_happened', text: 'Tell us what happened' },
    questions_asked: 0,
    ready_for_review: false,
    notice: null,
    ...over,
  };
}

test('a free-text answer is masked before it leaves the phone', () => {
  const body = maskAnswer({ text: 'they asked my OTP 482913 and card 4111 1111 1111 1111' }, fields);
  assert.ok('text' in body);
  assert.ok(!body.text.includes('482913'));
  assert.ok(!body.text.includes('4111 1111 1111 1111'));
  assert.ok(body.text.includes('[CARD ••••1111]'));
});

test('a NIC typed into an answer is masked too', () => {
  const body = maskAnswer({ text: 'my NIC 199175012345 was used' }, fields);
  assert.ok('text' in body && body.text.includes('[NIC ••••2345]'));
});

test('changing a text field is masked; other kinds are sent as typed', () => {
  const t = maskAnswer({ change: { field: 'what_happened', value: 'OTP 482913 given' } }, fields);
  assert.ok('change' in t && !String(t.change.value).includes('482913'));
  const n = maskAnswer({ change: { field: 'card_last4', value: '1234' } }, fields);
  assert.deepEqual(n, { change: { field: 'card_last4', value: '1234' } });
});

test('whole-form values: only text fields are masked', () => {
  const out = maskValues({ what_happened: 'PIN 7364 shared', card_last4: '1234' }, fields);
  assert.ok(!String(out.what_happened).includes('7364'));
  assert.equal(out.card_last4, '1234');
});

test('pending proposals come before the next question', () => {
  assert.equal(nextStep(view()), 'confirm');
  assert.equal(canContinue(view()), false);
  const none = fields.map((f) => (f.state === 'pending' ? { ...f, state: 'confirmed' as const } : f));
  assert.equal(nextStep(view({ fields: none })), 'question');
  assert.equal(nextStep(view({ fields: none, question: null })), 'review');
  assert.equal(nextStep(view({ fields: none, mode: 'form' })), 'review');
});

// Phase 2 test run (TC-107): "Continue" skipped every question that was still hidden.
test('"Continue" waits until every question is answered or skipped', () => {
  const none = fields.map((f) => (f.state === 'pending' ? { ...f, state: 'confirmed' as const } : f));
  assert.equal(canContinue(view({ fields: none })), false, 'questions are still open');
  assert.equal(canContinue(view({ fields: none, question: null, ready_for_review: true })), true);
  assert.equal(canContinue(view({ ready_for_review: true })), false, 'a proposal still waits');
  assert.equal(canContinue(view({ fields: none, mode: 'form' })), true, 'the basic form has no questions');
});

// TC-106: a confirmed answer was shown nowhere on the complaint screen.
test('confirmed answers are listed with what was already filled in', () => {
  const answered = fields.map((f) =>
    f.key === 'what_happened' ? { ...f, value: 'they took it', display: 'they took it', state: 'confirmed' as const, by: 'user' as const } : f
  );
  assert.deepEqual(knownFields(view({ fields: answered })).map((f) => f.key), ['scam_type', 'what_happened']);
  assert.deepEqual(knownFields(view()).map((f) => f.key), ['scam_type'], 'a proposal is not known yet');
});

// TC-108: the whole form showed saved values as empty boxes and unselected choices.
test('the whole form shows the values already saved', () => {
  const saved = (over: Partial<ComplaintField>) => savedInput({ ...fields[3], state: 'confirmed', ...over });
  assert.equal(saved({ value: 25000 }), '25000');
  assert.equal(saved({ kind: 'choice', value: 'bank_transfer' }), 'bank_transfer');
  assert.equal(savedInput(fields[3]), '', 'a proposal is not saved yet');
  assert.equal(savedInput(fields[1]), '');
});

// TC-108: the date of the loss is picked from a calendar, in the form the server reads.
test('a picked day is sent as YYYY-MM-DD, and a saved one opens the calendar on that day', () => {
  assert.equal(isoDay(new Date(2026, 11, 6, 23, 30)), '2026-12-06');
  assert.equal(isoDay(new Date(2026, 0, 5)), '2026-01-05');
  assert.equal(isoDay(dayFromIso('2026-12-06') as Date), '2026-12-06');
  assert.equal(dayFromIso(''), null);
  assert.equal(dayFromIso('06/12/2026'), null);
  assert.equal(dayFromIso('2026-02-31'), null, 'not a real day');
  // The server refuses a day more than 730 days back (complaints/fields.py).
  assert.equal(isoDay(earliestLossDay(new Date(2026, 11, 7))), '2024-12-07');
});

test('acted answers and bank-first', () => {
  assert.equal(actedAny({ opened_link: true }), true);
  assert.equal(actedAny({ used_bank_card: true }), false, 'paying by card alone is not "acted"');
  assert.equal(bankFirst({ used_bank_card: true }), true);
  assert.equal(bankFirst({ opened_link: true }), false);
});

test('identity checks match the server', () => {
  const ok = { name: 'Nimal Perera', nic: '199175012345', phone: '077 123 4567', district: 'Gampaha', consent: true };
  assert.deepEqual(identityProblems(ok), []);
  assert.deepEqual(identityProblems({ ...ok, nic: '912345678v' }), []);
  assert.deepEqual(identityProblems({ ...ok, phone: '+94112345678' }), []);
  assert.deepEqual(identityProblems({ ...ok, nic: '12345', phone: '0771234', district: 'Atlantis', consent: false }), [
    'nic',
    'phone',
    'district',
    'consent',
  ]);
});

test('a submitted reference must look like an SP reference', () => {
  assert.equal(isSubmitted({ ref_no: 'SP-2026-000142', status: 'received', status_text: 'Received' }), true);
  assert.equal(isSubmitted({ ref_no: 'SP-123' }), false);
  assert.equal(isSubmitted(null), false);
});
