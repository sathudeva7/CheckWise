// The complaint flow's data and rules (spec 007, contracts/app-complaints.md). Pure TypeScript
// with no React Native imports, so it is tested with Node (`pnpm test`).
//
// Masking (research R4b, constitution V): every free-text answer and every `text` field value is
// masked on the phone before it is sent; the server masks again. Identity values are never
// masked (the user gives them on purpose) and never reach the AI.
import { mask } from './filter/redact.ts';

export type FieldState = 'confirmed' | 'pending' | 'skipped' | 'empty';
export type FieldKind = 'prefill' | 'text' | 'amount' | 'date' | 'bank' | 'insurer' | 'last4' | 'choice' | 'yesno';

export type ComplaintField = {
  key: string;
  label: string;
  kind: FieldKind;
  required: boolean;
  value: string | number | boolean | null;
  display: string | null;
  state: FieldState;
  by: 'prefill' | 'user' | 'helper' | null;
  options?: { value: string; label: string }[];
};

export type Department = { code: string; name: string; lead?: boolean };

export type ComplaintView = {
  complaint_id: number;
  status: 'collecting' | 'review' | 'submitted' | 'abandoned';
  mode: 'helper' | 'form';
  mode_label: string | null;
  risk: 'Low' | 'Medium' | 'High' | 'Critical';
  bank_first: boolean;
  departments: Department[];
  fields: ComplaintField[];
  question: { field: string; text: string } | null;
  questions_asked: number;
  ready_for_review: boolean;
  notice: string | null;
};

export type ReviewView = {
  complaint_id: number;
  status: string;
  statement_local: string | null;
  statement_en: string;
  statement_source: 'gemini' | 'template' | null;
  draft_hash: string;
  departments: Department[];
  identity_required: boolean;
};

export type Submitted = { ref_no: string; status: string; status_text: string };

export type AnswerBody =
  | { text: string }
  | { confirm: { field: string } }
  | { change: { field: string; value: string | number | boolean } }
  | { skip: { field: string } };

export type Identity = { name: string; nic: string; phone: string; district: string; consent: boolean };

/** Kinds whose value is the user's own words: masked before sending. */
const TEXT_KINDS: ReadonlySet<FieldKind> = new Set(['text']);

/** Masks a helper answer before it leaves the phone. */
export function maskAnswer(body: AnswerBody, fields: ComplaintField[]): AnswerBody {
  if ('text' in body) return { text: mask(body.text) };
  if ('change' in body) {
    const kind = fields.find((f) => f.key === body.change.field)?.kind;
    const { value } = body.change;
    if (kind && TEXT_KINDS.has(kind) && typeof value === 'string') {
      return { change: { field: body.change.field, value: mask(value) } };
    }
  }
  return body;
}

/** Masks the whole-form values whose field is free text. */
export function maskValues(
  values: Record<string, string | number | boolean>,
  fields: ComplaintField[]
): Record<string, string | number | boolean> {
  const out: Record<string, string | number | boolean> = {};
  for (const [key, value] of Object.entries(values)) {
    const kind = fields.find((f) => f.key === key)?.kind;
    out[key] = kind && TEXT_KINDS.has(kind) && typeof value === 'string' ? mask(value) : value;
  }
  return out;
}

/** Proposals from the helper that wait for Yes / Change / Skip. */
export function pendingFields(view: ComplaintView): ComplaintField[] {
  return view.fields.filter((f) => f.state === 'pending');
}

/** Fields the user can fill in the whole-form view (never the prefilled ones). */
export function editableFields(view: ComplaintView): ComplaintField[] {
  return view.fields.filter((f) => f.kind !== 'prefill');
}

/** What the complaint screen shows next. */
export type NextStep = 'confirm' | 'question' | 'review';

export function nextStep(view: ComplaintView): NextStep {
  if (pendingFields(view).length > 0) return 'confirm';
  if (view.mode === 'helper' && view.question) return 'question';
  return 'review';
}

/**
 * "Continue" is offered once nothing waits for a Yes / Change / Skip and every question has been
 * answered or skipped (the server's `ready_for_review`). The basic form has no questions.
 */
