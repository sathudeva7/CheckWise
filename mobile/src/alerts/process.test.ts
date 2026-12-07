/// <reference types="node" />
// Spec 003: one incoming message -> filter -> mask -> check -> alert, kept, or dropped.
import assert from 'node:assert/strict';
import { beforeEach, describe, test } from 'node:test';

import type { CheckOutcome, CheckResponse, Risk } from '../verdictView.ts';
import { type Deps, handleIncoming, type Incoming, messageId, retryWaiting } from './process.ts';
import { createStore, KEEP_MS, type Store } from './store.ts';

const NOW = Date.UTC(2026, 10, 29, 10);
// Only indicators (a link) and a weak classifier flag: the server decides, with no early alert.
const SCAM = 'BOC: please verify your account at http://boc-verify-lk.top';
// A full scam rule (rule.urgency) as well: the phone alerts before the check (spec 006).
const RULE_SCAM = 'BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top';
// Spec 006: no pattern hits, but the kind of message the classifier flags.
const SINGLISH = 'Oyage BOC account eka block karala. Link eka click karala verify karanna';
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
  /**
   * Spec 006: what the phone's classifier says ('none' = no flag). Unset: a weak flag ('check') on
   * every message but ORDINARY, because in `decide` mode an indicator alone sends nothing.
   */
  level: 'scam' | 'check' | 'none' | null = null;
  classified: string[] = [];
  /** How many alerts were already posted when each check was made. */
  postedBeforeCheck: number[] = [];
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
        this.postedBeforeCheck.push(this.posted.length);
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
        auto_flag_title: 'This looks like a scam',
        auto_flag_body: 'A message from {app} looks like a scam. Do not click, reply or pay.',
      }),
      classify: (text) => {
        this.classified.push(text);
        return this.level ?? (text === ORDINARY ? 'none' : 'check');
      },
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

  // Tester report, 1 Dec: a second "Hi", or the same scam sent again, was ignored for 24 hours.
  test('the same text sent again is a new message: it has its own time', async () => {
    await handleIncoming(sms(SCAM, 'k1', { messageTime: NOW - 60_000 }), f.deps());
    assert.equal(await handleIncoming(sms(SCAM, 'k1', { messageTime: NOW }), f.deps()), 'high');
    assert.equal(f.checks.length, 2);
    assert.equal(f.store.get().found.length, 2);
  });

  test('a repeated ordinary message is counted each time', async () => {
    await handleIncoming(sms(ORDINARY, 'k1', { messageTime: NOW - 60_000 }), f.deps());
    await handleIncoming(sms(ORDINARY, 'k1', { messageTime: NOW }), f.deps());
    assert.equal(f.store.get().counter.kept, 2);
  });

  test('one message posted twice (same time) is still handled once', async () => {
    await handleIncoming(sms(SCAM, 'k1', { messageTime: NOW }), f.deps());
    assert.equal(await handleIncoming(sms(SCAM, 'k1', { messageTime: NOW }), f.deps()), 'duplicate');
    assert.equal(f.checks.length, 1);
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

describe('spec 006: the phone classifier decides what is sent', () => {
  test('a classifier flag alerts at once, before the check, and tells the server', async () => {
    f.level = 'scam';
    const out = await handleIncoming(sms(SINGLISH), f.deps());
    assert.equal(out, 'high');
    assert.deepEqual(f.postedBeforeCheck, [1]);
    const [early, verdict] = f.posted;
    assert.equal(early.title, 'This looks like a scam');
    assert.equal(early.body, 'A message from Messages looks like a scam. Do not click, reply or pay.');
    assert.equal(early.high, true);
    assert.equal(f.checks[0].hits[0], 'model.scam');
    // The verdict updates the same alert: one notification, not two.
    assert.equal(verdict.id, early.id);
    assert.equal(verdict.title, 'This is very likely a scam.');
    assert.equal(f.store.get().found.length, 1);
  });

  test('a weaker classifier flag is sent quietly: no early alert, and the server is not told "scam"', async () => {
    f.level = 'check';
    f.outcome = { kind: 'ok', response: response('Low') };
    assert.equal(await handleIncoming(sms(SINGLISH), f.deps()), 'low');
    assert.deepEqual(f.postedBeforeCheck, [0]);
    assert.equal(f.posted.length, 0);
    assert.deepEqual(f.checks[0].hits, ['model.check']);
  });

  test('a weaker classifier flag still alerts when the verdict is a scam', async () => {
    f.level = 'check';
    assert.equal(await handleIncoming(sms(SINGLISH), f.deps()), 'high');
    assert.deepEqual(f.postedBeforeCheck, [0]);
    assert.equal(f.posted.length, 1);
    assert.equal(f.posted[0].title, 'This is very likely a scam.');
  });

  test('a weaker classifier flag offline: the usual "could not check" notice, not a scam alert', async () => {
    f.level = 'check';
    f.outcome = { kind: 'could_not_check' };
    assert.equal(await handleIncoming(sms(SINGLISH), f.deps()), 'could_not_check');
    assert.equal(f.posted[0].title, 'Could not check a message');
  });

  test('a full scam rule alerts at once too, without the classifier', async () => {
    f.level = 'none';
    await handleIncoming(sms(RULE_SCAM), f.deps());
    assert.deepEqual(f.postedBeforeCheck, [1]);
    assert.equal(f.posted[0].title, 'This looks like a scam');
    assert.ok(!f.checks[0].hits.includes('model.scam'));
    assert.ok(f.checks[0].hits.includes('rule.urgency'));
  });

  test('only a link or number, no classifier flag: kept back, nothing sent or shown', async () => {
    f.level = 'none';
    assert.equal(await handleIncoming(sms(SCAM), f.deps()), 'kept_back');
    assert.equal(f.checks.length, 0);
    assert.equal(f.posted.length, 0);
  });

  test('no pattern hit and no classifier flag: kept back, the text goes nowhere', async () => {
    f.level = 'none';
    assert.equal(await handleIncoming(sms(SINGLISH), f.deps()), 'kept_back');
    assert.deepEqual(f.classified, [SINGLISH]); // scored on the phone only
    assert.equal(f.checks.length + f.posted.length, 0);
    assert.ok(!held().includes('karala'));
  });

  test('the check gets masked text even when only the classifier flagged it', async () => {
    f.level = 'scam';
    await handleIncoming(sms('Mata oyage OTP eka 482913 ewanna'), f.deps());
    assert.ok(!f.checks[0].text.includes('482913'), f.checks[0].text);
  });

  test('offline: the early alert stays, no second notice, the masked message waits', async () => {
    f.level = 'scam';
    f.outcome = { kind: 'could_not_check' };
    assert.equal(await handleIncoming(sms(SINGLISH), f.deps()), 'flagged_offline');
    assert.equal(f.posted.length, 1);
    assert.ok(!f.posted[0].id.startsWith('wait-'));
    const w = f.store.get().waiting;
    assert.equal(w.length, 1);
    assert.equal(w[0].phoneAlerted, true);
    assert.equal(f.store.get().log[0].outcome, 'flagged_offline');
  });

  test('back online: the same alert is updated with the verdict, no second alert', async () => {
    f.level = 'scam';
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SINGLISH), f.deps());
    f.outcome = { kind: 'ok', response: response('High') };
    await retryWaiting(f.deps());
    assert.equal(new Set(f.posted.map((p) => p.id)).size, 1);
    assert.equal(f.posted.at(-1)?.title, 'This is very likely a scam.');
    assert.equal(f.store.get().waiting.length, 0);
    assert.equal(f.store.get().found.length, 1);
  });

  test('a waiting flagged message from a sender now saved: its alert is removed too', async () => {
    f.level = 'scam';
    f.outcome = { kind: 'could_not_check' };
    await handleIncoming(sms(SINGLISH, 'k1', { sender: '0771234567' }), f.deps());
    f.savedSenders = ['0771234567'];
    await retryWaiting(f.deps());
    assert.ok(f.cancelled.includes(f.posted[0].id));
    assert.equal(f.store.get().waiting.length, 0);
  });

  test('the server still says Low or off-topic: the early alert is removed, nothing kept', async () => {
    // The server raises a phone-flagged Low to Medium (guard rule 8); this covers an older server.
    for (const extra of [{}, { off_topic: true }]) {
      f = new Fake();
      await f.store.load();
      f.level = 'scam';
      f.outcome = { kind: 'ok', response: response('Low', extra) };
      await handleIncoming(sms(SINGLISH), f.deps());
      assert.equal(f.posted.length, 1);
      assert.ok(f.cancelled.includes(f.posted[0].id));
      assert.equal(f.store.get().found.length, 0);
      assert.ok(!held().includes('karala'));
    }
  });

  test('the early alert never calls a message safe', async () => {
    f.level = 'scam';
    await handleIncoming(sms(SINGLISH), f.deps());
    assert.doesNotMatch(`${f.posted[0].title} ${f.posted[0].body}`, /\bsafe\b/i);
  });
});
