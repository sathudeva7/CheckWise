// SAMPLE DATA from the design prototype. Banks, links and messages are fictional.
// These stand in for real verdicts until the app sends messages to /app/check (next step, after
// the on-device filter and redaction). The shape follows the backend Verdict: risk, scam type,
// warning signs, each with the exact words from the message.
import type { Strings } from '../i18n';
import type { Risk } from '../theme';

export type ScenarioKey = 'high' | 'medium' | 'low' | 'paste';

export type Scenario = {
  key: ScenarioKey;
  risk: Risk;
  /** Where the message came from: an app name, or "Pasted". */
  app: string;
  /** Sender shown on the verdict, or '' when unknown (pasted messages). */
  from: string;
  time: string;
  /** Message text; `removed` parts were masked on the phone before checking. */
  parts: { s: string; removed?: boolean }[];
  typeText: string;
  flags: { text: string; quote: string }[];
  /** English, for the complaint draft. */
  kind: string;
  summary: string;
};

export function scenario(key: ScenarioKey, t: Strings): Scenario {
  switch (key) {
    case 'high':
      return {
        key,
        risk: 'high',
        app: 'Messages',
        from: 'LNK-BANK',
        time: '9:41',
        parts: [
          {
            s: 'Dear customer, your account is on hold. Verify within 2 hours or it will be closed: lankabank-secure.top/verify',
          },
        ],
        typeText: t.type_BNK,
        flags: [
          { text: t.flag_lookalike.replace('{official}', 'lankabank.lk'), quote: 'lankabank-secure.top' },
          { text: t.flag_urgency, quote: 'Verify within 2 hours or it will be closed' },
        ],
        kind: 'suspected phishing SMS',
        summary:
          'an SMS from "LNK-BANK" saying my account was on hold and asking me to verify at lankabank-secure.top/verify within 2 hours. The link imitates the official site lankabank.lk.',
      };
    case 'medium':
      return {
        key,
        risk: 'medium',
        app: 'WhatsApp',
        from: t.unknown_number,
        time: t.r_yest,
        parts: [
          {
            s: 'Part-time job from home! Earn Rs 5,000 a day by liking YouTube videos. Message our HR team on Telegram to start today.',
          },
        ],
        typeText: t.type_JOB,
        flags: [{ text: t.flag_easy_money, quote: 'Earn Rs 5,000 a day by liking YouTube videos' }],
        kind: 'suspected fake job offer on WhatsApp',
        summary:
          'a WhatsApp message from an unknown number offering Rs 5,000 a day for liking YouTube videos.',
      };
    case 'low':
      return {
        key,
        risk: 'low',
        app: 'Messages',
        from: 'LankaBank',
        time: t.r_yest,
        parts: [
          {
            s: 'Rs 2,500.00 debited from A/C ****1234 at CITY SUPER on 26/11. Not you? Call the number on the back of your card.',
          },
        ],
        typeText: t.type_OK,
        flags: [],
        kind: '',
        summary: '',
      };
    case 'paste':
      return {
        key,
        risk: 'high',
        app: t.pasted,
        from: '',
        time: '9:44',
        parts: [
          {
            s: 'Hi, I added you to our family meeting on Zoom. Please send me the 6-digit code you just got: ',
          },
          { s: t.v_removed, removed: true },
        ],
        typeText: t.type_OTP,
        flags: [
          { text: t.flag_meeting_code, quote: 'Please send me the 6-digit code you just got' },
          { text: t.flag_credential, quote: '6-digit code' },
        ],
        kind: 'WhatsApp account takeover attempt (request for a code)',
        summary:
          'a WhatsApp message saying I was added to a "family meeting on Zoom" and asking me to send the 6-digit code I had just received.',
      };
  }
}

export const SAMPLE_PASTE =
  'Hi, I added you to our family meeting on Zoom. Please send me the 6-digit code you just got: 482913';

/** Messages that stayed on the phone this week: a sample figure until the on-device filter counts. */
export const SAMPLE_STAYED = 128;

export type Acted = 'clicked' | 'shared' | 'paid';

/** The complaint the filing agent would draft (prototype screen 19). Always in English. */
export function draftComplaint(opts: {
  sc: Scenario;
  fromEmergency: boolean;
  acted: Acted | null;
  called: boolean;
  name: string;
  nic: string;
  phone: string;
}): string {
  const actedText = opts.acted
    ? { clicked: 'clicked the link', shared: 'shared a code', paid: 'paid money' }[opts.acted]
    : null;
  return (
    'Incident report: ' +
    opts.sc.kind +
    '\n\nOn 27 Nov 2026 at ' +
    (opts.sc.key === 'paste' ? '9:44' : '9:41') +
    ' I received ' +
    opts.sc.summary +
    (opts.fromEmergency && actedText
      ? '\n\nBefore I knew it was a scam, I ' +
        actedText +
        '.' +
        (opts.called ? ' I have called my bank.' : '')
      : '') +
    '\n\nName: ' +
    (opts.name || '[Your name]') +
    '\nNIC: ' +
    (opts.nic || '[Your NIC number]') +
    '\nPhone: ' +
    (opts.phone || '[Your phone number]') +
    '\n\nSuraksha-Pay case: SP-2026-000123'
  );
}
