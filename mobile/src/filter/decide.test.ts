/// <reference types="node" />
// Spec 003 FR-009, FR-010, FR-014 and spec 006 R3: what the phone does before any network call.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { decide, MAX_HITS, MODEL_CHECK_HIT, MODEL_HIT } from './decide.ts';
import { MODEL_MODE } from './model.ts';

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

test('assist mode, only an indicator (a link): send quietly', () => {
  const d = decide('Photos are at https://example.com/album', 'none', 'assist');
  assert.ok(d.send);
  assert.ok(d.hits.every((h) => !h.startsWith('rule.')));
  assert.equal(d.warnNow, false);
});

test('decide mode, only an indicator (a link, an amount): keep back', () => {
  assert.deepEqual(decide('Photos are at https://example.com/album', 'none', 'decide'), { send: false });
  assert.deepEqual(decide('Activate the Rs.159 data plan today', 'none', 'decide'), { send: false });
});

test('decide mode, a classifier flag: send, with the indicators as hits', () => {
  const d = decide('Photos are at https://example.com/album', 'check', 'decide');
  assert.ok(d.send);
  assert.equal(d.hits[0], MODEL_CHECK_HIT);
  assert.ok(d.hits.length > 1, d.hits.join(' '));
  assert.equal(d.warnNow, false);
});

test('decide mode, a full scam rule without a classifier flag: send and warn at once', () => {
  const d = decide('Please share your OTP with our officer to keep the account', 'none', 'decide');
  assert.ok(d.send);
  assert.ok(d.hits.includes('rule.credential_request'));
  assert.equal(d.warnNow, true);
});

test('the shipped model sets the mode when none is given', () => {
  const link = 'Photos are at https://example.com/album';
  assert.deepEqual(decide(link, 'none'), decide(link, 'none', MODEL_MODE));
});

test('assist mode, a bank message that says "do not share your OTP": send quietly, no instant warning', () => {
  const d = decide(
    'LKR 7,500.00 debited to Ac No:12345XXXXX67 on 07/12/26 Reason:MB BillPmt Bal:LKR 18,005.98 ' +
      'Protect from scams DO NOT SHARE ACCOUNT DETAILS /OTP',
    'none',
    'assist',
  );
  assert.ok(d.send);
  assert.ok(!d.hits.includes('rule.credential_request'), d.hits.join(' '));
  assert.equal(d.warnNow, false);
});

test('a real request for the OTP still warns at once', () => {
  const d = decide('Please share your OTP with our officer to keep the account', 'none');
  assert.ok(d.send);
  assert.ok(d.hits.includes('rule.credential_request'));
  assert.equal(d.warnNow, true);
});

test('codes are masked in what is sent', () => {
  const d = decide('Your OTP is 482913. Verify now at http://bank-verify.xyz/login', 'check');
  assert.ok(d.send);
  assert.ok(!d.masked.includes('482913'), d.masked);
});

test('never more than the contract allows', () => {
  const d = decide('x', 'scam');
  assert.ok(d.send && d.hits.length <= MAX_HITS);
});
