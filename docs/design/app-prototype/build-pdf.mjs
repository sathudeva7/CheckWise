// Builds a static, printable walkthrough of the prototype from Main.dc.html.
// Usage: node build-pdf.mjs Main.dc.html walkthrough.html (then print it with Chrome; see README.md)
import { readFileSync, writeFileSync } from 'node:fs';

const [src, out] = process.argv.slice(2);
const dc = readFileSync(src, 'utf8');
const between = (s, a, b) => {
  const i = s.indexOf(a);
  const j = s.indexOf(b, i + a.length);
  if (i < 0 || j < 0) throw new Error('marker not found: ' + a);
  return s.slice(i + a.length, j);
};
const helmet = between(dc, '<helmet>', '</helmet>');
const root = between(dc, '</helmet>', '</x-dc>');
const scriptOpen = dc.indexOf('data-dc-script');
const classSrc = dc.slice(dc.indexOf('>', scriptOpen) + 1, dc.indexOf('</script>', scriptOpen));

const PAGES = [
  { g: 'First run', title: 'Choose language', cap: 'Shown once, written in all three scripts so anyone can pick.', st: { screen: 'lang' }, single: true },
  { g: 'First run', title: 'What the app reads', cap: 'A plain-language disclosure before any permission: what is read, what stays on the phone, what is checked online. The app promises never to ask for an OTP.', st: { screen: 'privacy' } },
  { g: 'First run', title: 'Turn on Notification access', cap: 'Android’s own settings screen does the switching. We explain the system warning before the user sees it.', st: { screen: 'access' } },
  { g: 'First run', title: 'Choose apps to watch', cap: 'Only apps the user switches on are read. SMS and WhatsApp are on by default.', st: { screen: 'apps' } },
  { g: 'First run', title: 'Keep the warnings working', cap: 'Some phone makers stop background apps. We ask to be excluded from battery optimisation.', st: { screen: 'battery' } },
  { g: 'Home', title: 'Home', cap: 'Watching status, how many messages stayed on the phone, a manual check, recent checks and the user’s reports.', st: { screen: 'home' } },
  { g: 'Automatic alert', title: 'A scam SMS arrives', cap: 'High risk: the app posts its own heads-up alert a second or two after the SMS, before the user taps the link.', st: { screen: 'home', notif: 'high', scen: 'high' } },
  { g: 'Automatic alert', title: 'A suspicious WhatsApp message', cap: 'Medium risk: a quiet notification. Low risk gets no notification at all.', st: { screen: 'home', notif: 'medium', scen: 'medium' } },
  { g: 'Automatic alert', title: 'Verdict: High', cap: 'Risk, scam type, each warning sign with the exact words from the message, what to do, and a way into the emergency flow.', st: { screen: 'verdict', scen: 'high', seenHigh: true } },
  { g: 'Automatic alert', title: 'Verdict: Medium', cap: 'Advice only. A report is offered for High risk.', st: { screen: 'verdict', scen: 'medium' } },
  { g: 'Automatic alert', title: 'Verdict: Low', cap: 'The app never calls a message “safe”. It says no obvious signs were found, and that this is not proof.', st: { screen: 'verdict', scen: 'low' } },
  { g: 'Automatic alert', title: 'When the AI is unavailable', cap: 'If Gemini fails or takes longer than 8 seconds, the verdict comes from rules alone and says so.', st: { screen: 'verdict', scen: 'high', basic: true } },
  { g: 'Manual check', title: 'Check a message', cap: 'Paste a message, or share one from any app. This is the main path on iPhone.', st: { screen: 'paste' } },
  { g: 'Manual check', title: 'Checking', cap: 'The verdict comes back in the same request, within 8 seconds.', st: { screen: 'checking' } },
  { g: 'Manual check', title: 'Verdict for a pasted message', cap: 'A WhatsApp account takeover attempt. The 6-digit code was removed on the phone before the check.', st: { screen: 'verdict', scen: 'paste' } },
  { g: 'Emergency', title: 'I clicked the link', cap: 'Any of “I clicked”, “I shared a code” or “I paid” makes it Critical. The bank call always comes first, then the report.', st: { screen: 'emergency', scen: 'high', acted: 'clicked' } },
  { g: 'Report', title: 'Your details for this complaint', cap: 'No account and no sign-in. Name, NIC and phone are asked for only when filing, and sent only with the approved complaint.', st: { screen: 'details', scen: 'high', acted: 'clicked', reportFrom: 'emergency' } },
  { g: 'Report', title: 'Check and approve', cap: 'The filing agent drafts the complaint. Nothing is sent until the user approves the final text.', st: { screen: 'draft', scen: 'high', acted: 'clicked', called: true, reportFrom: 'emergency' } },
  { g: 'Report', title: 'My reports', cap: 'Each complaint with its reference number and status.', st: { screen: 'reports', filed: true } },
  { g: 'Settings', title: 'Settings', cap: 'Change watched apps, pause warnings, change language, see or delete your data.', st: { screen: 'settings' } },
  { g: 'Settings', title: 'Notification access turned off', cap: 'If the phone or the user turns access off, Home says so plainly and offers to turn it back on.', st: { screen: 'home', accessOff: true } },
  { g: 'Settings', title: 'Delete my data', cap: 'States exactly what is deleted on the phone and on the server, and that complaints already sent to an authority cannot be withdrawn.', st: { screen: 'delete' } }
];

