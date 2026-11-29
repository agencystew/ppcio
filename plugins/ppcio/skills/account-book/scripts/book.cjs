#!/usr/bin/env node
// The account book: what lasts between client calls.
//   accounts/<slug>/book.md    goal, plan, tests, call rhythm, owner. People write it.
//   accounts/<slug>/log.json   promises, actions, requests, decisions. Written after each call.
//
//   node book.cjs init <slug> --client "Name" [--owner "Sam"] [--every 2w]
//   node book.cjs add <slug> promise "Send the new page draft" --due 2026-12-04 --owner Sam
//   node book.cjs add <slug> action|request|decision "text" [--date 2026-11-29]
//   node book.cjs done <slug> <id or text>
//   node book.cjs drop <slug> <id>
//   node book.cjs show <slug>            open promises, overdue first, then the latest entries
//   node book.cjs state <slug>           the same as JSON, for the prep sheet
//   node book.cjs list                   every account: open promises, overdue, last call
//   node book.cjs board                  writes accounts/index.html, one row per account
// Root folder: --root <dir>, else ./accounts. Nothing here invents a number or a date.
const fs = require('fs');
const path = require('path');

const argv = process.argv.slice(2);
const flags = {};
const pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith('--')) { flags[argv[i].slice(2)] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true; }
  else pos.push(argv[i]);
}
const ROOT = path.resolve(flags.root || 'accounts');
const today = () => new Date().toISOString().slice(0, 10);
const KINDS = ['promise', 'action', 'request', 'decision', 'call'];
const slugOk = (s) => /^[a-z0-9][a-z0-9-]*$/.test(s || '');
const dir = (s) => path.join(ROOT, s);
const logPath = (s) => path.join(dir(s), 'log.json');
const die = (m) => { console.error(m); process.exit(1); };

function load(s) {
  if (!slugOk(s)) die(`Account name must be lower case letters, numbers and dashes: ${s}`);
  if (!fs.existsSync(logPath(s))) die(`No account "${s}" yet. Run: node book.cjs init ${s} --client "Client name"`);
  return JSON.parse(fs.readFileSync(logPath(s), 'utf8'));
}
function save(s, log) { fs.writeFileSync(logPath(s), JSON.stringify(log, null, 2) + '\n'); }

