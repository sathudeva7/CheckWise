// The background task `SurakshaIncoming` (spec 003 research R1). Android's notification listener
// starts it for every message from a watched app, and with `kind: "retry"` when the network
// comes back. It runs whether the app is open, in the background or swiped away.
import { checkText } from '../api';
import { classifierFlags } from '../filter/model';
import { stringsFor } from '../i18n';
import { appNameFor } from '../state';
import {
  cancelAlert,
  isContactLookupAllowed,
  isSavedContact,
  postAlert,
} from '../../modules/notification-listener';
import { appStore } from './appStore';
import { type Deps, handleIncoming, type Incoming, retryWaiting } from './process';

export const TASK_NAME = 'SurakshaIncoming';

export function liveDeps(): Deps {
  return {
    store: appStore,
    check: (masked, opts) =>
      checkText(masked, opts.lang, { origin: opts.origin, sender: opts.sender, deviceHits: opts.hits }),
    alerts: { post: postAlert, cancel: cancelAlert },
    strings: (lang) => stringsFor(lang),
    appName: appNameFor,
    contacts: { allowed: isContactLookupAllowed, isSaved: isSavedContact },
    classify: classifierFlags,
    now: Date.now,
  };
}

type TaskData = Incoming | { kind: 'retry' };

export async function surakshaIncoming(data: TaskData): Promise<void> {
  await appStore.load();
  const deps = liveDeps();
  // Messages that could not be checked before go first, so they keep their order.
  await retryWaiting(deps);
  if (data.kind === 'message') await handleIncoming(data, deps);
}
