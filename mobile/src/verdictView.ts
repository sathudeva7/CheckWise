// What the app shows for a check (spec 002). Pure TypeScript with no React Native imports, so the
// honesty rules are tested with Node (`pnpm test`): the app shows the server's verdict as it is,
// never raises it to Critical itself, and shows no risk at all when the check failed.
// Response shape: specs/002-app-check/contracts/app-api.md.
import type { Playbook } from './playbook.ts';

export type Risk = 'Low' | 'Medium' | 'High' | 'Critical';
const RISKS: readonly Risk[] = ['Low', 'Medium', 'High', 'Critical'];

export type Contact = {
  org: string;
  phones: string[];
  url: string | null;
  email: string | null;
  note: string | null;
};

export type Flag = { text: string; evidence: string };

export type Wording = {
  basic_label: string | null;
  headline: string | null;
  type_label: string | null;
  bank_step: string | null;
  flags_heading: string | null;
  flags: Flag[];
  report_heading: string | null;
  contacts: Contact[];
  advice: string | null;
  offer_report: boolean;
  universal_rule: string;
  notice: string | null;
  /** Spec 007 FR-003: one-tap questions on a High verdict (missing from older servers). */
  followups?: { key: string; text: string }[];
  /** Spec 007 FR-002: what to do for this scam type (missing from older servers). */
  todo?: string | null;
  /** Spec 007 FR-006: departments to report to, lead first (High and Critical only). */
  report_to?: { code: string; name: string }[];
  /**
   * What to do once the user says they acted, one plan per combination of "yes" answers. Missing
   * or null when the scam type, or the language, has no playbook: the app keeps its general screen.
   */
  playbook?: Playbook | null;
};

export type CheckResponse = {
  check_id: number | null;
  risk: Risk;
  source: 'gemini' | 'rules_only';
  uncertain: boolean;
  off_topic: boolean;
  scam_type: string | null;
  bank_first: boolean;
  user_acted: boolean;
  redacted_text: string;
  lang: 'si' | 'ta' | 'en';
  indicators: { kind: string; value: string }[];
  wording: Wording;
};

export type VerdictView = {
  risk: Risk;
  /** Colour set: Critical uses the High colours. */
  tone: 'high' | 'medium' | 'low';
  basicLabel: string | null;
  headline: string | null;
  typeLabel: string | null;
  bankStep: string | null;
  flagsHeading: string | null;
  flags: Flag[];
  reportHeading: string | null;
  contacts: Contact[];
  advice: string | null;
  offerReport: boolean;
  universalRule: string;
  /** Off-topic answer: when set, nothing but this and the universal rule is shown. */
  notice: string | null;
  message: string;
  /** Offer "I clicked the link / shared a code / paid" (opens the local emergency screen). */
  showActed: boolean;
};

const MAX_FLAGS = 3;

/** `basicFallback` labels a rules-only verdict if the server sent no label text. */
export function toVerdictView(r: CheckResponse, basicFallback: string): VerdictView {
  const w = r.wording;
  const basicLabel = r.source === 'rules_only' ? (w.basic_label ?? basicFallback) : null;
  if (r.off_topic) {
    return {
      risk: r.risk,
      tone: 'low',
      basicLabel,
      headline: null,
      typeLabel: null,
      bankStep: null,
      flagsHeading: null,
      flags: [],
      reportHeading: null,
      contacts: [],
      advice: null,
      offerReport: false,
      universalRule: w.universal_rule,
      notice: w.notice,
      message: r.redacted_text,
      showActed: false,
    };
  }
  const tone = r.risk === 'Critical' || r.risk === 'High' ? 'high' : r.risk === 'Medium' ? 'medium' : 'low';
  return {
    risk: r.risk,
    tone,
    basicLabel,
    headline: w.headline,
    typeLabel: w.type_label,
    bankStep: w.bank_step,
    flagsHeading: w.flags.length > 0 ? w.flags_heading : null,
    flags: w.flags.slice(0, MAX_FLAGS),
    reportHeading: w.contacts.length > 0 ? w.report_heading : null,
    contacts: w.contacts,
    advice: w.advice,
    offerReport: w.offer_report,
    universalRule: w.universal_rule,
    notice: null,
    message: r.redacted_text,
    showActed: tone !== 'low',
  };
}

export type CheckOutcome =
  | { kind: 'ok'; response: CheckResponse }
  | { kind: 'could_not_check' }
  | { kind: 'wait'; notice: string }
  | { kind: 'register_again' };

/** Turns an HTTP result (or a network error / timeout) into what the app does next. */
export function checkOutcome(input: { status: number; body?: unknown } | { error: unknown }): CheckOutcome {
  if ('error' in input) return { kind: 'could_not_check' };
  const { status, body } = input;
  if (status === 200 && isCheckResponse(body)) return { kind: 'ok', response: body };
  if (status === 401) return { kind: 'register_again' };
  if (status === 429 && isObject(body) && typeof body.notice === 'string' && body.notice) {
    return { kind: 'wait', notice: body.notice };
  }
  return { kind: 'could_not_check' };
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null;
}

function isCheckResponse(v: unknown): v is CheckResponse {
  if (!isObject(v) || !isObject(v.wording)) return false;
  const w = v.wording;
  return (
    RISKS.includes(v.risk as Risk) &&
    (v.source === 'gemini' || v.source === 'rules_only') &&
    typeof v.off_topic === 'boolean' &&
    typeof v.redacted_text === 'string' &&
    typeof w.universal_rule === 'string' &&
    Array.isArray(w.flags) &&
    Array.isArray(w.contacts) &&
    typeof w.offer_report === 'boolean'
  );
}
