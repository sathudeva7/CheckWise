// The app's calls to the backend (spec 002; contracts/app-api.md; spec 003 for iPhone).
// No sign-in: the first call registers this install and keeps the device token in secure storage
// (Android's Keystore; the iPhone keychain). The server keeps only a hash of it.
import Constants from 'expo-constants';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import { API_URL, CHECK_TIMEOUT_MS } from './config';
import type { Lang } from './i18n';
import {
  type AnswerBody,
  type ComplaintField,
  type ComplaintView,
  type Department,
  type Identity,
  isComplaintView,
  isReviewView,
  isSubmitted,
  maskAnswer,
  maskValues,
  type ReviewView,
  type Submitted,
} from './complaint';
import { type FamilyView, isFamilyView } from './family';
import { type CheckOutcome, checkOutcome } from './verdictView';

const TOKEN_KEY = 'suraksha_device_token';

/** Where a checked message came from (contracts/app-api.md `origin`). */
export type CheckOrigin = 'paste' | 'share' | 'sms' | 'whatsapp' | 'viber';

/**
 * On iPhone the token lives in a keychain item shared with the "Check message" action, so both use
 * one install (spec 003 data-model.md "Keychain item": service `suraksha` + `:no-auth`, account
 * `suraksha_device_token`, access group `<TeamID>.lk.surakshapay.shared`). It is readable after
 * the first unlock, because the action mostly runs while the phone is locked. Android keeps the
 * default options, so existing installs keep their token.
 */
const IOS_TEAM_ID = Constants.expoConfig?.ios?.appleTeamId;
const STORE_OPTIONS: SecureStore.SecureStoreOptions | undefined =
  Platform.OS === 'ios'
    ? {
        keychainService: 'suraksha',
        accessGroup: IOS_TEAM_ID ? `${IOS_TEAM_ID}.lk.surakshapay.shared` : undefined,
        keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK,
      }
    : undefined;

type HttpResult = { status: number; body: unknown };

async function request(
  method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  path: string,
  body: unknown,
  token?: string
): Promise<HttpResult> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), CHECK_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        'content-type': 'application/json',
        ...(token ? { authorization: `Bearer ${token}` } : {}),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      signal: controller.signal,
    });
    const json: unknown = await res.json().catch(() => null);
    return { status: res.status, body: json };
  } finally {
    clearTimeout(timer);
  }
}

const post = (path: string, body: unknown, token?: string) => request('POST', path, body, token);

async function register(lang: Lang): Promise<string> {
  const res = await post('/app/devices', { platform: Platform.OS === 'ios' ? 'ios' : 'android', lang });
  const token = (res.body as { device_token?: unknown } | null)?.device_token;
  if (res.status !== 201 || typeof token !== 'string') {
    throw new Error(`registration failed (${res.status})`);
  }
  await SecureStore.setItemAsync(TOKEN_KEY, token, STORE_OPTIONS);
  return token;
}

/** iPhone: a token saved before the action needed it was readable only while unlocked. */
let accessUpdated = false;

/** The stored device token, registering this install first if there is none. */
export async function ensureDevice(lang: Lang): Promise<string> {
  const token = await SecureStore.getItemAsync(TOKEN_KEY, STORE_OPTIONS);
  if (!token) return register(lang);
  if (Platform.OS === 'ios' && !accessUpdated) {
    // Saving again updates the item to "after first unlock" (expo-secure-store updates in place).
    await SecureStore.setItemAsync(TOKEN_KEY, token, STORE_OPTIONS);
    accessUpdated = true;
  }
  return token;
}

export type CheckOptions = {
  origin?: CheckOrigin;
  /** The notification's sender label (spec 002: not stored, not sent to the AI). */
  sender?: string | null;
  /** On-device filter hits (spec 003); can never lower a risk. */
  deviceHits?: string[];
};

/**
 * Checks a message (pasted, or masked by the background task). Never throws: failures come back
 * as `could_not_check` (or `wait` when over the limit), so no screen or alert can show a risk the
 * server did not give. An unknown token (for example after the server's data was reset)
 * registers once and retries once.
 */
