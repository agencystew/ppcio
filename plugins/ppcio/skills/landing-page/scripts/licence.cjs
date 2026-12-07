// node licence.cjs <command>: the PPC.io licence, checked on this computer.
//   status            prints PRO, TEAM or FREE (and the end date)
//   link [wait]       links this machine to the buyer's account (no key to copy), then as unlock
//   unlock <key>      checks a key, saves it in ~/.ppcio/key and downloads the Pro skills and the library
//   pro [skill] [--dir] puts the full Pro skills in place of their stubs; prints PRO: <SKILL.md> or LOCKED
//   need <part> [site] exits 0 when this part may run, or prints LOCKED and exits 4
//
// A key is "PPCIO-<data>.<signature>". The data is {p: plan, i: key id, x: end date}.
// PPC.io signs it with its private key when Stripe confirms the payment. This file
// holds only the public key, so the check needs no account and no server.
// There is no email and no name in a key.
//
// The free version runs the first look and the audit on one website. Each part
// below needs a licence. A key past its end date counts as FREE.
//
// The Pro skills (plugins/ppcio/tiers.json) are not in the public plugin. It holds a
// short stub for each one, and pro.json names the file of full skills for this version.
// A Pro key downloads that file once into ~/.ppcio/pro, then the full skills go in
// place of the stubs, beside the free skills, so every path between skills works.
// A plugin update brings the stubs back; the next run puts the saved copy back with
// no download.
const fs = require('fs'); const path = require('path'); const os = require('os'); const crypto = require('crypto');
const PUB = 'MCowBQYDK2VwAyEA2erlSOQpdU273OBr6YmXu32Set9UjsLTo9pppk2JU5o=';
const HOME = process.env.PPCIO_HOME || path.join(os.homedir(), '.ppcio');
const KEYFILE = path.join(HOME, 'key'); const SITES = path.join(HOME, 'free-site');
const PAID = { build: 'the page build and the style library', library: 'the full style library', agency: 'agency mode (many clients at once)', review: 'the review screen', pack: 'the go-live pack' };
const BUY = 'Get it at https://ppc.io/pro. After you pay, say "link this machine" here.';

