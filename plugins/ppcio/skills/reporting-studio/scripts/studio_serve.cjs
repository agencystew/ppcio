#!/usr/bin/env node
/**
 * PPC.io Unified Local Operating System Studio Server.
 *
 * Serves ALL Studios + Morning Approval Inbox + Role-Aware Loops & Autopilot
 * under one clean local web app (http://127.0.0.1:4880/):
 *   - Command Overview (MER/Profit, CRM Lead Quality, Pre-Flight Safe/Undo CSVs, Memory)
 *   - Morning Inbox (quiet calm-account collapse + Approve / Reject & Teach cards)
 *   - Loops & Autopilot (Solo / In-House / Agency dynamic switcher + $0-math cost meter + 1-click Demo)
 *   - Landing Page Studio, Client Reporting Studio & $0/mo Portals, Agency & PPC Ops OS
 *
 * Usage:
 *   node studio_serve.cjs [project-dir] [--port 4880] [--focus __inbox__|__loops__|reports/<slug>|ops]
 */
const http = require('http');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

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

const NIGHT_SHIFT_PY = path.resolve(__dirname, '..', '..', 'overnight-loops', 'scripts', 'night_shift.py');
const SHADOW_SIM_PY = path.resolve(__dirname, '..', '..', 'overnight-loops', 'scripts', 'shadow_sim.py');
const BRIDGE_JS_PATH = path.resolve(__dirname, '..', '..', 'connect-data-sources', 'scripts', '23-ppcio-live-sync-bridge.js');
const CONNECTORS_PY = path.resolve(__dirname, '..', '..', 'connect-data-sources', 'scripts', 'live_connectors.py');
const DOCTOR_PY = path.resolve(__dirname, '..', '..', '..', 'core', 'ppcio_doctor.py');

const SYSTEMS_CATALOG = [
  {
    id: 'sys-lp', num: 1, name: 'Landing Page & Conversion System', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Turn a leaking page into 4 finished, on-brand rebuilds verified on laptop and phone.',
    steps: ['Live Site + Rivals Capture', '14-Angle Audit + Proof Hunt', '4 Parallel Rebuilds', 'Fact Lock + Blind Judge', 'Go-Live Zip'],
    prompt: 'Audit my website for Google Ads and show me the biggest things costing me leads',
  },
  {
    id: 'sys-audit', num: 2, name: '360° Deep Account Audit & Pitch System', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Find the one real bottleneck costing leads or profit, export safe fix + undo files, and build a white-label pitch deck.',
    steps: ['Live Pull / 90d Data', '$0 Forensic Math', 'Causal Diagnosis Gate', 'Safe Apply + 1-Click Undo', 'Pitch Deck'],
    prompt: 'Run a full 360-degree Google Ads audit using the audit workflow and export safe fix and undo files',
  },
  {
    id: 'sys-guard', num: 3, name: '5-Minute Morning Account Guard', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Watch 1 to 100 accounts every morning for $0 in AI tokens; catch silent setting drift, broken mobile landing pages, and wasted spend.',
    steps: ['6 AM Live Sync', '$0 Drift + Tag + Waste Sweep', 'Hide Calm Accounts', 'Morning Approval Inbox', '14-Day Self-Grade'],
    prompt: 'Set up my tailored morning account guard and open the Morning Inbox',
    jump: '__inbox__',
  },
  {
    id: 'sys-report', num: 4, name: 'Client Reporting, Retention & Account Book', status: 'LIVE',
    roles: ['in_house', 'agency'],
    pitch: 'Log call promises, build verified brand-true client reports + 90-second Loom scripts, and host private $0/mo portals.',
    steps: ['Real Brand Harvest', 'Locked Facts + Auto Hold', 'Bespoke Report + 90s Loom', 'Truth Gate + Blind Judge', '$0/mo Client Portal'],
    prompt: 'Build my verified branded client report and 90-second Monday Loom video script',
  },
  {
    id: 'sys-offer', num: 5, name: 'Offer Engineering & Positioning System', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Capture top rivals, verify your real unit margins in Python, and design 3 profitable testable offers with matching ads and hero blocks.',
    steps: ['Rival Offer Matrix', '$0 Margin & CAC Math', '3 Testable Offers', 'Buyer Critic Gate', 'Matching Ads + Hero'],
    prompt: 'Compare my offer against my top competitors, check my unit margins, and design 3 stronger offers',
  },
  {
    id: 'sys-creative', num: 6, name: 'Creative Direction, Meta Fatigue & Video Scripts', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Catch fatiguing Meta/PMax winners 5 days early and write review-backed ad concepts and short-form video scripts with 0-3s hooks.',
    steps: ['Creative Fatigue Math', 'Real Review Proof Mine', 'Static + 0-3s Video Scripts', 'Anti-Slop Creative Gate', 'Ready Ad Pack'],
    prompt: 'Check my ads for creative fatigue and write review-backed replacement ad hooks and short video scripts',
  },
  {
    id: 'sys-ecom', num: 7, name: 'Ecommerce Profit & Shopping Feed System', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Reconcile Google + Meta against Shopify/Stripe profit and rewrite weak Merchant Center titles into a clean supplemental feed CSV.',
    steps: ['Shopify/Meta Profit Math', 'Hero/Zombie SKU Split', 'Feed Title Surgeon', '150-Char Title Gate', 'Supplemental Feed CSV'],
    prompt: 'Compare my Google Ads and Meta spend against my actual store revenue and optimize my Merchant Center product feed',
  },
  {
    id: 'sys-signal', num: 8, name: 'Tame Google\'s AI (Tracking, PMax & Lead Quality)', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Catch double-counted tags, strip Brand out of PMax, expose cheap spam-lead campaigns, and feed real CRM customer values back to Google.',
    steps: ['Mobile Tag X-Ray', 'PMax Brand Strip', 'CRM Deal-Value Math', 'Sequencing Lock Gate', 'Offline Upload CSV'],
    prompt: 'Check my landing page tags, PMax incremental return, and match my Google Ads campaigns to real CRM customer stages',
  },
  {
    id: 'sys-launch', num: 9, name: '90-Day Account Launch & Takeover System', status: 'LIVE',
    roles: ['solo', 'in_house', 'agency'],
    pitch: 'Build a budget-sized consolidated Google Ads structure with Presence-only geo, linted 30/90 RSAs, and a ready-to-import Editor launch CSV.',
    steps: ['Margins + Site Check', 'Budget-Sized Structure', '30/90-Char Linted Ads', 'Launch Safety Gate', 'Editor Launch CSV'],
    prompt: 'Build a clean, budget-sized Google Ads launch structure and ready-to-import Google Ads Editor launch CSV for my business',
  },
  {
    id: 'sys-cfo', num: 10, name: 'Multi-Channel Budget & Incrementality Partner', status: 'LIVE',
    roles: ['in_house', 'agency'],
    pitch: 'Simulate budget raises 30 days ahead, design statistically honest geo holdout tests, and prove real bank-account profit to leadership.',
    steps: ['Cross-Channel Profit', '30-Day Shadow Simulator', 'Power-Checked Holdout', 'Board Financial Brief', '14-Day Calibration'],
    prompt: 'Simulate raising my Google Ads budget 30 days ahead, check if a geo holdout test is viable, and build a leadership profit brief',
    jump: '__sim__',
  },
];

const ROLE_META = {
  solo: {
    label: 'Solo / Business Owner',
    blurb: 'Tailored for 1 business owner: watch your ads automatically without living inside Google Ads.',
    defaultAccounts: 1,
    defaultLoops: ['daily_guard', 'weekly_summary', 'search_to_lp', 'self_grade', 'budget_sim', 'profit_truth'],
  },
  in_house: {
    label: 'In-House Marketer',
    blurb: 'Tailored for 1 to 5 brands: clear leadership updates, real profit checks, and safe experiments.',
    defaultAccounts: 3,
    defaultLoops: ['daily_guard', 'weekly_summary', 'self_grade', 'search_to_lp', 'budget_sim', 'profit_truth', 'competitor_watch', 'crm_revenue'],
  },
  agency: {
    label: 'Agency / Consultant',
    blurb: 'Tailored for 5 to 100+ client accounts: $0 daily math scans every client and wakes AI only where something moved.',
    defaultAccounts: 20,
    defaultLoops: ['daily_guard', 'weekly_summary', 'self_grade', 'search_to_lp', 'calendar_pitch', 'agency_hive_mind', 'competitor_watch', 'crm_revenue'],
  },
};

