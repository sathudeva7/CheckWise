// Reads the iPhone inbox from the App Group (spec 003 FR-027, temporary). Kept apart from
// inbox.ts so the parser can be tested without native modules.
import { ExtensionStorage } from '@bacons/apple-targets';
import { Platform } from 'react-native';

import type { CapturedNotification } from '../modules/notification-listener';
import { parseInbox } from './inbox';

const APP_GROUP = 'group.lk.surakshapay.app';

/** The saved messages as Home rows; always empty off iPhone or if the App Group cannot be read. */
export function readInbox(now: number = Date.now()): CapturedNotification[] {
  if (Platform.OS !== 'ios') return [];
  try {
    return parseInbox(new ExtensionStorage(APP_GROUP).get('inbox'), now);
  } catch {
    return [];
  }
}