function check(key) {
  const m = String(key || '').trim().match(/^PPCIO-([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)$/);
  if (!m) return { ok: false, why: 'That is not a whole PPC.io key. A key starts with PPCIO- and has a dot in the middle. Copy the whole key from your PPC.io email.' };
  const pub = crypto.createPublicKey({ key: Buffer.from(PUB, 'base64'), format: 'der', type: 'spki' });
  if (!crypto.verify(null, Buffer.from(m[1]), pub, Buffer.from(m[2], 'base64url'))) return { ok: false, why: 'This key did not pass the check. Copy it again from your PPC.io email.' };
  let d; try { d = JSON.parse(Buffer.from(m[1], 'base64url').toString()); } catch (e) { return { ok: false, why: 'This key is damaged. Copy it again from your PPC.io email.' }; }
  if (d.x && new Date(d.x + 'T23:59:59Z') < new Date()) return { ok: false, why: `This licence ended on ${d.x}. Renew it at ppc.io.`, d };
  return { ok: true, d };
}
// A Pro chat-app pack (Claude app, ChatGPT) is made for one buyer after they pay, and it carries
// every Pro skill in full. A chat sandbox has no saved key and no way to link, so that pack is the
// licence there (7 Dec 2026: the Pro pack said FREE and pitched Pro to a paying buyer). The marker
// counts only when every Pro skill is really full: a free install has stubs, so a copied marker opens nothing.
const packIsPro = () => {
  try {
    const root = path.resolve(__dirname, '../../..');
    const mark = JSON.parse(fs.readFileSync(path.join(root, 'pro-pack.json'), 'utf8'));
    const pro = JSON.parse(fs.readFileSync(path.join(root, 'tiers.json'), 'utf8')).pro || [];
    // A chat pack leaves out jobs that need a computer, so a missing Pro skill is fine; a stub is not.
    const text = (s) => { try { return fs.readFileSync(path.join(root, 'skills', s, 'SKILL.md'), 'utf8'); } catch (e) { return null; } };
    const here = pro.map(text).filter((t) => t !== null);
    if (mark.tier !== 'pro') return false;
    if (here.length > 0) return here.every((t) => !t.includes('<!-- ppcio-pro-stub -->'));
    // ChatGPT runs the scripts from ppcio-tools.zip, which holds no SKILL.md. There the Pro scripts themselves
    // are the proof: a free kit's Pro skills are stubs with no scripts, so a copied marker still opens nothing.
    return pro.some((s) => { try { return fs.readdirSync(path.join(root, 'skills', s, 'scripts')).length > 0; } catch (e) { return false; } });
  } catch (e) { return false; }
};
const saved = () => {
  let r = { ok: false };
  try { r = check(fs.readFileSync(KEYFILE, 'utf8')); } catch (e) {}
  if (!r.ok && packIsPro()) return { ok: true, d: { p: 'pro' }, pack: true };
  return r;
};
const plan = r => r.ok ? String(r.d.p || 'pro').toUpperCase() : 'FREE';


// The full library: the server checks the key and answers a link that lasts 10 minutes.
const SERVER = process.env.PPCIO_SERVER || 'https://account.ppc.io';
async function fetchWithRetry(url, init, tries = 2, timeoutMs = 45000) {
  let lastErr;
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(url, { ...init, signal: AbortSignal.timeout(timeoutMs) });
      if (res.status >= 500 && i + 1 < tries) { await new Promise(r => setTimeout(r, 1200)); continue; }
      return res;
    } catch (e) {
      lastErr = e;
      if (i + 1 < tries) await new Promise(r => setTimeout(r, 1200));
    }
  }
  throw lastErr || new Error('network error');
}
async function getLibrary(key) {
  const res = await fetchWithRetry(`${SERVER}/api/public/ppcio/library`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ key }) }, 2, 20000);
  const j = await res.json().catch(() => ({}));
  if (res.status === 403) throw new Error('the server did not accept this key. Check you copied the whole PPCIO-... key from your email.');
  if (res.status === 429) throw new Error('this key downloaded the library too many times this month. Email support@ppc.io');
  if (!res.ok || !j.url) throw new Error(`the library server answered ${res.status}`);
  const lib = path.join(HOME, 'library'); const tmp = path.join(HOME, 'library.download'); const tgz = path.join(HOME, 'library.tar.gz');
  const file = await fetchWithRetry(j.url, {}, 2, 90000); if (!file.ok) throw new Error(`the download answered ${file.status}`);
  fs.mkdirSync(HOME, { recursive: true }); fs.writeFileSync(tgz, Buffer.from(await file.arrayBuffer()));
  fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true });
  require('child_process').execFileSync('tar', ['-xzf', tgz, '-C', tmp]);
  if (!fs.existsSync(path.join(tmp, 'index.json'))) throw new Error('the download was not a library');
  fs.rmSync(lib, { recursive: true, force: true }); fs.renameSync(tmp, lib); fs.rmSync(tgz, { force: true });
  const n = JSON.parse(fs.readFileSync(path.join(lib, 'index.json'), 'utf8')).length;
  console.log(`LIBRARY: the full style library is ready (${n} pages).`);
}

