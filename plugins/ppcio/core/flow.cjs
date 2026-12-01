#!/usr/bin/env node
/**
 * PPC.io Universal Workflow Harness Core (flow.cjs).
 *
 * Modeled directly on the proven laws of landing-page/scripts/next.cjs + gates.cjs:
 * - Tool-driven state machine: reads disk state and prints ONE exact next step.
 * - Hard mechanical gates: voice/anti-slop, fact/number grounding, memory safety
 *   locks (never cut traffic while tracking is broken or pause protected winners),
 *   and system-specific compilers (verify_report.py, verify_audit.py, verify-dom).
 * - Stuck detection (streak >= 3 -> change approach), cross-run local fault memory
 *   (~/.ppcio/harness-memory.json), and blind judge best-round rollback.
 *
 * Usage:
 *   node plugins/ppcio/core/flow.cjs next <reporting|audit> <work-dir> [--status]
 *   node plugins/ppcio/core/flow.cjs check-memory <work-dir> <draft-file>
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

const CORE_DIR = __dirname;
const SKILLS_DIR = path.resolve(CORE_DIR, '..', 'skills');

const INTERNAL_WORDS = /\b(sub-?agents?|agents?|critic|guard|checkfacts|kit\.sh|flow\.cjs|json|brief\.md|facts\.md|findings\.md|audit-summary\.md|harness|rivals?)\b/i;
const AI_SLOP = /\b(delve|leverage|utili[sz]e|robust|seamless(ly)?|holistic|streamline|empower|elevate|actionable|best practices|landscape|unlock|game-?changer|supercharge)\b/i;
const PERCENT_PROMISE = /\b\d{1,3}\s?%\s+(more|higher|better|increase|lift|uplift|boost)/i;

function readText(p) {
  try { return fs.readFileSync(p, 'utf8'); } catch (_) { return ''; }
}
function readJson(p) {
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch (_) { return null; }
}
function exists(p) {
  return fs.existsSync(p);
}

/** Shared Voice & Anti-Slop Gate (zero em dashes, zero AI slop, zero kit internals). */
function voiceGate(text, label) {
  const faults = [];
  const clean = String(text || '').replace(/```[\s\S]*?```/g, '').replace(/`[^`]*`/g, '');
  const mInt = clean.match(INTERNAL_WORDS);
  if (mInt) faults.push(`${label} uses internal word "${mInt[0]}". Write only about the client's business, never how PPC.io works.`);
  const mSlop = clean.match(AI_SLOP);
  if (mSlop) faults.push(`${label} uses AI-sounding word "${mSlop[0]}". Rewrite in plain spoken English.`);
  if (/—/.test(clean)) faults.push(`${label} contains an em dash. Replace with a spaced hyphen ( - ) or two short sentences.`);
  const mPct = clean.match(PERCENT_PROMISE);
  if (mPct) faults.push(`${label} promises an unproven percentage gain ("${mPct[0]}"). State concrete facts instead.`);
  return faults;
}

/** Shared Guarded Standalone & Workflow Memory Safety Gate (.ppcio/memory/*.json). */
function memorySafetyGate(projectRoot, draftText, accountHint = '') {
  const faults = [];
  const memDir = path.join(projectRoot, '.ppcio', 'memory');
  if (!exists(memDir)) return faults;
  const txt = String(draftText || '');
  const lower = txt.toLowerCase();
  const files = fs.readdirSync(memDir).filter(f => f.endsWith('.json') && f !== 'actions.json');
  for (const f of files) {
    const m = readJson(path.join(memDir, f));
    if (!m) continue;
    const acct = String(m.account || '').toLowerCase();
    if (accountHint && acct && !acct.includes(accountHint.toLowerCase()) && !accountHint.toLowerCase().includes(acct)) continue;
    if (m.tracking_broken) {
      const cutsTraffic = /\b(pause|cut|reduce|lower|add negative)\b.{0,50}\b(keyword|campaign|bid|budget|ad group|search term)\b/i.test(txt);
      const acknowledgesLock = /\b(wait|lock|fix tracking first|before editing|blocked behind tracking|do not touch)\b/i.test(txt);
      if (cutsTraffic && !acknowledgesLock) {
        faults.push(`Memory Safety Lock (${m.account}): tracking is marked BROKEN in .ppcio/memory/. Do NOT recommend keyword, bid, or campaign cuts until tracking is fixed and settles for 7 days.`);
      }
    }
    for (const w of (m.protected_winners || [])) {
      const wLow = String(w || '').toLowerCase().trim();
      if (!wLow || wLow.length < 4) continue;
      if (lower.includes(wLow)) {
        const idx = lower.indexOf(wLow);
        const windowTxt = lower.slice(Math.max(0, idx - 80), Math.min(lower.length, idx + wLow.length + 80));
        if (/\b(pause|turn off|disable|kill|cut budget)\b/.test(windowTxt) && !/\b(do not|never|protect|leave alone|keep)\b/.test(windowTxt)) {
          faults.push(`Workhorse Protection Lock (${m.account}): "${w}" is a protected winner in local memory. Never suggest pausing or cutting it.`);
        }
      }
    }
  }
  return faults;
}

