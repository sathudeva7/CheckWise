/// <reference types="node" />
// Spec 007: the complaint flow's rules on the phone.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  actedAny,
  bankFirst,
  canContinue,
  type ComplaintField,
  type ComplaintView,
  identityProblems,
  isSubmitted,
  maskAnswer,
  maskValues,
  nextStep,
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