// The Pro skills.
const SKILLS = path.resolve(__dirname, '../..');
const PRO_JSON = path.join(SKILLS, '..', 'pro.json');
const PRO_MARK = '<!-- ppcio-pro-stub -->';
const PRO_HOME = path.join(HOME, 'pro');
const PRO_RE = /^pro\/pro-skills-[0-9a-f]{12}\.tar\.gz$/;
const skillText = (s) => { try { return fs.readFileSync(path.join(SKILLS, s, 'SKILL.md'), 'utf8'); } catch (e) { return ''; } };
const isFull = (s) => { const t = skillText(s); return t !== '' && !t.includes(PRO_MARK); };
const placedFrom = (s) => { try { return fs.readFileSync(path.join(SKILLS, s, '.pro-object'), 'utf8').trim(); } catch (e) { return ''; } };
// A stub, a missing folder, or a full skill placed from an older Pro file. A full skill
// with no .pro-object came with this copy (the private repo) and is never replaced.
const needsPlace = (s, object) => !isFull(s) || (placedFrom(s) !== '' && placedFrom(s) !== object);
function proInfo() {
  try { const j = JSON.parse(fs.readFileSync(PRO_JSON, 'utf8')); return PRO_RE.test(j.object) && Array.isArray(j.skills) ? j : null; } catch (e) { return null; }
}
async function proFile(key, object) {
  const file = path.join(PRO_HOME, path.basename(object));
  if (fs.existsSync(file)) return file;
  const res = await fetchWithRetry(`${SERVER}/api/public/ppcio/pro`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ key, object }) }, 2, 20000);
  const j = await res.json().catch(() => ({}));
  if (res.status === 403) throw new Error('the server did not accept this key. Check you copied the whole PPCIO-... key from your email.');
  if (res.status === 429) throw new Error('this key downloaded PPC.io too many times this month. Email support@ppc.io');
  if (!res.ok || !j.url) throw new Error(`the Pro server answered ${res.status}`);
  const dl = await fetchWithRetry(j.url, {}, 2, 60000); if (!dl.ok) throw new Error(`the download answered ${dl.status}`);
  fs.mkdirSync(PRO_HOME, { recursive: true });
  fs.writeFileSync(file + '.part', Buffer.from(await dl.arrayBuffer())); fs.renameSync(file + '.part', file);
  for (const f of fs.readdirSync(PRO_HOME)) if (f !== path.basename(file) && f.startsWith('pro-skills-')) fs.rmSync(path.join(PRO_HOME, f), { force: true });
  return file;
}
function placePro(file, info) {
  const tmp = fs.mkdtempSync(path.join(SKILLS, '.pro-'));
  try {
    require('child_process').execFileSync('tar', ['-xzf', file, '-C', tmp], { stdio: 'ignore' });
    for (const s of info.skills) {
      const t = (() => { try { return fs.readFileSync(path.join(tmp, s, 'SKILL.md'), 'utf8'); } catch (e) { return ''; } })();
      if (!t || t.includes(PRO_MARK)) throw new Error(`the Pro file has no full ${s} skill`);
    }
    for (const s of info.skills) {
      if (!needsPlace(s, info.object)) continue;
      fs.writeFileSync(path.join(tmp, s, '.pro-object'), info.object + '\n');
      fs.rmSync(path.join(SKILLS, s), { recursive: true, force: true });
      // Two runs at once: the other one may have put this skill in place first.
      try { fs.renameSync(path.join(tmp, s), path.join(SKILLS, s)); } catch (e) { if (needsPlace(s, info.object)) throw e; }
    }
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
}
// pro [skill] [--dir] [--offline]: 0 when the skill (or every Pro skill) is in place, 4 LOCKED, 1 failed.
// --dir prints only the folder (for kit.sh book). --offline never downloads and prints nothing (kit.sh setup).
async function runPro(name, { dir = false, offline = false } = {}) {
  const say = (line) => { if (!offline) (dir ? console.error : console.log)(line); };
  const done = () => { if (name) console.log(dir ? path.join(SKILLS, name) : `PRO: ${path.join(SKILLS, name, 'SKILL.md')}`); else say(`PRO SKILLS: all ${info.skills.length} Pro skills are ready.`); return 0; };
  if (name && !/^[a-z0-9-]+$/.test(name)) { say('Usage: licence.cjs pro [skill] [--dir]'); return 1; }
  const info = proInfo();
  if (!info) {
    // No pro.json: this copy holds every skill in full (the private repo), or it is broken.
    if (name ? isFull(name) : true) { if (name) console.log(dir ? path.join(SKILLS, name) : `PRO: ${path.join(SKILLS, name, 'SKILL.md')}`); return 0; }
    say('PRO NOT DOWNLOADED: this copy of PPC.io has no pro.json. Update PPC.io, then try again.'); return 1;
  }
  if (name && !info.skills.includes(name)) { if (isFull(name)) return done(); say(`PRO NOT DOWNLOADED: ${name} is not a PPC.io skill.`); return 1; }
  const todo = info.skills.filter((s) => needsPlace(s, info.object));
  if (!todo.length) return done();
  const r = saved();
  if (!r.ok) { say(`LOCKED: ${name ? `the ${name} skill comes` : 'the Pro skills come'} with PPC.io Pro. ${BUY}`); return 4; }
  if (offline && !fs.existsSync(path.join(PRO_HOME, path.basename(info.object)))) return 0;
  try { placePro(await proFile(fs.readFileSync(KEYFILE, 'utf8').trim(), info.object), info); }
  catch (e) { say(`PRO NOT DOWNLOADED: ${e.message}. Everything else works now.`); return 1; }
  return done();
}

// Link this machine: no key to copy. The kit asks postclick for a short code and a page link.
// The buyer signs in on that page (Google or an emailed code) and clicks Link this machine.
// "link wait" then gets this machine's own key: the licence with a machine id in it ("m").
// The account page lists each machine and removes it; a removed machine gets 403 on downloads.
const PENDING = path.join(HOME, 'link-pending.json');
const machineName = () => {
  let n = os.hostname().replace(/\.local$/, '');
  try { if (process.platform === 'darwin') n = require('child_process').execFileSync('scutil', ['--get', 'ComputerName'], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim() || n; } catch (e) {}
  return n.replace(/[^\p{L}\p{N} '\u2019._-]/gu, '').slice(0, 60) || 'This computer';
};
function openPage(url) {
  if (process.env.PPCIO_NO_OPEN) return false;
  const cp = require('child_process');
  const [bin, args] = process.platform === 'darwin' ? ['open', [url]] : process.platform === 'win32' ? ['cmd.exe', ['/c', 'start', '', url]] : ['xdg-open', [url]];
  try { const r = cp.spawnSync(bin, args, { stdio: 'ignore', timeout: 5000 }); return r.status === 0; } catch (e) { return false; }
}
async function linkStart() {
  const res = await fetchWithRetry(`${SERVER}/api/public/ppcio/link-start`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: machineName() }) }, 2, 20000);
  const j = await res.json().catch(() => ({}));
  if (res.status === 429) throw new Error('too many link requests from this network. Try again in an hour');
  if (!res.ok || !j.code || !j.url || !j.poll) throw new Error(`the PPC.io server answered ${res.status}`);
  fs.mkdirSync(HOME, { recursive: true });
  const opened = openPage(j.url);
  fs.writeFileSync(PENDING, JSON.stringify({ poll: j.poll, code: j.code, url: j.url, opened, waited: false, until: Date.now() + (j.expires_in || 900) * 1000 }) + '\n', { mode: 0o600 });
  console.log(`LINK: ${j.url}`);
  console.log(`CODE: ${j.code}`);
  console.log(opened ? 'OPENED: the page is open in the browser.' : 'NOT OPENED: give them the link to open.');
  // The buyer sees nothing until the AI app says it: send the message first, then wait.
  // Walkthrough, 7 Dec 2026 (0.10.24 and 0.10.27): agents ran "link wait" in the same turn, so the buyer saw
  // nothing for 105 s. The message has to reach the chat first, and only a finished turn shows it.
  console.log('SEND THIS MESSAGE AS YOUR REPLY AND END YOUR TURN. Do not run "kit.sh link wait" in this turn: they cannot click until they see it. When they say they clicked, run: kit.sh link wait');
  console.log(linkMessage(j.url, j.code, opened));
}
const linkMessage = (url, code, opened) =>
  `**One click turns on PPC.io Pro.** ${opened ? `I opened a page in your browser (or open ${url})` : `Open this page: ${url}`}. Sign in with the email you paid with, check it shows the code **${code}**, and click **Link this machine**.`;
async function linkWait(seconds) {
  let p; try { p = JSON.parse(fs.readFileSync(PENDING, 'utf8')); } catch (e) { console.log('NOT LINKED: no link was started on this machine. Run: kit.sh link'); return 1; }
  // AI apps often chain "link" and "link wait" with no chat message between them. When no page
  // opened, the buyer has seen no link yet, so the first wait is short and WAITING carries the message.
  // Default wait is short: the buyer says they clicked before this runs, so the link is usually there already.
  // A long default held the chat silent for 60 to 105 s (walkthrough, 7 Dec 2026). Pass seconds to wait longer.
  if (seconds === null) seconds = 5;
  if (seconds === null) seconds = 100;
  if (!p.waited) { p.waited = true; try { fs.writeFileSync(PENDING, JSON.stringify(p) + '\n', { mode: 0o600 }); } catch (e) {} }
  const end = Date.now() + seconds * 1000;
  for (;;) {
    let res, j = {};
    try {
      res = await fetchWithRetry(`${SERVER}/api/public/ppcio/link-poll`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ poll: p.poll }) }, 2, 15000);
      j = await res.json().catch(() => ({}));
    } catch (e) { res = { status: 0 }; }
    if (res.status === 200 && j.status === 'linked' && check(j.key).ok) {
      fs.writeFileSync(KEYFILE, j.key.trim() + '\n', { mode: 0o600 }); fs.rmSync(PENDING, { force: true });
      console.log(`LINKED: this machine (${j.name || machineName()}) now has PPC.io Pro, for life. Every agent, every website, the full style library and agency mode.`);
      await runPro(null);
      await getLibrary(j.key.trim()).catch((e) => console.log(`LIBRARY NOT DOWNLOADED: ${e.message}. Run "kit.sh library update" later. Everything else works now.`));
      return 0;
    }
    if (res.status === 410 || res.status === 404) { fs.rmSync(PENDING, { force: true }); console.log('EXPIRED: the link ran out (15 minutes) or was used. Run: kit.sh link'); return 1; }
    if (res.status === 403) { fs.rmSync(PENDING, { force: true }); console.log(`NOT LINKED: ${j.error === 'too_many_machines' ? 'this licence already has 5 machines. Remove one on the account page, then run kit.sh link' : 'the account has no PPC.io Pro'}.`); return 1; }
    if (Date.now() >= end) { console.log(`WAITING: not linked yet. Send this message now, then end your turn. When they say they clicked, run: kit.sh link wait`); console.log(linkMessage(p.url, p.code, p.opened)); return 3; }
    await new Promise((r) => setTimeout(r, 2500));
  }
}