const runtime = `
class DCLogic {
  constructor(props) { this.props = props || {}; this.state = {}; }
  setState(o) { Object.assign(this.state, typeof o === 'function' ? o(this.state) : o); }
  forceUpdate() {}
}
${classSrc}
const HOLE = /\\{\\{\\s*([^}]*?)\\s*\\}\\}/g;
function lookup(scope, path) {
  path = path.trim();
  if (path === 'true') return true;
  if (path === 'false') return false;
  if (/^-?\\d+(\\.\\d+)?$/.test(path)) return Number(path);
  let cur = scope;
  for (const k of path.split('.')) { if (cur == null) return undefined; cur = cur[k]; }
  return cur;
}
function interp(str, scope) {
  const m = str.match(/^\\s*\\{\\{\\s*([^}]*?)\\s*\\}\\}\\s*$/);
  if (m) return lookup(scope, m[1]);
  return str.replace(HOLE, (_, p) => { const v = lookup(scope, p); return v == null ? '' : String(v); });
}
function render(node, scope, parent) {
  for (const ch of node.childNodes) {
    if (ch.nodeType === 3) { const v = interp(ch.nodeValue, scope); parent.appendChild(document.createTextNode(v == null ? '' : String(v))); continue; }
    if (ch.nodeType !== 1) continue;
    const tag = ch.localName;
    if (tag === 'sc-if') { if (interp(ch.getAttribute('value'), scope)) render(ch, scope, parent); continue; }
    if (tag === 'sc-for') {
      const list = interp(ch.getAttribute('list'), scope) || [];
      const as = ch.getAttribute('as') || 'item';
      list.forEach((it, i) => render(ch, Object.assign({}, scope, { [as]: it, $index: i }), parent));
      continue;
    }
    if (ch.namespaceURI === 'http://www.w3.org/2000/svg') { parent.appendChild(document.importNode(ch, true)); continue; }
    const el = document.createElement(tag);
    for (const a of ch.attributes) {
      if (a.name.startsWith('on') || a.name.startsWith('hint-')) continue;
      const v = interp(a.value, scope);
      if (v === false || v == null) continue;
      el.setAttribute(a.name, String(v));
    }
    if (tag === 'textarea') { el.textContent = String(interp(ch.getAttribute('value') || '', scope) || ''); el.removeAttribute('value'); }
    render(ch, scope, el);
    parent.appendChild(el);
  }
}
const tpl = document.getElementById('tpl').content;
function shot(st, lang) {
  const c = new Component({ startLang: lang });
  Object.assign(c.state, st, { lang: lang });
  const box = document.createElement('div');
  render(tpl, c.renderVals(), box);
  const phone = box.querySelector(':scope > div > div');
  phone.classList.add('phone');
  return phone;
}
const PAGES = ${JSON.stringify(PAGES)};
const LANGS = [['en', 'English'], ['si', 'සිංහල · Sinhala (draft)'], ['ta', 'தமிழ் · Tamil (draft)']];
const total = PAGES.length + 1;
const main = document.getElementById('pages');
PAGES.forEach((p, i) => {
  const sec = document.createElement('section');
  sec.className = 'page';
  const head = document.createElement('header');
  head.innerHTML = '<p class="kicker"></p><h2></h2><p class="cap"></p>';
  head.querySelector('.kicker').textContent = p.g;
  head.querySelector('h2').textContent = p.title;
  head.querySelector('.cap').textContent = p.cap;
  sec.appendChild(head);
  const row = document.createElement('div');
  row.className = 'shots';
  (p.single ? [['en', 'All languages']] : LANGS).forEach(([code, label]) => {
    const fig = document.createElement('figure');
    const fc = document.createElement('figcaption');
    fc.textContent = label;
    const sc = document.createElement('div');
    sc.className = 'scaler';
    sc.appendChild(shot(p.st, code));
    fig.appendChild(fc);
    fig.appendChild(sc);
    row.appendChild(fig);
  });
  sec.appendChild(row);
  const foot = document.createElement('footer');
  foot.textContent = 'Suraksha-Pay · Android app prototype · design draft, 27 Nov 2026 · ' + (i + 2) + ' / ' + total;
  sec.appendChild(foot);
  main.appendChild(sec);
});
document.getElementById('cover-total').textContent = String(total);
// Give each page its own height, tall enough for its longest screen (CSS named pages).
const pageRules = document.createElement('style');
document.head.appendChild(pageRules);
function sizePages() {
  let css = '';
  document.querySelectorAll('#pages > .page').forEach((sec, i) => {
    sec.style.height = 'auto';
    const h = Math.max(1060, Math.ceil(sec.scrollHeight));
    sec.style.height = h + 'px';
    sec.style.page = 'p' + i;
    css += '@page p' + i + ' { size: 1500px ' + h + 'px; margin: 0; }\\n';
  });
  pageRules.textContent = css;
}
sizePages();
if (document.fonts) document.fonts.ready.then(sizePages);
`;

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Suraksha-Pay Android app prototype</title>
${helmet}
<style>
@page { size: 1500px 1060px; margin: 0; }
html, body { margin: 0; background: #FFFFFF; }
body { font-family: 'Noto Sans', 'Noto Sans Sinhala', 'Noto Sans Tamil', 'Sinhala Sangam MN', 'Tamil Sangam MN', system-ui, sans-serif; color: #101828; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 1500px; height: 1060px; box-sizing: border-box; padding: 48px 64px 72px; display: flex; flex-direction: column; gap: 24px; page-break-after: always; break-after: page; overflow: hidden; position: relative; background: #F2F4F7; }
.page header { display: flex; flex-direction: column; gap: 6px; max-width: 1100px; }
.kicker { margin: 0; font-size: 15px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: #0B4F9C; }
.page h2 { margin: 0; font-size: 34px; line-height: 1.2; }
.cap { margin: 0; font-size: 18px; line-height: 1.5; color: #344054; }
.shots { display: flex; gap: 48px; justify-content: center; align-items: flex-start; }
figure { margin: 0; display: flex; flex-direction: column; align-items: center; gap: 10px; }
figcaption { font-size: 15px; font-weight: 700; color: #475467; }
footer { position: absolute; left: 64px; right: 64px; bottom: 20px; font-size: 13px; color: #667085; }
.phone { height: auto !important; }
.phone > div { height: auto !important; min-height: 844px; }
.phone > div > div:last-child { flex: none !important; }
.phone .screen { position: relative !important; overflow: visible !important; min-height: 776px; }
.cover { background: #0B4F9C; color: #FFFFFF; padding: 96px 112px; gap: 28px; justify-content: center; }
.cover h1 { margin: 0; font-size: 64px; line-height: 1.1; }
.cover .sub { margin: 0; font-size: 24px; line-height: 1.5; color: #D6E4F7; max-width: 1100px; }
.cover .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 32px 64px; margin-top: 24px; max-width: 1200px; }
.cover h3 { margin: 0 0 8px; font-size: 20px; }
.cover p, .cover li { font-size: 18px; line-height: 1.55; color: #E8F0FB; margin: 0; }
.cover ul { margin: 0; padding-left: 22px; }
.cover .note { background: #FFFAEB; color: #7A2E0E; border-radius: 16px; padding: 20px 24px; max-width: 1200px; }
.cover .note p { color: #7A2E0E; }
.cover footer { color: #D6E4F7; left: 112px; }
</style>
</head>
<body>
<section class="page cover">
<p class="kicker" style="color: #D6E4F7">Design prototype · Android</p>
<h1>Suraksha-Pay</h1>
<p class="sub">An app that warns Sri Lankans in Sinhala, Tamil or English when an SMS or WhatsApp message they just received is a scam, and tells them exactly what to do next.</p>
<div class="grid">
<div><h3>How it works</h3><p>With the user’s permission, the app reads new notifications from the apps they choose. A filter on the phone keeps ordinary messages on the phone. Suspicious messages have codes and card numbers removed, then Gemini checks them. A scam gets an alert before the user taps the link.</p></div>
<div><h3>How to read this document</h3><p>Each page shows one screen in English, Sinhala and Tamil, side by side. Long screens are shown at full length, as if scrolled. The flows covered:</p>
<ul><li>First run and permissions</li><li>Automatic alert and the verdict screen</li><li>Manual check by paste or share</li><li>Emergency flow and reporting to authorities</li><li>Settings and deleting your data</li></ul></div>
</div>
<div class="note"><p><b>Draft.</b> The Sinhala and Tamil text has not yet been reviewed by a native speaker. Banks, links, numbers and messages are fictional. This shows the design, not the working app.</p></div>
<footer>Suraksha-Pay · Android app prototype · design draft, 27 Nov 2026 · 1 / <span id="cover-total"></span></footer>
</section>
<main id="pages"></main>
<template id="tpl">${root}</template>
<script>${runtime}</script>
</body>
</html>`;

writeFileSync(out, html);
console.log('wrote', out, html.length, 'bytes');
