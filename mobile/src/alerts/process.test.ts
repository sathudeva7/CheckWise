/// <reference types="node" />
// Spec 003: one incoming message -> filter -> mask -> check -> alert, kept, or dropped.
import assert from 'node:assert/strict';
import { beforeEach, describe, test } from 'node:test';

import type { CheckOutcome, CheckResponse, Risk } from '../verdictView.ts';
import { type Deps, handleIncoming, type Incoming, messageId, retryWaiting } from './process.ts';
import { createStore, KEEP_MS, type Store } from './store.ts';

const NOW = Date.UTC(2026, 10, 29, 10);
const SCAM = 'BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top';
const WITH_OTP = 'Please send me the 6-digit code you just got: 482913';
const ORDINARY = 'See you at 7 for dinner';

function response(risk: Risk, extra: Partial<CheckResponse> = {}): CheckResponse {
  return {
    check_id: 1,
    risk,
    source: 'gemini',
    uncertain: false,
    off_topic: false,
    scam_type: 'BNK',
    bank_first: false,
    user_acted: false,
    redacted_text: 'masked',
    lang: 'en',
    indicators: [],
    ...extra,
    wording: {
      basic_label: null,
      headline: risk === 'Medium' ? 'Be careful with this message.' : 'This is very likely a scam.',
      type_label: 'Type: bank phishing link',
      bank_step: null,
      flags_heading: null,
      flags: [],
      report_heading: null,
      contacts: [],
      advice: null,
      offer_report: true,
      universal_rule: 'Remember: no bank will ever ask for your OTP.',
      notice: null,
    },
  };
}

type Posted = { id: string; title: string; body: string; high: boolean };

class Fake {
  store: Store;
  data: string | null = null;
  posted: Posted[] = [];
  cancelled: string[] = [];
  checks: { text: string; origin: string; sender: string | null; hits: string[]; lang: string }[] = [];
  outcome: CheckOutcome = { kind: 'ok', response: response('High') };
  now = NOW;
  /** Spec 005: the phone's answer to "may I look up contacts" and "is this sender saved". */
  lookupAllowed = true;
  savedSenders: string[] = [];
  asked: { app: string; sender: string | null }[] = [];

  constructor() {
    this.store = createStore(
      {
        read: async () => this.data,
        write: async (s) => {
          this.data = s;
        },
      },
      () => this.now
    );
  }

  deps(): Deps {
    return {
      store: this.store,
      check: async (text, opts) => {
        this.checks.push({ text, ...opts });
        return this.outcome;
      },
      alerts: {
        post: (id, title, body, high) => this.posted.push({ id, title, body, high }),
        cancel: (id) => this.cancelled.push(id),
      },
      strings: () => ({
        auto_wait_title: 'Could not check a message',
        auto_wait_body: 'A message from {app} could not be checked yet. Be careful with links and codes.',
      }),
      appName: (pkg) => (pkg.includes('whatsapp') ? 'WhatsApp' : 'Messages'),
      contacts: {
        allowed: () => this.lookupAllowed,
        isSaved: (app, sender) => {
          this.asked.push({ app, sender });
          return sender !== null && this.savedSenders.includes(sender);
        },
      },
      now: () => this.now,
    };
  }
}

const sms = (text: string | null, key = 'k1', extra: Partial<Incoming> = {}): Incoming => ({
  kind: 'message',
  key,
  packageName: 'com.google.android.apps.messaging',
  sender: 'BOC',
  conversation: null,
  text,
  postedAt: NOW,
  ...extra,
});

let f: Fake;
beforeEach(async () => {
  f = new Fake();
  await f.store.load();
});

/** Everything the phone holds, as text: to prove a message's text is or is not kept. */
const held = () => JSON.stringify(f.store.get()) + (f.data ?? '');

