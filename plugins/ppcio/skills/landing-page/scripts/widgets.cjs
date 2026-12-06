// Their tags on the new page: does a chat bubble, pop-up or badge that their tag manager adds cover the
// headline, the form or the call button? (1 Dec blind test: on all 3 pages of a roofing test site a "Text us here"
// chat bubble from their GTM container covered the form on a phone. The guard and the renders block
// googletagmanager, so neither saw it. The HVAC test site's chat button covered text on a phone too.)
//
// How: open the page at their own web address (Playwright answers those requests from the local files), so
// tag rules that test the host name fire as they will live. Mark every element the page itself drew, then
// add their tags (inputs/tracking-tags.html) and wait. Anything unmarked arrived from their tags. Sweep the
// page and hit-test the targets at 5 points; a foreign element on top at 2 or more is a fault.
// Every other request is blocked (an allow list, not a block list, so a pixel we have never heard of
// cannot fire on a client's real account): only the page's own files, the fonts and photos the page itself
// names, googletagmanager.com, and the chat and pop-up vendors a container loads may go out. Even on those
// hosts, their own analytics and ad pixels stay blocked. A check never counts as a visit or a conversion.
const fs = require('fs'); const path = require('path');
const CHAT = /(^|\.)(googletagmanager\.com|usehatchapp\.com|hubspot\.com|hs-scripts\.com|usemessages\.com|hubspotusercontent\d*\.net|hscollectedforms\.net|hs-banner\.com|netic\.ai|hsforms\.(?:com|net)|intercom\.io|intercomcdn\.com|intercomassets\.com|driftt\.com|drift\.com|livechatinc\.com|livechat\.com|tidio\.co|tidiochat\.com|podium\.com|podiumcdn\.com|birdeye\.com|leadconnectorhq\.com|msgsndr\.com|zdassets\.com|zopim\.com|zendesk\.com|tawk\.to|crisp\.chat|olark\.com|gorgias\.chat|smartsupp\.com|ngageics\.com|apexchat\.net|liveperson\.net|lpsnmedia\.net|purechat\.com|chatra\.io|freshchat\.com|freshworks\.com|wchat\.freshchat\.com|qualified\.com|signpost\.com|broadly\.com|nicejob\.co|gethearth\.com|optinmonster\.com|privy\.com|klaviyo\.com|justuno\.com)$/i;
// Hatch serves its script from a shared S3 host: allowed by path.
const CHAT_PATH = /^https:\/\/hatch-javascript\.s3\.amazonaws\.com\//i;
const PIXELS = /google-analytics\.com|\/g\/collect|googleadservices\.com|doubleclick\.net|facebook\.com\/tr|bat\.bing\.com|px\d*\.ads\.linkedin\.com|analytics\.tiktok\.com|snap\.licdn\.com\/li\.lms|saq_pxl|clarity\.ms\/collect|bzr\.openai\.com|\/collect(\?|$)|\/pixel(\?|\/|$)|\/beacon(\?|\/|$)/i;

function tagsFor(SITE) {
  try { return fs.readFileSync(path.join(SITE, 'inputs', 'tracking-tags.html'), 'utf8').replace(/^<!--[^]*?-->\s*/, '').trim(); } catch (e) { return ''; }
}
function originFor(SITE) {
  try { const sf = JSON.parse(fs.readFileSync(path.join(SITE, 'inputs', 'site-facts.json'), 'utf8')); return new URL(sf.final_url || sf.url).origin; } catch (e) { return null; }
}