const LOOP_DEFS = [
  {
    id: 'daily_guard',
    name: 'Morning Safety & Spend Check',
    cadence: 'Daily at 6:00 AM',
    aiWeight: 0.15,
    needs: 'Live Google Ads connection',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Checks your tracking and wasted clicks every morning before you wake up so a broken form never wastes a weekend budget.',
      in_house: 'Checks tracking, daily pacing, and wasted spend across your brands every morning. Quiet days cost $0 in AI.',
      agency: 'Scans every client every morning for $0 in AI tokens and hides healthy accounts so your team only sees what broke.',
    },
  },
  {
    id: 'weekly_summary',
    name: 'Monday Plain-English Update & Portals',
    cadence: 'Weekly (Sunday night)',
    aiWeight: 1.0,
    needs: 'Live Google Ads connection',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Prepares a 2-minute Monday rundown of what worked, what wasted money, and the one change worth approving.',
      in_house: 'Builds a clean Monday leadership brief automatically without spending 2 hours screenshotting dashboards.',
      agency: 'Refreshes every client web portal Sunday night, drafts Monday emails, and holds back any broken account automatically.',
    },
  },
  {
    id: 'self_grade',
    name: '14-Day Self-Grading Memory Loop',
    cadence: 'Every 14 days',
    aiWeight: 0.1,
    needs: 'Live Google Ads connection',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Grades every change you approved 14 days later. If it worked, it remembers why. If it hurt leads, it hands you a 1-click Undo.',
      in_house: 'Measures every campaign or page change 14 days later against real leads and revenue so wins stick and misses revert fast.',
      agency: 'Grades every approved change 14 days later across all clients, queuing Undo files on misses and saving verified wins.',
    },
  },
  {
    id: 'search_to_lp',
    name: 'Search-Term-to-Landing-Page Builder',
    cadence: 'Weekly scan (builds only on big mismatches)',
    aiWeight: 0.12,
    needs: 'Live Google Ads connection',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Spots when buyers search one specific service and land on your generic homepage, then preps a matching page overnight.',
      in_house: 'Finds high-spend search themes leaking on generic pages and builds a brand-matched landing page + matching ads.',
      agency: 'Automatically finds high-spend search clusters across clients that deserve dedicated pages for retention or upsells.',
    },
  },
  {
    id: 'budget_sim',
    name: '30-Day Budget & Bid Simulator',
    cadence: 'Before budget changes ($0 math)',
    aiWeight: 0.0,
    needs: 'Live Google Ads connection',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Shows what is likely to happen to your cost per lead before you add budget, so you do not overpay for the same clicks.',
      in_house: 'Models conservative, expected, and downside 30-day results using your own 90-day data before moving spend.',
      agency: 'Simulates client budget raises before you pitch them, proving where extra budget buys new leads vs. higher click prices.',
    },
  },
  {
    id: 'profit_truth',
    name: 'Real Profit Check (Ads vs. Actual Sales)',
    cadence: 'Weekly (Sunday night)',
    aiWeight: 0.1,
    needs: 'Google Ads + Shopify/Stripe (optional Meta)',
    roles: ['solo', 'in_house', 'agency'],
    copy: {
      solo: 'Compares what Google and Meta claim they sold against the real money in your store or Stripe so you know true profit.',
      in_house: 'Reconciles ad platforms against real store revenue after margins and fees, and warns if pausing Meta will hurt Brand search.',
      agency: 'Gives multi-channel clients honest profit math and catches Meta-to-Google-Brand dependencies before anyone cuts spend.',
    },
  },
  {
    id: 'competitor_watch',
    name: 'Smart Competitor Offer Watch',
    cadence: 'Monthly (or if conversion rate drops)',
    aiWeight: 0.08,
    needs: 'Website URL + Google Ads',
    roles: ['in_house', 'agency'],
    copy: {
      solo: 'Checks your top local competitors once a month so you know if someone changed prices or guarantees.',
      in_house: 'Captures rivals once a month, or immediately if your conversion rate drops 20%, and shows a visual before/after diff.',
      agency: 'Checks rivals monthly or whenever auction pressure jumps, drafting a counter-ad instead of wasting nightly browser runs.',
    },
  },
  {
    id: 'crm_revenue',
    name: 'Real Customer Sync (Stop Junk Leads)',
    cadence: 'Weekly',
    aiWeight: 0.05,
    needs: 'Google Ads + CRM or Call Tracking',
    roles: ['in_house', 'agency'],
    copy: {
      solo: 'Matches real paying customers back to the ads that brought them so Google stops chasing spam form fills.',
      in_house: 'Joins ad spend to CRM stages weekly, catches cheap spam-lead campaigns, and builds clean customer upload files for Google.',
      agency: 'Closes the loop between ads and client CRMs weekly, spotting junk-lead traps and prepping clean offline conversion uploads.',
    },
  },
  {
    id: 'calendar_pitch',
    name: 'Night-Before Call Prep & Prospect Pitches',
    cadence: 'Only before booked meetings',
    aiWeight: 0.25,
    needs: 'Read-only Google Calendar or prospect list',
    roles: ['agency'],
    copy: {
      solo: 'Preps a short summary before your marketing review.',
      in_house: 'Writes a 1-page cheat sheet 2 hours before your weekly marketing meeting.',
      agency: 'Checks tomorrow\'s calendar at 9 PM: builds 4 rebuilt prospect landing pages + portal preview for sales calls, and 1-page cheat sheets before client calls.',
    },
  },
  {
    id: 'agency_hive_mind',
    name: 'Private Cross-Client Winning Patterns',
    cadence: 'Weekly (100% local on your computer)',
    aiWeight: 0.02,
    needs: '2+ accounts in local memory',
    roles: ['agency'],
    copy: {
      solo: 'Saves your own verified wins locally so your AI gets sharper every month.',
      in_house: 'Shares verified wins across your brands privately on your machine.',
      agency: 'Spots wins verified across 2+ clients locally (zero data leaves your machine) and suggests testing them on similar accounts.',
    },
  },
];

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

function getLiveConnectionStatus() {
  const base = process.env.PPCIO_HOME || path.join(os.homedir(), '.ppcio');
  const apiCfg = readJsonSafe(path.join(base, 'secrets', 'google-ads.json'));
  const brCfg = readJsonSafe(path.join(base, 'secrets', 'google-ads-bridge.json'));
  const extra = readJsonSafe(path.join(base, 'secrets', 'connectors.json')) || {};
  const connectors = {
    meta: Boolean(extra.meta && extra.meta.access_token && extra.meta.ad_account_id),
    shopify: Boolean(extra.shopify && extra.shopify.shop_domain && extra.shopify.access_token),
    stripe: Boolean(extra.stripe && extra.stripe.api_key),
    clarity: Boolean(extra.clarity && extra.clarity.api_token),
    hubspot: Boolean(extra.hubspot && extra.hubspot.access_token),
    calendar_ics: Boolean(extra.calendar && extra.calendar.ics_url),
    notify_webhook: Boolean(extra.notify && extra.notify.webhook_url),
  };
  if (apiCfg && apiCfg.client_id && apiCfg.refresh_token && apiCfg.developer_token) {
    return {
      mode: 'CONNECTED_API',
      label: `Google Ads API live (${(apiCfg.customer_ids || []).length} account(s))`,
      write_enabled: Boolean(apiCfg.write_enabled),
      connectors,
    };
  }
  if (brCfg && (brCfg.sheet_csv_url || brCfg.sync_folder)) {
    return {
      mode: 'CONNECTED_SCRIPT_BRIDGE',
      label: '60-second Google Ads Script bridge live',
      write_enabled: false,
      connectors,
    };
  }
  return {
    mode: 'NOT_CONNECTED',
    label: 'Google Ads not connected live yet (CSV mode)',
    write_enabled: false,
    connectors,
  };
}

function scanWorkspace(root) {
  const result = {
    root,
    landing_pages: [],
    reports: [],
    portals: [],
    ops: null,
    mer_cfo: null,
    lead_quality: null,
    preflight: null,
    memory: [],
    actions_graded: [],
    loops_config: null,
    inbox: null,
    live_connection: getLiveConnectionStatus(),
  };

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

  // 4. Cross-Channel MER/CFO, CRM Lead Quality, Pre-Flight Rollback, Memory & Loops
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
      if (f === 'actions.json') {
        const a = readJsonSafe(path.join(memRoot, f));
        if (Array.isArray(a)) result.actions_graded = a;
        continue;
      }
      const m = readJsonSafe(path.join(memRoot, f));
      if (m) result.memory.push(m);
    }
  }
  result.loops_config = readJsonSafe(path.join(root, '.ppcio/loops/config.json')) || {
    role: 'solo',
    account_count: 1,
    autonomy_level: 1,
    weekly_ai_run_cap: 15,
    enabled_loops: ROLE_META.solo.defaultLoops,
  };
  result.inbox = readJsonSafe(path.join(root, '.ppcio/loops/inbox.json'));

  return result;
}

