#!/usr/bin/env node
/**
 * PPC.io Shared Visual & DOM Board Verifier (verify_board.cjs).
 *
 * Brings Landing Page Studio's mechanical browser verification standard to ALL
 * growth systems (Reporting, Audit, Offer, Creative, Ecommerce, Signals, Launch, CFO):
 *   1. Compiles every inline <script> with `new Function(...)` (catches syntax bugs).
 *   2. Launches real headless Playwright Chromium at 1440x900 desktop AND 390x844 phone.
 *   3. Verifies 0 JS pageerrors, 0px horizontal overflow on desktop & phone, 0 broken
 *      images, 0 em dashes, and 0 AI slop / kit internal leaks in visible body text.
 *   4. Saves desktop.png, phone.png, and board-check.json so blind critic agents grade
 *      the actual rendered pixels.
 *
 * Usage:
 *   node plugins/ppcio/core/verify_board.cjs --html <board.html> [--shots-dir <dir>] [--skip-browser]
 */
const fs = require('fs');
const path = require('path');

const INTERNAL_LEAK = /\b(flow\.cjs|verify_board\.cjs|render_boards\.py|kit\.sh|sub-?agent|harness|facts\.json|ops_state\.json)\b/i;
const AI_SLOP = /\b(delve|leverage|utili[sz]e|robust|seamless(ly)?|holistic|streamline|empower|elevate|actionable|best practices|landscape|unlock|game-?changer|supercharge)\b/i;

function parseArgs(argv) {
  const out = { html: '', shotsDir: '', skipBrowser: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--html' && argv[i + 1]) out.html = argv[++i];
    else if (a === '--shots-dir' && argv[i + 1]) out.shotsDir = argv[++i];
    else if (a === '--skip-browser') out.skipBrowser = true;
  }
  return out;
}

function loadPlaywright() {
  const candidates = [
    'playwright',
    path.join(process.env.HOME || '', '.landing-page-kit', 'node_modules', 'playwright'),
    path.join(process.env.LPK_HOME || '', 'node_modules', 'playwright'),
  ].filter(Boolean);
  for (const c of candidates) {
    try { return require(c); } catch (_) {}
  }
  return null;
}