// Returns { ran, faults, notes }. html is the page as the guard draws it (kit.css already inlined).
async function check(browser, { html, file, SITE, name, viewport, waitMs = 9000, origin: forceOrigin }) {
  const tags = tagsFor(SITE); const out = { ran: false, faults: [], notes: [], sent: [], blocked: [], blockedScripts: new Set() };
  if (!tags || !/<script/i.test(tags)) return out;
  const origin = forceOrigin || originFor(SITE) || 'https://example.com';
  const PRE = '/__ppcio_check__';
  const url = origin + PRE + file.split(path.sep).map(encodeURIComponent).join('/');
  const ctx = await browser.newContext({ viewport, ignoreHTTPSErrors: true, ...(name === 'phone' ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2, userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' } : {}) });
  const p = await ctx.newPage();
  await p.route('**/*', async r => {
    const u = r.request().url();
    if (u.startsWith(origin + PRE)) {
      let f = decodeURIComponent(new URL(u).pathname.slice(PRE.length));
      if (path.resolve(f) === path.resolve(file)) return r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html });
      if (fs.existsSync(f) && fs.statSync(f).isFile()) return r.fulfill({ status: 200, path: f });
      return r.fulfill({ status: 404, body: '' });
    }
    if (/^(data|blob):/i.test(u)) return r.continue();
    let host = ''; try { host = new URL(u).hostname; } catch (e) {}
    const type = r.request().resourceType();
    const pageNames = /^(image|font|stylesheet|media)$/.test(type) && (html.includes(u) || /^fonts\.(googleapis|gstatic)\.com$/i.test(host));
    const allowed = !PIXELS.test(u) && type !== 'ping' && (pageNames || CHAT.test(host) || CHAT_PATH.test(u));
    if (!allowed) { out.blocked.push(u); if (type === 'script') out.blockedScripts.add(host); return r.abort(); }
    out.sent.push(u); return r.continue();
  }).catch(() => {});
  try {
    await p.goto(url, { waitUntil: 'load', timeout: 60000 }).catch(() => {});
    await p.waitForTimeout(800);
    await p.evaluate(() => { document.documentElement.style.setProperty('scroll-behavior', 'auto', 'important'); document.querySelectorAll('*').forEach(e => e.setAttribute('data-ppcio-own', '')); });
    await p.evaluate(tagHtml => {
      const t = document.createElement('template'); t.innerHTML = tagHtml;
      for (const s of t.content.querySelectorAll('script')) { const n = document.createElement('script'); for (const a of s.attributes) n.setAttribute(a.name, a.value); n.text = s.textContent; document.head.appendChild(n); }
    }, tags);
    await p.waitForTimeout(waitMs);
    out.ran = true;
    const res = await p.evaluate(async () => {
      const sleep = ms => new Promise(r => setTimeout(r, ms));
      const vis = el => { const s = getComputedStyle(el); const rc = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0.05 && rc.width > 0 && rc.height > 0; };
      const label = el => (el.innerText || el.value || el.placeholder || el.name || el.type || '').replace(/\s+/g, ' ').trim().slice(0, 40);
      // The foreign element: walk up from the hit element (shadow hosts and iframes count as the hit) to the
      // highest ancestor the page did not draw. Its selector goes into the fix.
      const foreignRoot = el => { let x = el, top = null; while (x && x !== document.body && x !== document.documentElement) { if (!x.hasAttribute('data-ppcio-own')) top = x; x = x.parentElement; } return top; };
      const own = el => { const t = el.tagName.toLowerCase(); if (el.id && /^[A-Za-z][\w-]*$/.test(el.id)) return `${t}#${el.id}`; const c = typeof el.className === 'string' && el.className.trim().split(/\s+/)[0]; return c && /^[A-Za-z_-][\w-]*$/.test(c) ? `${t}.${c}` : null; };
      // A root with no id or class is named by the first named part inside it, so the fix can target it.
      const sel = el => { const s = own(el); if (s) return s; const t = el.tagName.toLowerCase(); if (t.includes('-')) return t; for (const d of el.querySelectorAll('*')) { const ds = own(d); if (ds) return `${t}:has(${ds})`; } const fr = el.tagName === 'IFRAME' ? el : el.querySelector('iframe[src]'); if (fr) { try { const h = new URL(fr.src).hostname; return fr === el ? `iframe[src*="${h}"]` : `${t}:has(iframe[src*="${h}"])`; } catch (e) {} } const at = [...el.attributes].find(a => /^(data-|aria-label|role)/.test(a.name)); if (at) return `${t}[${at.name}${at.value && at.value.length < 40 ? `="${at.value}"` : ''}]`; const par = el.parentElement ? el.parentElement.tagName.toLowerCase() : 'body'; return !el.attributes.length && !el.children.length ? `${par} > ${t}:not([class]):not([id]):empty` : `${par} > ${t}:last-of-type`; };
      const said = el => { const t = (el.innerText || '').replace(/\s+/g, ' ').trim(); if (t) return t.slice(0, 40); try { const sr = el.shadowRoot; if (sr) return [...sr.querySelectorAll('*')].filter(c => !/^(STYLE|SCRIPT|LINK)$/.test(c.tagName) && c.children.length === 0).map(c => (c.innerText || c.textContent || '').trim()).filter(Boolean).join(' ').replace(/\s+/g, ' ').slice(0, 40); } catch (e) {} return el.tagName === 'IFRAME' ? (el.title || el.src || '').slice(0, 50) : ''; };
      const forms = [...document.querySelectorAll('form')].filter(f => [...f.querySelectorAll('input,select,textarea')].filter(i => !/^(hidden|submit|button|search|image|reset)$/i.test(i.type || '')).length >= 2);
      const targets = [];
      const add = (el, kind) => { if (el && el.hasAttribute('data-ppcio-own') && vis(el) && !targets.some(t => t.el === el)) targets.push({ el, kind }); };
      document.querySelectorAll('h1').forEach(h => add(h, 'the headline'));
      for (const f of forms) { f.querySelectorAll('input,select,textarea,button,[type=submit]').forEach(i => { if (!/^hidden$/i.test(i.type || '')) add(i, 'a form field'); });
        const box = f.closest('section,aside,div') || f; const hd = [...box.querySelectorAll('h2,h3,h4')].find(h => (h.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING) || f.contains(h)); add(hd, 'the form heading'); }
      document.querySelectorAll('a[href^="tel:"]').forEach(a => add(a, 'a call button'));
      document.querySelectorAll('a,button').forEach(a => { const s = getComputedStyle(a); const bg = s.backgroundColor; if (bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg) && a.getBoundingClientRect().height >= 40 && /^(call|book|get|schedule|request|start|claim|text)/i.test(label(a))) add(a, 'a main button'); });
      const hits = new Map();
      const probe = () => { for (const { el, kind } of targets) { if (!vis(el)) continue; const rc = el.getBoundingClientRect(); if (rc.bottom <= 0 || rc.top >= innerHeight) continue;
        let n = 0, by = null; for (const [fx, fy] of [[0.5, 0.5], [0.15, 0.3], [0.85, 0.3], [0.15, 0.7], [0.85, 0.7]]) { const x = rc.left + rc.width * fx, y = rc.top + rc.height * fy; if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue; const top = document.elementFromPoint(x, y); if (!top || top === el || el.contains(top)) continue; const f = foreignRoot(top); if (f) { n++; by = by || f; } }
        if (n >= 2) { const k = sel(by) + '|' + label(el); if (!hits.has(k)) hits.set(k, { by: sel(by), says: said(by), what: kind, label: label(el), y: Math.round(scrollY) }); } } };
      const H = document.documentElement.scrollHeight;
      for (let y = 0; y < H; y += Math.round(innerHeight * 0.4)) { window.scrollTo(0, y); await sleep(120); probe(); }
      window.scrollTo(0, 0); await sleep(150); probe();
      const added = [...document.body.querySelectorAll(':scope > *')].filter(e => !e.hasAttribute('data-ppcio-own') && vis(e)).map(sel);
      return { hits: [...hits.values()], added: [...new Set(added)].slice(0, 6), n: targets.length };
    });
    const byEl = new Map(); for (const h of res.hits) (byEl.get(h.by) || byEl.set(h.by, []).get(h.by)).push(h);
    for (const [by, hs] of [...byEl].slice(0, 3)) { const h = hs[0]; out.faults.push(`${name}: their tags add ${by}${h.says ? ` ("${h.says}")` : ''}, and on this page it covers ${[...new Set(hs.map(x => `${x.what} ("${x.label}")`))].slice(0, 4).join(', ')} (first at scroll ${h.y}px). It comes from their tag manager, so it is not in page.html: add CSS to page.html that hides it ${name === 'phone' ? 'on phones' : 'on this page'} (${name === 'phone' ? '@media (max-width: 767px) { ' : ''}${h.by} { display: none !important; }${name === 'phone' ? ' }' : ''}) or moves it clear of the form, the call button and the headline`); }
    if (res.added.length) out.notes.push(`${name}: their tags add ${res.added.join(', ')} to the page (checked: it covers ${res.hits.length ? 'something' : 'nothing the buyer needs'})`);
    if (out.blockedScripts.size) out.notes.push(`${name}: the tag check blocked scripts from ${[...out.blockedScripts].slice(0, 8).join(', ')}. A chat or pop-up vendor among them was not tested: add its host to CHAT in widgets.cjs`);
  } catch (e) { out.notes.push(`${name}: the check with their tags did not finish (${String((e && e.message) || e).slice(0, 80)})`); }
  await ctx.close();
  return out;
}
module.exports = { check, tagsFor };