function appShellHtml(focus) {
  const safeFocus = JSON.stringify(focus || '');
  const safeRoles = JSON.stringify(ROLE_META);
  const safeLoops = JSON.stringify(LOOP_DEFS);
  const safeSystems = JSON.stringify(SYSTEMS_CATALOG);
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
    .rail{background:var(--rail);border-right:1px solid var(--line);display:flex;flex-direction:column;overflow-y:auto;padding:18px 14px;gap:14px}
    .brand{display:flex;align-items:center;gap:10px;padding:4px 6px;font-weight:800;font-size:16px;letter-spacing:-.02em}
    .mark{width:26px;height:26px;border-radius:7px;background:var(--acc);display:grid;place-items:center;color:#fff;font-size:13px}
    .grp-lbl{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);padding:0 8px;margin-bottom:6px}
    .nav-btn{width:100%;text-align:left;background:transparent;color:var(--ink);border:1px solid transparent;border-radius:10px;padding:9px 10px;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:8px;font:inherit}
    .nav-btn:hover{background:rgba(255,255,255,.05)}
    .nav-btn.active{background:rgba(128,87,255,.18);border-color:rgba(128,87,255,.45);color:#fff}
    .badge{font-size:11px;font-weight:700;padding:2px 7px;border-radius:99px;background:rgba(255,255,255,.08);color:var(--muted);white-space:nowrap}
    .b-bad{background:rgba(239,68,68,.18);color:#fca5a5}.b-good{background:rgba(34,197,94,.18);color:#86efac}.b-warn{background:rgba(245,158,11,.18);color:#fcd34d}.b-acc{background:rgba(128,87,255,.22);color:#d8ccff}
    .main{display:grid;grid-template-rows:56px minmax(0,1fr) auto;min-width:0;height:100vh}
    .topbar{background:var(--rail);border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 16px;min-width:0}
    .vtabs{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;align-items:center}
    .vtab{background:transparent;color:var(--muted);border:1px solid var(--line);border-radius:8px;padding:6px 11px;font:600 12.5px/1 inherit;cursor:pointer;white-space:nowrap}
    .vtab.active{background:var(--acc);color:#fff;border-color:var(--acc)}
    .tools{display:flex;gap:8px;align-items:center;flex-shrink:0}
    .tbtn{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font:600 12px/1 inherit;cursor:pointer;text-decoration:none}
    .tbtn.active{border-color:var(--acc);color:#d6c8ff}
    .stage{background:#111116;display:flex;justify-content:center;align-items:stretch;padding:12px;overflow:auto;min-height:0}
    .frame-wrap{width:100%;height:100%;background:#fff;border-radius:12px;overflow:hidden;border:1px solid var(--line);transition:width .2s ease}
    .frame-wrap.phone{width:390px;max-width:100%;margin:0 auto;border-radius:26px;border:6px solid #252530}
    iframe{width:100%;height:100%;border:0;display:block;background:#fff}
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
    .ov-v{font-size:26px;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1.15}
    .ov-sub{font-size:13.5px;color:var(--muted);margin-top:6px;line-height:1.5}
    .ov-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
    .ov-list{margin:8px 0 0;padding-left:18px;color:var(--muted);font-size:13.5px;display:grid;gap:6px}
    .ov-btn{display:inline-flex;align-items:center;gap:6px;margin-top:10px;margin-right:8px;padding:8px 13px;border-radius:8px;background:rgba(128,87,255,.18);color:#e8e1ff;border:1px solid rgba(128,87,255,.45);font-size:12.5px;font-weight:600;text-decoration:none;cursor:pointer}
    .ov-btn:hover{background:rgba(128,87,255,.28)}
    .ov-btn-good{background:rgba(34,197,94,.16);color:#bbf7d0;border-color:rgba(34,197,94,.42)}
    .ov-btn-rb{background:rgba(245,158,11,.15);color:#fde68a;border-color:rgba(245,158,11,.4)}
    .ov-btn-ghost{background:transparent;color:var(--muted);border-color:var(--line)}
    .banner{background:linear-gradient(135deg,rgba(128,87,255,.16),rgba(34,197,94,.08));border:1px solid rgba(128,87,255,.35);border-radius:14px;padding:16px 18px;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
    .banner-warn{background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.35);border-radius:14px;padding:14px 18px;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
    .pill-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
    .seg{display:inline-flex;background:#111116;border:1px solid var(--line);border-radius:10px;padding:3px;gap:3px}
    .seg button{background:transparent;color:var(--muted);border:0;border-radius:7px;padding:7px 12px;font:600 12.5px/1 inherit;cursor:pointer}
    .seg button.active{background:var(--acc);color:#fff}
    .inbox-card{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--acc);border-radius:14px;padding:18px;display:grid;gap:10px}
    .inbox-card.p-urgent{border-left-color:var(--bad)}
    .inbox-card.p-high{border-left-color:var(--warn)}
    .inbox-card.p-win{border-left-color:var(--good)}
    .inbox-card.decided{opacity:.62}
    .card-top{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
    .card-title{font-size:16px;font-weight:750;color:#fff;margin:0}
    .loop-card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px;display:flex;flex-direction:column;justify-content:space-between;gap:12px}
    .loop-card.off{opacity:.55}
    .toggle-btn{padding:6px 12px;border-radius:99px;font:700 12px/1 inherit;border:1px solid var(--line);cursor:pointer}
    .toggle-on{background:rgba(34,197,94,.18);color:#86efac;border-color:rgba(34,197,94,.45)}
    .toggle-off{background:rgba(255,255,255,.06);color:var(--muted)}
    .cost-box{background:#121218;border:1px solid rgba(34,197,94,.35);border-radius:14px;padding:16px 18px;display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;align-items:center}
    .step-chain{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
    .step-pill{font-size:11.5px;font-weight:600;padding:4px 9px;border-radius:7px;background:rgba(128,87,255,.12);border:1px solid rgba(128,87,255,.28);color:#e4dcff}
    .step-arr{color:var(--muted);font-size:11px;font-weight:700}
    .q-btn{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:99px;background:rgba(255,255,255,.1);color:#d8ccff;border:1px solid rgba(255,255,255,.2);font:700 11px/1 inherit;cursor:pointer;margin-left:6px;vertical-align:middle}
    .q-box{margin-top:8px;padding:9px 11px;border-radius:8px;background:#111116;border:1px solid rgba(128,87,255,.35);font-size:12.5px;color:#d6d6e6;display:none}
    .q-box.open{display:block}
    .conn-form{display:none;margin-top:10px;padding-top:10px;border-top:1px solid var(--line);gap:8px}
    .conn-form.open{display:grid}
    .conn-form input{width:100%;padding:8px 10px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);font:13px/1.3 inherit}
    @media (max-width:960px){.ov-row{grid-template-columns:1fr}}
    @media (max-width:860px){body{grid-template-columns:1fr;grid-template-rows:auto minmax(0,1fr)}.rail{max-height:220px;border-right:0;border-bottom:1px solid var(--line)}.main{height:auto;min-height:0}}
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
      <div class="ov"><div class="ov-card"><div class="ov-k">Loading</div><div class="ov-sub">Scanning your accounts, reports, landing pages, and morning inbox...</div></div></div>
    </div>
    <form class="bar" id="req-form">
      <input id="req-input" type="text" placeholder="Ask your AI for a change or say 'connect my Google Ads API'...">
      <button type="submit">Send Change to AI</button>
      <span class="status" id="req-status"></span>
    </form>
  </section>
<script>
const FOCUS = ${safeFocus};
const ROLE_META = ${safeRoles};
const LOOP_DEFS = ${safeLoops};
const SYSTEMS_CATALOG = ${safeSystems};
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

  const pendingCount = (WS.inbox && WS.inbox.cards) ? WS.inbox.cards.filter(c => c.status === 'pending').length : 0;
  const roleKey = (WS.loops_config && WS.loops_config.role) || 'solo';

  const addTopBtn = (id, label, badgeHtml, onClick) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'nav-btn';
    b.dataset.itemId = id;
    b.innerHTML = '<span>' + esc(label) + '</span>' + badgeHtml;
    b.addEventListener('click', onClick);
    nav.appendChild(b);
  };

  addTopBtn('__systems__', 'Systems Map', '<span class="badge b-acc">10 Flows</span>', () => renderSystems());
  addTopBtn('__inbox__', 'Morning Inbox', pendingCount > 0 ? '<span class="badge b-bad">' + pendingCount + ' ready</span>' : '<span class="badge b-good">Calm</span>', () => renderInbox());
  addTopBtn('__loops__', 'Loops & Autopilot', '<span class="badge b-acc">' + esc(roleKey === 'in_house' ? 'In-House' : (roleKey === 'agency' ? 'Agency' : 'Solo')) + '</span>', () => renderLoops());
  const connLive = WS.live_connection && WS.live_connection.mode !== 'NOT_CONNECTED';
  addTopBtn('__connections__', 'Live Connections', connLive ? '<span class="badge b-good">Live</span>' : '<span class="badge b-warn">Setup</span>', () => renderConnections());
  addTopBtn('__sim__', 'Budget Simulator', '<span class="badge">$0 math</span>', () => renderSimulator());
  addTopBtn('__overview__', 'Command Overview', '<span class="badge b-good">OS</span>', () => renderOverview());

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

  const prevId = preserveSelection && curItem ? curItem.id : null;
  const targetId = prevId || (FOCUS || '__overview__');
  if (targetId === '__systems__') renderSystems();
  else if (targetId === '__inbox__') renderInbox();
  else if (targetId === '__loops__') renderLoops();
  else if (targetId === '__connections__') renderConnections();
  else if (targetId === '__sim__') renderSimulator();
  else if (targetId === '__overview__' || !ITEMS.length) renderOverview();
  else if (ITEMS.find(x => x.id === targetId)) selectItem(targetId, preserveSelection && curView ? curView.id : null);
  else renderOverview();
}

function setActiveNav(id, heading){
  curItem = { id, name: heading, views: [] };
  curView = null;
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.itemId === id));
  document.getElementById('vtabs').innerHTML = '<span style="font-weight:700;color:#fff;font-size:13.5px;">' + esc(heading) + '</span>';
  document.getElementById('open-raw').href = '/api/workspace';
}

function renderInbox(){
  setActiveNav('__inbox__', 'Morning Approval Inbox · Decisions Ready While You Slept');
  const inbox = WS.inbox;
  const conn = WS.live_connection || {};
  const roleKey = (WS.loops_config && WS.loops_config.role) || 'solo';

  let connBanner = '';
  if (conn.mode === 'NOT_CONNECTED') {
    connBanner = '<div class="banner-warn">'
      + '<div><strong style="color:#fde68a;">Live Google Ads not connected yet</strong>'
      + '<div class="ov-sub" style="margin-top:3px;color:#e7e5e4;">Exporting CSVs works for a quick check, but connecting the Google Ads API (or the 60-second script bridge) lets PPC.io watch your accounts every morning for $0 in AI tokens.</div></div>'
      + '<button type="button" class="ov-btn ov-btn-rb" style="margin:0;" data-act="go-conn">Connect Google Ads Live</button>'
      + '</div>';
  } else {
    connBanner = '<div class="banner">'
      + '<div><strong style="color:#bbf7d0;">' + esc(conn.label) + '</strong>'
      + '<div class="ov-sub" style="margin-top:2px;">Daily safety math runs automatically for $0.00 in AI tokens. Only real issues show up below.</div></div>'
      + '<button type="button" class="ov-btn" style="margin:0;" onclick="renderLoops()">Tune Loops &amp; Cadence</button>'
      + '</div>';
  }

  let bodyHtml = '';
  if (!inbox || !inbox.cards || !inbox.cards.length) {
    bodyHtml = '<div class="ov-card">'
      + '<div class="ov-k">See What Your Morning Inbox Looks Like</div>'
      + '<div class="ov-v" style="font-size:21px;">Preview a realistic morning queue tailored to your role in 5 seconds</div>'
      + '<div class="ov-sub">Pick how you run ads below. We will fill your inbox with real-world examples showing how PPC.io watches accounts overnight, hides quiet ones, and puts ready-to-approve actions here.</div>'
      + '<div class="pill-row" style="margin-top:14px;">'
      + '<button type="button" class="ov-btn" data-act="demo" data-val="solo">Preview as Solo / Business Owner</button>'
      + '<button type="button" class="ov-btn" data-act="demo" data-val="in_house">Preview as In-House Marketer</button>'
      + '<button type="button" class="ov-btn" data-act="demo" data-val="agency">Preview as PPC Agency (24 clients)</button>'
      + '</div></div>';
  } else {
    const calmCount = (inbox.calm_accounts || []).length;
    const pending = inbox.cards.filter(c => c.status === 'pending').length;
    bodyHtml = '<div class="ov-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">'
      + '<div><div class="ov-k">Morning Check' + (inbox.is_demo ? ' (Interactive Demo Preview)' : '') + '</div>'
      + '<div style="font-weight:700;font-size:15px;color:#fff;">' + esc(inbox.headline) + '</div>'
      + (calmCount ? '<div class="ov-sub">' + calmCount + ' calm account(s) collapsed automatically so you only review what matters.</div>' : '')
      + '</div>'
      + '<div class="pill-row">'
      + '<span class="badge b-good">Layer-1 Math: $0.00</span>'
      + '<span class="badge b-acc">' + pending + ' Waiting</span>'
      + '<button type="button" class="ov-btn ov-btn-ghost" style="margin:0;" data-act="go-loops">Switch Role / Loops</button>'
      + '</div></div>';

    bodyHtml += inbox.cards.map(c => {
      const pCls = c.priority === 'urgent' ? 'p-urgent' : (c.priority === 'high' ? 'p-high' : (c.priority === 'win' ? 'p-win' : ''));
      const decided = c.status && c.status !== 'pending';
      const badgeCls = c.priority === 'urgent' ? 'b-bad' : (c.priority === 'win' ? 'b-good' : (c.priority === 'high' ? 'b-warn' : 'b-acc'));
      return '<div class="inbox-card ' + pCls + (decided ? ' decided' : '') + '">'
        + '<div class="card-top">'
        + '<div class="pill-row"><span class="badge ' + badgeCls + '">' + esc(c.category) + '</span><span class="badge">' + esc(c.account) + '</span></div>'
        + '<span class="badge ' + (c.status === 'approved' ? 'b-good' : (c.status === 'rejected' ? 'b-bad' : 'b-warn')) + '">'
        + esc(c.status === 'approved' ? 'Approved (14-Day Grade Scheduled)' : (c.status === 'rejected' ? 'Rejected (Saved to Memory)' : (c.impact_label || 'Needs OK'))) + '</span>'
        + '</div>'
        + '<h3 class="card-title">' + esc(c.title) + '</h3>'
        + '<div class="ov-sub" style="margin:0;color:#d6d6e6;">' + esc(c.summary) + '</div>'
        + '<div class="ov-sub" style="margin:0;"><strong>Suggested move:</strong> ' + esc(c.recommended_action) + ' &middot; <span style="color:#86efac;">' + esc(c.safety_note || '') + '</span></div>'
        + (c.decision_note ? '<div class="ov-sub" style="margin:0;color:#fde68a;">Your saved rule: "' + esc(c.decision_note) + '"</div>' : '')
        + (!decided ? '<div class="pill-row" style="margin-top:4px;">'
          + '<button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="approve" data-val="' + esc(c.id) + '">Approve</button>'
          + '<button type="button" class="ov-btn ov-btn-ghost" style="margin:0;" data-act="reject" data-val="' + esc(c.id) + '">Reject &amp; Teach Memory</button>'
          + (c.apply_path ? '<a class="ov-btn" style="margin:0;" href="' + esc(c.apply_path) + '" download>Download SAFE-APPLY.csv</a>' : '')
          + (c.rollback_path ? '<a class="ov-btn ov-btn-rb" style="margin:0;" href="' + esc(c.rollback_path) + '" download>Download 1-Click Undo CSV</a>' : '')
          + '</div>' : (
            (c.apply_path || c.rollback_path) ? '<div class="pill-row" style="margin-top:4px;">'
              + (c.apply_path ? '<a class="ov-btn" style="margin:0;" href="' + esc(c.apply_path) + '" download>Download SAFE-APPLY.csv</a>' : '')
              + (c.rollback_path ? '<a class="ov-btn ov-btn-rb" style="margin:0;" href="' + esc(c.rollback_path) + '" download>Download 1-Click Undo CSV</a>' : '')
              + '</div>' : ''
          ))
        + '</div>';
    }).join('');
  }

  document.getElementById('stage').innerHTML = '<div class="ov">' + connBanner + bodyHtml + '</div>';
}

function calcCost(role, accts, enabledList, cap){
  let runs = 0;
  for (const lp of LOOP_DEFS) {
    if (enabledList.includes(lp.id)) runs += lp.aiWeight * accts;
  }
  const capped = Math.min(Math.ceil(runs), cap);
  const apiUsd = (capped * 0.12).toFixed(2);
  return { runs: capped, apiUsd };
}

function renderLoops(){
  setActiveNav('__loops__', 'Loops & Autopilot · Pick What Works While You Sleep');
  const cfg = WS.loops_config || { role: 'solo', account_count: 1, autonomy_level: 1, weekly_ai_run_cap: 15, enabled_loops: ROLE_META.solo.defaultLoops };
  const role = cfg.role in ROLE_META ? cfg.role : 'solo';
  const accts = Math.max(1, Number(cfg.account_count || 1));
  const enabled = Array.isArray(cfg.enabled_loops) ? cfg.enabled_loops : ROLE_META[role].defaultLoops;
  const cap = Math.max(5, Number(cfg.weekly_ai_run_cap || 20));
  const autoLvl = Number(cfg.autonomy_level ?? 1);
  const cost = calcCost(role, accts, enabled, cap);

  const visibleLoops = LOOP_DEFS.filter(l => l.roles.includes(role));
  const autoLabels = [
    'Level 0: Watch & Alert Only',
    'Level 1: Draft Overnight, You Click Approve (Recommended)',
    'Level 2: Safe Auto Hygiene + 1-Click Undo',
  ];

  const headerHtml = '<div class="ov-card" style="display:grid;gap:14px;">'
    + '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">'
    + '<div><div class="ov-k">Tailored To How You Work</div>'
    + '<div style="font-size:18px;font-weight:800;color:#fff;">' + esc(ROLE_META[role].label) + '</div>'
    + '<div class="ov-sub" style="margin-top:2px;">' + esc(ROLE_META[role].blurb) + '</div></div>'
    + '<div class="seg">'
    + '<button type="button" class="' + (role==='solo'?'active':'') + '" data-act="role" data-val="solo">Solo / Owner</button>'
    + '<button type="button" class="' + (role==='in_house'?'active':'') + '" data-act="role" data-val="in_house">In-House</button>'
    + '<button type="button" class="' + (role==='agency'?'active':'') + '" data-act="role" data-val="agency">Agency</button>'
    + '</div></div>'
    + '<div class="cost-box">'
    + '<div><div class="ov-k">Accounts Watched</div><div style="display:flex;align-items:center;gap:10px;"><input id="acct-slider" type="range" min="1" max="' + (role==='solo'?5:(role==='in_house'?15:80)) + '" value="' + accts + '" oninput="updateAccountsPreview(this.value)" onchange="saveLoopConfig({account_count:Number(this.value)})" style="width:120px;"><strong id="acct-val" style="font-size:18px;">' + accts + '</strong></div></div>'
    + '<div><div class="ov-k">Daily Monitoring Math</div><div class="ov-v" style="font-size:22px;color:#86efac;">$0.00 / wk</div><div class="ov-sub" style="margin-top:2px;">Runs in local Python (0 AI tokens)</div></div>'
    + '<div><div class="ov-k">Targeted AI Wake-Ups</div><div class="ov-v" id="cost-runs" style="font-size:22px;">~' + cost.runs + ' runs / wk</div><div class="ov-sub" id="cost-usd" style="margin-top:2px;">Included in Claude/ChatGPT plan (or ~$' + cost.apiUsd + '/wk API)</div></div>'
    + '<div><button type="button" class="ov-btn ov-btn-good" style="margin:0;width:100%;justify-content:center;" data-act="demo" data-val="' + role + '">Preview Inbox for ' + esc(role==='in_house'?'In-House':(role==='agency'?'Agency':'Solo')) + '</button></div>'
    + '</div>'
    + '<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-top:4px;">'
    + '<div class="ov-sub" style="margin:0;"><strong>Control Dial:</strong> ' + esc(autoLabels[autoLvl] || autoLabels[1]) + '</div>'
    + '<div class="pill-row">'
    + '<button type="button" class="ov-btn ' + (cfg.schedule_installed ? 'ov-btn-good' : 'ov-btn-ghost') + '" style="margin:0;" data-act="toggle-sched" data-val="' + (cfg.schedule_installed ? 'off' : 'on') + '">' + (cfg.schedule_installed ? 'Daily 6 AM Schedule: Active' : 'Turn On Daily 6 AM Schedule') + '</button>'
    + '<div class="seg">'
    + '<button type="button" class="' + (autoLvl===0?'active':'') + '" data-act="auto" data-val="0">Watch Only</button>'
    + '<button type="button" class="' + (autoLvl===1?'active':'') + '" data-act="auto" data-val="1">You Approve</button>'
    + '<button type="button" class="' + (autoLvl===2?'active':'') + '" data-act="auto" data-val="2">Safe Auto</button>'
    + '</div></div></div></div>';

  const cardsHtml = '<div class="ov-row">' + visibleLoops.map(lp => {
    const isOn = enabled.includes(lp.id);
    return '<div class="loop-card' + (isOn ? '' : ' off') + '">'
      + '<div>'
      + '<div class="card-top"><span class="badge b-acc">' + esc(lp.cadence) + '</span>'
      + '<button type="button" class="toggle-btn ' + (isOn ? 'toggle-on' : 'toggle-off') + '" data-act="toggle-loop" data-val="' + lp.id + '">' + (isOn ? 'Active' : 'Paused') + '</button></div>'
      + '<h3 class="card-title" style="margin-top:10px;">' + esc(lp.name) + '</h3>'
      + '<div class="ov-sub" style="color:#d6d6e6;">' + esc(lp.copy[role] || lp.copy.solo) + '</div>'
      + '</div>'
      + '<div class="ov-sub" style="margin:0;font-size:12px;">Needs: <strong>' + esc(lp.needs) + '</strong></div>'
      + '</div>';
  }).join('') + '</div>';

  document.getElementById('stage').innerHTML = '<div class="ov">' + headerHtml + cardsHtml + '</div>';
}

document.getElementById('stage').addEventListener('click', (e) => {
  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const act = btn.dataset.act;
  const val = btn.dataset.val || '';
  if (act === 'role') switchRole(val);
  else if (act === 'demo') seedDemo(val);
  else if (act === 'toggle-loop') toggleLoop(val);
  else if (act === 'auto') saveLoopConfig({ autonomy_level: Number(val) });
  else if (act === 'approve') decideCard(val, 'approved');
  else if (act === 'reject') rejectCard(val);
  else if (act === 'go-loops') renderLoops();
  else if (act === 'go-conn') renderConnections();
  else if (act === 'go-sys') renderSystems();
  else if (act === 'toggle-sched') toggleSchedule(val === 'on');
  else if (act === 'show-bridge') loadBridgeScript();
  else if (act === 'copy-bridge') copyBridgeScript();
  else if (act === 'ask-connect') askConnect(val);
  else if (act === 'run-sim') runBudgetSim();
  else if (act === 'run-doctor') runHealthDoctor();
  else if (act === 'open-conn-form') toggleConnForm(val);
  else if (act === 'save-conn') saveConnForm(val);
  else if (act === 'save-setup') saveQuickSetup();
  else if (act === 'start-sys') startSystem(val);
  else if (act === 'toggle-q') {
    const el = document.getElementById(val);
    if (el) el.classList.toggle('open');
  }
});

let showAllSystems = false;

function renderSystems(){
  setActiveNav('__systems__', 'The 10 End-to-End PPC.io Systems · Visual Workflow Map');
  const cfg = WS.loops_config || { role: 'solo', website: '' };
  const role = cfg.role in ROLE_META ? cfg.role : 'solo';
  const list = showAllSystems ? SYSTEMS_CATALOG : SYSTEMS_CATALOG.filter(s => s.roles.includes(role));

  const setupHtml = '<div class="banner" style="align-items:flex-end;">'
    + '<div style="flex:1;min-width:260px;">'
    + '<div class="ov-k" style="color:#d8ccff;">Quick 3-Click Personalization (Zero Technical Setup)</div>'
    + '<div style="font-size:17px;font-weight:800;color:#fff;">See the exact multi-step systems built for how you work</div>'
    + '<div class="ov-sub" style="margin-top:4px;color:#d6d6e6;">Every system chains live data, $0 local code checks, senior AI craft, and hard safety gates together. Pick your role and paste your website below to tailor every screen.</div>'
    + '</div>'
    + '<div class="pill-row" style="align-items:center;">'
    + '<div class="seg">'
    + '<button type="button" class="' + (role==='solo'?'active':'') + '" data-act="role" data-val="solo">Solo / Owner</button>'
    + '<button type="button" class="' + (role==='in_house'?'active':'') + '" data-act="role" data-val="in_house">In-House</button>'
    + '<button type="button" class="' + (role==='agency'?'active':'') + '" data-act="role" data-val="agency">Agency</button>'
    + '</div>'
    + '<input id="setup-url" type="text" placeholder="https://yourwebsite.com" value="' + esc(cfg.website || '') + '" style="padding:8px 11px;border-radius:9px;background:#111116;color:#fff;border:1px solid var(--line);width:220px;">'
    + '<button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="save-setup">Save Profile</button>'
    + '</div></div>';

  const cardsHtml = '<div class="ov-row">' + list.map(s => {
    const chain = s.steps.map((st, idx) => '<span class="step-pill">' + esc(st) + '</span>' + (idx < s.steps.length - 1 ? '<span class="step-arr">-&gt;</span>' : '')).join('');
    return '<div class="ov-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">'
      + '<div>'
      + '<div class="card-top"><span class="badge b-acc">System ' + s.num + '</span><span class="badge ' + (s.status==='LIVE'?'b-good':'b-warn') + '">' + (s.status==='LIVE'?'Live Now':'Roadmap Next') + '</span></div>'
      + '<h3 class="card-title" style="margin-top:8px;">' + esc(s.name) + '</h3>'
      + '<div class="ov-sub" style="color:#d6d6e6;">' + esc(s.pitch) + '</div>'
      + '<div class="step-chain">' + chain + '</div>'
      + '</div>'
      + '<div class="pill-row"><button type="button" class="ov-btn" style="margin:0;" data-act="start-sys" data-val="' + esc(s.id) + '">' + (s.jump ? 'Open Live Tool' : 'Ask My AI To Run This') + '</button></div>'
      + '</div>';
  }).join('') + '</div>';

  document.getElementById('stage').innerHTML = '<div class="ov">' + setupHtml + cardsHtml + '</div>';
}

async function saveQuickSetup(){
  const inp = document.getElementById('setup-url');
  const website = inp ? inp.value.trim() : '';
  const role = (WS.loops_config && WS.loops_config.role) || 'solo';
  await fetch('/api/setup/profile', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ role, website }) });
  document.getElementById('req-status').textContent = website ? ('Saved ' + website + ' to your local profile!') : 'Profile updated!';
  await loadState(true);
}

function startSystem(sysId){
  const s = SYSTEMS_CATALOG.find(x => x.id === sysId);
  if (!s) return;
  if (s.jump === '__inbox__') { renderInbox(); return; }
  if (s.jump === '__sim__') { renderSimulator(); return; }
  const site = (WS.loops_config && WS.loops_config.website) ? (' for ' + WS.loops_config.website) : '';
  const inp = document.getElementById('req-input');
  inp.value = s.prompt + site;
  inp.focus();
  document.getElementById('req-status').textContent = 'Ready! Click Send Change to AI or paste into your chat.';
}

async function runHealthDoctor(){
  const box = document.getElementById('doctor-box');
  if (!box) return;
  box.style.display = 'block';
  box.innerHTML = '<div class="ov-sub">Running local health check...</div>';
  const r = await fetch('/api/doctor');
  const d = await r.json();
  box.innerHTML = '<div class="ov-k" style="margin-bottom:8px;">System Health Check (' + esc(d.overall) + ' &middot; v' + esc(d.version) + ')</div>'
    + '<div style="display:grid;gap:8px;">' + (d.checks || []).map(c => (
      '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:8px 10px;border-radius:8px;background:#111116;border:1px solid var(--line);">'
      + '<div><strong style="color:#fff;">' + esc(c.name) + '</strong><div class="ov-sub" style="margin-top:2px;">' + esc(c.detail) + (c.fix ? ' <span style="color:#fde68a;">Next: ' + esc(c.fix) + '</span>' : '') + '</div></div>'
      + '<span class="badge ' + (c.status==='PASS'?'b-good':(c.status==='WARN'?'b-warn':'b-acc')) + '">' + esc(c.status) + '</span>'
      + '</div>'
    )).join('') + '</div>';
}

function toggleConnForm(key){
  const el = document.getElementById('cform-' + key);
  if (el) el.classList.toggle('open');
}

async function saveConnForm(key){
  const box = document.getElementById('cform-' + key);
  if (!box) return;
  const fields = {};
  box.querySelectorAll('input[data-field]').forEach(i => { fields[i.dataset.field] = i.value.trim(); });
  const r = await fetch('/api/connectors/save', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ provider: key, fields }) });
  const st = document.getElementById('cst-' + key);
  if (r.ok) {
    if (st) st.textContent = 'Saved securely to ~/.ppcio/secrets/connectors.json (0600, private to your machine).';
    await loadState(true);
  } else {
    const err = await r.text();
    if (st) st.textContent = 'Check fields: ' + err;
  }
}

async function toggleSchedule(turnOn){
  await fetch('/api/loops/schedule', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ enable: turnOn }) });
  await loadState(true);
}

function askConnect(platform){
  const inp = document.getElementById('req-input');
  inp.value = 'Walk me through connecting ' + platform + ' live step by step in plain English';
  inp.focus();
  document.getElementById('req-status').textContent = 'Click Send Change to AI or paste this into your chat!';
}

async function loadBridgeScript(){
  const box = document.getElementById('bridge-box');
  if (!box) return;
  const r = await fetch('/api/bridge-script');
  const txt = await r.text();
  box.style.display = 'block';
  document.getElementById('bridge-code').value = txt;
}

function copyBridgeScript(){
  const ta = document.getElementById('bridge-code');
  if (!ta) return;
  ta.select();
  if (navigator.clipboard) navigator.clipboard.writeText(ta.value).catch(() => {});
  const st = document.getElementById('bridge-status');
  if (st) st.textContent = 'Copied! Paste into Google Ads -> Scripts and schedule Daily at 5:00 AM.';
}

function renderConnections(){
  setActiveNav('__connections__', 'Live Data Connections · Stop Exporting CSVs by Hand');
  const conn = WS.live_connection || {};
  const ex = conn.connectors || {};
  const role = (WS.loops_config && WS.loops_config.role) || 'solo';
  const gLive = conn.mode !== 'NOT_CONNECTED';

  const intro = '<div class="banner">'
    + '<div><strong style="color:#fff;font-size:15px;">Why connect live instead of exporting CSVs?</strong>'
    + '<div class="ov-sub" style="margin-top:3px;color:#d6d6e6;">With a live connection, your computer checks your accounts every morning at 6 AM for $0 in AI tokens, catches broken tracking before it wastes a weekend budget, and keeps reports fresh automatically. All keys stay strictly private in ~/.ppcio/secrets/ on your computer.</div></div>'
    + '<div class="pill-row">'
    + '<span class="badge ' + (gLive ? 'b-good' : 'b-warn') + '">' + esc(conn.label || 'Not connected') + '</span>'
    + '<button type="button" class="ov-btn" style="margin:0;" data-act="run-doctor">Run System Health Check</button>'
    + '</div></div>'
    + '<div id="doctor-box" class="ov-card" style="display:none;"></div>';

  const gCard = '<div class="ov-card" style="display:grid;gap:12px;">'
    + '<div class="card-top"><span class="badge ' + (gLive ? 'b-good' : 'b-warn') + '">' + (gLive ? 'Connected' : 'Start Here (#1 Priority)') + '</span><span class="badge">Read-only by default</span></div>'
    + '<h3 class="card-title">Google Ads (1 Account or Full Agency MCC)</h3>'
    + '<div class="ov-sub" style="margin:0;color:#d6d6e6;">Two easy ways to connect: (1) <strong>Direct API with 1-click browser sign-in</strong> (5 mins, best long-term), or (2) <strong>60-Second Daily Script Bridge</strong> (paste one script into Google Ads to get live daily data today while Google approves your API token).</div>'
    + '<div class="pill-row">'
    + '<button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="ask-connect" data-val="Google Ads API (1-click browser sign-in)">Walk Me Through API Sign-In</button>'
    + '<button type="button" class="ov-btn" style="margin:0;" data-act="show-bridge">View &amp; Copy 60-Second Script</button>'
    + '</div>'
    + '<div id="bridge-box" style="display:none;margin-top:6px;">'
    + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;"><span class="ov-sub" style="margin:0;">Paste into Google Ads -&gt; Tools -&gt; Scripts, add a blank Google Sheet URL, schedule Daily 5 AM:</span><button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="copy-bridge">Copy Script</button></div>'
    + '<textarea id="bridge-code" readonly style="width:100%;height:160px;background:#0c0c0e;color:#bbf7d0;border:1px solid var(--line);border-radius:10px;padding:10px;font:12px/1.4 ui-monospace,monospace;"></textarea>'
    + '<div id="bridge-status" class="status" style="margin-top:6px;"></div>'
    + '</div></div>';

  const extras = [
    { key: 'shopify', live: ex.shopify, title: 'Shopify (Real Store Sales)', desc: 'Compares what Google and Meta claim they sold against actual money banked in Shopify so you always know true profit.', roles: ['solo', 'in_house', 'agency'], inputs: [{f:'shop_domain', ph:'yourstore.myshopify.com'}, {f:'access_token', ph:'Shopify Admin read-only token', pw:true}] },
    { key: 'stripe', live: ex.stripe, title: 'Stripe (Real Bank Revenue)', desc: 'Pulls actual Stripe charges to verify true acquisition profit and stop platform over-claiming.', roles: ['solo', 'in_house', 'agency'], inputs: [{f:'api_key', ph:'Stripe restricted read-only key', pw:true}] },
    { key: 'meta', live: ex.meta, title: 'Meta Ads (Read-Only)', desc: 'Pulls daily Meta spend and sales to catch double-counting, ad fatigue, and whether Meta lifts Google Brand search.', roles: ['solo', 'in_house', 'agency'], inputs: [{f:'ad_account_id', ph:'Ad Account ID (e.g. 123456789)'}, {f:'access_token', ph:'Meta ads_read token', pw:true}] },
    { key: 'clarity', live: ex.clarity, title: 'Microsoft Clarity (Free Click & Scroll Proof)', desc: 'Spots phone rage-clicks and where visitors give up on your landing page. Cached locally so it never hits Clarity daily limits.', roles: ['solo', 'in_house', 'agency'], inputs: [{f:'api_token', ph:'Clarity Data Export read-only token', pw:true}] },
    { key: 'hubspot', live: ex.hubspot, title: 'HubSpot CRM (Real Paying Customers)', desc: 'Matches real qualified leads and closed deals back to your ads so Google stops chasing cheap spam form fills.', roles: ['in_house', 'agency'], inputs: [{f:'access_token', ph:'HubSpot private app read-only token', pw:true}] },
    { key: 'calendar', live: ex.calendar_ics, title: 'Calendar Link (.ics) for Auto Call Prep & Pitches', desc: 'Paste your private read-only calendar link. PPC.io quietly preps a 1-page cheat sheet before client calls and pitch packs the night before sales calls.', roles: ['in_house', 'agency'], inputs: [{f:'ics_url', ph:'Private Google Calendar .ics URL'}] },
    { key: 'webhook', live: ex.notify_webhook, title: 'Quiet Morning Ping (Slack or Discord)', desc: 'Sends one short morning message ONLY when an account actually needs your OK. Completely silent on calm days.', roles: ['solo', 'in_house', 'agency'], inputs: [{f:'webhook_url', ph:'Slack or Discord incoming webhook URL', pw:true}] },
  ].filter(x => x.roles.includes(role));

  const grid = '<div class="ov-row">' + extras.map(x => (
    '<div class="ov-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">'
    + '<div><div class="card-top"><span class="badge ' + (x.live ? 'b-good' : '') + '">' + (x.live ? 'Connected Locally' : 'Optional') + '</span></div>'
    + '<h3 class="card-title" style="margin-top:8px;">' + esc(x.title) + '</h3>'
    + '<div class="ov-sub" style="color:#d6d6e6;">' + esc(x.desc) + '</div>'
    + '<div class="conn-form" id="cform-' + x.key + '">'
    + x.inputs.map(i => '<input type="' + (i.pw ? 'password' : 'text') + '" data-field="' + i.f + '" placeholder="' + esc(i.ph) + '">').join('')
    + '<div class="pill-row"><button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="save-conn" data-val="' + x.key + '">Save Key Privately (0600)</button></div>'
    + '<div class="status" id="cst-' + x.key + '"></div>'
    + '</div></div>'
    + '<div class="pill-row">'
    + '<button type="button" class="ov-btn" style="margin:0;" data-act="open-conn-form" data-val="' + x.key + '">' + (x.live ? 'Update Key' : 'Enter Key in Browser') + '</button>'
    + '<button type="button" class="ov-btn ov-btn-ghost" style="margin:0;" data-act="ask-connect" data-val="' + esc(x.title) + '">Guide Me</button>'
    + '</div></div>'
  )).join('') + '</div>';

  document.getElementById('stage').innerHTML = '<div class="ov">' + intro + gCard + grid + '</div>';
}

function renderSimulator(){
  setActiveNav('__sim__', '30-Day Budget & Bid Simulator · Test Before You Spend');
  const html = '<div class="ov">'
    + '<div class="ov-card" style="display:grid;gap:14px;">'
    + '<div><div class="ov-k">Test Budget Changes Before Spending a Dollar ($0 Local Math)</div>'
    + '<div style="font-size:18px;font-weight:800;color:#fff;">What happens if I add budget to this campaign?</div>'
    + '<div class="ov-sub">Enter your campaign numbers from the last 30 days. PPC.io models conservative, expected, and optimistic outcomes using your Lost Impression Share (Budget) so you never pay higher click prices for the same leads.</div></div>'
    + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;">'
    + '<div><div class="ov-k">Campaign Name</div><input id="sim-name" value="Search - Core Service" style="width:100%;padding:9px 11px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);"></div>'
    + '<div><div class="ov-k">Monthly Spend ($)</div><input id="sim-spend" type="number" value="5000" style="width:100%;padding:9px 11px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);"></div>'
    + '<div><div class="ov-k">Monthly Leads</div><input id="sim-conv" type="number" value="65" style="width:100%;padding:9px 11px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);"></div>'
    + '<div><div class="ov-k">Lost IS (Budget) %</div><input id="sim-lost" type="number" value="9" style="width:100%;padding:9px 11px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);"></div>'
    + '<div><div class="ov-k">Extra Budget ($)</div><input id="sim-add" type="number" value="3000" style="width:100%;padding:9px 11px;border-radius:8px;background:#111116;color:#fff;border:1px solid var(--line);"></div>'
    + '</div>'
    + '<div class="pill-row"><button type="button" class="ov-btn ov-btn-good" style="margin:0;" data-act="run-sim">Simulate Next 30 Days ($0 Math)</button></div>'
    + '</div>'
    + '<div id="sim-result"></div>'
    + '</div>';
  document.getElementById('stage').innerHTML = html;
  runBudgetSim();
}

async function runBudgetSim(){
  const payload = {
    campaign: document.getElementById('sim-name').value || 'Campaign',
    spend: Number(document.getElementById('sim-spend').value || 5000),
    conversions: Number(document.getElementById('sim-conv').value || 50),
    lost_is_budget: Number(document.getElementById('sim-lost').value || 15),
    add_budget: Number(document.getElementById('sim-add').value || 2000),
  };
  const r = await fetch('/api/simulate', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload) });
  if (!r.ok) return;
  const d = await r.json();
  const warn = d.verdict === 'WARNING_CPC_INFLATION_WALL';
  const sc = d.scenarios || {};
  const box = document.getElementById('sim-result');
  if (!box) return;
  box.innerHTML = '<div class="ov-card" style="border-left:4px solid ' + (warn ? 'var(--bad)' : 'var(--good)') + ';display:grid;gap:14px;">'
    + '<div class="card-top"><span class="badge ' + (warn ? 'b-bad' : 'b-good') + '">' + (warn ? 'Warning: Click-Price Inflation Wall' : 'Safe Headroom to Scale') + '</span><span class="badge">Recommended Safe First Step: +$' + Number(d.safe_first_step_budget || 0).toLocaleString() + '/mo</span></div>'
    + '<div style="font-size:15.5px;font-weight:700;color:#fff;">' + esc(d.plain_advice) + '</div>'
    + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;">'
    + '<div class="ov-card" style="background:#121218;"><div class="ov-k">Conservative Case</div><div class="ov-v" style="font-size:22px;">$' + esc(sc.conservative.marginal_cpa) + ' / extra lead</div><div class="ov-sub">+' + esc(sc.conservative.incremental_conversions) + ' extra leads (blended $' + esc(sc.conservative.blended_cpa) + ')</div></div>'
    + '<div class="ov-card" style="background:#121218;border-color:rgba(128,87,255,.45);"><div class="ov-k">Expected Case</div><div class="ov-v" style="font-size:22px;">$' + esc(sc.expected.marginal_cpa) + ' / extra lead</div><div class="ov-sub">+' + esc(sc.expected.incremental_conversions) + ' extra leads (blended $' + esc(sc.expected.blended_cpa) + ')</div></div>'
    + '<div class="ov-card" style="background:#121218;"><div class="ov-k">Optimistic Case</div><div class="ov-v" style="font-size:22px;">$' + esc(sc.optimistic.marginal_cpa) + ' / extra lead</div><div class="ov-sub">+' + esc(sc.optimistic.incremental_conversions) + ' extra leads (blended $' + esc(sc.optimistic.blended_cpa) + ')</div></div>'
    + '</div></div>';
}

function updateAccountsPreview(val){
  const el = document.getElementById('acct-val');
  if (el) el.textContent = val;
  const cfg = WS.loops_config || {};
  const role = cfg.role || 'solo';
  const c = calcCost(role, Number(val), cfg.enabled_loops || ROLE_META[role].defaultLoops, cfg.weekly_ai_run_cap || 25);
  const rEl = document.getElementById('cost-runs');
  const uEl = document.getElementById('cost-usd');
  if (rEl) rEl.textContent = '~' + c.runs + ' runs / wk';
  if (uEl) uEl.textContent = 'Included in Claude/ChatGPT plan (or ~$' + c.apiUsd + '/wk API)';
}

async function saveLoopConfig(patch){
  const cur = WS.loops_config || {};
  const next = Object.assign({}, cur, patch);
  await fetch('/api/loops/config', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(next) });
  await loadState(true);
}

async function switchRole(role){
  const m = ROLE_META[role] || ROLE_META.solo;
  await saveLoopConfig({ role, account_count: m.defaultAccounts, enabled_loops: m.defaultLoops });
}

async function toggleLoop(id){
  const cur = (WS.loops_config && WS.loops_config.enabled_loops) ? [...WS.loops_config.enabled_loops] : [];
  const idx = cur.indexOf(id);
  if (idx >= 0) cur.splice(idx, 1); else cur.push(id);
  await saveLoopConfig({ enabled_loops: cur });
}

async function seedDemo(role){
  const accts = (WS.loops_config && WS.loops_config.role === role) ? WS.loops_config.account_count : ROLE_META[role].defaultAccounts;
  await fetch('/api/loops/demo', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ role, accounts: accts }) });
  curItem = { id: '__inbox__', name: 'Morning Inbox', views: [] };
  await loadState(true);
}

async function decideCard(id, decision, note=''){
  await fetch('/api/inbox/decide', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ id, decision, note }) });
  await loadState(true);
}

