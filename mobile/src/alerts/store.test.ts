/// <reference types="node" />
// Spec 003 data-model.md: what the phone keeps, and for how long.
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import type { CheckResponse } from '../verdictView.ts';
import {
  addFound,
  addWaiting,
  countKept,
  createStore,
  deleteAll,
  emptyState,
  expireWaiting,
  type FoundScam,
  isHandled,
  logDecision,
  markHandled,
  MAX_FOUND,
  MAX_WAITING,
  type StoredState,
  type WaitingMessage,
  weekStartOf,
} from './store.ts';

const DAY = 24 * 3600 * 1000;
const NOW = Date.UTC(2026, 10, 29, 10); // Sunday 29 Nov 2026

const check = { risk: 'High' } as CheckResponse;
const found = (id: string, at = NOW): FoundScam => ({ id, app: 'sms', sender: 'BOC', receivedAt: at, check });
const waiting = (id: string, at = NOW): WaitingMessage => ({
  id,
  app: 'sms',
  sender: null,
  receivedAt: at,
  masked: 'masked',
  hits: ['extract.url'],
  attempts: 0,
});

describe('found scams', () => {
  test('newest first, no duplicates, at most MAX_FOUND', () => {
    let s = emptyState(NOW);
    for (let i = 0; i < MAX_FOUND + 5; i++) s = addFound(s, found(`f${i}`));
    assert.equal(s.found.length, MAX_FOUND);
    assert.equal(s.found[0].id, `f${MAX_FOUND + 4}`);
    s = addFound(s, found('f60'));
    assert.equal(s.found.filter((f) => f.id === 'f60').length, 1);
  });
});

describe('waiting messages', () => {
  test('at most MAX_WAITING, oldest dropped first', () => {
    let s = emptyState(NOW);
    for (let i = 0; i < MAX_WAITING + 3; i++) s = addWaiting(s, waiting(`w${i}`, NOW + i));
    assert.equal(s.waiting.length, MAX_WAITING);
    assert.equal(s.waiting[0].id, 'w3');
  });

  test('expire after 24 hours', () => {
    let s = addWaiting(emptyState(NOW), waiting('old', NOW - DAY - 1));
    s = addWaiting(s, waiting('new', NOW - 1000));
    const { state, expired } = expireWaiting(s, NOW);
    assert.deepEqual(
      expired.map((w) => w.id),
      ['old']
    );
    assert.deepEqual(
      state.waiting.map((w) => w.id),
      ['new']
    );
  });
});

describe('handled messages', () => {
  test('remembered for 24 hours', () => {
    const s = markHandled(emptyState(NOW), 'm1', NOW);
    assert.equal(isHandled(s, 'm1', NOW + DAY - 1), true);
    assert.equal(isHandled(s, 'm1', NOW + DAY + 1), false);
    assert.equal(isHandled(s, 'other', NOW), false);
  });

  test('at most 200 kept', () => {
    let s = emptyState(NOW);
    for (let i = 0; i < 250; i++) s = markHandled(s, `m${i}`, NOW);
    assert.equal(s.handled.length, 200);
    assert.equal(isHandled(s, 'm249', NOW), true);
  });
});

describe('counter', () => {
  test('counts kept-back messages and resets on a new week', () => {
    let s = countKept(emptyState(NOW), NOW);
    s = countKept(s, NOW);
    assert.equal(s.counter.kept, 2);
    const nextMonday = Date.UTC(2026, 10, 30, 8);
    s = countKept(s, nextMonday);
    assert.equal(s.counter.kept, 1);
    assert.equal(s.counter.weekStart, '2026-11-30');
  });

  test('weeks start on Monday', () => {
    assert.equal(weekStartOf(NOW), '2026-11-23');
    assert.equal(weekStartOf(Date.UTC(2026, 10, 30)), '2026-11-30');
  });
});

describe('decision log', () => {
  test('at most 20, never message text', () => {
    let s = emptyState(NOW);
    for (let i = 0; i < 30; i++) s = logDecision(s, { at: NOW + i, app: 'sms', outcome: 'kept_back' });
    assert.equal(s.log.length, 20);
    assert.deepEqual(Object.keys(s.log[0]).sort(), ['app', 'at', 'outcome']);
  });
});

test('delete all keeps settings only', () => {
  let s = emptyState(NOW);
  s = { ...s, settings: { ...s.settings, lang: 'si', onboarded: true } };
  s = addFound(addWaiting(markHandled(countKept(s, NOW), 'm', NOW), waiting('w')), found('f'));
  const d = deleteAll(s, NOW);
  assert.deepEqual([d.found, d.waiting, d.handled, d.log], [[], [], [], []]);
  assert.equal(d.counter.kept, 0);
  assert.equal(d.settings.lang, 'si');
});

test('after delete all, setup is not finished: reopening the app shows setup again', () => {
  const s = emptyState(NOW);
  const done = { ...s, settings: { ...s.settings, onboarded: true } };
  assert.equal(deleteAll(done, NOW).settings.onboarded, false);
});

describe('createStore', () => {
  function memory(initial: string | null = null) {
    let data = initial;
    let writes = 0;
    return {
      storage: {
        read: async () => data,
        write: async (s: string) => {
          writes++;
          data = s;
        },
      },
      get data() {
        return data;
      },
      get writes() {
        return writes;
      },
    };
  }

  test('loads, updates in order, persists and notifies', async () => {
    const mem = memory();
    const store = createStore(mem.storage, () => NOW);
    await store.load();
    const seen: number[] = [];
    const off = store.subscribe((s) => seen.push(s.counter.kept));
    await Promise.all([
      store.update((s) => countKept(s, NOW)),
      store.update((s) => countKept(s, NOW)),
      store.update((s) => countKept(s, NOW)),
    ]);
    off();
    assert.equal(store.get().counter.kept, 3);
    assert.deepEqual(seen, [1, 2, 3]);
    assert.equal((JSON.parse(mem.data ?? '{}') as StoredState).counter.kept, 3);
  });

  test('load() after updates gives the current state, not the first one', async () => {
    const store = createStore(memory().storage, () => NOW);
    await store.load();
    await store.update((s) => addFound(s, found('later')));
    assert.deepEqual(
      (await store.load()).found.map((f) => f.id),
      ['later']
    );
  });

  test('a broken or old file starts fresh instead of crashing', async () => {
    const store = createStore(memory('{not json').storage, () => NOW);
    const s = await store.load();
    assert.deepEqual(s.found, []);
    const store2 = createStore(memory(JSON.stringify({ version: 0 })).storage, () => NOW);
    assert.deepEqual((await store2.load()).found, []);
  });
});
