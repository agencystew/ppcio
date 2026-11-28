#!/usr/bin/env node
/**
 * PPC.io Unified Local Operating System Studio Server.
 *
 * Serves ALL 3 Studios under one clean local web app (http://127.0.0.1:4880/):
 *   1. Landing Page Studio (landing-pages/*)
 *   2. Client Reporting Studio & $0/mo Multi-Client Portal (reports/*)
 *   3. Agency & In-House PPC Ops / Audit OS Studio (ops/*)
 *
 * Includes live Desktop (1440px) / Phone (390px) viewport toggle, instant Version A/B/C/D/Board/Final
 * switcher, CSV export links, and an interactive "Request a Change / Pick Version" feedback channel
 * that writes studio-request.json cleanly for your AI agent.
 *
 * Usage:
 *   node studio_serve.cjs [project-dir] [--port 4880] [--focus reports/<slug>|ops]
 */
const http = require('http');
const fs = require('fs');
const path = require('path');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.csv': 'text/csv; charset=utf-8',
  '.md': 'text/plain; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

function parseArgs(argv) {
  const out = { root: process.cwd(), port: 4880, focus: '' };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--port' && argv[i + 1]) out.port = parseInt(argv[++i], 10) || 4880;
    else if (a === '--focus' && argv[i + 1]) out.focus = argv[++i];
    else if (!a.startsWith('--')) out.root = path.resolve(a);
  }
  return out;
}

function readJsonSafe(p) {
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch (_) { return null; }
}