function rejectCard(id){
  const reason = window.prompt('Why is this not right? (Saved to local memory so your AI remembers next time):', '') || 'Skipped by user';
  decideCard(id, 'rejected', reason);
}

function promptApiSetup(){
  const inp = document.getElementById('req-input');
  inp.value = 'Walk me through connecting my Google Ads API (or the 60-second daily script bridge) right now';
  inp.focus();
  document.getElementById('req-status').textContent = 'Click Send Change to AI or paste this in your chat!';
}

function renderOverview(){
  setActiveNav('__overview__', 'PPC.io Operating System · Cross-Studio Command Overview');
  const broken = (WS.ops && WS.ops.counts) ? WS.ops.counts.BROKEN : 0;
  const atRisk = (WS.ops && WS.ops.counts) ? WS.ops.counts.AT_RISK : 0;
  const mer = WS.mer_cfo;
  const lq = WS.lead_quality;
  const pf = WS.preflight;

  let panels = '';
  if (mer) {
    const bt = mer.bank_account_truth || {};
    const vLabel = String(mer.verdict || '').replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase());
    panels += '<div class="ov-card"><div class="ov-k">Cross-Channel MER &amp; Attribution Truth <button type="button" class="q-btn" data-act="toggle-q" data-val="q-mer" title="What does this mean?">?</button></div>'
      + '<div class="q-box" id="q-mer"><strong>Plain English:</strong> MER is total real store sales divided by total ad spend across Google and Meta. aMER looks only at first-time buyers. If aMER sits below your break-even number, scaling spend loses money today even when Google Ads claims a great ROAS.</div>'
      + '<div class="ov-v" style="color:'+(mer.verdict==='STOP_BLEEDING_CASH'?'#fca5a5':'#86efac')+'">' + esc(bt.blended_mer ? bt.blended_mer+'x MER' : vLabel) + '</div>'
      + '<div class="ov-sub">Verdict: <strong>' + esc(vLabel) + '</strong>' + (bt.acquisition_mer_amer ? ' &middot; aMER: <strong>' + esc(bt.acquisition_mer_amer) + 'x</strong>' : '') + ' &middot; Break-even: ' + esc(bt.break_even_mer) + 'x &middot; Platform Over-Claim: <strong>' + esc(mer.currency) + Number(bt.overclaim_dollars||0).toLocaleString() + '</strong></div>'
      + (mer.halo_check && mer.halo_check.halo_detected ? '<div class="ov-sub" style="color:#fde68a;">Meta-to-Brand Halo detected (r=' + esc(mer.halo_check.meta_to_google_brand_r) + '). Protect Meta prospecting!</div>' : '')
      + '</div>';
  }
  if (lq) {
    const s = lq.summary || {};
    const w = lq.oct_value_blueprint || {};
    const sqlVal = w.recommended_sql_value ? Number(w.recommended_sql_value).toLocaleString(undefined, {maximumFractionDigits: 0}) : 'N/A';
    panels += '<div class="ov-card"><div class="ov-k">CRM Lead-to-Revenue &amp; OCT Blueprint <button type="button" class="q-btn" data-act="toggle-q" data-val="q-sql" title="What does this mean?">?</button></div>'
      + '<div class="q-box" id="q-sql"><strong>Plain English:</strong> Cost per SQL is what you actually pay for a real qualified sales lead (ignoring spam form fills). Uploading this value back to Google teaches its bidding to hunt buyers instead of junk clicks.</div>'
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
      + WS.memory.map(m => '<li><strong>' + esc(m.account) + ':</strong> ' + (m.tracking_broken ? '<span style="color:#fca5a5;">TRACKING BROKEN</span> | ' : '') + 'Winners protected: ' + esc((m.protected_winners||[]).join(', ') || 'None yet') + (m.rejected_advice && m.rejected_advice.length ? ' | Saved rules: ' + m.rejected_advice.length : '') + '</li>').join('')
      + '</ul></div>';
  }

  document.getElementById('stage').innerHTML = '<div class="ov">'
    + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;">'
    + '<div class="ov-card"><div class="ov-k">Landing Pages</div><div class="ov-v">' + WS.landing_pages.length + '</div><div class="ov-sub">Audits &amp; 4-version builds ready</div></div>'
    + '<div class="ov-card"><div class="ov-k">Client Reports</div><div class="ov-v">' + WS.reports.length + '</div><div class="ov-sub">' + WS.portals.length + ' active $0/mo static portal(s)</div></div>'
    + '<div class="ov-card"><div class="ov-k">Ops Triage Status</div><div class="ov-v" style="color:'+(broken>0?'#fca5a5':'#86efac')+'">' + broken + ' Broken &middot; ' + atRisk + ' At Risk</div><div class="ov-sub">Tracking-first dependency locks active</div></div>'
    + '<div class="ov-card"><div class="ov-k">Background Loops</div><div class="ov-v" style="font-size:20px;">' + esc((WS.live_connection && WS.live_connection.mode !== 'NOT_CONNECTED') ? 'Live Sync On' : 'Demo Ready') + '</div><div class="ov-sub"><a href="#" style="color:#c8b6ff;" onclick="renderInbox();return false;">Open Morning Inbox</a> &middot; <a href="#" style="color:#c8b6ff;" onclick="renderLoops();return false;">Configure Loops</a></div></div>'
    + '</div>'
    + (panels ? '<div class="ov-row">' + panels + '</div>' : '<div class="ov-card"><div class="ov-k">Ready for Action</div><div class="ov-sub">Open <strong>Morning Inbox</strong> or <strong>Loops &amp; Autopilot</strong> on the left to see what PPC.io can watch automatically while you sleep, or click any Studio to preview Desktop and 390px Phone builds. Shortcuts: I = Inbox, L = Loops, O = Overview, D = Desktop, P = Phone, R = Refresh.</div></div>')
    + '</div>';
}

