// Runs the iPhone filter bundle in Apple's JavaScriptCore (the engine the "Check message" action
// uses) and checks it decides every exported sample exactly as Node does (spec 003 research R13).
// macOS only: JavaScriptCore is reached through `osascript -l JavaScript`.
//   node scripts/check-ios-filter.mjs        (or: pnpm check:ios-filter)
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { buildFilterBundle } from './build-ios-filter.mjs';

if (process.platform !== 'darwin') {
  console.log('[check-ios-filter] skipped: needs macOS (JavaScriptCore)');
  process.exit(0);
}

const { decide } = await import('../src/filter/decide.ts');
const { classifierLevel } = await import('../src/filter/model.ts');
const patterns = (await import('../src/filter/patterns.ts')).default;
const classifier = (await import('../src/filter/classifier.ts')).default;

const texts = [...patterns.samples.map((s) => s.text), ...classifier.samples.map((s) => s.text)];
const expected = texts.map((text) => JSON.stringify(decide(text, classifierLevel(text))));

const harness = `
var texts = ${JSON.stringify(texts)};
var expected = ${JSON.stringify(expected)};
var fails = [];
var t0 = Date.now();
for (var i = 0; i < texts.length; i++) {
  var got = SurakshaFilter.check(texts[i]);
  if (got !== expected[i]) fails.push(texts[i].slice(0, 50));
}
JSON.stringify({ n: texts.length, fails: fails, ms: (Date.now() - t0) / texts.length });
`;

const dir = mkdtempSync(join(tmpdir(), 'ios-filter-'));
try {
  const file = join(dir, 'run.js');
  writeFileSync(file, `${buildFilterBundle()}\n${harness}`);
  const result = JSON.parse(execFileSync('osascript', ['-l', 'JavaScript', file], { encoding: 'utf8' }));
  console.log(
    `[check-ios-filter] JavaScriptCore: ${result.n} samples, ${result.fails.length} different, ` +
      `${result.ms.toFixed(2)} ms per message`
  );
  if (result.fails.length > 0) {
    for (const f of result.fails) console.log(`  different: ${f}`);
    process.exit(1);
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