export async function checkText(text: string, lang: Lang, opts: CheckOptions = {}): Promise<CheckOutcome> {
  const body = {
    text,
    origin: opts.origin ?? 'paste',
    lang,
    ...(opts.sender ? { sender: opts.sender } : {}),
    ...(opts.deviceHits?.length ? { device_hits: opts.deviceHits } : {}),
  };
  try {
    const token = await ensureDevice(lang);
    const first = checkOutcome(await post('/app/check', body, token));
    if (first.kind !== 'register_again') return first;

    await SecureStore.deleteItemAsync(TOKEN_KEY, STORE_OPTIONS);
    const fresh = await register(lang);
    const second = checkOutcome(await post('/app/check', body, fresh));
    return second.kind === 'register_again' ? { kind: 'could_not_check' } : second;
  } catch (error) {
    return checkOutcome({ error });
  }
}

// --- Spec 007: complaints (contracts/app-complaints.md) ---------------------------------------

/** A complaint call's result. `notice` is the server's own text in the user's language. */
export type ComplaintResult<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; notice: string | null; body: unknown };

async function complaintCall<T>(
  lang: Lang,
  method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  path: string,
  body: unknown,
  accept: (v: unknown) => v is T,
  okStatus: number[] = [200, 201]
): Promise<ComplaintResult<T>> {
  try {
    const token = await ensureDevice(lang);
    const res = await request(method, path, body, token);
    if (okStatus.includes(res.status) && accept(res.body)) return { ok: true, data: res.body };
    const notice =
      typeof res.body === 'object' && res.body !== null && typeof (res.body as { notice?: unknown }).notice === 'string'
        ? (res.body as { notice: string }).notice
        : null;
    return { ok: false, status: res.status, notice, body: res.body };
  } catch {
    return { ok: false, status: 0, notice: null, body: null };
  }
}

const anything = (_v: unknown): _v is null => true;

export function startComplaint(
  lang: Lang,
  checkId: number,
  followups: Record<string, boolean>,
  departments: string[] | null = null
): Promise<ComplaintResult<ComplaintView>> {
  return complaintCall(lang, 'POST', '/app/complaints', { check_id: checkId, followups, departments }, isComplaintView);
}

/** One helper turn. Free text is masked on the phone first (constitution V). */
export function answerComplaint(
  lang: Lang,
  view: ComplaintView,
  body: AnswerBody
): Promise<ComplaintResult<ComplaintView>> {
  return complaintCall(
    lang,
    'POST',
    `/app/complaints/${view.complaint_id}/answer`,
    maskAnswer(body, view.fields),
    isComplaintView
  );
}

export function putComplaintFields(
  lang: Lang,
  view: ComplaintView,
  values: Record<string, string | number | boolean>
): Promise<ComplaintResult<ComplaintView>> {
  const fields: ComplaintField[] = view.fields;
  return complaintCall(
    lang,
    'PUT',
    `/app/complaints/${view.complaint_id}/fields`,
    { values: maskValues(values, fields) },
    isComplaintView
  );
}

export function reviewComplaint(lang: Lang, complaintId: number): Promise<ComplaintResult<ReviewView>> {
  return complaintCall(lang, 'POST', `/app/complaints/${complaintId}/review`, undefined, isReviewView);
}

/** Identity is never masked and never sent to the AI; the server stores it encrypted. */
export function putIdentity(lang: Lang, complaintId: number, identity: Identity): Promise<ComplaintResult<null>> {
  return complaintCall(lang, 'PUT', `/app/complaints/${complaintId}/identity`, identity, anything, [204]);
}

export function submitComplaint(
  lang: Lang,
  complaintId: number,
  draftHash: string
): Promise<ComplaintResult<Submitted>> {
  return complaintCall(
    lang,
    'POST',
    `/app/complaints/${complaintId}/submit`,
    { draft_hash: draftHash, approve: true },
    isSubmitted
  );
}

export function discardComplaint(lang: Lang, complaintId: number): Promise<ComplaintResult<null>> {
  return complaintCall(lang, 'DELETE', `/app/complaints/${complaintId}`, undefined, anything, [204]);
}

export function listDepartments(lang: Lang): Promise<ComplaintResult<Department[]>> {
  const isList = (v: unknown): v is Department[] => Array.isArray(v);
  return complaintCall(lang, 'GET', `/app/departments?lang=${lang}`, undefined, isList);
}