function selectItem(id, preferViewId=null){
  curItem = ITEMS.find(x => x.id === id) || ITEMS[0];
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.itemId === curItem.id));
  const vt = document.getElementById('vtabs');
  vt.innerHTML = '';
  curItem.views.forEach((v) => {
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
  const wsId = ['landing-pages', 'reports', 'ops'].some(p => curItem.id === p || curItem.id.startsWith(p + '/')) ? curItem.id : 'ops';
  const r = await fetch('/api/request', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ workspace: wsId, view: curView ? curView.id : curItem.id, message: msg }),
  });
  if (r.ok) {
    inp.value = '';
    st.textContent = 'Saved to ' + wsId + '/studio-request.json. Tell your AI "apply my studio request"!';
    setTimeout(() => { st.textContent = ''; }, 6000);
  }
});

document.addEventListener('keydown', (e) => {
  if (document.activeElement && ['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) return;
  const k = e.key.toLowerCase();
  if (k === 's') renderSystems();
  else if (k === 'i') renderInbox();
  else if (k === 'l') renderLoops();
  else if (k === 'c') renderConnections();
  else if (k === 'b') renderSimulator();
  else if (k === 'o') renderOverview();
  else if (k === 'd') document.getElementById('vp-desk').click();
  else if (k === 'p') document.getElementById('vp-phone').click();
  else if (k === 'r') loadState(true);
});

loadState(false);
</script>
</body>
</html>`;
}

function readBody(req, cb) {
  let body = '';
  req.on('data', c => { body += c; if (body.length > 65536) req.destroy(); });
  req.on('end', () => cb(body));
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

    if (req.method === 'GET' && parsed.pathname === '/api/doctor') {
      try {
        const out = execFileSync('python3', [DOCTOR_PY, '--root', root, '--json'], { timeout: 10000, encoding: 'utf8' });
        res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
        res.end(out);
      } catch (err) {
        res.writeHead(500); res.end(String(err.message || err));
      }
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/setup/profile') {
      readBody(req, (body) => {
        try {
          const p = JSON.parse(body || '{}');
          const lpDir = path.join(root, '.ppcio', 'loops');
          fs.mkdirSync(lpDir, { recursive: true });
          const cfgPath = path.join(lpDir, 'config.json');
          const cur = readJsonSafe(cfgPath) || { role: 'solo', account_count: 1, autonomy_level: 1, weekly_ai_run_cap: 15, enabled_loops: ROLE_META.solo.defaultLoops };
          if (['solo', 'in_house', 'agency'].includes(p.role)) cur.role = p.role;
          if (typeof p.website === 'string') cur.website = p.website.trim().slice(0, 240);
          cur.updated_at = new Date().toISOString();
          fs.writeFileSync(cfgPath, JSON.stringify(cur, null, 2) + '\n', 'utf8');
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, config: cur }));
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/connectors/save') {
      readBody(req, (body) => {
        try {
          const p = JSON.parse(body || '{}');
          const prov = String(p.provider || '');
          const f = p.fields || {};
          let args = null;
          if (prov === 'shopify' && f.shop_domain && f.access_token) args = ['save-shopify', '--shop-domain', f.shop_domain, '--access-token', f.access_token];
          else if (prov === 'stripe' && f.api_key) args = ['save-stripe', '--api-key', f.api_key];
          else if (prov === 'meta' && f.ad_account_id && f.access_token) args = ['save-meta', '--ad-account-id', f.ad_account_id, '--access-token', f.access_token];
          else if (prov === 'clarity' && f.api_token) args = ['save-clarity', '--api-token', f.api_token];
          else if (prov === 'hubspot' && f.access_token) args = ['save-hubspot', '--access-token', f.access_token];
          else if (prov === 'calendar' && f.ics_url) args = ['save-calendar', '--ics-url', f.ics_url];
          else if (prov === 'webhook' && f.webhook_url) args = ['save-webhook', '--webhook-url', f.webhook_url];
          if (!args) { res.writeHead(400); res.end('Please fill in all required fields.'); return; }
          const out = execFileSync('python3', [CONNECTORS_PY, ...args], { timeout: 8000, encoding: 'utf8' });
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(out);
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'GET' && parsed.pathname === '/api/bridge-script') {
      if (!fs.existsSync(BRIDGE_JS_PATH)) { res.writeHead(404); res.end('Script not found'); return; }
      res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(fs.readFileSync(BRIDGE_JS_PATH, 'utf8'));
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/simulate') {
      readBody(req, (body) => {
        try {
          const p = JSON.parse(body || '{}');
          const out = execFileSync('python3', [
            SHADOW_SIM_PY,
            '--campaign', String(p.campaign || 'Campaign').slice(0, 120),
            '--spend', String(Number(p.spend || 5000)),
            '--conversions', String(Number(p.conversions || 50)),
            '--lost-is-budget', String(Number(p.lost_is_budget || 15)),
            '--add-budget', String(Number(p.add_budget || 2000)),
          ], { timeout: 8000, encoding: 'utf8' });
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(out);
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/loops/schedule') {
      readBody(req, (body) => {
        try {
          const p = JSON.parse(body || '{}');
          const sub = p.enable ? 'install-schedule' : 'uninstall-schedule';
          const out = execFileSync('python3', [NIGHT_SHIFT_PY, sub, '--root', root], { timeout: 8000, encoding: 'utf8' });
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(out);
        } catch (err) {
          res.writeHead(500); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/loops/config') {
      readBody(req, (body) => {
        try {
          const payload = JSON.parse(body || '{}');
          const role = ['solo', 'in_house', 'agency'].includes(payload.role) ? payload.role : 'solo';
          const cfg = {
            role,
            account_count: Math.max(1, Math.min(500, parseInt(payload.account_count || ROLE_META[role].defaultAccounts, 10) || 1)),
            autonomy_level: Math.max(0, Math.min(3, parseInt(payload.autonomy_level ?? 1, 10) || 0)),
            weekly_ai_run_cap: Math.max(5, Math.min(500, parseInt(payload.weekly_ai_run_cap || 25, 10) || 25)),
            enabled_loops: Array.isArray(payload.enabled_loops) ? payload.enabled_loops.map(String) : ROLE_META[role].defaultLoops,
            updated_at: new Date().toISOString(),
          };
          const lpDir = path.join(root, '.ppcio', 'loops');
          fs.mkdirSync(lpDir, { recursive: true });
          fs.writeFileSync(path.join(lpDir, 'config.json'), JSON.stringify(cfg, null, 2) + '\n', 'utf8');
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, config: cfg }));
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/loops/demo') {
      readBody(req, (body) => {
        try {
          const payload = JSON.parse(body || '{}');
          const role = ['solo', 'in_house', 'agency'].includes(payload.role) ? payload.role : 'solo';
          const accts = String(Math.max(1, parseInt(payload.accounts || ROLE_META[role].defaultAccounts, 10) || 1));
          execFileSync('python3', [NIGHT_SHIFT_PY, 'seed-demo', '--root', root, '--role', role, '--accounts', accts], { timeout: 10000 });
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, role }));
        } catch (err) {
          res.writeHead(500); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/inbox/decide') {
      readBody(req, (body) => {
        try {
          const payload = JSON.parse(body || '{}');
          const id = String(payload.id || '');
          const decision = payload.decision === 'approved' ? 'approved' : 'rejected';
          const note = String(payload.note || '').slice(0, 500);
          const inboxPath = path.join(root, '.ppcio', 'loops', 'inbox.json');
          const inbox = readJsonSafe(inboxPath);
          if (!inbox || !Array.isArray(inbox.cards)) {
            res.writeHead(404); res.end('No inbox found'); return;
          }
          const card = inbox.cards.find(c => c.id === id);
          if (!card) { res.writeHead(404); res.end('Card not found'); return; }
          card.status = decision;
          card.decided_at = new Date().toISOString();
          if (note) card.decision_note = note;
          fs.writeFileSync(inboxPath, JSON.stringify(inbox, null, 2) + '\n', 'utf8');

          const memDir = path.join(root, '.ppcio', 'memory');
          fs.mkdirSync(memDir, { recursive: true });
          if (decision === 'approved') {
            const actPath = path.join(memDir, 'actions.json');
            const acts = readJsonSafe(actPath) || [];
            const due = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);
            acts.push({
              id: 'act-' + String(acts.length + 1).padStart(4, '0'),
              account: card.account,
              title: card.title,
              change_type: card.loop_id || 'inbox_approval',
              approved_at: new Date().toISOString().slice(0, 10),
              grade_due_at: due,
              grade_status: 'PENDING',
            });
            fs.writeFileSync(actPath, JSON.stringify(acts, null, 2) + '\n', 'utf8');
          } else if (note) {
            const slug = String(card.account || 'account').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'account';
            const mp = path.join(memDir, slug + '.json');
            const mem = readJsonSafe(mp) || { account: card.account, rejected_advice: [] };
            mem.rejected_advice = Array.isArray(mem.rejected_advice) ? mem.rejected_advice : [];
            mem.rejected_advice.push(card.title + ' -> ' + note);
            fs.writeFileSync(mp, JSON.stringify(mem, null, 2) + '\n', 'utf8');
          }
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, id, decision }));
        } catch (err) {
          res.writeHead(400); res.end(String(err.message || err));
        }
      });
      return;
    }

    if (req.method === 'POST' && parsed.pathname === '/api/request') {
      readBody(req, (body) => {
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