function scanWorkspace(root) {
  const result = { root, landing_pages: [], reports: [], portals: [], ops: null, mer_cfo: null, lead_quality: null, preflight: null, memory: [] };

  // 1. Landing Pages
  const lpRoot = path.join(root, 'landing-pages');
  if (fs.existsSync(lpRoot)) {
    for (const d of fs.readdirSync(lpRoot).sort()) {
      const full = path.join(lpRoot, d);
      if (!fs.statSync(full).isDirectory() || d.startsWith('.')) continue;
      const views = [];
      if (fs.existsSync(path.join(full, 'versions/board.html'))) views.push({ id: 'board', label: '4-Version Board', path: `/files/landing-pages/${d}/versions/board.html` });
      for (const l of ['a', 'b', 'c', 'd']) {
        if (fs.existsSync(path.join(full, `versions/${l}/page.html`))) views.push({ id: l, label: `Version ${l.toUpperCase()}`, path: `/files/landing-pages/${d}/versions/${l}/page.html` });
      }
      if (fs.existsSync(path.join(full, 'page.html'))) views.push({ id: 'final', label: 'Final Page', path: `/files/landing-pages/${d}/page.html` });
      if (fs.existsSync(path.join(full, 'audit.html'))) views.push({ id: 'audit', label: 'Audit Report', path: `/files/landing-pages/${d}/audit.html` });
      if (views.length) result.landing_pages.push({ id: `landing-pages/${d}`, name: d, views });
    }
  }

  // 2. Client Reporting Studio
  const repRoot = path.join(root, 'reports');
  if (fs.existsSync(repRoot)) {
    for (const d of fs.readdirSync(repRoot).sort()) {
      const full = path.join(repRoot, d);
      if (!fs.statSync(full).isDirectory() || d.startsWith('.')) continue;
      const manifest = readJsonSafe(path.join(full, 'portal-manifest.json'));
      if (manifest) {
        const adminDir = path.join(full, 'admin');
        let adminPath = '';
        if (fs.existsSync(adminDir)) {
          const tok = fs.readdirSync(adminDir).find(x => fs.existsSync(path.join(adminDir, x, 'index.html')));
          if (tok) adminPath = `/files/reports/${d}/admin/${tok}/index.html`;
        }
        result.portals.push({
          id: `reports/${d}`,
          agency: manifest.agency || d,
          clients: Object.keys(manifest.clients || {}).length,
          admin_path: adminPath,
        });
        continue;
      }
      const facts = readJsonSafe(path.join(full, 'facts.json'));
      const views = [];
      if (fs.existsSync(path.join(full, 'versions/board.html'))) views.push({ id: 'board', label: '4-Version Board', path: `/files/reports/${d}/versions/board.html` });
      for (const l of ['a', 'b', 'c', 'd']) {
        if (fs.existsSync(path.join(full, `versions/${l}/page.html`))) views.push({ id: l, label: `Version ${l.toUpperCase()}`, path: `/files/reports/${d}/versions/${l}/page.html` });
      }
      if (fs.existsSync(path.join(full, 'final/page.html'))) views.push({ id: 'final', label: 'Final Pick', path: `/files/reports/${d}/final/page.html` });
      if (fs.existsSync(path.join(full, 'prototypes/index.html'))) views.push({ id: 'fallback', label: 'Fallback Wireframes', path: `/files/reports/${d}/prototypes/index.html` });
      if (views.length) {
        result.reports.push({
          id: `reports/${d}`,
          name: (facts && facts.client_name) || d,
          period: (facts && facts.period) || '',
          pacing: (facts && facts.pacing && facts.pacing.status) || '',
          safety_hold: Boolean(facts && facts.safety_hold),
          is_demo: fs.existsSync(path.join(full, '.demo-data')),
          views,
        });
      }
    }
  }

  // 3. Agency & In-House PPC Ops OS
  const opsRoot = path.join(root, 'ops');
  if (fs.existsSync(opsRoot) && fs.statSync(opsRoot).isDirectory()) {
    const state = readJsonSafe(path.join(opsRoot, 'ops_state.json'));
    const views = [];
    if (fs.existsSync(path.join(opsRoot, 'versions/board.html'))) views.push({ id: 'board', label: '4-Version Board', path: `/files/ops/versions/board.html` });
    for (const l of ['a', 'b', 'c', 'd']) {
      if (fs.existsSync(path.join(opsRoot, `versions/${l}/page.html`))) views.push({ id: l, label: `Version ${l.toUpperCase()}`, path: `/files/ops/versions/${l}/page.html` });
    }
    if (fs.existsSync(path.join(opsRoot, 'final/page.html'))) views.push({ id: 'final', label: 'Final Ops OS', path: `/files/ops/final/page.html` });
    if (fs.existsSync(path.join(opsRoot, 'prototypes/index.html'))) views.push({ id: 'fallback', label: 'Fallback Wireframes', path: `/files/ops/prototypes/index.html` });
    const exportsDir = path.join(opsRoot, 'editor-exports');
    const exportsList = fs.existsSync(exportsDir)
      ? fs.readdirSync(exportsDir).filter(f => f.endsWith('.csv')).sort().map(f => ({ name: f, path: `/files/ops/editor-exports/${f}` }))
      : [];
    if (views.length) {
      result.ops = {
        id: 'ops',
        name: 'PPC Operations & Audit OS',
        counts: (state && state.portfolio_counts) || null,
        is_demo: fs.existsSync(path.join(opsRoot, '.demo-data')),
        exports: exportsList,
        views,
      };
    }
  }

  // 4. Cross-Channel MER/CFO, CRM Lead Quality, Pre-Flight Rollback & Shared Institutional Memory
  result.mer_cfo = readJsonSafe(path.join(root, 'reports/mer-cfo/mer_report.json'));
  result.lead_quality = readJsonSafe(path.join(root, 'ops/lead_quality.json'));
  const pf = readJsonSafe(path.join(root, 'ops/preflight/preflight_report.json'));
  if (pf) {
    result.preflight = {
      summary: pf.summary,
      blocked: (pf.blocked || []).slice(0, 6),
      apply_path: fs.existsSync(path.join(root, 'ops/preflight/google-ads-editor-SAFE-APPLY.csv')) ? '/files/ops/preflight/google-ads-editor-SAFE-APPLY.csv' : '',
      rollback_path: fs.existsSync(path.join(root, 'ops/preflight/google-ads-editor-ROLLBACK.csv')) ? '/files/ops/preflight/google-ads-editor-ROLLBACK.csv' : '',
    };
  }
  const memRoot = path.join(root, '.ppcio/memory');
  if (fs.existsSync(memRoot)) {
    for (const f of fs.readdirSync(memRoot).filter(x => x.endsWith('.json')).sort()) {
      const m = readJsonSafe(path.join(memRoot, f));
      if (m) result.memory.push(m);
    }
  }

  return result;
}