const [cmd, a, b] = process.argv.slice(2);
if (cmd === 'status') {
  const r = saved();
  console.log(r.ok ? (r.d.x ? `${plan(r)} until ${r.d.x}` : `${plan(r)}, for life`) : `FREE${r.why ? ` (${r.why})` : ''}`);
} else if (cmd === 'unlock') {
  const r = check(a);
  if (!r.ok) { console.log(`NOT UNLOCKED: ${r.why}`); process.exit(1); }
  fs.mkdirSync(HOME, { recursive: true }); fs.writeFileSync(KEYFILE, a.trim() + '\n', { mode: 0o600 });
  console.log(`UNLOCKED: PPC.io ${plan(r) === 'TEAM' ? 'Team' : 'Pro'}${r.d.x ? ` until ${r.d.x}` : ', for life'}. Everything is open: every agent, every website, the full style library and agency mode.`);
  (async () => {
    await runPro(null);
    await getLibrary(a.trim()).catch((e) => console.log(`LIBRARY NOT DOWNLOADED: ${e.message}. Run "kit.sh library update" later. Everything else works now.`));
  })();
} else if (cmd === 'link') {
  // link: start (prints LINK, CODE). link wait [seconds]: checks for the click (default 5 s; up to 600 when asked).
  const r = saved();
  if (r.pack) { console.log('LINKED: this app already has PPC.io Pro. The Pro plugin you added is your licence here, so there is nothing to link.'); process.exit(0); }
  if (a !== 'wait' && r.ok && r.d.m) { console.log(`LINKED: this machine already has PPC.io ${plan(r) === 'TEAM' ? 'Team' : 'Pro'}.`); process.exit(0); }
  (a === 'wait' ? linkWait(b ? Math.min(Math.max(Number(b) || 100, 1), 600) : null) : linkStart().then(() => 0))
    .then((code) => process.exit(code))
    .catch((e) => { console.log(`NOT LINKED: ${e.message}. Try again in a minute.`); process.exit(1); });
} else if (cmd === 'pro') {
  const args = process.argv.slice(3);
  runPro(args.find((x) => !x.startsWith('--')), { dir: args.includes('--dir'), offline: args.includes('--offline') }).then((code) => process.exit(code));
} else if (cmd === 'library') {
  const r = saved();
  if (!r.ok) { console.log(`LOCKED: the full style library comes with PPC.io Pro. ${BUY}`); process.exit(4); }
  if (r.pack) { console.log('LIBRARY NOT IN THIS APP: the 322-page style library downloads in Claude Code (the Code tab of the Claude desktop app). Everything else works here.'); process.exit(1); }
  getLibrary(fs.readFileSync(KEYFILE, 'utf8').trim()).catch((e) => { console.log(`LIBRARY NOT DOWNLOADED: ${e.message}`); process.exit(1); });
} else if (cmd === 'need') {
  const r = saved();
  // One offer: every paid key opens every part, agency mode included.
  if (r.ok) process.exit(0);
  if (a === 'site') {
    // The free version: one website. The first site audited is the free one.
    const host = String(b || '').toLowerCase().replace(/^www\./, '').trim();
    if (!host) { console.log('Usage: licence.cjs need site <site-name>'); process.exit(1); }
    let first = ''; try { first = fs.readFileSync(SITES, 'utf8').trim(); } catch (e) {}
    if (!first) { fs.mkdirSync(HOME, { recursive: true }); fs.writeFileSync(SITES, host + '\n'); process.exit(0); }
    if (first === host) process.exit(0);
    console.log(`LOCKED: the free version audits one website (${first}). Auditing ${host} needs PPC.io Pro. ${BUY}`);
    process.exit(4);
  }
  console.log(`LOCKED: ${PAID[a] || a} comes with PPC.io Pro. ${BUY}`);
  process.exit(4);
} else {
  console.log('Commands: status | link [wait] | unlock <key> | library | pro [skill] [--dir] | need <part> [site]');
}