function checkStatic(html) {
  const faults = [];
  const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
  for (let i = 0; i < scripts.length; i++) {
    const code = (scripts[i][1] || '').trim();
    if (!code) continue;
    try { new Function(code); } catch (err) {
      faults.push(`Inline script #${i + 1} syntax error: ${err.message}`);
    }
  }
  const stripped = html
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&[a-z#0-9]+;/gi, ' ');
  if (/—/.test(stripped)) faults.push('Rendered text contains an em dash. Replace with a spaced hyphen ( - ) or two short sentences.');
  const mInt = stripped.match(INTERNAL_LEAK);
  if (mInt) faults.push(`Rendered board leaks internal tool word "${mInt[0]}".`);
  const mSlop = stripped.match(AI_SLOP);
  if (mSlop) faults.push(`Rendered board uses AI-sounding word "${mSlop[0]}".`);
  if (!/<meta[^>]+name=['"]?viewport['"]?/i.test(html)) faults.push('Missing mobile viewport meta tag.');
  return faults;
}

async function runBrowserCheck(htmlPath, shotsDir) {
  const pw = loadPlaywright();
  if (!pw) {
    return { ran: false, note: 'Playwright not installed in environment; static checks only.', js_errors: [], desktop_overflow_px: 0, phone_overflow_px: 0, broken_images: 0, faults: [] };
  }
  // Playwright is often installed without its own browser: fall back to a Chrome on the machine.
  let browser;
  try { browser = await pw.chromium.launch(); } catch (first) {
    const paths = [process.env.PPCIO_CHROME, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'];
    for (const p of paths) {
      if (!browser && p && fs.existsSync(p)) { try { browser = await pw.chromium.launch({ executablePath: p }); } catch (_) {} }
    }
    if (!browser) { try { browser = await pw.chromium.launch({ channel: 'chrome' }); } catch (_) {} }
    if (!browser) throw first;
  }
  const faults = [];
  const jsErrors = [];
  let desktopOverflow = 0;
  let phoneOverflow = 0;
  let brokenImages = 0;
  try {
    const fileUrl = 'file://' + path.resolve(htmlPath);
    if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });

    // Desktop 1440x900
    const dPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    dPage.on('pageerror', e => jsErrors.push(`desktop: ${e.message || e}`));
    await dPage.goto(fileUrl, { waitUntil: 'load', timeout: 20000 });
    await dPage.waitForTimeout(250);
    const dMetrics = await dPage.evaluate(() => ({
      overflow: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
      brokenImgs: [...document.images].filter(img => !img.complete || img.naturalWidth === 0).length,
      textLen: (document.body.innerText || '').trim().length,
    }));
    desktopOverflow = dMetrics.overflow;
    brokenImages = dMetrics.brokenImgs;
    if (dMetrics.textLen < 120) faults.push(`Board rendered nearly blank (${dMetrics.textLen} chars).`);
    if (desktopOverflow > 2) faults.push(`Desktop horizontal overflow detected (${desktopOverflow}px at 1440px).`);
    if (brokenImages > 0) faults.push(`${brokenImages} broken image(s) detected.`);
    if (shotsDir) await dPage.screenshot({ path: path.join(shotsDir, 'desktop.png'), fullPage: true });
    await dPage.close();

    // Phone 390x844
    const pPage = await browser.newPage({ viewport: { width: 390, height: 844 } });
    pPage.on('pageerror', e => jsErrors.push(`phone: ${e.message || e}`));
    await pPage.goto(fileUrl, { waitUntil: 'load', timeout: 20000 });
    await pPage.waitForTimeout(250);
    phoneOverflow = await pPage.evaluate(() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth));
    if (phoneOverflow > 2) faults.push(`Mobile 390px horizontal overflow detected (${phoneOverflow}px).`);
    if (shotsDir) await pPage.screenshot({ path: path.join(shotsDir, 'phone.png'), fullPage: true });
    await pPage.close();

    if (jsErrors.length) faults.push(`JavaScript error(s) in browser: ${jsErrors.join(' | ')}`);
  } finally {
    await browser.close();
  }
  return {
    ran: true,
    js_errors: jsErrors,
    desktop_overflow_px: desktopOverflow,
    phone_overflow_px: phoneOverflow,
    broken_images: brokenImages,
    desktop_shot: shotsDir ? path.join(shotsDir, 'desktop.png') : '',
    phone_shot: shotsDir ? path.join(shotsDir, 'phone.png') : '',
    faults,
  };
}

(async () => {
  const args = parseArgs(process.argv.slice(2));
  if (!args.html || !fs.existsSync(args.html)) {
    console.error('Usage: node verify_board.cjs --html <board.html> [--shots-dir <dir>] [--skip-browser]');
    process.exit(2);
  }
  const html = fs.readFileSync(args.html, 'utf8');
  const staticFaults = checkStatic(html);
  const browserRes = args.skipBrowser
    ? { ran: false, js_errors: [], desktop_overflow_px: 0, phone_overflow_px: 0, broken_images: 0, faults: [] }
    : await runBrowserCheck(args.html, args.shotsDir);
  const allFaults = [...staticFaults, ...(browserRes.faults || [])];
  const report = {
    ok: allFaults.length === 0,
    html: path.resolve(args.html),
    browser_verified: browserRes.ran,
    desktop_overflow_px: browserRes.desktop_overflow_px,
    phone_overflow_px: browserRes.phone_overflow_px,
    js_errors: browserRes.js_errors,
    broken_images: browserRes.broken_images,
    desktop_shot: browserRes.desktop_shot || '',
    phone_shot: browserRes.phone_shot || '',
    faults: allFaults,
  };
  if (args.shotsDir) {
    fs.mkdirSync(args.shotsDir, { recursive: true });
    fs.writeFileSync(path.join(args.shotsDir, 'board-check.json'), JSON.stringify(report, null, 2) + '\n', 'utf8');
  }
  console.log(JSON.stringify(report, null, 2));
  process.exit(report.ok ? 0 : 1);
})();