function overdue(e) { return e.kind === 'promise' && !e.done && e.due && e.due < today(); }
function openPromises(log) {
  return log.entries.filter((e) => e.kind === 'promise' && !e.done)
    .sort((a, b) => (overdue(b) - overdue(a)) || String(a.due || '9').localeCompare(String(b.due || '9')));
}
function lastCall(log) {
  const c = log.entries.filter((e) => e.kind === 'call').map((e) => e.date).sort();
  return c.length ? c[c.length - 1] : null;
}
function state(s) {
  const log = load(s);
  const book = fs.existsSync(path.join(dir(s), 'book.md')) ? fs.readFileSync(path.join(dir(s), 'book.md'), 'utf8') : '';
  const recent = (k, n) => log.entries.filter((e) => e.kind === k).slice(-n);
  return {
    account: s, client: log.client, owner: log.owner || null, every: log.every || null,
    last_call: lastCall(log), today: today(),
    open_promises: openPromises(log).map((e) => ({ ...e, overdue: overdue(e) })),
    done_since_last_call: log.entries.filter((e) => e.kind === 'promise' && e.done && (!lastCall(log) || e.done >= lastCall(log))),
    actions: recent('action', 10), requests: recent('request', 10).filter((e) => !e.done), decisions: recent('decision', 10),
    book,
  };
}
function line(e) {
  const bits = [`#${e.id}`, e.kind, e.date];
  if (e.due) bits.push(`due ${e.due}${overdue(e) ? ' (OVERDUE)' : ''}`);
  if (e.owner) bits.push(e.owner);
  if (e.done) bits.push(`done ${e.done}`);
  return `${bits.join(' · ')}: ${e.text}`;
}
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const [cmd, slug, ...rest] = pos;
switch (cmd) {
  case 'init': {
    if (!slugOk(slug)) die('Usage: node book.cjs init <slug> --client "Client name"');
    fs.mkdirSync(dir(slug), { recursive: true });
    if (!fs.existsSync(logPath(slug))) save(slug, { client: flags.client || slug, owner: flags.owner || null, every: flags.every || null, next_id: 1, entries: [] });
    const bp = path.join(dir(slug), 'book.md');
    if (!fs.existsSync(bp)) {
      fs.writeFileSync(bp, `# ${flags.client || slug}\n\n## Goal\nNot agreed yet.\n\n## What they sell and to whom\n\n## The plan this quarter\n\n## Tests running\n\n## What the client cares about\n\n## Never ask them\nBudgets, bids, schedules or settings. Ask about their business: what sells, what is busy, what is new.\n\n## Notes\n`);
    }
    console.log(`Account book ready: ${dir(slug)}`);
    break;
  }
  case 'add': {
    const [kind, ...words] = rest;
    if (!KINDS.includes(kind)) die(`Kind must be one of: ${KINDS.join(', ')}`);
    const text = words.join(' ').trim();
    if (!text) die('Say what it is, in quotes.');
    if (flags.due && !/^\d{4}-\d{2}-\d{2}$/.test(flags.due)) die('Use a date like 2026-12-04 for --due.');
    const log = load(slug);
    const e = { id: log.next_id++, kind, text, date: flags.date || today() };
    if (flags.due) e.due = flags.due;
    if (flags.owner) e.owner = flags.owner;
    log.entries.push(e); save(slug, log);
    console.log(line(e));
    break;
  }
  case 'done': {
    const log = load(slug); const q = rest.join(' ').trim();
    const e = /^\d+$/.test(q) ? log.entries.find((x) => x.id === Number(q))
      : log.entries.find((x) => !x.done && ['promise', 'request'].includes(x.kind) && x.text.toLowerCase().includes(q.toLowerCase()));
    if (!e) die(`No open promise or request matches "${q}".`);
    e.done = flags.date || today(); save(slug, log); console.log(line(e));
    break;
  }
  case 'drop': {
    const log = load(slug); const id = Number(rest[0]);
    const n = log.entries.length; log.entries = log.entries.filter((x) => x.id !== id);
    if (log.entries.length === n) die(`No entry #${rest[0]}.`);
    save(slug, log); console.log(`Removed #${id}.`);
    break;
  }
  case 'show': {
    const st = state(slug);
    console.log(`${st.client} · last call ${st.last_call || 'none logged'}`);
    console.log(`\nOpen promises (${st.open_promises.length}):`); st.open_promises.forEach((e) => console.log('  ' + line(e)));
    console.log('\nOpen requests:'); st.requests.forEach((e) => console.log('  ' + line(e)));
    console.log('\nLatest actions:'); st.actions.forEach((e) => console.log('  ' + line(e)));
    console.log('\nDecisions:'); st.decisions.forEach((e) => console.log('  ' + line(e)));
    break;
  }
  case 'state': console.log(JSON.stringify(state(slug), null, 2)); break;
  case 'list':
  case 'board': {
    const slugs = fs.existsSync(ROOT) ? fs.readdirSync(ROOT).filter((s) => fs.existsSync(logPath(s))).sort() : [];
    const rows = slugs.map((s) => { const st = state(s); return { s, client: st.client, owner: st.owner, last: st.last_call, open: st.open_promises.length, late: st.open_promises.filter((e) => e.overdue).length, next: st.open_promises[0] || null }; })
      .sort((a, b) => b.late - a.late || b.open - a.open);
    if (cmd === 'list') { rows.forEach((r) => console.log(`${r.s}: ${r.open} open, ${r.late} overdue, last call ${r.last || 'none'}`)); if (!rows.length) console.log('No accounts yet.'); break; }
    const tr = rows.map((r) => `<tr class="${r.late ? 'late' : ''}"><td><b>${esc(r.client)}</b><span>${esc(r.owner || '')}</span></td><td>${esc(r.last || '-')}</td><td>${r.open}</td><td>${r.late ? `<em>${r.late}</em>` : '0'}</td><td>${r.next ? esc(r.next.text) + (r.next.due ? ` <span>by ${esc(r.next.due)}</span>` : '') : '-'}</td></tr>`).join('');
    const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Accounts</title><style>
:root{--bg:#f7f7f9;--card:#fff;--ink:#16161d;--mute:#5d5d6b;--line:#e4e4ea;--red:#b42318;--redbg:#fef3f2}
@media(prefers-color-scheme:dark){:root{--bg:#111116;--card:#1a1a22;--ink:#f1f1f5;--mute:#a1a1b0;--line:#2c2c38;--red:#fda29b;--redbg:#3a1714}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:40px max(16px,env(safe-area-inset-left))}
h1{font-size:32px;margin:0 0 4px}p{color:var(--mute);margin:0 0 24px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{text-align:left;padding:14px 16px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:13px;color:var(--mute);font-weight:600}
td span{display:block;color:var(--mute);font-size:14px}tr.late td:first-child{box-shadow:inset 4px 0 var(--red)}em{font-style:normal;color:var(--red);background:var(--redbg);padding:2px 8px;border-radius:99px;font-weight:700}
@media(max-width:700px){thead{display:none}table,tbody,tr,td{display:block}tr{border-bottom:1px solid var(--line)}td{border:0;padding:6px 16px}td:first-child{padding-top:14px}td:last-child{padding-bottom:14px}
td:nth-child(2)::before{content:"Last call: "}td:nth-child(3)::before{content:"Open promises: "}td:nth-child(4)::before{content:"Overdue: "}td:nth-child(5)::before{content:"Next: ";color:var(--mute)}td:nth-child(5) span{display:inline}}
</style></head><body><main><h1>Accounts</h1><p>${rows.length} accounts · ${(() => { const n = rows.reduce((a, r) => a + r.late, 0); return n + (n === 1 ? " overdue promise" : " overdue promises"); })()} · built ${today()}</p>
<table><thead><tr><th>Client</th><th>Last call</th><th>Open promises</th><th>Overdue</th><th>Next promise</th></tr></thead><tbody>${tr || '<tr><td colspan="5">No accounts yet.</td></tr>'}</tbody></table></main></body></html>\n`;
    fs.mkdirSync(ROOT, { recursive: true });
    fs.writeFileSync(path.join(ROOT, 'index.html'), html);
    console.log(path.join(ROOT, 'index.html'));
    break;
  }
  default:
    die('Commands: init, add, done, drop, show, state, list, board. See the top of this file.');
}