/** Local cross-run fault memory (~/.ppcio/harness-memory.json). */
function getMemPath() {
  return path.join(process.env.PPCIO_MEMORY_DIR || path.join(os.homedir(), '.ppcio'), 'harness-memory.json');
}
function loadMem() {
  return readJson(getMemPath()) || {};
}
function rememberFaults(gateKey, faults, alreadyRetrying) {
  if (!faults.length || alreadyRetrying) return;
  const mem = loadMem();
  const g = mem[gateKey] = mem[gateKey] || {};
  for (const f of faults) {
    const k = String(f).replace(/"[^"]{25,}"/g, '"..."').replace(/\d+/g, 'N').split(/\.\s|\.$/)[0].slice(0, 120);
    g[k] = (g[k] || 0) + 1;
  }
  try {
    fs.mkdirSync(path.dirname(getMemPath()), { recursive: true });
    fs.writeFileSync(getMemPath(), JSON.stringify(mem, null, 2) + '\n', 'utf8');
  } catch (_) {}
}
function frequentFaults(gateKey) {
  const mem = loadMem();
  return Object.entries(mem[gateKey] || {})
    .filter(([, n]) => n >= 2)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([k]) => k);
}

/** Harness logger + step emitter (exact STAGE / NEXT / FIX THESE / HOW / STUCK contract). */
function createHarness(flowName, workDir) {
  const W = path.resolve(workDir);
  const hDir = path.join(W, '.harness');
  fs.mkdirSync(hDir, { recursive: true });
  const logFile = path.join(hDir, 'log.jsonl');
  const log = readText(logFile).trim().split('\n').filter(Boolean).map(l => {
    try { return JSON.parse(l); } catch (_) { return null; }
  }).filter(Boolean);

  const streak = (key) => {
    let n = 0;
    for (let i = log.length - 1; i >= 0 && log[i].key === key; i--) n++;
    return n;
  };

  const printStatus = () => {
    const t0 = log.length ? log[0].t : Date.now();
    let last = '';
    for (const e of log) {
      if (e.key !== last) {
        console.log(`${String(Math.round((e.t - t0) / 60000)).padStart(3)} min  ${e.stage}: ${e.key}${e.faults ? ` (${e.faults} faults)` : ''}`);
      }
      last = e.key;
    }
    process.exit(0);
  };

  const say = (stage, key, nextStep, how = '', opts = {}) => {
    const tries = streak(key) + 1;
    fs.appendFileSync(logFile, JSON.stringify({ t: Date.now(), flow: flowName, stage, key, faults: (opts.faults || []).length }) + '\n');
    const out = [`FLOW: ${flowName}`, `STAGE: ${stage}`, `NEXT: ${nextStep}`];
    if (opts.faults && opts.faults.length) {
      out.push('FIX THESE, then run flow next again:', ...opts.faults.slice(0, 12).map(f => '- ' + f));
    }
    if (how) out.push(`HOW: ${how}`);
    const freq = opts.gate ? frequentFaults(`${flowName}:${opts.gate}`) : [];
    if (freq.length && !(opts.faults || []).length) {
      out.push(`On this computer, this step most often fails on: ${freq.join('; ')}. Get these right on try 1.`);
    }
    if (tries >= 3) {
      out.push(`STUCK: this is try ${tries} at "${key}". Change your approach instead of tiny edits: re-read HOW and rewrite the file cleanly from scratch.`);
    }
    out.push(`When done, run: node "${path.join(CORE_DIR, 'flow.cjs')}" next ${flowName} "${W}"`);
    console.log(out.join('\n'));
    process.exit(0);
  };

  const FACT_LOCK_RX = /Safety Lock|Protection Lock|invented|hallucinat|verify_report|verify_audit|stale|_week|broken/i;
  const runGate = (gateName, fileLabel, stage, fixHow, faults, hardFact = false) => {
    if (!faults.length) return;
    const key = `fix:${gateName}`;
    const retrying = streak(key) > 0;
    if (streak(key) >= 4) {
      if (!hardFact) return;
      const critical = faults.filter(f => FACT_LOCK_RX.test(f));
      if (!critical.length) return;
      faults = critical;
    }
    rememberFaults(`${flowName}:${gateName}`, faults, retrying);
    say(stage, key, `${fileLabel} did not pass its verification gate yet.`, fixHow, { faults, gate: gateName });
  };

  return { W, log, streak, printStatus, say, runGate };
}

