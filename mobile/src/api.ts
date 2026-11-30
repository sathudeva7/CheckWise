// The app's calls to the backend (spec 002; contracts/app-api.md; spec 003 for iPhone).
// No sign-in: the first call registers this install and keeps the device token in secure storage
// (Android's Keystore; the iPhone keychain). The server keeps only a hash of it.
import Constants from 'expo-constants';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import { API_URL, CHECK_TIMEOUT_MS } from './config';
import type { Lang } from './i18n';
import { type CheckOutcome, checkOutcome } from './verdictView';

const TOKEN_KEY = 'suraksha_device_token';

/** Where a checked message came from (contracts/app-api.md `origin`). */
export type CheckOrigin = 'paste' | 'share' | 'sms' | 'whatsapp' | 'viber';

/**
 * On iPhone the token lives in a keychain item shared with the "Check message" action, so both use
 * one install (spec 003 data-model.md "Keychain item": service `suraksha` + `:no-auth`, account
 * `suraksha_device_token`, access group `<TeamID>.lk.surakshapay.shared`). Android keeps the
 * default options, so existing installs keep their token.
 */
const IOS_TEAM_ID = Constants.expoConfig?.ios?.appleTeamId;
const STORE_OPTIONS: SecureStore.SecureStoreOptions | undefined =
  Platform.OS === 'ios'
    ? {
        keychainService: 'suraksha',
        accessGroup: IOS_TEAM_ID ? `${IOS_TEAM_ID}.lk.surakshapay.shared` : undefined,
      }
    : undefined;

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
  const res = await post('/app/devices', { platform: Platform.OS === 'ios' ? 'ios' : 'android', lang });
  const token = (res.body as { device_token?: unknown } | null)?.device_token;
  if (res.status !== 201 || typeof token !== 'string') {
    throw new Error(`registration failed (${res.status})`);
  }
  await SecureStore.setItemAsync(TOKEN_KEY, token, STORE_OPTIONS);
  return token;
}

/** The stored device token, registering this install first if there is none. */
export async function ensureDevice(lang: Lang): Promise<string> {
  return (await SecureStore.getItemAsync(TOKEN_KEY, STORE_OPTIONS)) ?? register(lang);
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
