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
 *   node plugins/ppcio/core/flow.cjs next <reporting|audit|offer|creative|ecommerce|signals|launch|cfo> <work-dir> [--status]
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
function readJudgeJsonStrict(p) {
  if (!exists(p)) return null;
  let parsed;
  try {
    parsed = JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (err) {
    console.error(`ERROR: Invalid judge JSON in "${p}": ${err.message}. Fix or delete this file and run flow.cjs next again.`);
    process.exit(1);
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || typeof parsed.score !== 'number' || !Number.isFinite(parsed.score)) {
    console.error(`ERROR: Malformed judge JSON in "${p}": expected a JSON object with a numeric "score" (0-10). Fix or delete this file and run flow.cjs next again.`);
    process.exit(1);
  }
  return parsed;
}
/** A file a safety gate reads: a missing file is {}, a corrupt one stops the run. */
function readGateJson(p) {
  if (!exists(p)) return {};
  let parsed;
  try {
    parsed = JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (err) {
    console.error(`ERROR: Invalid JSON in "${p}": ${err.message}. A gate cannot pass on an unreadable file. Re-run the engine that writes it, then run flow.cjs next again.`);
    process.exit(1);
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    console.error(`ERROR: "${p}" is not a JSON object. Re-run the engine that writes it, then run flow.cjs next again.`);
    process.exit(1);
  }
  return parsed;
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

  const runGate = (gateName, fileLabel, stage, fixHow, faults, hardFact = false) => {
    if (!faults.length) return;
    const key = `fix:${gateName}`;
    const retrying = streak(key) > 0;
    // Never bypass or pass a failing gate after repeated failures; keep blocking until faults are fixed.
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
  // The design check (4 Dec): contrast, small uppercase labels, text under 12 px and sideways scroll,
  // measured in a real browser at laptop and phone size. A client reads this page, so it gets the same floor as a landing page.
  if (exists(pagePath)) {
    const chkDir = path.join(W, 'final', 'check');
    try {
      execFileSync('bash', [path.join(SKILLS_DIR, 'landing-page', 'scripts', 'kit.sh'), 'check', pagePath, '--report', '--out', chkDir], { encoding: 'utf8', stdio: 'pipe', timeout: 240000 });
      const r = JSON.parse(fs.readFileSync(path.join(chkDir, 'check.json'), 'utf8'));
      r.faults.forEach(f => repFaults.push(`design check: ${f}`));
    } catch (err) {
      repFaults.push(`design check could not run: ${String(err.stdout || err.message).trim().split('\n')[0]}. Run kit.sh check ${pagePath} --report and fix what it prints`);
    }
  }
  h.runGate('report-html', 'final/page.html', 'build', 'Fix every truth, week-lock, vocabulary or jargon failure from verify_report.py, and every design check fault (contrast, small uppercase labels, small text, sideways scroll).', repFaults, true);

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

  // Stage 4: Fresh Blind Judge Loop (up to 3 rounds, real snapshot + auto-rollback to best round!)
  const jr = runBlindJudgeLoop(h, W, 'final/page.html', 'report-critic');
  const rbNote = jr.rolledBack
    ? `, auto-rolled back final/page.html to round ${jr.bestRound}`
    : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: reporting\nSTAGE: done\nNEXT: Report verified (final/page.html + loom-script.md; best round ${jr.bestRound}, score ${jr.bestScore}/10${rbNote}). Pack into the static portal via portal_pack.py if publishing for clients, and hand over with a 3-line summary.`);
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

/** Helper: parse simple RFC-4180 CSV into array of row objects. */
function parseCsvRows(text) {
  const rows = [];
  let row = [], cell = '', inQ = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQ) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') inQ = false;
      else cell += ch;
    } else {
      if (ch === '"') inQ = true;
      else if (ch === ',') { row.push(cell); cell = ''; }
      else if (ch === '\n' || ch === '\r') {
        if (ch === '\r' && text[i + 1] === '\n') i++;
        row.push(cell); cell = '';
        if (row.some(c => c.length)) rows.push(row);
        row = [];
      } else cell += ch;
    }
  }
  if (cell.length || row.length) { row.push(cell); if (row.some(c => c.length)) rows.push(row); }
  if (rows.length < 2) return [];
  const hdr = rows[0].map(h => h.replace(/^\uFEFF/, '').trim());
  return rows.slice(1).map(r => {
    const obj = {};
    hdr.forEach((k, idx) => { obj[k] = (r[idx] || '').trim(); });
    return obj;
  });
}

/** Helper: verify an interactive Studio HTML board via verify_board.cjs (syntax + Playwright desktop/390px overflow + anti-slop). */
function verifyBoardGate(h, W, boardName, stage) {
  const boardPath = path.join(W, boardName);
  const shotsDir = path.join(W, 'shots');
  const args = [path.join(CORE_DIR, 'verify_board.cjs'), '--html', boardPath, '--shots-dir', shotsDir];
  if (process.env.PPCIO_SKIP_BROWSER === '1') args.push('--skip-browser');
  const faults = [];
  try {
    execFileSync(process.execPath, args, { encoding: 'utf8', stdio: 'pipe' });
  } catch (err) {
    let detail = String(err.stdout || err.stderr || err.message || 'verify_board.cjs failed').trim();
    try {
      const parsed = JSON.parse(detail);
      if (Array.isArray(parsed.faults) && parsed.faults.length) {
        faults.push(...parsed.faults);
      } else {
        faults.push(detail.slice(0, 300));
      }
    } catch (_) {
      faults.push(detail.split('\n').slice(0, 4).join(' | '));
    }
  }
  h.runGate(`board:${boardName}`, boardName, stage, 'Fix every visual, mobile overflow, JS error, or copy fault reported by verify_board.cjs and re-render.', faults, true);
}

/** Helper: snapshot best round + fresh blind critic loop with automatic best-round rollback (up to 3 rounds). */
function runBlindJudgeLoop(h, W, boardName, criticAgent) {
  const boardPath = path.join(W, boardName);
  const hDir = path.join(W, '.harness');
  fs.mkdirSync(hDir, { recursive: true });
  const safeName = String(boardName).replace(/[\\/]+/g, '__');
  const snap = (r) => path.join(hDir, `round-${r}-${safeName}`);
  const jPath = (r) => path.join(W, `judge-${r}.json`);

  const readScore = (r) => {
    const j = readJudgeJsonStrict(jPath(r));
    return j ? { round: r, score: Number(j.score), top_fix: j.top_fix || 'Tighten clarity and visual hierarchy', raw: j } : null;
  };

  const captureSnapshot = (r) => {
    if (exists(snap(r))) return true;
    if (!exists(boardPath)) {
      console.error(`WARNING: Board file "${boardPath}" is missing, so Round ${r} snapshot could not be saved for rollback.`);
      return false;
    }
    fs.copyFileSync(boardPath, snap(r));
    return true;
  };

  const restoreSnapshot = (fromRound, targetRound, meta) => {
    // Restore once. Later "next" calls must not overwrite edits made after the rollback.
    const done = readJson(path.join(hDir, 'rollback.json'));
    if (done && done.rolled_back_from === fromRound && done.restored_round === targetRound) {
      return { bestRound: targetRound, bestScore: meta.best_score ?? meta.round1_score, rolledBack: !!done.rolled_back, rollbackWarning: done.rollback_skipped_reason || '' };
    }
    if (!exists(snap(targetRound))) {
      const warn = `Rollback skipped: Round ${fromRound} regressed below Round ${targetRound}, but snapshot "${snap(targetRound)}" is missing because "${boardName}" was missing when Round ${targetRound} was snapshotted.`;
      console.error(`WARNING: ${warn}`);
      fs.writeFileSync(path.join(hDir, 'rollback.json'), JSON.stringify({
        ...meta,
        rolled_back: false,
        rollback_skipped_reason: warn,
      }, null, 2) + '\n', 'utf8');
      return { bestRound: targetRound, bestScore: meta.best_score ?? meta.round1_score, rolledBack: false, rollbackWarning: warn };
    }
    fs.mkdirSync(path.dirname(boardPath), { recursive: true });
    fs.copyFileSync(snap(targetRound), boardPath);
    fs.writeFileSync(path.join(hDir, 'rollback.json'), JSON.stringify({
      ...meta,
      rolled_back: true,
    }, null, 2) + '\n', 'utf8');
    return { bestRound: targetRound, bestScore: meta.best_score ?? meta.round1_score, rolledBack: true, rollbackWarning: '' };
  };

  if (!exists(jPath(1))) {
    captureSnapshot(1);
    h.say('judge', 'blind-judge-1',
      `Run a FRESH blind critic subagent (${criticAgent}) inspecting "${boardPath}" and "${path.join(W, 'shots')}" to write "${jPath(1)}" with {"score": <0-10>, "verdict": "PASS|REVISE", "top_fix": "..."}.`,
      `Never reuse the builder's context. Score strictly against real desktop + phone visuals and verified numbers.`);
  }
  const j1 = readScore(1);
  if (j1.score >= 9.0) return { bestRound: 1, bestScore: j1.score, rolledBack: false, rollbackWarning: '' };

  if (!exists(jPath(2))) {
    // Capture Round 1 snapshot before Round 2 edits if it was not captured yet.
    captureSnapshot(1);
    h.say('judge', 'blind-judge-2',
      `Round 1 blind critic (${criticAgent}) scored ${j1.score}/10 ("${j1.top_fix}"). Apply the fix, re-render "${boardName}", re-run verify_board.cjs, and run a FRESH ${criticAgent} to write "${jPath(2)}".`,
      'Make surgical fixes without breaking verified numbers or mobile layout.');
  }
  captureSnapshot(2);
  const j2 = readScore(2);

  // Automatic best-round rollback if Round 2 regressed below Round 1!
  if (j2.score < j1.score) {
    return restoreSnapshot(2, 1, {
      rolled_back_from: 2, restored_round: 1, round1_score: j1.score, round2_score: j2.score, best_score: j1.score,
    });
  }
  if (j2.score >= 9.0) return { bestRound: 2, bestScore: j2.score, rolledBack: false, rollbackWarning: '' };

  if (!exists(jPath(3))) {
    h.say('judge', 'blind-judge-3',
      `Round 2 blind critic (${criticAgent}) scored ${j2.score}/10 ("${j2.top_fix}"). Apply one final targeted fix, re-render "${boardName}", and write "${jPath(3)}".`,
      'Cut clutter rather than adding boxes. Best round is kept automatically.');
  }
  const j3 = readScore(3);
  const best = [j1, j2, j3].sort((a, b) => b.score - a.score)[0];
  if (best.round !== 3) {
    return restoreSnapshot(3, best.round, {
      rolled_back_from: 3, restored_round: best.round, best_score: best.score, round3_score: j3.score,
    });
  }
  return { bestRound: 3, bestScore: j3.score, rolledBack: false, rollbackWarning: '' };
}

/** SYSTEM 5 HARNESS: Offer Engineering & Conversion Assets (Book Ch. 3). */
function runOfferFlow(workDir, statusOnly) {
  const h = createHarness('offer', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const offerScripts = path.join(SKILLS_DIR, 'offer-engineering', 'scripts');

  const matrixPath = path.join(W, 'market-matrix.md');
  if (!exists(matrixPath)) {
    h.say('research', 'write-market-matrix',
      `Write "${matrixPath}" mapping 3 real competitor offers, top buyer objections, and real proof points from the business site.`,
      'Read offer-engineering/SKILL.md. Quote real facts only; never invent fake reviews or competitor pricing.', { gate: 'market-matrix' });
  }

  const mathPath = path.join(W, 'offer-math.json');
  if (!exists(mathPath)) {
    h.say('economics', 'run-offer-math',
      `Validate unit economics in Python: python3 "${path.join(offerScripts, 'offer_math.py')}" --deal-value <val> --gross-margin <65> --close-rate <25> --discount-pct <pct> --offer-cost <cost> > "${mathPath}"`,
      'Pass percentages as 0 to 100 (e.g. 65 for 65%). Proves the offer leaves healthy profit per sale before writing copy.');
  }
  const mathData = readGateJson(mathPath);
  const mathFaults = [];
  if (mathData.verdict === 'MARGIN_BREACH') {
    const gp = (mathData.unit_economics && mathData.unit_economics.first_order_gp_after_offer) ?? mathData.net_profit_after_cac_usd ?? 0;
    mathFaults.push(`MARGIN_BREACH: offer-math.json shows negative or unsafe margin ($${gp} gross profit after offer). Rework the offer (use a value bonus or risk-reversal instead of a heavy discount) and re-run offer_math.py.`);
  }
  h.runGate('offer-math', 'offer-math.json', 'economics', 'Fix the unit economics and re-run offer_math.py until verdict is PROFITABLE_OFFER or THIN_MARGIN_WARNING.', mathFaults, true);

  const offersPath = path.join(W, 'offers.md');
  if (!exists(offersPath)) {
    h.say('build', 'write-offers',
      `Write "${offersPath}" with 3 complete offer tiers (1. Core Offer, 2. Lower-Risk Offer, 3. Low-Friction Foot-in-the-Door) grounded in market-matrix.md and offer-math.json. Use only a guarantee, warranty or refund the business already offers; never invent one.`,
      'Plain spoken English, zero AI slop, zero unproven percentage promises.', { gate: 'offers' });
  }
  const offersTxt = readText(offersPath);
  const oFaults = [...voiceGate(offersTxt, 'offers.md')];
  if (offersTxt.trim().length < 220) oFaults.push('offers.md is too short (<220 chars). Write all 3 offer tiers with clear scope, risk reversal, and proof.');
  // Ask for a guarantee only when the research shows the business offers one: a required
  // guarantee pushes the agent to invent it.
  const matrixTxt = readText(path.join(W, 'market-matrix.md'));
  // Only the business's own line counts (You: ...). A competitor's "no warranty" must not
  // let an invented guarantee through.
  const ownLines = matrixTxt.split('\n').filter((l) => /^\s*[-*]?\s*(you|us|our business|this business)\s*[:(\u2013-]/i.test(l)).join('\n');
  const ownGuarantee = /\b(guarantee[sd]?|warrant(y|ies)|refunds?|money[- ]back)\b/i.test(ownLines) && !/\bno (guarantee|warranty|refund)/i.test(ownLines);
  if (ownGuarantee && !/guarantee|warranty|refund|money[- ]back/i.test(offersTxt)) oFaults.push("The business's own line in market-matrix.md (You: ...) shows a guarantee, warranty or refund, but offers.md does not use it.");
  if (!ownGuarantee && /\b(guarantee[sd]?|warrant(y|ies)|money[- ]back)\b/i.test(offersTxt)) oFaults.push("offers.md promises a guarantee, warranty or refund that the business's own line in market-matrix.md (You: ...) does not show. Remove it, or confirm it with the owner and add it to that line.");
  h.runGate('offers', 'offers.md', 'build', 'Fix every voice or offer-structure fault above.', oFaults, false);

  const boardPath = path.join(W, 'offer-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-offer-board',
      `Compile the interactive Visual Offer Studio Board: python3 "${path.join(CORE_DIR, 'render_boards.py')}" offer --dir "${W}"`,
      'Renders unit-economics gauges, competitor matrix, and 3 copy-ready offer cards for desktop and 390px phone.');
  }
  verifyBoardGate(h, W, 'offer-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'offer-board.html', 'offer-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: offer\nSTAGE: done\nNEXT: Verified Offer comparison board ready (offer-board.html + offer-math.json + offers.md; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
  process.exit(0);
}

/** SYSTEM 6 HARNESS: Paid Creative, Ad Copy & Video Scripts (Book Ch. 5). */
function runCreativeFlow(workDir, statusOnly) {
  const h = createHarness('creative', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const rootDir = path.resolve(W, '..');

  const voicePath = path.join(W, 'voice-facts.md');
  if (!exists(voicePath)) {
    h.say('voice', 'write-voice-facts',
      `Write "${voicePath}" with real customer quotes/objections, verified offer proof, and (if refreshing live ads) findings from creative_fatigue.py.`,
      'Read creative-direction/SKILL.md. Every angle must come from real buyer words, never generic ad templates.', { gate: 'voice-facts' });
  }

  const packPath = path.join(W, 'creative-pack.md');
  if (!exists(packPath)) {
    h.say('build', 'write-creative-pack',
      `Write "${packPath}" following creative-direction/SKILL.md (6 static concepts across distinct buyer angles), covering: (1) Google RSA headlines (<=30 chars) & descriptions (<=90 chars), (2) Static image ad concepts (visual + headline + CTA), and (3) UGC/Founder video scripts with explicit 0-3s hook, body, and CTA.`,
      'Write how real customers talk. Zero AI slop, zero em dashes, zero unproven percentage claims.', { gate: 'creative-pack' });
  }
  const packTxt = readText(packPath);
  const cFaults = [...voiceGate(packTxt, 'creative-pack.md'), ...memorySafetyGate(rootDir, packTxt)];
  if (packTxt.trim().length < 250) cFaults.push('creative-pack.md is too short (<250 chars). Include RSA copy, static visual concepts, and video scripts.');
  if (!/0\s*[-–]\s*3\s*s|hook/i.test(packTxt)) cFaults.push('creative-pack.md must include explicit 0-3s video hooks.');
  if (!/static|image|visual/i.test(packTxt)) cFaults.push('creative-pack.md must include static visual ad concepts.');
  h.runGate('creative-pack', 'creative-pack.md', 'build', 'Fix every voice, hook, or format fault above.', cFaults, false);

  const boardPath = path.join(W, 'creative-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-creative-board',
      `Compile the interactive Visual Creative & Storyboard Studio: python3 "${path.join(CORE_DIR, 'render_boards.py')}" creative --dir "${W}"`,
      'Renders Fatigue Radar, static ad mockups, 0-3s video storyboards, and linted RSA cards.');
  }
  verifyBoardGate(h, W, 'creative-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'creative-board.html', 'creative-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: creative\nSTAGE: done\nNEXT: Verified Ad creative board ready (creative-board.html + creative-pack.md; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
  process.exit(0);
}

/** SYSTEM 7 HARNESS: Ecommerce Shopping & Feed Growth. */
function runEcommerceFlow(workDir, statusOnly) {
  const h = createHarness('ecommerce', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const ecomScripts = path.join(SKILLS_DIR, 'ecommerce-shopping-builder', 'scripts');
  const rootDir = path.resolve(W, '..');

  const feedRepPath = path.join(W, 'feed_report.json');
  const supCsvPath = path.join(W, 'merchant-center-supplemental-feed.csv');
  if (!exists(feedRepPath) || !exists(supCsvPath)) {
    h.say('feed-surgery', 'run-feed-surgeon',
      `Run Merchant Center Feed Surgeon ($0): python3 "${path.join(ecomScripts, 'feed_surgeon.py')}" --feed <feed.csv> --perf <sku_perf.csv> --out-csv "${supCsvPath}" > "${feedRepPath}"`,
      'Classifies HERO / PROFITABLE / ZOMBIE / BLEEDER SKUs and writes clean <=150-char supplemental titles.');
  }
  const supRows = parseCsvRows(readText(supCsvPath));
  const fFaults = [];
  const SPAM_RX = /\b(free shipping|best seller|hot deal|limited time|buy now)\b|!!/i;
  for (const r of supRows) {
    const title = r.title || r.Title || '';
    if (title.length > 150) fFaults.push(`Supplemental feed SKU "${r.id || ''}" title exceeds 150 chars (${title.length}).`);
    if (SPAM_RX.test(title)) fFaults.push(`Supplemental feed SKU "${r.id || ''}" still contains promo spam ("${title.slice(0, 60)}").`);
  }
  h.runGate('feed-csv', 'merchant-center-supplemental-feed.csv', 'feed-surgery', 'Re-run feed_surgeon.py so every title is <=150 chars with zero promo spam.', fFaults, true);

  const planPath = path.join(W, 'ecom-plan.md');
  if (!exists(planPath)) {
    h.say('plan', 'write-ecom-plan',
      `Write "${planPath}" summarizing HERO scaling, ZOMBIE revival, BLEEDER cuts, margin-based custom_label tiers, and the supplemental feed upload steps.`,
      'Read ecommerce-shopping-builder/SKILL.md. Plain English, grounded in feed_report.json.', { gate: 'ecom-plan' });
  }
  const planTxt = readText(planPath);
  const pFaults = [...voiceGate(planTxt, 'ecom-plan.md'), ...memorySafetyGate(rootDir, planTxt)];
  if (!/hero|zombie|bleeder/i.test(planTxt)) pFaults.push('ecom-plan.md must explicitly address SKU buckets (HERO / ZOMBIE / BLEEDER).');
  h.runGate('ecom-plan', 'ecom-plan.md', 'plan', 'Fix every voice, safety, or SKU-tiering fault above.', pFaults, true);

  const boardPath = path.join(W, 'ecom-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-ecom-board',
      `Compile the interactive Ecommerce Profit & Feed Diff Board: python3 "${path.join(CORE_DIR, 'render_boards.py')}" ecommerce --dir "${W}"`,
      'Renders SKU profit tiers, before/after title diffs, and 1-click Merchant Center CSV download.');
  }
  verifyBoardGate(h, W, 'ecom-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'ecom-board.html', 'ecom-feed-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: ecommerce\nSTAGE: done\nNEXT: Verified Shopping feed board ready (ecom-board.html + merchant-center-supplemental-feed.csv; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
  process.exit(0);
}

/** SYSTEM 8 HARNESS: Lead Quality, Tracking X-Ray & Offline Conversions. */
function runSignalsFlow(workDir, statusOnly) {
  const h = createHarness('signals', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const lqScripts = path.join(SKILLS_DIR, 'lead-gen-quality', 'scripts');
  const rootDir = path.resolve(W, '..');

  const lqPath = path.join(W, 'lead_quality.json');
  const tagPath = path.join(W, 'tag_xray.json');
  if (!exists(lqPath) && !exists(tagPath)) {
    h.say('diagnostics', 'run-signal-engines',
      `Run Lead Quality & OCT engine ($0): python3 "${path.join(lqScripts, 'lead_quality_engine.py')}" --ads <campaigns.csv> --crm <crm_leads.csv> --out "${lqPath}" --oct-out "${path.join(W, 'oct-upload.csv')}" --json (and optionally lp_health_check.cjs > "${tagPath}")`,
      'Separates real qualified buyers from spam leads and checks live tags for double-counting.');
  }
  const lq = readGateJson(lqPath);
  const tag = readGateJson(tagPath);

  const planPath = path.join(W, 'signals-plan.md');
  if (!exists(planPath)) {
    h.say('plan', 'write-signals-plan',
      `Write "${planPath}" covering: (1) Conversion Sequencing Lock (fix broken/duplicate tags BEFORE editing bids), (2) junk-lead traps found in CRM, (3) exact offline conversion upload steps, and (4) value weights.`,
      'Read lead-gen-quality/SKILL.md. Plain English, never edit bids while tracking is broken or double-counting.', { gate: 'signals-plan' });
  }
  const planTxt = readText(planPath);
  const sFaults = [...voiceGate(planTxt, 'signals-plan.md'), ...memorySafetyGate(rootDir, planTxt)];
  const hasDoubleCount = (Array.isArray(tag.issues) && tag.issues.some(i => {
    const s = typeof i === 'string' ? i : JSON.stringify(i);
    return /duplicate|double|broken|disabled|404|500|urgent/i.test(s);
  })) || tag.healthy === false;
  const hasJunkTrap = Array.isArray(lq.flags) && lq.flags.some(f => String(f).includes('CHEAP_JUNK_LEAD_TRAP'));
  if (hasDoubleCount && !/\b(fix|remove duplicate|before|hold|wait|lock)\b/i.test(planTxt)) {
    sFaults.push('Safety Lock: tag_xray.json detected urgent tag/double-counting errors. signals-plan.md MUST fix tracking first before bidding changes.');
  }
  if (hasJunkTrap && !/\b(crm|qualified|offline|spam|junk|upload)\b/i.test(planTxt)) {
    sFaults.push('lead_quality.json flagged CHEAP_JUNK_LEAD_TRAP. signals-plan.md MUST address stopping junk leads via CRM/offline conversions.');
  }
  h.runGate('signals-plan', 'signals-plan.md', 'plan', 'Fix every voice, tracking-lock, or junk-lead fault above.', sFaults, true);

  const boardPath = path.join(W, 'signals-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-signals-board',
      `Compile the interactive Tracking X-Ray & Lead Quality Studio: python3 "${path.join(CORE_DIR, 'render_boards.py')}" signals --dir "${W}"`,
      'Renders 7-day Sequencing Lock status, mobile tag diagnostics, and Surface CPL vs. True Cost/SQL table.');
  }
  verifyBoardGate(h, W, 'signals-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'signals-board.html', 'signals-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: signals\nSTAGE: done\nNEXT: Verified Lead quality board ready (signals-board.html + oct-upload.csv; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
  process.exit(0);
}

/** SYSTEM 9 HARNESS: New Account & Campaign Launch (90-Day Build). */
function runLaunchFlow(workDir, statusOnly) {
  const h = createHarness('launch', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const launchScripts = path.join(SKILLS_DIR, 'new-client-onboarding', 'scripts');

  const specPath = path.join(W, 'launch_spec.json');
  const csvPath = path.join(W, 'google-ads-editor-LAUNCH.csv');
  if (!exists(specPath) || !exists(csvPath)) {
    h.say('build-csv', 'run-structure-builder',
      `Run Launch Structure Builder ($0): python3 "${path.join(launchScripts, 'structure_builder.py')}" --spec-json <input_spec.json> --out-csv "${csvPath}" > "${specPath}"`,
      'Enforces budget consolidation cap, Presence-only geo, Search Partners OFF, Display OFF, and <=30/90 RSA character limits.');
  }
  const rows = parseCsvRows(readText(csvPath));
  const lFaults = [];
  if (!rows.length) lFaults.push('google-ads-editor-LAUNCH.csv is empty or invalid.');
  for (const r of rows) {
    const nets = (r['Networks'] || '').toLowerCase();
    const sp = (r['Search Partners'] || r['Search partners'] || '').toLowerCase();
    const dn = (r['Display Network'] || r['Display network'] || '').toLowerCase();
    const loc = r['Targeting method'] || r['Location Option'] || r['Location targeting method'] || r['Location'] || '';
    if (sp === 'enabled' || nets.includes('search partners')) lFaults.push(`Unsafe Launch CSV: Search partners is Enabled on "${r.Campaign}". Must be Disabled.`);
    if (dn === 'enabled' || nets.includes('display network')) lFaults.push(`Unsafe Launch CSV: Display Network is Enabled on "${r.Campaign}". Must be Disabled.`);
    if (/presence or interest|area of interest/i.test(loc)) lFaults.push(`Unsafe Launch CSV: Presence or interest detected on "${r.Campaign}". Must be Location of presence only.`);
    if ((r['Row Type'] || '').toLowerCase().includes('rsa')) {
      for (const hl of (r['Keyword / Headlines'] || '').split('|').map(s => s.trim()).filter(Boolean)) {
        if (hl.length > 30) lFaults.push(`RSA Headline exceeds 30 chars (${hl.length}): "${hl}"`);
      }
      for (const desc of (r['Match Type / Descriptions'] || '').split('|').map(s => s.trim()).filter(Boolean)) {
        if (desc.length > 90) lFaults.push(`RSA Description exceeds 90 chars (${desc.length}).`);
      }
    }
    let hlCount = 0;
    let descCount = 0;
    for (let i = 1; i <= 15; i++) {
      const hl = (r[`Headline ${i}`] || '').trim();
      if (hl) hlCount++;
      if (hl.length > 30) lFaults.push(`RSA Headline ${i} exceeds 30 chars (${hl.length}): "${hl}"`);
    }
    for (let i = 1; i <= 4; i++) {
      const desc = (r[`Description ${i}`] || '').trim();
      if (desc) descCount++;
      if (desc.length > 90) lFaults.push(`RSA Description ${i} exceeds 90 chars (${desc.length}).`);
    }
    if ((r['Ad type'] || '').toLowerCase().includes('responsive search ad')) {
      if (hlCount < 3) lFaults.push(`RSA on "${r.Campaign}" / "${r['Ad Group']}" has only ${hlCount} headlines (minimum 3 required).`);
      if (descCount < 2) lFaults.push(`RSA on "${r.Campaign}" / "${r['Ad Group']}" has only ${descCount} descriptions (minimum 2 required).`);
    }
  }
  h.runGate('launch-csv', 'google-ads-editor-LAUNCH.csv', 'build-csv', 'Fix every unsafe launch setting or RSA character overflow and re-run structure_builder.py.', lFaults, true);

  const roadPath = path.join(W, 'launch-roadmap.md');
  if (!exists(roadPath)) {
    h.say('roadmap', 'write-launch-roadmap',
      `Write "${roadPath}" with Week 1 Tracking & Search Term Checks, Day 30 Review, and Day 90 Scaling Gates grounded in launch_spec.json.`,
      'Read new-client-onboarding/SKILL.md. Plain English, zero em dashes.', { gate: 'launch-roadmap' });
  }
  const roadTxt = readText(roadPath);
  const rFaults = [...voiceGate(roadTxt, 'launch-roadmap.md')];
  if (!/week 1|day 7/i.test(roadTxt) || !/day 30|30/i.test(roadTxt) || !/day 90|90/i.test(roadTxt)) {
    rFaults.push('launch-roadmap.md must include Week 1, Day 30, and Day 90 milestones.');
  }
  h.runGate('launch-roadmap', 'launch-roadmap.md', 'roadmap', 'Fix every voice or milestone fault above.', rFaults, false);

  const boardPath = path.join(W, 'launch-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-launch-board',
      `Compile the interactive 90-Day Launch Blueprint Studio: python3 "${path.join(CORE_DIR, 'render_boards.py')}" launch --dir "${W}"`,
      'Renders Campaign/Keyword/RSA architecture tree, locked safety settings shield, and 90-day milestones.');
  }
  verifyBoardGate(h, W, 'launch-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'launch-board.html', 'launch-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: launch\nSTAGE: done\nNEXT: Verified Launch plan board ready (launch-board.html + google-ads-editor-LAUNCH.csv; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
  process.exit(0);
}

/** SYSTEM 10 HARNESS: Executive Profit, Scaling & Incrementality (CFO). */
function runCfoFlow(workDir, statusOnly) {
  const h = createHarness('cfo', workDir);
  if (statusOnly) h.printStatus();
  const W = h.W;
  const cfoScripts = path.join(SKILLS_DIR, 'cross-channel-mer-cfo', 'scripts');
  const rootDir = path.resolve(W, '..');

  const merPath = path.join(W, 'mer_report.json');
  if (!exists(merPath)) {
    h.say('profit-truth', 'run-mer-engine',
      `Reconcile platform claims against real sales ($0): python3 "${path.join(cfoScripts, 'mer_engine.py')}" --google <google.csv> --meta <meta.csv> --revenue <actual_revenue.csv> --out "${merPath}" --json`,
      'Computes true blended return, new-customer acquisition cost, platform over-claim, and Meta-to-Brand halo.');
  }
  const holdPath = path.join(W, 'holdout_plan.json');
  const simPath = path.join(W, 'sim_report.json');
  if (!exists(holdPath) && !exists(simPath)) {
    h.say('scale-check', 'run-scale-or-holdout',
      `Run 30-day budget simulation (shadow_sim.py -> "${simPath}") or honest incrementality power check: python3 "${path.join(cfoScripts, 'holdout_planner.py')}" plan --csv <geo.csv> > "${holdPath}"`,
      'Checks whether scaling or a geo holdout test is mathematically viable before recommending budget moves.');
  }
  const mer = readGateJson(merPath);
  const hold = readGateJson(holdPath);
  const sim = readGateJson(simPath);

  const briefPath = path.join(W, 'cfo-brief.md');
  if (!exists(briefPath)) {
    h.say('brief', 'write-cfo-brief',
      `Write "${briefPath}" as a 1-page board/founder memo covering: true blended profit vs platform claims, Meta-to-Brand halo check, the scaling limit from sim_report.json (say there is none if it was not run), and honest incrementality test readiness.`,
      'Read cross-channel-mer-cfo/SKILL.md. Plain executive English, zero AI slop, zero em dashes.', { gate: 'cfo-brief' });
  }
  const briefTxt = readText(briefPath);
  const bFaults = [...voiceGate(briefTxt, 'cfo-brief.md'), ...memorySafetyGate(rootDir, briefTxt)];
  if (mer.verdict === 'STOP_BLEEDING_CASH' && !/\b(stop|hold|bleed|below break-even|do not scale|cap)\b/i.test(briefTxt)) {
    bFaults.push('STOP_BLEEDING_CASH in mer_report.json: cfo-brief.md MUST warn leadership not to scale until profit is above break-even.');
  }
  if (hold.verdict === 'INSUFFICIENT_VOLUME_FOR_GEO_HOLDOUT' && !/\b(too small|insufficient|not enough volume|wait|cannot detect)\b/i.test(briefTxt)) {
    bFaults.push('INSUFFICIENT_VOLUME_FOR_GEO_HOLDOUT in holdout_plan.json: cfo-brief.md MUST honestly disclose that volume is too small for a clean geo holdout test.');
  }
  if (hold.verdict === 'TEST_TOO_SHORT_FOR_TARGET_LIFT' && hold.min_detectable_lift_pct != null && !briefTxt.includes(String(hold.min_detectable_lift_pct))) {
    bFaults.push(`TEST_TOO_SHORT_FOR_TARGET_LIFT in holdout_plan.json: cfo-brief.md MUST say the test can only detect a lift of ${hold.min_detectable_lift_pct}% or more.`);
  }
  if (!Object.keys(sim).length && /\+\s?20\s?%/.test(briefTxt)) {
    bFaults.push('cfo-brief.md names a +20% scaling limit, but no sim_report.json backs it. Run shadow_sim.py or remove the figure.');
  }
  h.runGate('cfo-brief', 'cfo-brief.md', 'brief', 'Fix every profit-truth, honesty, or voice fault above.', bFaults, true);

  const boardPath = path.join(W, 'cfo-board.html');
  if (!exists(boardPath)) {
    h.say('studio-board', 'render-cfo-board',
      `Compile the interactive CFO Profit & Incrementality Studio Board: python3 "${path.join(CORE_DIR, 'render_boards.py')}" cfo --dir "${W}"`,
      'Renders Platform Claims vs. Bank-Account Revenue chart, Meta Halo meter, and Geo Holdout readiness.');
  }
  verifyBoardGate(h, W, 'cfo-board.html', 'studio-board');

  const jr = runBlindJudgeLoop(h, W, 'cfo-board.html', 'cfo-critic');
  const note = jr.rolledBack ? ', auto-rolled back to best round' : (jr.rollbackWarning ? `, WARNING: ${jr.rollbackWarning}` : '');
  console.log(`FLOW: cfo\nSTAGE: done\nNEXT: Verified Profit check board ready (cfo-board.html + mer_report.json + cfo-brief.md; best round ${jr.bestRound}, score ${jr.bestScore}/10${note}).`);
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
    const flows = {
      reporting: [runReportingFlow, 'reports/current'],
      audit: [runAuditFlow, 'ops'],
      offer: [runOfferFlow, 'offers/current'],
      creative: [runCreativeFlow, 'creative/current'],
      ecommerce: [runEcommerceFlow, 'ecommerce/current'],
      signals: [runSignalsFlow, 'signals/current'],
      launch: [runLaunchFlow, 'launch/current'],
      cfo: [runCfoFlow, 'reports/mer-cfo'],
    };
    if (flows[a1]) return flows[a1][0](a2 || flows[a1][1], statusOnly);
    console.error(`Unknown workflow "${a1}". Supported: ${Object.keys(flows).join(', ')} (landing-page uses kit.sh next; loops use night_shift.py).`);
    process.exit(2);
  }
  console.log('Usage:\n  node flow.cjs next <reporting|audit|offer|creative|ecommerce|signals|launch|cfo> <work-dir> [--status]\n  node flow.cjs check-memory <project-root> <draft-file>');
}

if (require.main === module) main();
module.exports = { voiceGate, memorySafetyGate, createHarness, parseCsvRows };