describe('US1: scam messages raise an alert', () => {
  test('High: pop-up alert with the server headline, listed as found', async () => {
    const out = await handleIncoming(sms(SCAM), f.deps());
    assert.equal(out, 'high');
    assert.equal(f.posted.length, 1);
    const p = f.posted[0];
    assert.equal(p.high, true);
    assert.equal(p.title, 'This is very likely a scam.');
    assert.match(p.body, /bank phishing link/);
    assert.match(p.body, /BOC/);
    const found = f.store.get().found;
    assert.equal(found.length, 1);
    assert.equal(found[0].id, p.id);
    assert.equal(found[0].sender, 'BOC');
  });

  test('Critical pops up too', async () => {
    f.outcome = { kind: 'ok', response: response('Critical') };
    assert.equal(await handleIncoming(sms(SCAM), f.deps()), 'critical');
    assert.equal(f.posted[0].high, true);
  });

  test('Medium: quiet alert, listed', async () => {
    f.outcome = { kind: 'ok', response: response('Medium') };
    assert.equal(await handleIncoming(sms(SCAM), f.deps()), 'medium');
    assert.equal(f.posted[0].high, false);
    assert.equal(f.store.get().found.length, 1);
  });

  test('the check gets masked text, origin, sender, hits and language', async () => {
    await f.store.update((s) => ({ ...s, settings: { ...s.settings, lang: 'si' } }));
    await handleIncoming(sms(WITH_OTP, 'k1', { packageName: 'com.whatsapp', sender: 'Kasun' }), f.deps());
    const c = f.checks[0];
    assert.ok(!c.text.includes('482913'), c.text);
    assert.equal(c.origin, 'whatsapp');
    assert.equal(c.sender, 'Kasun');
    assert.equal(c.lang, 'si');
    assert.ok(c.hits.length > 0 && c.hits.length <= 20);
  });

  test('the same notification is handled once', async () => {
    await handleIncoming(sms(SCAM), f.deps());
    assert.equal(await handleIncoming(sms(SCAM), f.deps()), 'duplicate');
    assert.equal(f.checks.length, 1);
    assert.equal(f.posted.length, 1);
  });

  test('a new message in the same conversation is judged on its own', () => {
    assert.notEqual(messageId('k1', SCAM), messageId('k1', WITH_OTP));
    assert.equal(messageId('k1', SCAM), messageId('k1', SCAM));
  });
});

describe('US2: normal messages stay private', () => {
  test('kept back: no check, no alert, counted, no text kept', async () => {
    assert.equal(await handleIncoming(sms(ORDINARY), f.deps()), 'kept_back');
    assert.equal(f.checks.length, 0);
    assert.equal(f.posted.length, 0);
    assert.equal(f.store.get().counter.kept, 1);
    assert.ok(!held().includes('See you at 7'));
  });

  for (const [risk, extra] of [
    ['Low', {}],
    ['Low', { off_topic: true }],
  ] as const) {
    test(`checked and ${extra.off_topic ? 'off-topic' : risk}: no alert, nothing kept`, async () => {
      f.outcome = { kind: 'ok', response: response(risk, extra) };
      await handleIncoming(sms(SCAM), f.deps());
      assert.equal(f.posted.length, 0);
      assert.equal(f.store.get().found.length, 0);
      assert.ok(!held().includes('boc-verify'));
    });
  }

  test('paused: nothing is read or counted', async () => {
    await f.store.update((s) => ({ ...s, settings: { ...s.settings, paused: true } }));
    await handleIncoming(sms(SCAM), f.deps());
    await handleIncoming(sms(ORDINARY, 'k2'), f.deps());
    assert.equal(f.checks.length, 0);
    assert.equal(f.store.get().counter.kept, 0);
  });

  test('Android hid the text: logged, nothing else', async () => {
    assert.equal(await handleIncoming(sms(null, 'k1', { hidden: true }), f.deps()), 'hidden');
    assert.equal(f.checks.length + f.posted.length, 0);
  });

  test('the decision log never holds text or sender', async () => {
    await handleIncoming(sms(SCAM), f.deps());
    await handleIncoming(sms(ORDINARY, 'k2'), f.deps());
    const log = JSON.stringify(f.store.get().log);
    assert.ok(!log.includes('BOC') && !log.includes('See you'));
  });

  test('nothing the app writes calls a message safe', async () => {
    for (const r of ['Low', 'Medium', 'High'] as const) {
      f.outcome = { kind: 'ok', response: response(r) };
      await handleIncoming(sms(SCAM, `k-${r}`), f.deps());
    }
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM, 'k-fail'), f.deps());
    for (const p of f.posted) assert.doesNotMatch(`${p.title} ${p.body}`, /\bsafe\b/i);
  });
});