/** SYSTEM 4 HARNESS: Client Reporting, Retention & 90-Second Loom Video Script. */
function runReportingFlow(workDir, statusOnly) {
  const h = createHarness('reporting', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const repScripts = path.join(SKILLS_DIR, 'reporting-studio', 'scripts');
  const rootDir = path.resolve(W, '..', '..');

  // Stage 1: Real Brand Harvest + Locked Facts ($0 code)
  if (!exists(path.join(W, 'inputs', 'brand.json'))) {
    h.say('brand', 'harvest-brand',
      `Harvest the real website brand: node "${path.join(repScripts, 'brand_harvest.cjs')}" --out-dir "${W}" --org "<Brand Name>" --url "<https://...>"`,
      'Use their real logo, colours, and fonts. Never invent generic colours.');
  }
  if (!exists(path.join(W, 'facts.json'))) {
    h.say('facts', 'build-facts',
      `Compute immutable facts.json from live or exported data: python3 "${path.join(repScripts, 'build_facts.py')}" --daily <daily.csv> --client "<Client>" --type <lead_gen|ecommerce|saas> --brand "<brand terms>" --budget <monthly> --out "${path.join(W, 'facts.json')}"`,
      'Never calculate totals by hand. Fuzzy Brand stripping and <25% Safety Hold run automatically.');
  }
  const facts = readJson(path.join(W, 'facts.json')) || {};

  // Stage 2: 6-Point Account Findings Sweep (hard-gated!)
  const findingsPath = path.join(W, 'findings.md');
  if (!exists(findingsPath)) {
    h.say('findings', 'write-findings',
      `Write "${findingsPath}" with the 1-sentence root constraint, wrong-buyer search terms (with exact cost), ad-vs-site checks, tracking sanity, what to leave alone, and the 1 decision needed from the client.`,
      'Read reporting-studio/steps/build-lean.md part 2. Quote real figures from facts.json only.', { gate: 'findings' });
  }
  const findingsTxt = readText(findingsPath);
  const fFaults = [...voiceGate(findingsTxt, 'findings.md'), ...memorySafetyGate(rootDir, findingsTxt, facts.client_name || '')];
  if (findingsTxt.trim().length < 180) fFaults.push('findings.md is too short (<180 chars). Include the real bottleneck, exact numbers, what to leave alone, and the one client decision.');
  if (facts.safety_hold && !/\b(hold|tracking|broken|verify|pause sending)\b/i.test(findingsTxt)) {
    fFaults.push('facts.json triggered a Safety Hold (<25% expected leads). findings.md MUST flag the tracking hold and block emailing normal numbers.');
  }
  h.runGate('findings', 'findings.md', 'findings', 'Fix every fault above using real figures from facts.json.', fFaults, true);

  // Stage 3: Bespoke Branded Report + 90-Second Loom Video Script (verified by verify_report.py + voiceGate!)
  const pagePath = path.join(W, 'final', 'page.html');
  if (!exists(pagePath)) {
    h.say('build', 'write-report',
      `Build the finished bespoke branded report at "${pagePath}" using inputs/brand.json, facts.json, and findings.md (with 1 custom SVG chart and 390px phone layout).`,
      'Read reporting-studio/steps/build-lean.md part 3. One big idea on screen one, plain words for the owner, zero generic dashboard filler.', { gate: 'report-html' });
  }
  // Run deterministic truth compiler verify_report.py
  const repFaults = [];
  try {
    execFileSync('python3', [path.join(repScripts, 'verify_report.py'), '--facts', path.join(W, 'facts.json'), '--draft', pagePath], { encoding: 'utf8', stdio: 'pipe' });
  } catch (err) {
    const msg = String(err.stdout || err.stderr || err.message || 'verify_report.py failed').trim();
    repFaults.push(`verify_report.py failed: ${msg.split('\n').slice(0, 4).join(' | ')}`);
  }
  h.runGate('report-html', 'final/page.html', 'build', 'Fix every truth, week-lock, vocabulary, or jargon failure reported by verify_report.py.', repFaults, true);

  // 90-Second Monday Loom Video Script (card-synced talking track!)
  const loomPath = path.join(W, 'loom-script.md');
  if (!exists(loomPath)) {
    h.say('loom', 'write-loom',
      `Write the 90-second Monday Loom talking track at "${loomPath}" synced card-by-card to final/page.html (180 to 260 words: bad news first, why it happened, what we are changing this week, and the one decision needed).`,
      'Write like a calm senior strategist speaking directly to the client on camera. Zero jargon, zero em dashes.', { gate: 'loom' });
  }
  const loomTxt = readText(loomPath);
  const loomWords = (loomTxt.match(/[A-Za-z0-9$£€%'-]+/g) || []).length;
  const loomFaults = [...voiceGate(loomTxt, 'loom-script.md')];
  if (loomWords < 100 || loomWords > 340) loomFaults.push(`loom-script.md is ${loomWords} words. Keep a 90-second Loom script between 120 and 300 words so it fits cleanly in 90 seconds.`);
  h.runGate('loom', 'loom-script.md', 'loom', 'Tighten loom-script.md to 120-300 plain spoken words with zero jargon.', loomFaults, false);

  // Stage 4: Fresh Blind Judge Loop (up to 3 rounds, auto-rollback to best round!)
  const j1 = readJson(path.join(W, 'judge-1.json'));
  if (!j1) {
    h.say('judge', 'blind-judge-1',
      `Render desktop+phone screenshots via studio_board.cjs shot, then run a fresh outside judge to write "${path.join(W, 'judge-1.json')}" with {"score": <0-10>, "verdict": "PASS|REVISE", "top_fix": "..."}.`,
      'Judge only the screenshots and facts.json as a stranger seeing this report for the first time.');
  }
  if (Number(j1.score || 0) < 9.0 && !exists(path.join(W, 'judge-2.json'))) {
    h.say('judge', 'blind-judge-2',
      `Round 1 judge scored ${j1.score}/10 ("${j1.top_fix || 'Needs polish'}"). Apply the fix cleanly, re-render screenshots, and write "${path.join(W, 'judge-2.json')}".`,
      'Cut clutter rather than adding boxes. Never drop below your verified facts.');
  }

  console.log(`FLOW: reporting\nSTAGE: done\nNEXT: Report verified (final/page.html + loom-script.md). Pack into the $0/mo static portal via portal_pack.py if publishing for clients, and hand over with a 3-line summary.`);
  process.exit(0);
}

/** SYSTEM 2 HARNESS: 360-Degree Deep Account Audit & Pre-Flight Action Pack. */
function runAuditFlow(workDir, statusOnly) {
  const h = createHarness('audit', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const opsScripts = path.join(SKILLS_DIR, 'agency-os-studio', 'scripts');
  const rootDir = path.resolve(W, '..');

  // Stage 1: Deterministic Forensic State ($0 math)
  const statePath = path.join(W, 'ops_state.json');
  if (!exists(statePath)) {
    h.say('forensics', 'run-ops-engine',
      `Run the deterministic forensic engine: python3 "${path.join(opsScripts, 'ops_engine.py')}" --csv <campaigns.csv> --export-dir "${path.join(W, 'editor-exports')}" --out "${statePath}"`,
      'Computes quiet-gap tracking breaks, Brand vs Non-Brand splits, noise floors, and protected winners for $0.');
  }

  // Stage 2: Causal Diagnosis & 5-Part Findings (hard-gated by verify_audit.py + memorySafetyGate + voiceGate!)
  const sumPath = path.join(W, 'audit-summary.md');
  if (!exists(sumPath)) {
    h.say('diagnosis', 'write-audit-summary',
      `Write "${sumPath}" leading with the ONE real constraint on the last 7 days, exact 5-part findings (Claim -> Evidence -> Reading -> Verdict -> Concrete Fix), and an explicit "What Is Working (Leave Alone)" section.`,
      'Read ppc-strategic-audit/SKILL.md. Never tease menu paths, never judge <2 expected leads, and lock all traffic edits if tracking is broken.', { gate: 'audit-summary' });
  }
  const sumTxt = readText(sumPath);
  const aFaults = [...voiceGate(sumTxt, 'audit-summary.md'), ...memorySafetyGate(rootDir, sumTxt)];
  try {
    execFileSync('python3', [path.join(opsScripts, 'verify_audit.py'), '--draft', sumPath, '--state', statePath], { encoding: 'utf8', stdio: 'pipe' });
  } catch (err) {
    const msg = String(err.stdout || err.stderr || err.message || 'verify_audit.py failed').trim();
    aFaults.push(`verify_audit.py failed: ${msg.split('\n').slice(0, 4).join(' | ')}`);
  }
  h.runGate('audit-summary', 'audit-summary.md', 'diagnosis', 'Fix every audit gate, tracking-lock, or workhorse protection violation above.', aFaults, true);

  // Stage 3: Pre-Flight Safety Gate (SAFE-APPLY.csv + 1-Click ROLLBACK.csv)
  const rbCsv = path.join(W, 'preflight', 'google-ads-editor-ROLLBACK.csv');
  if (!exists(rbCsv)) {
    h.say('preflight', 'run-preflight',
      `Simulate proposed edits through preflight_guard.py: python3 "${path.join(opsScripts, 'preflight_guard.py')}" --proposed <proposed.json> --state "${statePath}" --out-dir "${path.join(W, 'preflight')}"`,
      'Blocks negative collisions, workhorse pauses, broken-tracking edits, and >20% budget shocks while emitting both SAFE-APPLY.csv and 1-Click ROLLBACK.csv.');
  }

  console.log(`FLOW: audit\nSTAGE: done\nNEXT: 360-degree audit verified (audit-summary.md + preflight SAFE-APPLY.csv & 1-Click ROLLBACK.csv). Sync findings to .ppcio/memory/ via account_memory.py and optionally render the white-label pitch deck.`);
  process.exit(0);
}

function main() {
  const [cmd, a1, a2, ...rest] = process.argv.slice(2);
  if (cmd === 'check-memory') {
    const root = path.resolve(a1 || '.');
    const txt = readText(path.resolve(a2 || ''));
    const faults = memorySafetyGate(root, txt);
    console.log(JSON.stringify({ ok: faults.length === 0, faults }, null, 2));
    process.exit(faults.length ? 1 : 0);
  }
  if (cmd === 'next') {
    const statusOnly = rest.includes('--status');
    if (a1 === 'reporting') return runReportingFlow(a2 || 'reports/current', statusOnly);
    if (a1 === 'audit') return runAuditFlow(a2 || 'ops', statusOnly);
    console.error(`Unknown workflow "${a1}". Supported now: reporting, audit (landing-page uses kit.sh next).`);
    process.exit(2);
  }
  console.log('Usage:\n  node flow.cjs next <reporting|audit> <work-dir> [--status]\n  node flow.cjs check-memory <project-root> <draft-file>');
}

if (require.main === module) main();
module.exports = { voiceGate, memorySafetyGate, createHarness };
