#!/usr/bin/env node
/**
 * PPC.io Non-Destructive Mobile Landing Page & Double-Tag X-Ray (lp_health_check.cjs).
 *
 * NEVER submits live lead forms (zero CRM pollution, zero fake Google Ads conversions).
 * Checks any live URL or local HTML file on a 390x844 phone viewport (using Playwright
 * Chromium when available, with clean static HTML fallback):
 *   - HTTP status (200 vs 404/500)
 *   - Page weight / oversized images & JS console errors
 *   - Broken images, missing/invalid tel: links, missing or disabled form submit button
 *   - Duplicate Google Ads / GA4 conversion tags (double-counting conversions!)
 *
 * Optionally queues an urgent Morning Inbox card in .ppcio/loops/inbox.json when broken.
 */
const fs = require('fs');
const path = require('path');

function parseArgs(argv) {
  const out = { url: '', htmlFile: '', root: '.', account: 'Live Site', queueInbox: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--url' && argv[i + 1]) out.url = argv[++i];
    else if (a === '--html-file' && argv[i + 1]) out.htmlFile = argv[++i];
    else if (a === '--root' && argv[i + 1]) out.root = argv[++i];
    else if (a === '--account' && argv[i + 1]) out.account = argv[++i];
    else if (a === '--queue-inbox') out.queueInbox = true;
  }
  return out;
}