function appShellHtml(focus) {
  const safeFocus = JSON.stringify(focus || '');
  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>PPC.io Operating System Studio</title>
  <style>
    :root{--bg:#0c0c0e;--rail:#121217;--panel:#181820;--line:rgba(255,255,255,.1);--ink:#f5f5fa;--muted:#9b9bb2;--acc:#8057ff;--acc-h:#6943e0;--good:#22c55e;--warn:#f59e0b;--bad:#ef4444;}
    *{box-sizing:border-box}
    body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;height:100vh;display:grid;grid-template-columns:270px minmax(0,1fr);overflow:hidden}
    .rail{background:var(--rail);border-right:1px solid var(--line);display:flex;flex-direction:column;overflow-y:auto;padding:18px 14px;gap:18px}
    .brand{display:flex;align-items:center;gap:10px;padding:4px 6px;font-weight:800;font-size:16px;letter-spacing:-.02em}
    .mark{width:26px;height:26px;border-radius:7px;background:var(--acc);display:grid;place-items:center;color:#fff;font-size:13px}
    .grp-lbl{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);padding:0 8px;margin-bottom:6px}
    .nav-btn{width:100%;text-align:left;background:transparent;color:var(--ink);border:1px solid transparent;border-radius:10px;padding:9px 10px;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:8px;font:inherit}
    .nav-btn:hover{background:rgba(255,255,255,.05)}
    .nav-btn.active{background:rgba(128,87,255,.18);border-color:rgba(128,87,255,.45);color:#fff}
    .badge{font-size:11px;font-weight:700;padding:2px 7px;border-radius:99px;background:rgba(255,255,255,.08);color:var(--muted);white-space:nowrap}
    .b-bad{background:rgba(239,68,68,.18);color:#fca5a5}.b-good{background:rgba(34,197,94,.18);color:#86efac}.b-warn{background:rgba(245,158,11,.18);color:#fcd34d}
    .main{display:grid;grid-template-rows:56px minmax(0,1fr) auto;min-width:0;height:100vh}
    .topbar{background:var(--rail);border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 16px;min-width:0}
    .vtabs{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}
    .vtab{background:transparent;color:var(--muted);border:1px solid var(--line);border-radius:8px;padding:6px 11px;font:600 12.5px/1 inherit;cursor:pointer;white-space:nowrap}
    .vtab.active{background:var(--acc);color:#fff;border-color:var(--acc)}
    .tools{display:flex;gap:8px;align-items:center;flex-shrink:0}
    .tbtn{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font:600 12px/1 inherit;cursor:pointer;text-decoration:none}
    .tbtn.active{border-color:var(--acc);color:#d6c8ff}
    .stage{background:#111116;display:flex;justify-content:center;align-items:stretch;padding:12px;overflow:auto;min-height:0}
    .frame-wrap{width:100%;height:100%;background:#fff;border-radius:12px;overflow:hidden;border:1px solid var(--line);transition:width .2s ease}
    .frame-wrap.phone{width:390px;max-width:100%;margin:0 auto;border-radius:26px;border:6px solid #252530}
    iframe{width:100%;height:100%;border:0;display:block;background:#fff}
    .empty{margin:auto;text-align:center;max-width:440px;color:var(--muted);padding:32px}
    .empty h2{color:#fff;margin:0 0 8px;font-size:20px}
    .bar{background:var(--rail);border-top:1px solid var(--line);padding:10px 16px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
    .bar input{flex:1;min-width:220px;background:var(--panel);color:#fff;border:1px solid var(--line);border-radius:10px;padding:9px 12px;font:inherit}
    .bar input:focus{outline:2px solid var(--acc);border-color:transparent}
    .bar button{background:var(--acc);color:#fff;border:0;border-radius:10px;padding:9px 14px;font:600 13px/1 inherit;cursor:pointer}
    .bar button:hover{background:var(--acc-h)}
    .status{font-size:12px;color:#86efac}
    .exp-links{display:flex;gap:6px;flex-wrap:wrap;padding:0 8px}
    .exp-links a{font-size:12px;color:#c8b6ff;text-decoration:none;background:rgba(128,87,255,.12);padding:4px 8px;border-radius:6px}
    .ov{width:100%;max-width:1120px;margin:0 auto;padding:18px;display:grid;gap:18px;align-content:start}
    .ov-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
    .ov-card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}
    .ov-k{font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:700;margin-bottom:6px}
    .ov-v{font-size:28px;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1.1}
    .ov-sub{font-size:13px;color:var(--muted);margin-top:6px}
    .ov-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
    @media (max-width:960px){.ov-row{grid-template-columns:1fr}}
    .ov-list{margin:8px 0 0;padding-left:18px;color:var(--muted);font-size:13.5px;display:grid;gap:6px}
    .ov-btn{display:inline-flex;align-items:center;gap:6px;margin-top:10px;margin-right:8px;padding:7px 12px;border-radius:8px;background:rgba(128,87,255,.16);color:#e4dcff;border:1px solid rgba(128,87,255,.4);font-size:12.5px;font-weight:600;text-decoration:none;cursor:pointer}
    .ov-btn-rb{background:rgba(245,158,11,.15);color:#fde68a;border-color:rgba(245,158,11,.4)}
    @media (max-width:860px){body{grid-template-columns:1fr;grid-template-rows:auto minmax(0,1fr)}.rail{max-height:200px;border-right:0;border-bottom:1px solid var(--line)}.main{height:auto;min-height:0}}
  </style>
</head>
<body>
  <aside class="rail">
    <div class="brand"><span class="mark">P.</span> PPC.io OS Studio</div>
    <div id="nav-root"></div>
  </aside>
  <section class="main">
    <header class="topbar">
      <div class="vtabs" id="vtabs"></div>
      <div class="tools">
        <button type="button" class="tbtn active" id="vp-desk">Desktop</button>
        <button type="button" class="tbtn" id="vp-phone">Phone 390px</button>
        <a class="tbtn" id="open-raw" href="#" target="_blank" rel="noopener">Open Full</a>
        <button type="button" class="tbtn" id="refresh-btn">Refresh</button>
      </div>
    </header>
    <div class="stage" id="stage">
      <div class="empty"><h2>Loading your Studios...</h2><p>Scanning landing pages, client reports, portals, and PPC Ops workspaces.</p></div>
    </div>
    <form class="bar" id="req-form">
      <input id="req-input" type="text" placeholder="Ask your AI for a change (e.g. 'Pick Version B and add GA4 bounce rate' or 'Make header darker')...">
      <button type="submit">Send Change to AI</button>
      <span class="status" id="req-status"></span>
    </form>
  </section>
<script>
const FOCUS = ${safeFocus};
let WS = null;
let ITEMS = [];
let curItem = null;
let curView = null;
let phoneMode = false;

function esc(s){return String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}

async function loadState(preserveSelection=false){
  const res = await fetch('/api/workspace');
  WS = await res.json();
  ITEMS = [];
  const nav = document.getElementById('nav-root');
  nav.innerHTML = '';

  const addGroup = (title, list, renderBadge) => {
    if (!list.length) return;
    const g = document.createElement('div');
    g.innerHTML = '<div class="grp-lbl">' + esc(title) + '</div>';
    for (const item of list) {
      ITEMS.push(item);
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'nav-btn';
      b.dataset.itemId = item.id;
      const badgeHtml = renderBadge ? renderBadge(item) : '';
      b.innerHTML = '<span>' + esc(item.name) + '</span>' + badgeHtml;
      b.addEventListener('click', () => selectItem(item.id));
      g.appendChild(b);
      if (item.exports && item.exports.length) {
        const ex = document.createElement('div');
        ex.className = 'exp-links';
        ex.innerHTML = item.exports.map(e => '<a href="'+esc(e.path)+'" download>'+esc(e.name)+'</a>').join('');
        g.appendChild(ex);
      }
    }
    nav.appendChild(g);
  };

  const ovBtn = document.createElement('button');
  ovBtn.type = 'button';
  ovBtn.className = 'nav-btn';
  ovBtn.dataset.itemId = '__overview__';
  ovBtn.innerHTML = '<span>Command Overview</span><span class="badge b-good">OS</span>';
  ovBtn.addEventListener('click', () => renderOverview());
  nav.appendChild(ovBtn);

  addGroup('Landing Page Studio', WS.landing_pages, () => '<span class="badge">LP</span>');
  addGroup('Client Reporting Studio', WS.reports, r => r.safety_hold ? '<span class="badge b-bad">HOLD</span>' : (r.is_demo ? '<span class="badge b-warn">DEMO</span>' : '<span class="badge b-good">' + esc(r.pacing || 'LIVE') + '</span>'));
  addGroup('Client Portals ($0/mo)', WS.portals.map(p => ({
    id: p.id, name: p.agency + ' Portal', views: p.admin_path ? [{ id: 'admin', label: 'Private Admin (' + p.clients + ')', path: p.admin_path }] : []
  })).filter(x => x.views.length), () => '<span class="badge b-good">$0/mo</span>');
  if (WS.ops) {
    addGroup('Agency & PPC Ops OS', [WS.ops], o => {
      if (o.counts && o.counts.BROKEN > 0) return '<span class="badge b-bad">' + o.counts.BROKEN + ' BROKEN</span>';
      return o.is_demo ? '<span class="badge b-warn">DEMO</span>' : '<span class="badge b-good">READY</span>';
    });
  }

  if (preserveSelection && curItem && curItem.id === '__overview__') { renderOverview(); return; }
  if (!ITEMS.length) { renderOverview(); return; }
  const targetId = (preserveSelection && curItem && ITEMS.find(x => x.id === curItem.id))
    ? curItem.id
    : (FOCUS && ITEMS.find(x => x.id === FOCUS) ? FOCUS : '__overview__');
  if (targetId === '__overview__') renderOverview();
  else selectItem(targetId, preserveSelection ? curView && curView.id : null);
}

function renderOverview(){
  curItem = { id: '__overview__', name: 'Command Overview', views: [] };
  curView = null;
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.itemId === '__overview__'));
  document.getElementById('vtabs').innerHTML = '<span style="font-weight:700;color:#fff;font-size:13.5px;">PPC.io Operating System &middot; Cross-Studio Command Overview</span>';
  document.getElementById('open-raw').href = '/api/workspace';
  const broken = (WS.ops && WS.ops.counts) ? WS.ops.counts.BROKEN : 0;
  const atRisk = (WS.ops && WS.ops.counts) ? WS.ops.counts.AT_RISK : 0;
  const mer = WS.mer_cfo;
  const lq = WS.lead_quality;
  const pf = WS.preflight;

  let panels = '';
  if (mer) {
    const bt = mer.bank_account_truth || {};
    const vLabel = String(mer.verdict || '').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    panels += '<div class="ov-card"><div class="ov-k">Cross-Channel MER &amp; Attribution Truth</div>'
      + '<div class="ov-v" style="color:'+(mer.verdict==='STOP_BLEEDING_CASH'?'#fca5a5':'#86efac')+'">' + esc(bt.blended_mer ? bt.blended_mer+'x MER' : vLabel) + '</div>'
      + '<div class="ov-sub">Verdict: <strong>' + esc(vLabel) + '</strong>' + (bt.acquisition_mer_amer ? ' &middot; aMER: <strong>' + esc(bt.acquisition_mer_amer) + 'x</strong>' : '') + ' &middot; Break-even: ' + esc(bt.break_even_mer) + 'x &middot; Platform Over-Claim: <strong>' + esc(mer.currency) + Number(bt.overclaim_dollars||0).toLocaleString() + '</strong></div>'
      + (mer.halo_check && mer.halo_check.halo_detected ? '<div class="ov-sub" style="color:#fde68a;">Meta-to-Brand Halo detected (r=' + esc(mer.halo_check.meta_to_google_brand_r) + '). Protect Meta prospecting!</div>' : '')
      + '</div>';
  }
  if (lq) {
    const s = lq.summary || {};
    const w = lq.oct_value_blueprint || {};
    const sqlVal = w.recommended_sql_value ? Number(w.recommended_sql_value).toLocaleString(undefined, {maximumFractionDigits: 0}) : 'N/A';
    panels += '<div class="ov-card"><div class="ov-k">CRM Lead-to-Revenue &amp; OCT Blueprint</div>'
      + '<div class="ov-v">' + esc(lq.currency) + Number(s.blended_cost_per_sql||0).toLocaleString() + ' / SQL</div>'
      + '<div class="ov-sub">Closed Won: ' + esc(s.total_closed_won) + ' (' + esc(lq.currency) + Number(s.total_closed_revenue||0).toLocaleString() + ', ' + esc(s.blended_revenue_roas) + 'x ROAS) &middot; Recommended SQL OCT Value: <strong>' + esc(lq.currency) + esc(sqlVal) + '</strong></div>'
      + '</div>';
  }
  if (pf) {
    const ps = pf.summary || {};
    panels += '<div class="ov-card"><div class="ov-k">Pre-Flight Change Risk Simulator</div>'
      + '<div class="ov-v">' + esc(ps.approved_count) + ' Safe &middot; ' + esc(ps.blocked_count) + ' Blocked</div>'
      + '<div class="ov-sub">Adjusted/Shock-Capped: ' + esc(ps.adjusted_count) + '. Blocked unsafe negatives, broken-tracking edits, or workhorse pauses automatically.</div>'
      + (pf.apply_path ? '<a class="ov-btn" href="'+esc(pf.apply_path)+'" download>Download SAFE-APPLY.csv</a>' : '')
      + (pf.rollback_path ? '<a class="ov-btn ov-btn-rb" href="'+esc(pf.rollback_path)+'" download>Download 1-Click ROLLBACK.csv</a>' : '')
      + '</div>';
  }
  if (WS.memory && WS.memory.length) {
    panels += '<div class="ov-card"><div class="ov-k">Shared Cross-Studio Institutional Memory (' + WS.memory.length + ')</div><ul class="ov-list">'
      + WS.memory.map(m => '<li><strong>' + esc(m.account) + ':</strong> ' + (m.tracking_broken ? '<span style="color:#fca5a5;">TRACKING BROKEN</span> | ' : '') + 'Winners protected: ' + esc((m.protected_winners||[]).join(', ') || 'None yet') + (m.rejected_advice && m.rejected_advice.length ? ' | Rejected rules: ' + m.rejected_advice.length : '') + '</li>').join('')
      + '</ul></div>';
  }

  document.getElementById('stage').innerHTML = '<div class="ov">'
    + '<div class="ov-grid">'
    + '<div class="ov-card"><div class="ov-k">Landing Pages</div><div class="ov-v">' + WS.landing_pages.length + '</div><div class="ov-sub">Audits &amp; 4-version builds ready</div></div>'
    + '<div class="ov-card"><div class="ov-k">Client Reports</div><div class="ov-v">' + WS.reports.length + '</div><div class="ov-sub">' + WS.portals.length + ' active $0/mo static portal(s)</div></div>'
    + '<div class="ov-card"><div class="ov-k">Ops Triage Status</div><div class="ov-v" style="color:'+(broken>0?'#fca5a5':'#86efac')+'">' + broken + ' Broken &middot; ' + atRisk + ' At Risk</div><div class="ov-sub">Tracking-first dependency locks active</div></div>'
    + '<div class="ov-card"><div class="ov-k">Shared Account Memory</div><div class="ov-v">' + (WS.memory ? WS.memory.length : 0) + '</div><div class="ov-sub">Synced across LP, Reporting &amp; Ops Studios</div></div>'
    + '</div>'
    + (panels ? '<div class="ov-row">' + panels + '</div>' : '<div class="ov-card"><div class="ov-k">Ready for Action</div><div class="ov-sub">Click any Studio in the left rail to inspect live previews, switch between Desktop and 390px Phone, download Google Ads Editor CSVs, or send changes straight to your AI. Shortcuts: O = Overview, D = Desktop, P = Phone, R = Refresh.</div></div>')
    + '</div>';
}

function selectItem(id, preferViewId=null){
  curItem = ITEMS.find(x => x.id === id) || ITEMS[0];
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.itemId === curItem.id));
  const vt = document.getElementById('vtabs');
  vt.innerHTML = '';
  curItem.views.forEach((v, idx) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'vtab';
    b.dataset.vid = v.id;
    b.textContent = v.label;
    b.addEventListener('click', () => selectView(v.id));
    vt.appendChild(b);
  });
  const chosen = (preferViewId && curItem.views.find(v => v.id === preferViewId)) || curItem.views[0];
  if (chosen) selectView(chosen.id);
}

function selectView(vid){
  curView = curItem.views.find(v => v.id === vid) || curItem.views[0];
  document.querySelectorAll('.vtab').forEach(b => b.classList.toggle('active', b.dataset.vid === curView.id));
  document.getElementById('open-raw').href = curView.path;
  const stage = document.getElementById('stage');
  stage.innerHTML = '<div class="frame-wrap' + (phoneMode ? ' phone' : '') + '"><iframe src="' + esc(curView.path) + '" title="' + esc(curItem.name + ' - ' + curView.label) + '"></iframe></div>';
}

document.getElementById('vp-desk').addEventListener('click', () => {
  phoneMode = false;
  document.getElementById('vp-desk').classList.add('active');
  document.getElementById('vp-phone').classList.remove('active');
  const fw = document.querySelector('.frame-wrap');
  if (fw) fw.classList.remove('phone');
});
document.getElementById('vp-phone').addEventListener('click', () => {
  phoneMode = true;
  document.getElementById('vp-phone').classList.add('active');
  document.getElementById('vp-desk').classList.remove('active');
  const fw = document.querySelector('.frame-wrap');
  if (fw) fw.classList.add('phone');
});
document.getElementById('refresh-btn').addEventListener('click', () => loadState(true));

document.getElementById('req-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const inp = document.getElementById('req-input');
  const msg = inp.value.trim();
  if (!msg || !curItem) return;
  const st = document.getElementById('req-status');
  const r = await fetch('/api/request', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ workspace: curItem.id, view: curView ? curView.id : '', message: msg }),
  });
  if (r.ok) {
    inp.value = '';
    st.textContent = 'Saved to ' + curItem.id + '/studio-request.json. Tell your AI "apply my studio request"!';
    setTimeout(() => { st.textContent = ''; }, 6000);
  }
});

document.addEventListener('keydown', (e) => {
  if (document.activeElement && ['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) return;
  const k = e.key.toLowerCase();
  if (k === 'o') renderOverview();
  else if (k === 'd') document.getElementById('vp-desk').click();
  else if (k === 'p') document.getElementById('vp-phone').click();
  else if (k === 'r') loadState(true);
});

loadState(false);
</script>
</body>
</html>`;
}

function startServer(opts) {
  const root = path.resolve(opts.root);
  const server = http.createServer((req, res) => {
    const parsed = new URL(req.url, 'http://127.0.0.1');
    const hostHdr = String(req.headers.host || '').split(':')[0];
    if (hostHdr && hostHdr !== '127.0.0.1' && hostHdr !== 'localhost') {
      res.writeHead(403); res.end('Forbidden host'); return;
    }

    if (req.method === 'GET' && parsed.pathname === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(appShellHtml(opts.focus));
      return;
    }

    if (req.method === 'GET' && parsed.pathname === '/api/workspace') {
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(JSON.stringify(scanWorkspace(root), null, 2));
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/request') {
      let body = '';
      req.on('data', c => { body += c; if (body.length > 32768) req.destroy(); });
      req.on('end', () => {
        try {
          const payload = JSON.parse(body || '{}');
          const wsRel = String(payload.workspace || '').replace(/^\/+/, '');
          const targetDir = path.resolve(root, wsRel);
          const relCheck = path.relative(root, targetDir);
          if (!wsRel || relCheck.startsWith('..') || path.isAbsolute(relCheck) || !/^(landing-pages|reports|ops)(\/|$)/.test(wsRel)) {
            res.writeHead(400); res.end('Invalid workspace'); return;
          }
          fs.mkdirSync(targetDir, { recursive: true });
          const record = {
            at: new Date().toISOString(),
            workspace: wsRel,
            view: String(payload.view || ''),
            message: String(payload.message || '').slice(0, 2000),
          };
          fs.writeFileSync(path.join(targetDir, 'studio-request.json'), JSON.stringify(record, null, 2) + '\n', 'utf8');
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, saved: path.join(wsRel, 'studio-request.json') }));
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'GET' && parsed.pathname.startsWith('/files/')) {
      const rel = decodeURIComponent(parsed.pathname.slice('/files/'.length));
      if (!/^(landing-pages|reports|ops)\//.test(rel)) {
        res.writeHead(403); res.end('Forbidden path'); return;
      }
      const fp = path.resolve(root, rel);
      const relCheck = path.relative(root, fp);
      if (relCheck.startsWith('..') || path.isAbsolute(relCheck) || !fs.existsSync(fp) || !fs.statSync(fp).isFile()) {
        res.writeHead(404); res.end('Not found'); return;
      }
      const ext = path.extname(fp).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(fp).pipe(res);
      return;
    }

    res.writeHead(404); res.end('Not found');
  });

  const tryListen = (p, attempts) => {
    server.once('error', (err) => {
      if (err.code === 'EADDRINUSE' && attempts > 0) tryListen(p + 1, attempts - 1);
      else { console.error(err); process.exit(1); }
    });
    server.listen(p, '127.0.0.1', () => {
      console.log(`PPC.io OS Studio live: http://127.0.0.1:${p}/`);
    });
  };
  tryListen(opts.port, 15);
}

startServer(parseArgs(process.argv.slice(2)));
