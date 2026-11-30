/// <reference types="node" />
// Spec 003 FR-027 (temporary): the iPhone inbox the "Check message" action saves, turned into the
// rows Home already shows for Android's captured messages. Run with `pnpm test`.
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import { IOS_MESSAGES_SOURCE, MAX_AGE_MS, MAX_ENTRIES, parseInbox } from './inbox.ts';

const NOW = Date.parse('2026-11-29T12:00:00Z');
const at = (msAgo: number) => new Date(NOW - msAgo).toISOString();

function raw(entries: unknown[]): string {
  return JSON.stringify(entries);
}

describe('parseInbox', () => {
  test('valid entries become captured rows from Messages, newest first', () => {
    const rows = parseInbox(
      raw([
        { id: 'a', text: 'older', sender: null, received_at: at(60_000) },
        { id: 'b', text: 'newer', sender: '+94771234567', received_at: at(1_000) },
      ]),
      NOW
    );
    assert.deepEqual(
      rows.map((r) => [r.key, r.text, r.sender]),
      [
        ['b', 'newer', '+94771234567'],
        ['a', 'older', null],
      ]
    );
    for (const r of rows) {
      assert.equal(r.packageName, IOS_MESSAGES_SOURCE);
      assert.equal(r.conversation, null);
    }
    assert.equal(rows[0]?.postedAt, NOW - 1_000);
  });

  test('nothing stored, or broken JSON, gives an empty list', () => {
    assert.deepEqual(parseInbox(null, NOW), []);
    assert.deepEqual(parseInbox('', NOW), []);
    assert.deepEqual(parseInbox('{not json', NOW), []);
    assert.deepEqual(parseInbox('{"id":"a"}', NOW), []);
  });

  test('malformed entries are skipped, good ones kept', () => {
    const rows = parseInbox(
      raw([
        { id: 'ok', text: 'hello there', sender: null, received_at: at(5_000) },
        { id: 'no-text', sender: null, received_at: at(5_000) },
        { id: 'blank', text: '   ', sender: null, received_at: at(5_000) },
        { id: 'bad-date', text: 'x y', sender: null, received_at: 'yesterday' },
        { text: 'no id', sender: null, received_at: at(5_000) },
        'a string',
        null,
      ]),
      NOW
    );
    assert.deepEqual(
      rows.map((r) => r.key),
      ['ok']
    );
  });

  test('entries older than 24 hours are dropped', () => {
    const rows = parseInbox(
      raw([
        { id: 'fresh', text: 'a b', sender: null, received_at: at(MAX_AGE_MS - 1_000) },
        { id: 'stale', text: 'c d', sender: null, received_at: at(MAX_AGE_MS + 1_000) },
      ]),
      NOW
    );
    assert.deepEqual(
      rows.map((r) => r.key),
      ['fresh']
    );
  });

  test(`at most ${MAX_ENTRIES} entries are shown`, () => {
    const many = Array.from({ length: MAX_ENTRIES + 5 }, (_, i) => ({
      id: `m${i}`,
      text: `message ${i}`,
      sender: null,
      received_at: at(i * 1_000),
    }));
    const rows = parseInbox(raw(many), NOW);
    assert.equal(rows.length, MAX_ENTRIES);
    assert.equal(rows[0]?.key, 'm0');
  });

  test('a blank sender becomes no sender', () => {
    const rows = parseInbox(raw([{ id: 'a', text: 'a b', sender: '  ', received_at: at(1) }]), NOW);
    assert.equal(rows[0]?.sender, null);
  });
});