/** One complaint in "My reports" (spec 007 FR-035): status only, no notes, no AI summary. */
export type MyReport = {
  ref_no: string;
  submitted_at: string;
  scam_type_label: string | null;
  departments: string[];
  status: 'received' | 'looking' | 'action' | 'closed';
  status_text: string;
  details_deleted: boolean;
};

export function listReports(lang: Lang): Promise<ComplaintResult<MyReport[]>> {
  const isList = (v: unknown): v is MyReport[] => Array.isArray(v);
  return complaintCall(lang, 'GET', `/app/reports?lang=${lang}`, undefined, isList);
}

/** One step of a report's progress; `at` is null until the desk reaches it. */
export type ReportStep = {
  status: MyReport['status'];
  text: string;
  at: string | null;
  done: boolean;
  current: boolean;
};

/** One report opened from "My reports": still read-only, never notes or the AI summary. */
export type ReportDetail = MyReport & {
  steps: ReportStep[];
  statement_local: string | null;
  statement_en: string | null;
  advice: string | null;
  wait_advice: string;
};

function isReportDetail(v: unknown): v is ReportDetail {
  const d = v as Partial<ReportDetail> | null;
  return typeof d === 'object' && d !== null && typeof d.ref_no === 'string' && Array.isArray(d.steps);
}

export function getReport(lang: Lang, refNo: string): Promise<ComplaintResult<ReportDetail>> {
  return complaintCall(lang, 'GET', `/app/reports/${encodeURIComponent(refNo)}?lang=${lang}`, undefined, isReportDetail);
}

/**
 * "Delete my data" on the server (`DELETE /app/me`): this install, its checks, its unfinished
 * complaints, the family contact, and the name, NIC and phone on complaints already sent. The
 * token then stops working, so the phone forgets it. True when the server holds nothing more of
 * this install: it deleted it, it does not know the token (401), or the phone never registered.
 */
export async function deleteMyData(): Promise<boolean> {
  try {
    const token = await SecureStore.getItemAsync(TOKEN_KEY, STORE_OPTIONS);
    if (!token) return true;
    const res = await request('DELETE', '/app/me', undefined, token);
    if (res.status !== 204 && res.status !== 401) return false;
    await SecureStore.deleteItemAsync(TOKEN_KEY, STORE_OPTIONS);
    return true;
  } catch {
    return false;
  }
}

// --- Family alert (backend app/api/family.py) --------------------------------------------------

/**
 * Reading or saving the family contact with a token the server does not know (for example after
 * the server's data was reset): register once and try once more, as `checkText` does. A new
 * registration is a new app user, so it has no contact yet, which is what the server then says.
 */
async function familyCall(lang: Lang, method: 'GET' | 'PUT', body: unknown): Promise<ComplaintResult<FamilyView>> {
  const first = await complaintCall(lang, method, '/app/me/family-contact', body, isFamilyView);
  if (first.ok || first.status !== 401) return first;
  try {
    await SecureStore.deleteItemAsync(TOKEN_KEY, STORE_OPTIONS);
    await register(lang);
  } catch {
    return first;
  }
  return complaintCall(lang, method, '/app/me/family-contact', body, isFamilyView);
}

/** The person this install chose to be told by email, and whether the server can send email. */
export function getFamilyContact(lang: Lang): Promise<ComplaintResult<FamilyView>> {
  return familyCall(lang, 'GET', undefined);
}

/** Saves the contact. The server sends them a first email and saves only if that worked. */
export function saveFamilyContact(lang: Lang, name: string, email: string): Promise<ComplaintResult<FamilyView>> {
  return familyCall(lang, 'PUT', { name, email, lang });
}

export function removeFamilyContact(lang: Lang): Promise<ComplaintResult<null>> {
  return complaintCall(lang, 'DELETE', '/app/me/family-contact', undefined, anything, [204]);
}

/**
 * The user said they clicked, shared a code or paid: the server emails the family contact, if
 * there is one. Nothing on the screen waits for this or depends on it.
 */
export async function tellFamily(lang: Lang, checkId: number, acted: 'clicked' | 'shared' | 'paid'): Promise<void> {
  await complaintCall(lang, 'POST', `/app/checks/${checkId}/family-alert`, { acted, lang }, anything, [202]);
}
