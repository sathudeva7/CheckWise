/// <reference types="node" />
// Spec 002: what the app shows for a server verdict, and for a failed check.
// Run with `pnpm test` (Node's built-in test runner; no React Native needed).
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import { type CheckResponse, checkOutcome, toVerdictView } from './verdictView.ts';

const BASIC = 'Basic check (AI unavailable)';

function response(over: Partial<CheckResponse> = {}, wording: Partial<CheckResponse['wording']> = {}): CheckResponse {
  return {
    check_id: 1,
    risk: 'High',
    source: 'gemini',
    uncertain: false,
    off_topic: false,
    scam_type: 'OTP',
    bank_first: false,
    user_acted: false,
    redacted_text: 'Send me the 6-digit code',
    lang: 'en',
    indicators: [],
    ...over,
    wording: {
      basic_label: null,
      headline: 'This is very likely a scam.',
      type_label: 'Account takeover (OTP)',
      bank_step: null,
      flags_heading: 'Warning signs I found:',
      flags: [{ text: 'Asks for your code', evidence: '6-digit code' }],
      report_heading: null,
      contacts: [],
      advice: null,
      offer_report: true,
      universal_rule: 'Remember: no bank will ever ask for your OTP.',
      notice: null,
      ...wording,
    },
  };
}

describe('toVerdictView (FR-017, FR-020)', () => {
  test('the basic-check label shows exactly when the server used rules only', () => {
    assert.equal(toVerdictView(response(), BASIC).basicLabel, null);
    const basic = toVerdictView(response({ source: 'rules_only' }, { basic_label: '⚠️ Basic check' }), BASIC);
    assert.equal(basic.basicLabel, '⚠️ Basic check');
  });

  test('a rules-only verdict is labelled even if the server sent no label text', () => {
    assert.equal(toVerdictView(response({ source: 'rules_only' }), BASIC).basicLabel, BASIC);
  });

  test('the risk shown is the server’s, never raised to Critical by the app', () => {
    for (const risk of ['Low', 'Medium', 'High', 'Critical'] as const) {
      assert.equal(toVerdictView(response({ risk }), BASIC).risk, risk);
    }
    const high = toVerdictView(response({ risk: 'High', user_acted: true }), BASIC);
    assert.equal(high.risk, 'High');
  });

  test('colours follow the risk; Critical uses the High colours', () => {
    assert.equal(toVerdictView(response({ risk: 'Critical' }), BASIC).tone, 'high');
    assert.equal(toVerdictView(response({ risk: 'Medium' }), BASIC).tone, 'medium');
    assert.equal(toVerdictView(response({ risk: 'Low' }), BASIC).tone, 'low');
  });

  test('at most three warning signs, each with its quote', () => {
    const flags = [1, 2, 3, 4, 5].map((i) => ({ text: `flag ${i}`, evidence: `quote ${i}` }));
    const view = toVerdictView(response({}, { flags }), BASIC);
    assert.equal(view.flags.length, 3);
    for (const f of view.flags) assert.ok(f.evidence.length > 0);
  });

  test('an off-topic answer shows only the notice and the universal rule', () => {
    const view = toVerdictView(
      response({ off_topic: true, risk: 'Low' }, { notice: 'I can only check messages.', headline: null }),
      BASIC
    );
    assert.equal(view.notice, 'I can only check messages.');
    assert.equal(view.headline, null);
    assert.deepEqual(view.flags, []);
    assert.equal(view.showActed, false);
    assert.equal(view.offerReport, false);
    assert.ok(view.universalRule);
  });

  test('"I clicked / shared / paid" is offered for Medium and above, not for Low', () => {
    assert.equal(toVerdictView(response({ risk: 'High' }), BASIC).showActed, true);
    assert.equal(toVerdictView(response({ risk: 'Medium' }), BASIC).showActed, true);
    assert.equal(toVerdictView(response({ risk: 'Low' }), BASIC).showActed, false);
  });

  test('the message shown is the server’s redacted text', () => {
    assert.equal(toVerdictView(response(), BASIC).message, 'Send me the 6-digit code');
  });
});

describe('checkOutcome (FR-004, FR-018)', () => {
  test('a valid 200 is a verdict', () => {
    const out = checkOutcome({ status: 200, body: response() });
    assert.equal(out.kind, 'ok');
  });

  test('network errors and timeouts cannot show a risk', () => {
    assert.deepEqual(checkOutcome({ error: new TypeError('Network request failed') }), { kind: 'could_not_check' });
    assert.deepEqual(checkOutcome({ error: new DOMException('aborted', 'AbortError') }), { kind: 'could_not_check' });
  });

  test('any other status cannot show a risk', () => {
    for (const status of [400, 403, 404, 422, 500, 502, 503]) {
      assert.deepEqual(checkOutcome({ status, body: response() }), { kind: 'could_not_check' }, `status ${status}`);
    }
  });

  test('a malformed 200 cannot show a risk', () => {
    assert.deepEqual(checkOutcome({ status: 200, body: { risk: 'High' } }), { kind: 'could_not_check' });
    assert.deepEqual(checkOutcome({ status: 200, body: response({ risk: 'Safe' as never }) }), {
      kind: 'could_not_check',
    });
    assert.deepEqual(checkOutcome({ status: 200, body: null }), { kind: 'could_not_check' });
  });

  test('429 asks the user to wait, with the server’s notice', () => {
    assert.deepEqual(checkOutcome({ status: 429, body: { notice: 'Please wait a minute.' } }), {
      kind: 'wait',
      notice: 'Please wait a minute.',
    });
    assert.deepEqual(checkOutcome({ status: 429, body: {} }), { kind: 'could_not_check' });
  });

  test('401 means register again', () => {
    assert.deepEqual(checkOutcome({ status: 401, body: { detail: 'unknown device' } }), { kind: 'register_again' });
  });
});
