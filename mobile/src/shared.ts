// The App Group shared with the iPhone "Check message" action (spec 003 data-model.md "App
// Group"). The app writes the settings the action needs and reads the scams it found. No-ops off
// iPhone. Kept apart from iphoneFound.ts so the parser is tested without native modules.
import { ExtensionStorage } from '@bacons/apple-targets';
import { Platform } from 'react-native';

import type { FoundScam } from './alerts/store';
import type { Lang } from './i18n';
import { parseFound } from './iphoneFound';

const APP_GROUP = 'group.lk.surakshapay.app';
const storage = Platform.OS === 'ios' ? new ExtensionStorage(APP_GROUP) : null;

/** Found scams for Home; empty off iPhone or if the App Group cannot be read. */
export function readIphoneFound(now: number = Date.now()): FoundScam[] {
  if (!storage) return [];
  try {
    return parseFound(storage.get('found'), now);
  } catch {
    return [];
  }
}

/** The language for the action's notices, and "Pause warnings" (the action then checks nothing). */
export function setSharedSettings(lang: Lang, paused: boolean): void {
  if (!storage) return;
  try {
    storage.set('lang', lang);
    storage.set('paused', paused ? 'true' : 'false');
  } catch {
    // The action falls back to English and not paused.
  }
}

/** "Delete my data": the found scams and the masked messages waiting for a retry. */
export function clearShared(): void {
  if (!storage) return;
  for (const key of ['found', 'waiting', 'inbox']) {
    try {
      storage.remove(key);
    } catch {
      // Nothing to remove.
    }
  }
}