describe('US3: honest when a check cannot be made', () => {
  for (const outcome of [{ kind: 'could_not_check' }, { kind: 'wait', notice: 'Please wait.' }] as const) {
    test(`${outcome.kind}: quiet notice, masked message waits`, async () => {
      f.outcome = outcome;
      assert.equal(await handleIncoming(sms(WITH_OTP), f.deps()), 'could_not_check');
      const p = f.posted[0];
      assert.equal(p.high, false);
      assert.ok(p.id.startsWith('wait-'));
      assert.equal(p.body, 'A message from Messages could not be checked yet. Be careful with links and codes.');
      const w = f.store.get().waiting;
      assert.equal(w.length, 1);
      assert.ok(!w[0].masked.includes('482913'));
      assert.ok(!held().includes('482913'));
      assert.equal(f.store.get().found.length, 0);
    });
  }

  test('retry succeeds: alert posted, notice cancelled, no longer waiting', async () => {
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM), f.deps());
    f.outcome = { kind: 'ok', response: response('High') };
    await retryWaiting(f.deps());
    assert.equal(f.store.get().waiting.length, 0);
    assert.ok(f.cancelled.some((id) => id.startsWith('wait-')));
    assert.equal(f.posted.filter((p) => p.high).length, 1);
    assert.equal(f.store.get().found.length, 1);
  });

  test('retry finds it was Low: notice cancelled, nothing kept', async () => {
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM), f.deps());
    f.outcome = { kind: 'ok', response: response('Low') };
    await retryWaiting(f.deps());
    assert.equal(f.store.get().waiting.length, 0);
    assert.equal(f.store.get().found.length, 0);
    assert.ok(f.cancelled.some((id) => id.startsWith('wait-')));
  });

  test('still failing: stays waiting, attempts counted', async () => {
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM), f.deps());
    await retryWaiting(f.deps());
    assert.equal(f.store.get().waiting[0].attempts, 1);
  });

  test('after 24 hours: dropped and notice cancelled', async () => {
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM), f.deps());
    f.now = NOW + KEEP_MS + 1;
    f.outcome = { kind: 'ok', response: response('High') };
    await retryWaiting(f.deps());
    assert.equal(f.store.get().waiting.length, 0);
    assert.equal(f.posted.filter((p) => p.high).length, 0);
    assert.ok(f.cancelled.some((id) => id.startsWith('wait-')));
  });
});

describe('spec 005: saved contacts and the contact lookup', () => {
  const UNSAVED = '0779876543';
  const wait = async (sender: string, key: string) => {
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SCAM, key, { sender }), f.deps());
    f.outcome = { kind: 'ok', response: response('High') };
    f.checks = [];
    f.posted = [];
    f.cancelled = [];
  };

  test('a waiting message whose sender is now a contact is dropped without a check', async () => {
    await wait('0778888888', 'k1');
    const id = f.store.get().waiting[0].id;
    f.savedSenders = ['0778888888'];
    await retryWaiting(f.deps());
    assert.equal(f.checks.length, 0, 'no check request');
    assert.equal(f.store.get().waiting.length, 0);
    assert.equal(f.store.get().found.length, 0);
    assert.deepEqual(f.cancelled, [`wait-${id}`]);
    assert.equal(f.posted.length, 0);
    assert.ok(!held().includes('boc-verify-lk.top'), 'nothing of the message is kept');
  });

  test('the phone is asked with the message app and sender', async () => {
    await wait(UNSAVED, 'k1');
    await retryWaiting(f.deps());
    assert.deepEqual(f.asked, [{ app: 'com.google.android.apps.messaging', sender: UNSAVED }]);
  });

  test('a waiting message from an unsaved sender is retried as before', async () => {
    await wait(UNSAVED, 'k1');
    f.savedSenders = ['0778888888'];
    await retryWaiting(f.deps());
    assert.equal(f.checks.length, 1);
    assert.equal(f.store.get().found.length, 1);
    assert.equal(f.posted.filter((p) => p.high).length, 1);
  });

  test('only the saved sender is dropped when several messages wait', async () => {
    await wait('0778888888', 'k1');
    await wait(UNSAVED, 'k2');
    f.savedSenders = ['0778888888'];
    await retryWaiting(f.deps());
    assert.deepEqual(
      f.checks.map((c) => c.sender),
      [UNSAVED]
    );
    assert.equal(f.store.get().waiting.length, 0);
    assert.equal(f.store.get().found.length, 1);
  });

  test('without the contact lookup nothing is retried or changed', async () => {
    await wait(UNSAVED, 'k1');
    const before = held();
    f.lookupAllowed = false;
    await retryWaiting(f.deps());
    assert.equal(f.checks.length, 0);
    assert.equal(f.posted.length, 0);
    assert.equal(f.cancelled.length, 0);
    assert.equal(held(), before);
    assert.equal(f.asked.length, 0, 'the contacts are not asked either');
  });

  test('a check request carries only its own message: masked text, origin, sender, hits, language', async () => {
    f.savedSenders = ['Amma', '0771234567'];
    await handleIncoming(sms(WITH_OTP, 'k1', { sender: UNSAVED }), f.deps());
    assert.equal(f.checks.length, 1);
    assert.deepEqual(Object.keys(f.checks[0]).sort(), ['hits', 'lang', 'origin', 'sender', 'text']);
    const sent = JSON.stringify(f.checks[0]);
    assert.ok(!sent.includes('Amma') && !sent.includes('0771234567'), 'nothing from the contacts');
    assert.equal(f.checks[0].sender, UNSAVED);
  });

  test('nothing written for a dropped contact message says safe or checked', async () => {
    await wait('0778888888', 'k1');
    f.savedSenders = ['0778888888'];
    await retryWaiting(f.deps());
    assert.doesNotMatch(held() + JSON.stringify(f.posted), /safe|checked/i);
  });
});
