import assert from 'node:assert/strict';
import { test } from 'node:test';

import { hasUpdate, markSeen } from './reports.ts';

test('a new report that is still Received is not marked Updated', () => {
  assert.equal(hasUpdate({ ref_no: 'SP-1', status: 'received' }, {}), false);
});

test('a report the desk moved since it was filed is marked Updated until opened', () => {
  const report = { ref_no: 'SP-1', status: 'looking' } as const;
  assert.equal(hasUpdate(report, {}), true);
  const seen = markSeen({}, report);
  assert.equal(hasUpdate(report, seen), false);
  assert.equal(hasUpdate({ ref_no: 'SP-1', status: 'closed' }, seen), true);
});

test('markSeen forgets references the server no longer lists', () => {
  const seen = markSeen({ 'SP-1': 'looking', 'SP-2': 'closed' }, { ref_no: 'SP-3', status: 'received' }, ['SP-2']);
  assert.deepEqual(seen, { 'SP-2': 'closed', 'SP-3': 'received' });
});
