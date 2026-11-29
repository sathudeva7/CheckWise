// The app's calls to the backend (spec 002; contracts/app-api.md).
// No sign-in: the first call registers this install and keeps the device token in Android's
// Keystore-backed secure storage. The server keeps only a hash of it.
import * as SecureStore from 'expo-secure-store';

import { API_URL, CHECK_TIMEOUT_MS } from './config';
import type { Lang } from './i18n';
import { type CheckOutcome, checkOutcome } from './verdictView';

const TOKEN_KEY = 'suraksha_device_token';

type HttpResult = { status: number; body: unknown };

async function post(path: string, body: unknown, token?: string): Promise<HttpResult> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), CHECK_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        ...(token ? { authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const json: unknown = await res.json().catch(() => null);
    return { status: res.status, body: json };
  } finally {
    clearTimeout(timer);
  }
}

async function register(lang: Lang): Promise<string> {
  const res = await post('/app/devices', { platform: 'android', lang });
  const token = (res.body as { device_token?: unknown } | null)?.device_token;
  if (res.status !== 201 || typeof token !== 'string') {
    throw new Error(`registration failed (${res.status})`);
  }
  await SecureStore.setItemAsync(TOKEN_KEY, token);
  return token;
}

/** The stored device token, registering this install first if there is none. */
export async function ensureDevice(lang: Lang): Promise<string> {
  return (await SecureStore.getItemAsync(TOKEN_KEY)) ?? register(lang);
}

export type CheckOptions = {
  origin?: 'paste' | 'sms' | 'whatsapp' | 'viber' | 'share';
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

    await SecureStore.deleteItemAsync(TOKEN_KEY);
    const fresh = await register(lang);
    const second = checkOutcome(await post('/app/check', body, fresh));
    return second.kind === 'register_again' ? { kind: 'could_not_check' } : second;
  } catch (error) {
    return checkOutcome({ error });
  }
}