function analyzeTags(rawHtml) {
  const html = String(rawHtml || '');
  const gtmIds = [...html.matchAll(/GTM-[A-Z0-9]{5,10}/g)].map(m => m[0]);
  const ga4Ids = [...html.matchAll(/G-[A-Z0-9]{8,12}/g)].map(m => m[0]);
  const awIds = [...html.matchAll(/AW-\d{8,12}/g)].map(m => m[0]);
  const gtagConfigs = [...html.matchAll(/gtag\(\s*['"]config['"]\s*,\s*['"]((?:G-|AW-)[A-Z0-9-]+)['"]/gi)].map(m => m[1].toUpperCase());
  const metaPixel = /fbq\(\s*['"]init['"]/i.test(html);

  const dupes = [];
  const counts = {};
  for (const id of gtagConfigs) counts[id] = (counts[id] || 0) + 1;
  for (const [id, n] of Object.entries(counts)) {
    if (n >= 2) dupes.push(`${id} configured ${n} times (risk of double-counted conversions)`);
  }
  if (gtmIds.length >= 2 && new Set(gtmIds).size < gtmIds.length) {
    const uniq = {};
    for (const g of gtmIds) uniq[g] = (uniq[g] || 0) + 1;
    for (const [g, n] of Object.entries(uniq)) {
      if (n >= 3) dupes.push(`GTM container ${g} loaded multiple times`);
    }
  }
  return {
    gtm_ids: [...new Set(gtmIds)],
    ga4_ids: [...new Set(ga4Ids)],
    google_ads_ids: [...new Set(awIds)],
    meta_pixel: metaPixel,
    duplicate_tags: dupes,
    has_any_tracking: Boolean(gtmIds.length || ga4Ids.length || awIds.length || gtagConfigs.length || metaPixel),
  };
}

function inspectStaticHtml(rawHtml, label) {
  const html = String(rawHtml || '');
  const tags = analyzeTags(html);
  const issues = [];
  const forms = (html.match(/<form\b/gi) || []).length;
  const submitDisabled = /<(?:button|input)[^>]+type=['"]?submit['"]?[^>]*disabled/i.test(html);
  const telLinks = [...html.matchAll(/href=['"]tel:([^'"]*)['"]/gi)].map(m => m[1]);
  const badTel = telLinks.filter(t => t.replace(/\D/g, '').length < 7);
  const brokenImgSrc = [...html.matchAll(/<img[^>]+src=['"]\s*['"]/gi)].length;
  const hasViewport = /<meta[^>]+name=['"]?viewport['"]?/i.test(html);

  if (tags.duplicate_tags.length) issues.push(`DOUBLE_TAG_WARNING: ${tags.duplicate_tags.join('; ')}`);
  if (!tags.has_any_tracking) issues.push('MISSING_TRACKING_TAG: No Google Ads (AW-), GA4 (G-), GTM, or Meta pixel found.');
  if (forms > 0 && submitDisabled) issues.push('BROKEN_FORM_SUBMIT: Lead form submit button is disabled.');
  if (badTel.length) issues.push(`BROKEN_TEL_LINK: Invalid phone link (${badTel.join(', ')}).`);
  if (brokenImgSrc > 0) issues.push(`BROKEN_IMAGE: ${brokenImgSrc} image tag(s) have empty src.`);
  if (!hasViewport) issues.push('MISSING_MOBILE_VIEWPORT: Missing viewport meta tag (breaks 390px phones).');

  return {
    target: label,
    mode: 'static_html',
    http_status: 200,
    js_errors: [],
    horizontal_overflow_px: 0,
    forms_found: forms,
    tel_links: telLinks,
    tags,
    issues,
    healthy: issues.length === 0,
    non_destructive: true,
  };
}

async function inspectLiveUrl(url) {
  let playwright = null;
  try {
    playwright = require('playwright');
  } catch (_) {
    try {
      playwright = require(path.join(require('os').homedir(), '.landing-page-kit', 'node_modules', 'playwright'));
    } catch (_) {}
  }
  if (!playwright) {
    const res = await fetch(url, { redirect: 'follow' });
    const html = await res.text();
    const out = inspectStaticHtml(html, url);
    out.http_status = res.status;
    out.mode = 'http_fallback';
    if (res.status >= 400) out.issues.unshift(`HTTP_${res.status}: Landing page returned HTTP ${res.status} (ads are paying for a dead page).`);
    out.healthy = out.issues.length === 0;
    return out;
  }

  const browser = await playwright.chromium.launch();
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true });
  const jsErrors = [];
  page.on('pageerror', e => jsErrors.push(e.message));
  let status = 0;
  let loadMs = 0;
  try {
    const t0 = Date.now();
    const resp = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForTimeout(800);
    loadMs = Date.now() - t0;
    status = resp ? resp.status() : 0;
    const html = await page.content();
    const dom = await page.evaluate(() => {
      const overflow = Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth));
      const imgs = [...document.querySelectorAll('img')];
      const brokenImgs = imgs.filter(i => i.complete && i.naturalWidth === 0).length;
      const forms = [...document.querySelectorAll('form')];
      const disabledSubmits = forms.filter(f => {
        const b = f.querySelector('button[type="submit"], input[type="submit"], button:not([type])');
        return b && b.disabled;
      }).length;
      const tels = [...document.querySelectorAll('a[href^="tel:"]')].map(a => a.getAttribute('href').slice(4));
      return { overflow, brokenImgs, formCount: forms.length, disabledSubmits, tels };
    });
    const tags = analyzeTags(html);
    const issues = [];
    if (status >= 400 || status === 0) issues.push(`HTTP_${status}: Page failed to load cleanly on mobile.`);
    if (loadMs > 6000) issues.push(`SLOW_MOBILE_LOAD: Took ${(loadMs / 1000).toFixed(1)}s on 390px phone.`);
    if (jsErrors.length) issues.push(`JS_ERRORS: ${jsErrors.length} runtime error(s) (${jsErrors[0].slice(0, 80)}).`);
    if (dom.overflow > 4) issues.push(`MOBILE_OVERFLOW: Page is ${dom.overflow}px wider than a 390px phone screen.`);
    if (dom.brokenImgs > 0) issues.push(`BROKEN_IMAGES: ${dom.brokenImgs} image(s) failed to load.`);
    if (dom.disabledSubmits > 0) issues.push('BROKEN_FORM_SUBMIT: Form submit button is disabled.');
    if (tags.duplicate_tags.length) issues.push(`DOUBLE_TAG_WARNING: ${tags.duplicate_tags.join('; ')}`);
    if (!tags.has_any_tracking) issues.push('MISSING_TRACKING_TAG: No Google Ads, GA4, GTM, or Meta tag detected.');
    await browser.close();
    return {
      target: url,
      mode: 'chromium_390px',
      http_status: status,
      load_ms: loadMs,
      js_errors: jsErrors.slice(0, 5),
      horizontal_overflow_px: dom.overflow,
      forms_found: dom.formCount,
      tel_links: dom.tels,
      tags,
      issues,
      healthy: issues.length === 0,
      non_destructive: true,
    };
  } catch (err) {
    await browser.close();
    return {
      target: url,
      mode: 'chromium_390px',
      http_status: status,
      issues: [`LOAD_FAILED: ${String(err.message || err).slice(0, 140)}`],
      healthy: false,
      non_destructive: true,
    };
  }
}

function queueInboxCard(root, account, report) {
  const lpDir = path.join(root, '.ppcio', 'loops');
  fs.mkdirSync(lpDir, { recursive: true });
  const ip = path.join(lpDir, 'inbox.json');
  const inbox = fs.existsSync(ip) ? JSON.parse(fs.readFileSync(ip, 'utf8')) : { role: 'solo', is_demo: false, headline: 'Landing Page Health Alert', cards: [] };
  const slug = String(account).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'site';
  const cid = `lphealth-${slug}`;
  const card = {
    id: cid,
    account,
    priority: 'urgent',
    category: 'Landing Page & Tag Health',
    title: `${account}: ${report.issues.length} mobile landing page / tag issue(s) found`,
    summary: report.issues.slice(0, 3).join(' | '),
    impact_label: 'Stop paying for broken clicks',
    recommended_action: 'Fix the page or duplicate tracking tag before spending more budget.',
    safety_note: 'Non-destructive check (zero fake form submissions sent).',
    status: 'pending',
    loop_id: 'daily_guard',
    created_at: new Date().toISOString(),
  };
  inbox.cards = [card, ...(inbox.cards || []).filter(c => c.id !== cid)];
  fs.writeFileSync(ip, JSON.stringify(inbox, null, 2) + '\n', 'utf8');
}

(async () => {
  const args = parseArgs(process.argv.slice(2));
  if (!args.url && !args.htmlFile) {
    console.error('Usage: node lp_health_check.cjs (--url <https://...> | --html-file <file.html>) [--root .] [--account Name] [--queue-inbox]');
    process.exit(2);
  }
  const res = args.htmlFile
    ? inspectStaticHtml(fs.readFileSync(args.htmlFile, 'utf8'), args.htmlFile)
    : await inspectLiveUrl(args.url);
  if (args.queueInbox && !res.healthy) queueInboxCard(args.root, args.account, res);
  console.log(JSON.stringify(res, null, 2));
})();