export function canContinue(view: ComplaintView): boolean {
  if (pendingFields(view).length > 0) return false;
  return view.mode === 'form' || view.ready_for_review;
}

/** What the complaint already holds: the prefilled facts, then the answers the user confirmed. */
export function knownFields(view: ComplaintView): ComplaintField[] {
  return view.fields.filter((f) => f.kind === 'prefill' || f.state === 'confirmed');
}

/** A saved value as the whole-form control holds it, so the form shows what is already saved. */
export function savedInput(field: ComplaintField): string {
  if (field.state !== 'confirmed' || field.value === null || typeof field.value === 'boolean') return '';
  return String(field.value);
}

/** How far back the date of the loss may be: the server's rule (backend complaints/fields.py). */
const LOSS_DATE_BACK_DAYS = 730;

/** A day on the phone's calendar as the server reads it: YYYY-MM-DD. */
export function isoDay(d: Date): string {
  const two = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

/** The day a YYYY-MM-DD value names, or null when it is not a real day. */
export function dayFromIso(value: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim());
  if (!m) return null;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return isoDay(d) === value.trim() ? d : null;
}

/** The earliest day the calendar offers for the date of the loss. */
export function earliestLossDay(today: Date): Date {
  return new Date(today.getFullYear(), today.getMonth(), today.getDate() - LOSS_DATE_BACK_DAYS);
}

/** Follow-up answers that mean the user acted (spec 007 FR-003; data/followups.json). */
export const ACTED_KEYS: readonly string[] = ['opened_link', 'shared_code', 'installed_app', 'sent_money'];

export function actedAny(answers: Record<string, boolean>): boolean {
  return ACTED_KEYS.some((k) => answers[k] === true);
}

/** Money or credentials involved: the bank comes first (constitution IV). */
export function bankFirst(answers: Record<string, boolean>): boolean {
  return answers.sent_money === true || answers.shared_code === true || answers.used_bank_card === true;
}

export const DISTRICTS: readonly string[] = [
  'Ampara', 'Anuradhapura', 'Badulla', 'Batticaloa', 'Colombo', 'Galle', 'Gampaha',
  'Hambantota', 'Jaffna', 'Kalutara', 'Kandy', 'Kegalle', 'Kilinochchi', 'Kurunegala',
  'Mannar', 'Matale', 'Matara', 'Monaragala', 'Mullaitivu', 'Nuwara Eliya', 'Polonnaruwa',
  'Puttalam', 'Ratnapura', 'Trincomalee', 'Vavuniya',
];

/** Same checks as the server (backend/app/complaints/identity.py), for an early message. */
export function identityProblems(id: Identity): (keyof Identity)[] {
  const problems: (keyof Identity)[] = [];
  const name = id.name.trim().replace(/\s+/g, ' ');
  if (name.length < 2 || name.length > 100) problems.push('name');
  const nic = id.nic.trim().toUpperCase().replace(/\s/g, '');
  if (!/^\d{9}[VX]$/.test(nic) && !/^(19|20)\d{10}$/.test(nic)) problems.push('nic');
  const phone = id.phone.replace(/[\s\-()]/g, '');
  const national = phone.startsWith('+94') ? phone.slice(3) : phone.startsWith('0') ? phone.slice(1) : '';
  if (!/^[1-9]\d{8}$/.test(national)) problems.push('phone');
  if (!DISTRICTS.includes(id.district)) problems.push('district');
  if (!id.consent) problems.push('consent');
  return problems;
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null;
}

export function isComplaintView(v: unknown): v is ComplaintView {
  return (
    isObject(v) &&
    typeof v.complaint_id === 'number' &&
    Array.isArray(v.fields) &&
    Array.isArray(v.departments) &&
    (v.mode === 'helper' || v.mode === 'form')
  );
}

export function isReviewView(v: unknown): v is ReviewView {
  return isObject(v) && typeof v.statement_en === 'string' && typeof v.draft_hash === 'string';
}

export function isSubmitted(v: unknown): v is Submitted {
  return isObject(v) && typeof v.ref_no === 'string' && /^SP-\d{4}-\d{6}$/.test(v.ref_no);
}
