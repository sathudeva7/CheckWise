// Copies generated and shared files into the iPhone target folders before every iOS build
// (spec 003 T005; contracts/check-message-action.md; research R1 results).
//
// Runs before `expo run:ios` (the `ios` script) and on EAS Build (`eas-build-post-install`).
// Everything it writes is listed in mobile/.gitignore: edit the sources, never the copies.
//
// - targets/check-message/Core/ is copied to targets/message-filter/Core/ (when both exist):
//   EAS (Xcode 26) does not follow symlinked folders, so the SMS filter gets a real copy.
// - assets/device-patterns.json (built from backend rules.py and redact.py) is copied into each
//   target that exists, so the action and the filter run the same exported patterns.
// - notice-strings.json is written into each target with the notification texts the action needs
//   when it has no server reply, taken from src/i18n/strings.json.
//
// Targets that do not exist yet are skipped, so the script is safe to run at any stage. While the
// on-device filter is not built (spec 003 T062), a missing export or notice text is a warning; make
// both errors again when the action starts using them (T027 / T034).
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const targets = join(root, 'targets');
const CHECK = join(targets, 'check-message');
const FILTER = join(targets, 'message-filter');
const NOTICE_KEYS = ['ios_could_not_check', 'v_rule'];
const LANGS = ['en', 'si', 'ta'];

const present = [CHECK, FILTER].filter((dir) => existsSync(dir));
const log = (msg) => console.log(`[sync-ios-resources] ${msg}`);

// 1. Shared Swift core: a real copy, never a symlink.
const core = join(CHECK, 'Core');
if (existsSync(core) && existsSync(FILTER)) {
  const copy = join(FILTER, 'Core');
  rmSync(copy, { recursive: true, force: true });
  cpSync(core, copy, { recursive: true });
  log('copied check-message/Core to message-filter/Core');
}

// 2. The exported on-device patterns.
const patterns = join(root, 'assets', 'device-patterns.json');
for (const dir of present) {
  if (!existsSync(patterns)) {
    log('WARNING: assets/device-patterns.json does not exist yet (built in spec 003 US2); skipped');
    break;
  }
  cpSync(patterns, join(dir, 'device-patterns.json'));
  log(`copied device-patterns.json to ${dir.slice(targets.length + 1)}`);
}

// 3. Notification fallback texts for the action.
if (existsSync(CHECK)) {
  const strings = JSON.parse(readFileSync(join(root, 'src', 'i18n', 'strings.json'), 'utf8'));
  const notice = {};
  const missing = [];
  for (const lang of LANGS) {
    notice[lang] = {};
    for (const key of NOTICE_KEYS) {
      const value = strings[lang]?.[key];
      if (typeof value !== 'string' || value.trim() === '') missing.push(`${lang}.${key}`);
      else notice[lang][key] = value;
    }
  }
  if (missing.length > 0) {
    log(`WARNING: notice strings not written yet; missing ${missing.join(', ')}`);
  } else {
    mkdirSync(CHECK, { recursive: true });
    writeFileSync(join(CHECK, 'notice-strings.json'), `${JSON.stringify(notice, null, 2)}\n`);
    log('wrote check-message/notice-strings.json');
  }
}

if (present.length === 0) log('no iPhone targets yet; nothing to copy');
