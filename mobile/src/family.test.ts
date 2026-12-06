/// <reference types="node" />
// Family alert: the checks before the server call, and what a failed save means.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { familyProblem, isFamilyView, saveFailure } from './family.ts';

test('a name in any script and a normal address pass', () => {
  for (const name of ['Appa', 'අම්මා', 'அப்பா', "Mary-Ann O'Neil"]) {
    assert.equal(familyProblem(name, 'son.perera@example.com'), null, name);
  }
});

test('a name with digits, a link or symbols is a name problem', () => {
  for (const name of ['', '  ', '-', 'Call 0771234567', 'evil.com', 'http://evil.example', 'x'.repeat(41)]) {
    assert.equal(familyProblem(name, 'son@example.com'), 'name', name);
  }
});

test('a bad or second address is an email problem', () => {
  for (const email of ['', 'son', 'son@example', 'son perera@example.com', 'a@example.com,b@example.com', 'a..b@example.com']) {
    assert.equal(familyProblem('Appa', email), 'email', email);
  }
});

test('the server view is accepted only in its exact shape', () => {
  assert.ok(isFamilyView({ available: true, contact: null }));
  assert.ok(isFamilyView({ available: true, contact: { name: 'Appa', email: 'a@example.com', last_alert_at: null } }));
  assert.ok(!isFamilyView({ contact: null }));
  assert.ok(!isFamilyView({ available: true, contact: { name: 'Appa' } }));
  assert.ok(!isFamilyView(null));
});

test('a failed save is never shown as saved', () => {
  assert.deepEqual(saveFailure(422, { field: 'email' }, null), { kind: 'field', field: 'email' });
  assert.deepEqual(saveFailure(429, { notice: 'wait' }, 'wait'), { kind: 'notice', notice: 'wait' });
  assert.deepEqual(saveFailure(503, null, null), { kind: 'unavailable' });
  assert.deepEqual(saveFailure(502, null, null), { kind: 'not_sent' });
  assert.deepEqual(saveFailure(0, null, null), { kind: 'not_sent' });
});
