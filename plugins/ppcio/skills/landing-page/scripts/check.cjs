// check.cjs: check any landing page, live or local, in about a minute (4 Dec).
// The guard checks only pages the kit built. Hallmark's linter (Shorts study, 4 Dec) showed that
// people want a check they can point at any page: their own, a client's, a prospect's.
// Every check here has a fixed number and was proven on real builds with no false alarms:
//   a11y.cjs (contrast, keyboard focus, sticky + overflow-x, text hidden until a script runs,
//   wrapped buttons, reduced motion), plus sideways scroll from 320 to 2560 px, text under 12 px,
//   no call or form in the first screen, and a sentence repeated 3 times or more.
// Usage: kit.sh check <url | page.html> [--report] [--out <folder>]
// --report: for a client report, dashboard, board or deck. It skips the call-button rule and adds
// the eyebrow check (small uppercase labels) and the small-text check on laptop too.
// Prints the faults worst first, each with its fix. Saves first-screen shots (laptop, phone)
// and check.json in the out folder (default: ./page-check/<host>).
const fs = require('fs'); const path = require('path');
const { chromium } = require('playwright');
const A = require(path.join(__dirname, 'a11y.cjs'));

const BOT = /pardon the interruption|press (&|and) hold|verify you are (a )?human|are you a robot|access denied|attention required|checking your browser|just a moment|confirm you are (a )?human|security check before continuing/i;
const args = process.argv.slice(2);
const target = args.find(a => !a.startsWith('--'));
if (!target) { console.log('Usage: kit.sh check <url | page.html> [--out <folder>]'); process.exit(1); }
const isUrl = /^https?:\/\//.test(target);
const REPORT = args.includes('--report');
const file = isUrl ? target : path.resolve(target);
if (!isUrl && !fs.existsSync(file)) { console.log(`No file: ${target}`); process.exit(1); }
const host = isUrl ? new URL(target).hostname.replace(/^www\./, '') : path.basename(path.dirname(file));
const oi = args.indexOf('--out'); const OUT = path.resolve(oi > -1 ? args[oi + 1] : path.join('page-check', host));
fs.mkdirSync(OUT, { recursive: true });

// Close a cookie banner the way a visitor would, so it does not hide the page.
const CONSENT = `(()=>{const re=/^(accept( all)?( cookies)?|reject( all)?|decline( all)?|got it|i agree|agree|ok|allow all)$/i;
for(const b of document.querySelectorAll('button,a,[role=button]')){if(re.test((b.innerText||'').trim())){b.click();break}}})()`;

