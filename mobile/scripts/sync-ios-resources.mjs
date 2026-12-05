// Writes the generated files the iPhone targets need before every iOS build (spec 003 T005, T063;
// contracts/check-message-action.md; research R1 results, R13).
//
// Runs before `expo run:ios` (the `ios` script) and on EAS Build (`eas-build-post-install`).
// Everything it writes is listed in mobile/.gitignore: edit the sources, never the copies.
//
// - targets/check-message/filter.js: the phone's filter, masking and classifier from src/filter/,
//   packed by build-ios-filter.mjs. The action runs it in JavaScriptCore, so iPhone and Android run
//   the same code (exported from rules.py, extract.py, redact.py and the spec 006 model).
// - targets/check-message/notice-strings.json: the texts the action shows before or without a
//   server reply, taken from src/i18n/strings.json (reviewed en, si and ta).
// - targets/check-message/api.json: the API address from EXPO_PUBLIC_API_URL (HTTPS only).
// - targets/check-message/Core/ is copied to targets/message-filter/Core/ when both exist (stretch
//   SMS filter): EAS (Xcode 26) does not follow symlinked folders.
import { cpSync, existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { buildFilterBundle } from './build-ios-filter.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const targets = join(root, 'targets');
const CHECK = join(targets, 'check-message');
const FILTER = join(targets, 'message-filter');
const LANGS = ['en', 'si', 'ta'];
/** Texts the action needs without a reply. `{app}` is filled with the app name below. */
const NOTICE_KEYS = ['auto_flag_title', 'auto_flag_body', 'auto_wait_title', 'auto_wait_body', 'v_rule'];
/** How Android names SMS in the same texts (APP_LABELS.sms.short in src/state.tsx). */
const MESSAGES_APP = 'Messages';
const onEas = process.env.EAS_BUILD === 'true';

const log = (msg) => console.log(`[sync-ios-resources] ${msg}`);
const fail = (msg) => {
  console.error(`[sync-ios-resources] ERROR: ${msg}`);
  process.exit(1);
};

if (!existsSync(CHECK)) {
  log('no targets/check-message; nothing to write');
  process.exit(0);
}

// 1. The filter bundle.
writeFileSync(join(CHECK, 'filter.js'), buildFilterBundle());
log('wrote check-message/filter.js');

// 2. Notification texts.
const strings = JSON.parse(readFileSync(join(root, 'src', 'i18n', 'strings.json'), 'utf8'));
const notice = {};
const missing = [];
for (const lang of LANGS) {
  notice[lang] = {};
  for (const key of NOTICE_KEYS) {
    const value = strings[lang]?.[key];
    if (typeof value !== 'string' || value.trim() === '') missing.push(`${lang}.${key}`);
    else notice[lang][key] = value.replaceAll('{app}', MESSAGES_APP);
  }
}
if (missing.length > 0) fail(`missing notice strings: ${missing.join(', ')}`);
writeFileSync(join(CHECK, 'notice-strings.json'), `${JSON.stringify(notice, null, 2)}\n`);
log('wrote check-message/notice-strings.json');

// 3. The API address. EAS sets EXPO_PUBLIC_API_URL from its environment; locally it may be in
// .env.local or .env (Expo reads those for the app, but this script runs outside Expo).
function readEnvFile(name) {
  const file = join(root, name);
  if (!existsSync(file)) return undefined;
  const line = readFileSync(file, 'utf8')
    .split('\n')
    .find((l) => l.trim().startsWith('EXPO_PUBLIC_API_URL='));
  return line?.split('=').slice(1).join('=').trim().replace(/^["']|["']$/g, '');
}
const apiUrl = (process.env.EXPO_PUBLIC_API_URL ?? readEnvFile('.env.local') ?? readEnvFile('.env') ?? '').replace(
  /\/+$/,
  ''
);
const apiFile = join(CHECK, 'api.json');
if (/^https:\/\/[^\s/]+/.test(apiUrl)) {
  writeFileSync(apiFile, `${JSON.stringify({ url: apiUrl })}\n`);
  log(`wrote check-message/api.json (${apiUrl})`);
} else {
  // Without an HTTPS address the action cannot check anything: it shows "could not check".
  rmSync(apiFile, { force: true });
  const msg = `EXPO_PUBLIC_API_URL is "${apiUrl}", not an HTTPS address; the iPhone action needs one (research R4)`;
  if (onEas) fail(msg);
  log(`WARNING: ${msg}`);
}

// 4. Stretch SMS filter: a real copy of the shared Swift core, never a symlink.
const core = join(CHECK, 'Core');
if (existsSync(core) && existsSync(FILTER)) {
  const copy = join(FILTER, 'Core');
  rmSync(copy, { recursive: true, force: true });
  cpSync(core, copy, { recursive: true });
  log('copied check-message/Core to message-filter/Core');
}