(async () => {
  const b = await chromium.launch();
  const faults = []; // [rank, text]
  // A bot wall measured as if it were the page gives a list of nonsense. Stop instead.
  const p0 = await b.newPage({ viewport: { width: 1440, height: 900 } });
  await p0.goto(isUrl ? file : 'file://' + file, { waitUntil: 'load', timeout: 60000 }).catch(() => {});
  await p0.waitForTimeout(2500);
  const head = await p0.evaluate(() => (document.title + ' ' + (document.body ? document.body.innerText.slice(0, 2000) : ''))).catch(() => '');
  if (BOT.test(head)) { console.log(`${host} shows a bot check to automated browsers, so it cannot be checked from here. Save the page from your browser (File > Save Page As) and run: kit.sh check page.html`); await b.close(); process.exit(3); }
  await p0.close();

  // The access checks. a11y.cjs takes a file; a live page goes in as its address.
  const rank = t => /invisible until a script/.test(t) ? 1 : /contrast/.test(t) ? 4 : /keyboard focus/.test(t) ? 5 : /breaks over 2 lines/.test(t) ? 6 : /sticky/.test(t) ? 7 : 8;
  for (const [name, vp] of [['laptop', { width: 1440, height: 900 }], ['phone', { width: 390, height: 844 }]]) {
    const r = await A.check(b, { file, name, viewport: vp, consent: isUrl ? CONSENT : '' });
    r.faults.forEach(f => faults.push([rank(f), f]));
  }

  // First screen, small text and repeats, on laptop and phone. One shot of each first screen.
  for (const [name, w, h] of [['laptop', 1440, 900], ['phone', 390, 844]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.goto(isUrl ? file : 'file://' + file, { waitUntil: 'load', timeout: 60000 }).catch(() => {});
    await p.waitForTimeout(2000); if (isUrl) { await p.evaluate(CONSENT).catch(() => {}); await p.waitForTimeout(800); }
    await p.screenshot({ path: path.join(OUT, `${name}-first.png`) });
    const r = await p.evaluate(() => {
      const vis = el => { const s = getComputedStyle(el); const q = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0.05 && q.width > 0 && q.height > 0; };
      const inFirst = el => { const q = el.getBoundingClientRect(); return q.top < innerHeight && q.bottom > 0; };
      const act = [...document.querySelectorAll('a[href^="tel:"], form input:not([type=hidden]), a, button')].filter(vis).filter(inFirst).filter(el => {
        // A header button or phone number counts: Mr. Rooter's "Book Online" and number sit in the header (4 Dec).
        if (el.matches('a[href^="tel:"], input')) return true;
        const s = getComputedStyle(el); const q = el.getBoundingClientRect();
        return q.height >= 36 && q.width >= 100 && !/rgba\(0, 0, 0, 0\)|transparent/.test(s.backgroundColor);
      });
      const small = [...document.querySelectorAll('body *')].filter(e => vis(e) && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 3) && parseFloat(getComputedStyle(e).fontSize) < 12 && !e.closest('.sr-only,[class*=visually-hidden],footer,sup,sub'));
      const eyebrow = [...document.querySelectorAll('body *')].filter(e => vis(e) && !e.closest('table,th,svg,button,nav') && [...e.childNodes].some(n => n.nodeType === 3 && /[A-Za-z]{3}/.test(n.textContent)) && (() => { const s = getComputedStyle(e); const t = e.innerText.trim(); return t.length > 2 && t.length < 40 && parseFloat(s.fontSize) < 13 && (s.textTransform === 'uppercase' || (t === t.toUpperCase() && /[A-Z]{3}/.test(t))); })());
      const sents = (document.body.innerText || '').split(/(?<=[.!?])\s+|\n+/).map(s => s.trim()).filter(s => s.split(/\s+/).length >= 6);
      const count = {}; sents.forEach(s => { count[s] = (count[s] || 0) + 1; });
      return { eyebrow: eyebrow.length, eyebrowEg: [...new Set(eyebrow.map(e => e.innerText.trim()))].slice(0, 4), action: act.length, small: small.length, smallEg: small.slice(0, 2).map(e => e.innerText.trim().slice(0, 40)), repeats: Object.entries(count).filter(([, n]) => n >= 3).map(([s, n]) => `"${s.slice(0, 60)}" (${n} times)`).slice(0, 3) };
    });
    if (REPORT && r.eyebrow) faults.push([5, `${name}: ${r.eyebrow} small uppercase labels (e.g. ${r.eyebrowEg.map(t => `"${t}"`).join(', ')}). They read as filler and are hard to read. Delete them, or make the label a normal-case heading at 14 px or more`]);
    if (REPORT && name === 'laptop' && r.small) faults.push([9, `laptop: ${r.small} text blocks are under 12 px (e.g. ${r.smallEg.map(t => `"${t}"`).join(', ')}). Nothing a client reads goes under 12 px`]);
    if (!REPORT && !r.action) faults.push([2, `${name}: no call button, phone link or form in the first screen. A paid visitor must see how to act without scrolling. Put the main button or the phone number in the first screen`]);
    if (name === 'phone' && r.small) faults.push([9, `phone: ${r.small} text blocks are under 12 px (e.g. ${r.smallEg.map(t => `"${t}"`).join(', ')}). Set body text to 16 px and nothing under 12 px`]);
    if (name === 'laptop' && r.repeats.length) faults.push([9, `the same sentence shows 3 times or more: ${r.repeats.join('; ')}. Say it once, where it matters most`]);
    await p.close();
  }

  // Sideways scroll at every common width, and the element that causes it.
  const wide = [];
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  await p.goto(isUrl ? file : 'file://' + file, { waitUntil: 'load', timeout: 60000 }).catch(() => {});
  await p.waitForTimeout(1500);
  for (const w of [320, 375, 390, 414, 768, 1024, 1280, 1440, 1920, 2560]) {
    await p.setViewportSize({ width: w, height: 900 }); await p.waitForTimeout(250);
    const o = await p.evaluate(() => { const d = document.documentElement.scrollWidth - document.documentElement.clientWidth; if (d <= 0) return null;
      const el = [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right)[0];
      return { d, el: el ? el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '') : '' }; });
    if (o) wide.push(`${w} px: ${o.d} px too wide (${o.el})`);
  }
  await p.close();
  if (wide.length) faults.push([3, `the page scrolls sideways: ${wide.slice(0, 3).join('; ')}${wide.length > 3 ? ` and ${wide.length - 3} more widths` : ''}. Visitors on those screens see a cut-off page. Make that element fit its column`]);
  await b.close();

  faults.sort((x, y) => x[0] - y[0]);
  const list = faults.map(f => f[1]);
  fs.writeFileSync(path.join(OUT, 'check.json'), JSON.stringify({ page: target, checked: new Date().toISOString(), faults: list }, null, 2));
  if (!list.length) console.log(`${host}: no faults found by the ${'11'} checks. Shots: ${OUT}`);
  else { console.log(`${host}: ${list.length} fault${list.length > 1 ? 's' : ''}, worst first.`); list.forEach((f, i) => console.log(`${i + 1}. ${f}`)); console.log(`Shots and check.json: ${OUT}`); }
})();
