// node ../guard.cjs page.html  -> measured faults at laptop and phone; exit 0 only when clean.
const fs = require('fs'); const path = require('path');
const SITE = process.env.SITE_DIR || (fs.existsSync('/workspace/site/prompt.md') ? '/workspace/site' : process.cwd());
// Review 14 (20 Nov): the guard checks only the new page. Before page.html or
// directions/ exist it says so in one line and stops: our audit already read
// their live page, and a guard and critic on it again cost build f5fc9fe0 90 s.
if (!fs.existsSync(path.join(SITE, 'page.html')) && !fs.existsSync(path.join(SITE, 'directions')) && !fs.existsSync(path.join(SITE, 'versions'))) { console.log('There is no new page to check yet. Our audit already read their live page: build directions/ or page.html first.'); process.exit(1); }
// 0.9.0: `--version a` checks version A ("Your page, fixed"), which is their live page with the audit's fixes.
// A fault their live page has too (inputs/live.html) is their own design: it is named and stays. New faults, and
// the faults in MUST below, still block. Stewart, 28 Nov: 2 of the 4 versions are "a clone, tightened up".
const ARGS = process.argv.slice(2); const VI = ARGS.indexOf('--version');
const LEAN = ARGS.includes('--lean');
const VA = VI >= 0 && /^a$/i.test(ARGS[VI + 1] || ''); const POS = ARGS.filter((a, i) => !a.startsWith('--') && (VI < 0 || i !== VI + 1));
const src = path.resolve(SITE, POS[0] || 'page.html'); const dir = path.dirname(src);
// A version in versions/<letter>/ shares brand.md and kit.css with the whole site.
const slopNames = h => require(path.join(__dirname, 'slop.cjs')).slopMarks(h, []).map(m => m.mark);
const near = f => fs.existsSync(path.join(dir, f)) ? path.join(dir, f) : path.join(SITE, f);
if (!fs.existsSync(src)) { console.log(`There is no ${path.relative(SITE, src) || src} yet, so there is nothing to check.`); process.exit(1); }
const { chromium } = require('playwright');
(async () => {
  let html = fs.readFileSync(src, 'utf8'); const kit = near('kit.css');
  if (fs.existsSync(kit)) html = html.replace(/<head[^>]*>/i, m => m + '<style id="brand-kit">' + fs.readFileSync(kit, 'utf8') + '</style>');
  const tmp = path.join(dir, '.guard.html'); fs.writeFileSync(tmp, html);
// Lines about the site itself (24 Nov, Subaru). Each matches one sentence.
const META_LINES = [
  /[^.\n]*\bour (?:old|previous|current|existing) (?:page|site|website|homepage|tool|form|calculator|payment tool|search)\b[^.\n]*/i,
  /[^.\n]*\b(?:our|the) (?:site|website)?\s?search (?:says|shows|returns|said)\b[^.\n]*/i,
  /[^.\n]*\bthis (?:list|page|section|tool|calculator|form) (?:does the job of|replaces|fixes)\b[^.\n]*/i,
  /[^.\n]*\bfrom our (?:homepage|home page|website|live page)\b[^.\n]*/i,
  /[^.\n]*\b(?:our|their|the) (?:live|old) (?:page|site)\b[^.\n]*/i,
  /[^.\n]*\bour [a-z ]{0,25}\b(?:reads|says) ["\u201c][^.\n]*/i,
];
  const b = await chromium.launch(); const faults = []; const notes = []; const facts = {};
  // Where they work, from facts.md's "Area:" line (1-audit.md). "everywhere" skips the check; "finder <url>" asks for a link to it.
  let area = null; try { const m = fs.readFileSync(path.join(SITE, 'facts.md'), 'utf8').match(/^[\s*>-]*(?:\*\*)?(?:service )?area(?:\*\*)?\s*:\s*(.+)$/im); if (m) area = m[1].replace(/\*\*/g, '').trim(); } catch (e) {}
  const GENERIC = /^(?:the|all|and|or|our|we|they|area|areas|greater|most|within|across|serving|serves|including|plus|find|zip|code|locations?|offices?|miles?|radius|of|in|around|near|nearby|surrounding|metro|region|state|county|finder|everywhere)$/i;
  const places = area && !/^(?:everywhere|online|nationwide|worldwide|anywhere)\b/i.test(area) && !/^finder\b/i.test(area) ? [...new Set((area.match(/[A-Z][\w'.-]*(?:\s+(?:[A-Z][\w'.-]*|of|on|upon|de|la))*/g) || []).map(x => x.split(/\s+/)).map(w => { while (w.length && GENERIC.test(w[0])) w.shift(); return w.join(' ').replace(/[.,]+$/, ''); }).filter(x => x.length >= 2))] : [];
  const finder = area && /^finder\b/i.test(area) ? (area.match(/https?:\/\/\S+/) || [''])[0].replace(/[).,]+$/, '') : null;
  // Their tracking tags belong only in the live copy that pack writes. In page.html every render and every
  // preview sends a visit to their real analytics and ads (johnnyrooter.com GA4, GTM and Meta, 26 Nov).
  const tagHits = [...new Set((html.match(/googletagmanager\.com\/(?:gtag\/js|gtm\.js)[^"'\s]*|\bgtag\(\s*['"]config['"]\s*,\s*['"][^'"]+|\bfbq\(\s*['"]init['"]\s*,\s*['"][^'"]+|clarity\.ms\/tag\/\w+|GTM-[A-Z0-9]{4,}/g) || []))];
  if (tagHits.length) faults.push(`tracking tags in page.html (${tagHits.slice(0, 3).join(' | ')}): take them out and leave <!-- ppcio:tracking-tags --> in the <head>. pack puts them into the live copy only.`);
  for (const [name, vp] of [['laptop', { width: 1440, height: 900 }], ['phone', { width: 390, height: 844 }]]) {
    const p = await b.newPage({ viewport: vp, ignoreHTTPSErrors: true }); const loaded = new Set(); p.on('request', q => { if (q.url().startsWith('file://')) loaded.add(q.url()); }); await p.route(/googletagmanager\.com|google-analytics\.com|googleadservices\.com|doubleclick\.net|connect\.facebook\.net|facebook\.com\/tr|clarity\.ms|hotjar\.com|bat\.bing\.com|analytics\.tiktok\.com|snap\.licdn\.com/i, r => r.abort()).catch(() => {}); await p.goto('file://' + tmp, { waitUntil: 'load', timeout: 60000 }).catch(() => {}); await p.waitForTimeout(1200); await p.evaluate(() => document.fonts.ready).catch(() => {}); await p.addStyleTag({ content: '*{content-visibility:visible!important}' }).catch(() => {}); // off-screen parts drawn (28 Nov)
    const r = await p.evaluate(() => {
      const out = { small: [], dash: [], buttons: [], fonts: [], strips: [], broken: [], dupes: [], overflow: 0 };
      const vis = el => { const s = getComputedStyle(el); const rc = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0.05 && rc.width > 0 && rc.height > 0; };
      const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const seenEl = new Set();
      while (tw.nextNode()) { const t = tw.currentNode.textContent.trim(); if (!t) continue; const el = tw.currentNode.parentElement; if (!el || seenEl.has(el) || !vis(el)) continue; seenEl.add(el); const s = getComputedStyle(el); const fs = parseFloat(s.fontSize);
        if (fs < 14 && t.length > 1) out.small.push(`${fs}px "${t.slice(0, 40)}"`);
        if (/—/.test(t) && !el.closest('blockquote,q,cite') && !/[“"][^”"]*—[^”"]*[”"]/.test(t)) out.dash.push(t.slice(0, 60)); // run 12: a quoted review keeps its own dash
        const fam = s.fontFamily.split(',')[0].replace(/["']/g, '').trim();
        if (/^(times|times new roman|serif)$/i.test(fam) || (fam && ![...document.fonts].some(f => f.family.replace(/["']/g, '') === fam && f.status === 'loaded') && !document.fonts.check(`${s.fontWeight} 16px "${fam}"`) && !/^(system-ui|-apple-system|sans-serif|serif|arial|helvetica|georgia|inherit)$/i.test(fam))) out.fonts.push(`${fam} on "${t.slice(0, 30)}"`); }
      document.querySelectorAll('a,button,[role=button],input[type=submit]').forEach(el => { if (!vis(el)) return; const s = getComputedStyle(el); const t = (el.innerText || el.value || '').trim(); const cls = (el.className || '') + '';
        const looksAction = el.tagName !== 'A' || /btn|button|cta/i.test(cls) || /^(call|book|get|schedule|start|find|request|claim|see|apply|reserve|contact)\b/i.test(t);
        if (!looksAction || !t || t.length > 60) return; const bg = s.backgroundColor; const hasBg = bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg); const hasBorder = parseFloat(s.borderTopWidth) > 0 && !/rgba\(0, 0, 0, 0\)/.test(s.borderTopColor);
        const rc = el.getBoundingClientRect(); const pad = parseFloat(s.paddingTop) + parseFloat(s.paddingBottom); const underlined = /underline/.test(s.textDecorationLine); if (el.closest('nav,header') === null && ((!hasBg && !hasBorder && rc.height < 44) || (pad < 12 && rc.height < 36) || (underlined && (hasBg || /btn|button|cta/i.test(cls))))) out.buttons.push(`"${t.slice(0, 30)}" is an action with no button look (${Math.round(rc.height)}px tall)`); });
      document.querySelectorAll('img').forEach(im => { if (!vis(im)) return; const rc = im.getBoundingClientRect(); if (im.complete && im.naturalWidth === 0) out.broken.push(im.src.slice(-60)); else if (rc.width > 700 && rc.width / rc.height > 3.4) out.strips.push(`${Math.round(rc.width)}x${Math.round(rc.height)} ${im.src.slice(-40)}`); });
      const hs = {}; document.querySelectorAll('h1,h2,h3').forEach(h => { const t = h.innerText.trim().toLowerCase(); if (t) hs[t] = (hs[t] || 0) + 1; }); out.dupes = Object.entries(hs).filter(([, n]) => n > 1).map(([t]) => t.slice(0, 50));
      out.overflow = document.documentElement.scrollWidth - window.innerWidth;
      // Blind runs 6 and 10: the same button twice in the first screen ("Book Now" in the header and the hero), and a logo too small to read.
      const vh = window.innerHeight; const firstActs = {};
      document.querySelectorAll('a,button,input[type=submit]').forEach(el => { if (!vis(el)) return; const rc = el.getBoundingClientRect(); const pos = getComputedStyle(el.closest('[style*=fixed],[style*=sticky]') || el).position; const top = rc.top + window.scrollY; if (top + rc.height / 2 < 0 || top + rc.height / 2 > vh || /fixed|sticky/.test(pos) && rc.top > vh * 0.6) return; const t = (el.innerText || el.value || '').trim().toLowerCase().replace(/\s+/g, ' '); if (t && t.length < 40 && !/^[\d()+\-\s.]+$/.test(t)) firstActs[t] = (firstActs[t] || 0) + 1; });
      out.twice = Object.entries(firstActs).filter(([, n]) => n > 1).map(([t]) => `"${t}"`);
      const logo = [...document.querySelectorAll('header img, nav img, header svg, [class*=logo] img, img[alt*=logo i], img[src*=logo i]')].filter(vis)[0];
      out.logoH = logo ? Math.round(logo.getBoundingClientRect().height) : null;
      const heads = [...document.querySelectorAll('h1,h2,h3')].filter(vis);
      out.italicHeads = heads.filter(h => h.querySelector('em,i') || [...h.querySelectorAll('*')].some(x => getComputedStyle(x).fontStyle === 'italic') || getComputedStyle(h).fontStyle === 'italic').map(h => h.innerText.trim().slice(0, 50));
      out.fragments = heads.map(h => h.innerText.trim()).filter(t => { const parts = t.split(/[.!?]\s+/).map(x => x.replace(/[.!?]$/, '').trim()).filter(Boolean); return parts.length >= 2 && parts.every(p => p.split(/\s+/).length <= 4); }).map(t => t.slice(0, 50));
      const deck = /\b(unlock|leverage|seamless(ly)?|elevate[sd]?|robust|empower|streamline|holistic|synergy|game-?changer|effortless(ly)?|curated|bespoke journey)\b/i;
      out.deck = [...new Set((document.body.innerText.match(new RegExp(deck.source, 'gi')) || []).map(x => x.toLowerCase()))];
      const acts = [...document.querySelectorAll('a,button,input[type=submit]')].filter(vis).map(a => (a.innerText || a.value || '').trim().replace(/[\d()+\-\s]{7,}/g, ' #').replace(/\s+/g, ' ').toLowerCase()).filter(t => t && t.length < 40 && /^(book|call|get|schedule|find|request|start|see|choose|claim|reserve|contact|send|apply|text|email|plan)/.test(t));
      out.actionNames = [...new Set(acts)];
      out.lookalikes = [...document.querySelectorAll('body *')].filter(vis).filter(el => getComputedStyle(el).cursor === 'pointer' && !el.closest('a,button,label,input,select,textarea,summary,[role=button],[role=tab],[role=radio],[role=checkbox],[onclick],[tabindex],details')).map(el => (el.innerText || el.className || el.tagName).toString().trim().slice(0, 30)).slice(0, 6);
      const js = [...document.scripts].map(x => x.textContent).join('\n');
      out.mailForm = [...document.querySelectorAll('form')].some(f => /^mailto:/i.test(f.getAttribute('action') || '')) || /(submit[\s\S]{0,1500}mailto:|location\.href\s*=\s*['"`]mailto:)/.test([...document.scripts].map(x => x.textContent).join(''));
      // A form the kit has not connected yet says so in plain words (3-build.md). That is honest, so it is a
      // go-live note, not a fault. Before 26 Nov the guard failed it and the builders hacked around it.
      out.formNotConnected = /this form is not connected yet/i.test(js + document.body.innerHTML);
      out.fakeSend = !out.formNotConnected && /preventDefault\(\)/.test(js) && /submit/.test(js) && !/fetch\(|XMLHttpRequest|sendBeacon|location\.(href|assign)|mailto:|window\.open|\.submit\(\)/.test(js);
      out.eyebrows = [...document.querySelectorAll('body *')].filter(vis).filter(el => { const s = getComputedStyle(el); const t = (el.innerText || '').trim(); return t && t.length < 50 && el.children.length <= 1 && s.textTransform === 'uppercase' && parseFloat(s.letterSpacing) > 0.5 && parseFloat(s.fontSize) <= 17 && !el.closest('a,button,nav,footer,header,label'); }).map(el => el.innerText.trim().slice(0, 30));
      out.mono = [...new Set([...document.querySelectorAll('body *')].filter(vis).filter(el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(el => getComputedStyle(el).fontFamily.split(',')[0].replace(/["']/g, '').trim()).filter(f => /mono|courier|consolas|menlo|^monospace$/i.test(f)))];
      out.caseHeads = heads.filter(h => { const tt = getComputedStyle(h).textTransform; const w = h.innerText.trim().split(/\s+/).length; return tt === 'lowercase' || (tt === 'uppercase' && w > 6); }).map(h => h.innerText.trim().slice(0, 50));
      out.ctaFirst = [...document.querySelectorAll('a,button,input[type=submit]')].filter(vis).some(el => { const rc = el.getBoundingClientRect(); const s = getComputedStyle(el); const bg = s.backgroundColor; const t = (el.innerText || el.value || '').trim(); return rc.top >= 0 && rc.bottom <= window.innerHeight && rc.height >= 40 && rc.width >= 120 && bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg) && t.length > 2 && !el.closest('nav'); });
      const wc = t => t.trim().split(/\s+/).filter(Boolean).length;
      const chrome = e => !!e.closest('header,nav,footer');
      const h12 = [...document.querySelectorAll('h1,h2')].filter(e => vis(e) && !chrome(e)).map(e => wc(e.innerText));
      out.headWords = h12.length ? +(h12.reduce((x, y) => x + y, 0) / h12.length).toFixed(1) : 0;
      const pw = [...document.querySelectorAll('p')].filter(e => vis(e) && !chrome(e)).map(e => wc(e.innerText)).filter(n => n > 3).sort((x, y) => x - y);
      out.paraWords = pw.length ? pw[Math.floor(pw.length / 2)] : 0;
      const alltext = [...document.querySelectorAll('p,li,h1,h2,h3')].filter(e => vis(e) && !chrome(e)).map(e => e.innerText).join(' ');
      const sents = alltext.split(/[.!?]+\s/).map(wc).filter(n => n > 2); out.sentWords = sents.length ? +(sents.reduce((x, y) => x + y, 0) / sents.length).toFixed(1) : 0;
      let fw = 0; const tw2 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (tw2.nextNode()) { const n = tw2.currentNode; const el = n.parentElement; if (!el || !vis(el) || chrome(el) || el.closest('script,style')) continue; if (el.getBoundingClientRect().top + scrollY < window.innerHeight) fw += wc(n.textContent); } out.firstWords = fw;
      // 28 Nov (judge, run 11): the first screen must say where they work. Text, links and inputs in the first screen.
      { let ft = ''; const tw3 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (tw3.nextNode()) { const n = tw3.currentNode; const el = n.parentElement; if (!el || !vis(el) || el.closest('script,style')) continue; if (el.getBoundingClientRect().top + scrollY < window.innerHeight) ft += ' ' + n.textContent; }
        const top = el => el.getBoundingClientRect().top + scrollY < window.innerHeight;
        out.firstText = ft.replace(/\s+/g, ' ').trim();
        out.firstLinks = [...document.querySelectorAll('a[href]')].filter(a => vis(a) && top(a)).map(a => ({ href: a.href, t: (a.innerText || '').trim().slice(0, 60) }));
        out.zipBox = [...document.querySelectorAll('input')].some(i => vis(i) && top(i) && /zip|post ?code|postal|location|suburb|town|city/i.test([i.name, i.id, i.placeholder, i.autocomplete, i.getAttribute('aria-label')].join(' '))); }
      out.headTexts = [...document.querySelectorAll('h1,h2,h3')].map(e => e.textContent.replace(/\s+/g, ' ').trim().toLowerCase()).filter(Boolean);
      out.btnTexts = [...document.querySelectorAll('a,button,input[type=submit]')].map(e => (e.textContent || e.value || '').replace(/\s+/g, ' ').trim().toLowerCase()).filter(t => t && t.length < 40);
      out.leadForms = [...document.querySelectorAll('form')].filter(f => [...f.querySelectorAll('input,select,textarea')].filter(i => !/^(hidden|submit|button|search|image|reset)$/i.test(i.type || '')).length >= 2).length;
      // 24 Nov (agency builds): what the live-parts checks below compare.
      const fieldTops = [...document.querySelectorAll('input,select,textarea')].filter(i => vis(i) && !/^(hidden|submit|button|search|image|reset|checkbox|radio)$/i.test(i.type || '')).map(i => i.getBoundingClientRect().top + scrollY).sort((a, b) => a - b);
      out.formTop = fieldTops.length >= 2 ? Math.round(fieldTops[0]) : null;
      out.faqCount = new Set([...document.querySelectorAll('summary,dt,h2,h3,h4,h5,h6,button,[aria-expanded],p,strong')].map(e => (e.textContent || '').replace(/\s+/g, ' ').trim().replace(/[^\w?)]+$/, '')).filter(t => t.length <= 160 && t.split(' ').length >= 4 && /\?$/.test(t))).size;
      out.bodyText = (document.body.innerText || '').slice(0, 200000);
      // The page's own words, one string per block, for the repeated-line check. Opacity is not checked:
      // a block that fades in on scroll is still read. Header, nav, footer, links and buttons are left out.
      const shown = el => { const s = getComputedStyle(el); const rc = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && rc.width > 1 && rc.height > 1; }; // 1 px: screen-reader text
      const blockOf = el => { let x = el; while (x.parentElement && x !== document.body && /^inline/.test(getComputedStyle(x).display)) x = x.parentElement; return x; };
      const groups = new Map(); const tw3 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (tw3.nextNode()) { const n = tw3.currentNode; if (!n.textContent.trim()) continue; const el = n.parentElement; if (!el || el.closest('script,style,noscript,a,button,label,select,option,summary,header,nav,footer,svg,[aria-hidden=true]') || !shown(el)) continue; const blk = blockOf(el); groups.set(blk, (groups.get(blk) || '') + ' ' + n.textContent); }
      out.prose = [...groups.values()].map(t => t.replace(/\s+/g, ' ').trim()).filter(t => t.split(' ').length >= 5);
      // A review quote cut in the middle with "..." reads as stitched (the blind judge, run 15). Innermost quote only.
      const qEls = [...document.querySelectorAll('blockquote,q,[class*=quote]')].filter(shown); const midCut = /\S+(?:\s+\S+){2,}\s*(?:\.\.\.|…)\s*\S+(?:\s+\S+){2,}/;
      out.cutQuotes = [...new Set(qEls.filter(e => midCut.test(e.innerText || '') && !qEls.some(x => x !== e && e.contains(x) && midCut.test(x.innerText || ''))).map(e => (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 90)))];
      // 28 Nov (judge, run 15): one sentence that joins 2 review pieces with words of our own reads machine-made:
      // <q>My A/C went out while I was out of town</q> and the team <q>quickly diagnosed and repaired my A/C unit</q>.
      { const sent = t => t.split(/(?<=[.!?][”"’']?)\s+(?=[A-Z“"‘'])/); const seen = new Set(); out.woven = [];
        for (const e of document.querySelectorAll('p,li,figcaption,dd,td,blockquote,h2,h3')) { if (!shown(e)) continue; const t = (e.innerText || '').replace(/\s+/g, ' ').trim(); if (t.length < 20 || seen.has(t)) continue;
          const qs = [...e.querySelectorAll('q')].map(q => (q.innerText || '').replace(/\s+/g, ' ').trim()).filter(x => x.length > 3);
          if (sent(t).some(sn => qs.filter(q => sn.includes(q.slice(0, 25))).length + (sn.match(/[“"][^”"]{4,}[”"]/g) || []).length >= 2)) { seen.add(t); out.woven.push(t.slice(0, 110)); } } }
      // A thin line (4 px or less) that crosses heading text: the GenConnect
      // hero shipped with a stray vertical rule through its headline.
      const bigHeads = [...document.querySelectorAll('h1,h2')].filter(vis).map(h => { const rg = document.createRange(); rg.selectNodeContents(h); return { t: h.textContent.replace(/\s+/g, ' ').trim().slice(0, 50), rs: [...rg.getClientRects()].filter(x => x.width > 2), h }; });
      out.linesOverHeads = [];
      for (const e of document.querySelectorAll('body *')) {
        if (!vis(e) || e.closest('h1,h2')) continue; const rc = e.getBoundingClientRect(); const thin = (rc.width <= 4 && rc.height >= 24) || (rc.height <= 4 && rc.width >= 24); if (!thin) continue;
        const c = getComputedStyle(e); const inked = (c.backgroundColor !== 'rgba(0, 0, 0, 0)' && c.backgroundColor !== 'transparent') || parseFloat(c.borderLeftWidth) > 0 || parseFloat(c.borderTopWidth) > 0 || c.backgroundImage !== 'none'; if (!inked) continue;
        for (const hd of bigHeads) { if (hd.h.contains(e)) continue; if (hd.rs.some(x => rc.left < x.right && rc.right > x.left && rc.top < x.bottom && rc.bottom > x.top)) { out.linesOverHeads.push(`a ${Math.round(rc.width)}x${Math.round(rc.height)} px line (${e.tagName.toLowerCase()}${e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/)[0] : ''}) crosses "${hd.t}"`); break; } }
        if (out.linesOverHeads.length >= 4) break;
      }
      // (No ::before/::after check: a heading's accent bar or underline is
      // design, and the pixel seam check below covers a real line.)
      out.ids = [...document.querySelectorAll('[id],a[name]')].map(e => e.id || e.getAttribute('name'));
      out.hrefs = [...document.querySelectorAll('a[href]')].map(a => ({ href: a.getAttribute('href') || '', t: (a.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 30) }));
      // 1 Dec blind test (an HVAC test site): 2 of 3 pages had no form, so "Book now" left the page. A booking tool shown
      // inside the page (an iframe) counts as a form.
      out.bookEmbed = [...document.querySelectorAll('iframe[src]')].some(f => vis(f) && f.getBoundingClientRect().height >= 300 && /calendly|acuity|servicetitan|housecall|jobber|schedul|booking|appointment|book/i.test(f.src));
      // 1 Dec (the HVAC site, phone): a city line "Phoenix · Tucson · Las Vegas" wrapped and left a dot at the start
      // of a line. A separator must never start or end a line.
      { const SEP = /^[·•|\/–]$/; const stray = []; const line = rc => Math.round(rc.top + rc.height / 2);
        const tw4 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        while (tw4.nextNode() && stray.length < 4) { const n = tw4.currentNode; const t = n.textContent; const el = n.parentElement; if (!el || !vis(el) || el.closest('script,style,noscript')) continue;
          const rectAt = i => { const rg = document.createRange(); rg.setStart(n, i); rg.setEnd(n, i + 1); return [...rg.getClientRects()].find(x => x.width > 0) || null; };
          for (let i = 0; i < t.length; i++) { if (!SEP.test(t[i]) || !/\s/.test(t[i - 1] || ' ') || !/\s/.test(t[i + 1] || ' ')) continue; if (i === 0 && !t.slice(1).trim()) continue;
            let a = i - 1; while (a >= 0 && /\s/.test(t[a])) a--; let z = i + 1; while (z < t.length && /\s/.test(t[z])) z++; if (a < 0 || z >= t.length) continue;
            const s = rectAt(i), pa = rectAt(a), nz = rectAt(z); if (!s || !pa || !nz) continue;
            if (line(s) !== line(pa) || line(s) !== line(nz)) { stray.push(`"${t.replace(/\s+/g, ' ').trim().slice(0, 60)}"`); break; } } }
        // A separator in its own element (<span>·</span>) between two words.
        for (const e of document.querySelectorAll('body *')) { if (stray.length >= 4) break; if (e.children.length || !SEP.test((e.textContent || '').trim()) || !vis(e)) continue;
          const pv = e.previousElementSibling, nx = e.nextElementSibling; if (!pv || !nx || !vis(pv) || !vis(nx)) continue; const s = e.getBoundingClientRect();
          if (Math.abs(line(s) - line(nx.getBoundingClientRect())) > 4 || Math.abs(line(s) - line(pv.getBoundingClientRect())) > 4) stray.push(`"${(e.parentElement.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60)}"`); }
        out.stray = [...new Set(stray)]; }
      // 1 Dec: the one idea of its own below the hero (build-lean.md rule 14). The section that carries it has
      // data-own-idea="<the fact it is built on>".
      { const own = [...document.querySelectorAll('[data-own-idea]')]; out.ownIdea = own.map(e => { const rc = e.getBoundingClientRect();
          const kids = [...e.querySelectorAll('*')].filter(k => k.parentElement && k.parentElement.children.length >= 3); const sets = new Map();
          for (const k of kids) { const key = k.parentElement; if (!sets.has(key)) { const g = {}; [...key.children].filter(vis).forEach(c => { const kk = c.tagName + '.' + ((typeof c.className === 'string' && c.className.trim().split(/\s+/)[0]) || ''); g[kk] = (g[kk] || 0) + (c.getBoundingClientRect().height >= 80 && (c.innerText || '').trim() ? 1 : 0); }); sets.set(key, Math.max(0, ...Object.values(g))); } }
          return { fact: e.getAttribute('data-own-idea') || '', top: Math.round(rc.top + scrollY), h: Math.round(rc.height), text: (e.innerText || '').replace(/\s+/g, ' ').trim(), cards: Math.max(0, ...sets.values()), label: (e.querySelector('h2,h3') || e).innerText.replace(/\s+/g, ' ').trim().slice(0, 50) }; }); }
      const h1 = document.querySelector('h1'); out.h1 = h1 ? parseFloat(getComputedStyle(h1).fontSize) : 0;
      const ps = [...document.querySelectorAll('p')].filter(vis).map(p => parseFloat(getComputedStyle(p).fontSize)).sort((a, b) => a - b); out.body = ps.length ? ps[Math.floor(ps.length / 2)] : 0;
      return out; });
    // Review 15 (21 Nov, his video 18:14): on a phone the card "Emergency
    // plumber in..." had its heading cut in half by the next card, and 3 of 9
    // service cards had a photo. The guard saw neither. Two checks:
    // (1) covered: each visible h1-h3 and button, scrolled to the middle of the
    //     screen, is hit-tested at 5 points; another element on top at 2 or
    //     more is a fault. In a stack of sticky cards, a heading may be fully
    //     hidden by the next card (that is the stack), never cut part way.
    // (2) cards: in a set of 3 or more like cards, photos go on all, none, or
    //     all but one (or one feature card). Icons do not count.
    const r3 = await p.evaluate(() => {
      const vis = el => { const s = getComputedStyle(el); const rc = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && rc.width > 0 && rc.height > 0; };
      const stuck = el => { for (let x = el; x && x !== document.body; x = x.parentElement) { const ps = getComputedStyle(x).position; if (ps === 'sticky' || ps === 'fixed') return x; } return null; };
      const label = el => (el.innerText || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 40);
      const who = el => el ? (el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : '')) : 'nothing';
      const probe = el => { const rc = el.getBoundingClientRect(); const pts = [[0.5, 0.5], [0.2, 0.25], [0.8, 0.25], [0.2, 0.75], [0.8, 0.75]]; let hit = 0; let by = null;
        for (const [fx, fy] of pts) { const x = rc.left + rc.width * fx; const y = rc.top + rc.height * fy; if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue; const top = document.elementFromPoint(x, y); if (top && top !== el && !el.contains(top) && !top.contains(el)) { hit++; by = by || top; } }
        return { hit, by }; };
      // A page with scroll-behavior: smooth would still be moving when we
      // hit-test (build 403bd3bb has it), so every scroll here is instant.
      document.documentElement.style.setProperty('scroll-behavior', 'auto', 'important'); document.body.style.setProperty('scroll-behavior', 'auto', 'important');
      const covered = []; const seen = new Set();
      const targets = [...document.querySelectorAll('h1,h2,h3,button,a.btn,a.button,[class*=cta],input[type=submit]')].filter(el => vis(el) && el.getBoundingClientRect().height < innerHeight * 0.6 && label(el)).slice(0, 80);
      for (const el of targets.filter(el => !stuck(el))) {
        const rc = el.getBoundingClientRect(); window.scrollTo(0, Math.max(0, rc.top + scrollY - innerHeight / 2 + rc.height / 2));
        const { hit, by } = probe(el); if (hit >= 2 && !seen.has(label(el))) { seen.add(label(el)); covered.push(`"${label(el)}" is covered by ${who(by)} at ${hit} of 5 points`); } }
      // Sticky stacks: when each card reaches its stuck place, the card before
      // it must show its heading whole or hide it whole.
      const stacks = new Map(); document.querySelectorAll('body *').forEach(el => { if (getComputedStyle(el).position === 'sticky' && el.parentElement && vis(el)) { const k = el.parentElement; (stacks.get(k) || stacks.set(k, []).get(k)).push(el); } });
      for (const cards of stacks.values()) { if (cards.length < 2) continue;
        for (let i = 1; i < cards.length; i++) { const prev = cards[i - 1]; const head = prev.querySelector('h1,h2,h3,h4'); if (!head || !vis(head)) continue; const next = cards[i];
          const topAt = parseFloat(getComputedStyle(next).top) || 0; window.scrollTo(0, 0); const flow = next.getBoundingClientRect().top + scrollY; window.scrollTo(0, Math.max(0, flow - topAt));
          const hr = head.getBoundingClientRect(); let hid = 0; let rows = 0;
          for (let fy = 0.05; fy < 1; fy += 0.1) { const y = hr.top + hr.height * fy; if (y < 0 || y >= innerHeight) continue; rows++; const top = document.elementFromPoint(hr.left + hr.width * 0.3, y); if (top && top !== head && !head.contains(top) && !top.contains(head)) hid++; }
          if (rows && hid && hid < rows && !seen.has(label(head))) { seen.add(label(head)); covered.push(`"${label(head)}" is cut part way by the next stacked card (${Math.round((100 * hid) / rows)}% of it hidden); give each card's heading room or hide it whole`); } } }
      window.scrollTo(0, 0);
      // Card sets: siblings with the same tag and first class, each with text.
      // Page parts (section, main and their direct children) are not cards:
      // the Pimlico style build (3e6fc38a) has photos in 2 of 5 sections by design.
      const part = /^(SECTION|MAIN|HEADER|FOOTER|NAV|ASIDE|FORM)$/;
      const sets = []; document.querySelectorAll('body *').forEach(par => { if (/^(BODY|MAIN)$/.test(par.tagName)) return; const kids = [...par.children].filter(k => vis(k) && !part.test(k.tagName)); if (kids.length < 3) return;
        const groups = {}; kids.forEach(k => { const key = k.tagName + '.' + ((typeof k.className === 'string' && k.className.trim().split(/\s+/)[0]) || ''); (groups[key] = groups[key] || []).push(k); });
        for (const g of Object.values(groups)) { if (g.length < 3 || g.some(k => k.getBoundingClientRect().height < 80 || !(k.innerText || '').trim() || k.closest('nav,header,footer'))) continue;
          const photo = k => { const w = k.getBoundingClientRect().width; return [...k.querySelectorAll('img,picture,video')].some(m => vis(m) && m.getBoundingClientRect().width >= w * 0.3) || [...k.querySelectorAll('*'), k].some(x => /url\(/.test(getComputedStyle(x).backgroundImage) && x.getBoundingClientRect().width >= w * 0.3 && x.getBoundingClientRect().height >= 80); };
          const n = g.length; const withPhoto = g.filter(photo).length; if (withPhoto >= 2 && withPhoto <= n - 2) sets.push(`${withPhoto} of ${n} cards have a photo ("${label(g.find(photo).querySelector('h2,h3,h4') || g.find(photo))}" has one, "${label(g.find(k => !photo(k)).querySelector('h2,h3,h4') || g.find(k => !photo(k)))}" has none); give every card a photo, or none`); } });
      return { covered, sets: [...new Set(sets)] }; });
    r3.covered.slice(0, 6).forEach(x => faults.push(`${name}: covered: ${x}`));
    // 28 Nov, 3 blind judges: "on phone a sticky bar overlaps the form", "a second call button stacks under
    // the sticky bar". A bottom bar shows only once the hero's main button has scrolled away, and hides while a form is on screen.
    if (name === 'phone') { const barNow = () => p.evaluate(() => { const el = [...document.querySelectorAll('body *')].find(e => { const s = getComputedStyle(e); if (!/fixed|sticky/.test(s.position) || s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.1) return false; const rc = e.getBoundingClientRect(); return rc.width > innerWidth * 0.5 && rc.height > 20 && rc.top > innerHeight * 0.6 && rc.top < innerHeight - 10 && e.querySelector('a,button'); });
        return el ? (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 50) : null; });
      await p.evaluate(() => { document.documentElement.style.setProperty('scroll-behavior', 'auto', 'important'); window.scrollTo(0, 0); }); await p.waitForTimeout(400);
      let bar = await barNow(); if (bar !== null) faults.push(`phone: a bottom bar ("${bar}") shows on the first screen and covers what is under it; show it only after the hero's main button has scrolled away`);
      // 29 Nov: one check with the form near the top missed a bar that covers the fields while the form
      // comes into view from below (a roofing test site, kit 0.10.9). Sweep the page and test every scroll position.
      const H = await p.evaluate(() => document.body.scrollHeight);
      for (let y = 0; y < H; y += 150) { await p.evaluate(y => window.scrollTo(0, y), y); await p.waitForTimeout(60);
        const hit = await p.evaluate(() => { const bars = [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e); if (!/fixed|sticky/.test(s.position) || s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.1) return false; const rc = e.getBoundingClientRect(); return rc.width > innerWidth * 0.5 && rc.height > 20 && rc.bottom >= innerHeight - 2 && rc.top > innerHeight * 0.6; });
          if (!bars.length) return null; const top = Math.min(...bars.map(e => e.getBoundingClientRect().top));
          const f = [...document.querySelectorAll('form')].filter(fm => fm.querySelectorAll('input:not([type=hidden]),textarea,select').length >= 2 && fm.getBoundingClientRect().top < innerHeight * 0.5).flatMap(fm => [...fm.querySelectorAll('input:not([type=hidden]),select,textarea,button[type=submit],input[type=submit]')]).find(i => { const q = i.getBoundingClientRect(); return q.height > 0 && q.bottom > top && q.top < innerHeight; });
          return f ? { bar: (bars[0].innerText || '').replace(/\s+/g, ' ').trim().slice(0, 50), field: f.name || f.placeholder || f.type } : null; });
        if (hit) { faults.push(`phone: a bottom bar ("${hit.bar}") covers a form field ("${hit.field}") at scroll ${y}px; hide the bar while the buyer is at a form`); break; } }
      await p.evaluate(() => window.scrollTo(0, 0)); }
    r3.sets.slice(0, 3).forEach(x => faults.push(`${name}: cards mix photos: ${x}`));
    facts[name] = { h1: r.h1, bodyMedian: r.body };
    const add = (k, list) => list.slice(0, 8).forEach(x => faults.push(`${name}: ${k}: ${x}`));
    add('text under 14px', r.small); add('em dash', r.dash); add('button', r.buttons); add('font not loaded or fallback', r.fonts.slice(0, 3)); add('photo cut to a strip', r.strips); add('broken image', r.broken); add('repeated heading', r.dupes); add('same button twice in the first screen', r.twice); if (r.logoH !== null && r.logoH < (name === 'phone' ? 22 : 30)) faults.push(`${name}: logo is ${r.logoH}px tall; make it at least ${name === 'phone' ? 22 : 30}px so the brand reads`);
    if (name === 'laptop') { if (r.italicHeads.length > 1) notes.push(`laptop: ${r.italicHeads.length} headings use italic accent words (the look the owner said grates): ${r.italicHeads.slice(0, 3).join(' | ')}`);
      if (r.fragments.length >= 2) notes.push(`laptop: ${r.fragments.length} headings are paired or tripled fragments (AI copy rhythm): ${r.fragments.slice(0, 4).join(' | ')}`);
      if (r.deck.length) notes.push(`laptop: deck words: ${r.deck.join(', ')}`);
      if (r.actionNames.length > 4) notes.push(`laptop: ${r.actionNames.length} different names for the page's actions (use the brand card's one name each): ${r.actionNames.slice(0, 8).join(' | ')}`);
      if (r.lookalikes.length) faults.push(`laptop: looks pressable (pointer) but is not a link, button or control: ${r.lookalikes.join(' | ')}`);
      if (r.eyebrows.length > 1) notes.push(`laptop: ${r.eyebrows.length} small letter-spaced uppercase labels (eyebrows, a banned AI tell): ${r.eyebrows.slice(0, 5).join(' | ')}`);
      if (r.mailForm) faults.push('laptop: a form opens the mail app on submit; it must send, hand off to their real form, or be a plain email link');
      if (r.formNotConnected) notes.push('laptop: the form says "This form is not connected yet". Before it goes live, connect it to their form tool, Formspree, Netlify Forms or their CRM (5-go-live.md)');
      if (r.fakeSend) faults.push('laptop: a form handler stops the submit and sends nothing; it must post somewhere real, hand off, or not pretend to send'); }
    if (r.mono.length) faults.push(`${name}: monospace type on the page (the owner's standing rule: none): ${r.mono.join(', ')}`);
    if (name === 'laptop' && r.caseHeads.length) faults.push(`laptop: headings forced into lowercase, or long uppercase sentences (set headlines in sentence case): ${r.caseHeads.slice(0, 4).join(' | ')}`);
    if (area === null && name === 'laptop' && fs.existsSync(path.join(SITE, 'facts.md'))) notes.push('laptop: facts.md has no "Area:" line, so the guard cannot check that the first screen says where they work (KIT/steps/1-audit.md, facts.md)');
    if (places.length || finder !== null) {
      const said = places.some(pl => new RegExp(`(?<![\\w])${pl.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\w])`, pl.length >= 4 ? 'i' : '').test(r.firstText));
      const findLink = r.firstLinks.some(l => (finder && l.href.replace(/\/+$/, '') === finder.replace(/\/+$/, '')) || /\b(?:find|locat|near you|nearest|your local|zip|post ?code)/i.test(l.t));
      if (!said && !r.zipBox && !(finder !== null && findLink)) faults.push(finder !== null
        ? `${name}: the first screen has no link to their location finder (facts.md: "Area: ${area}"). A buyer must find their local office in one tap: add a link such as "Find your local office" to ${finder || 'their finder page'}`
        : `${name}: the first screen does not say where they work (facts.md: "Area: ${area.slice(0, 80)}"). Put the place a buyer searched for (${places.slice(0, 3).join(', ')}) in the headline, the line under it or beside the main button`);
    }
    if (name === 'phone' && !r.ctaFirst) faults.push('phone: no filled main button on the first screen (390x844); the buyer must see how to act without scrolling');
    if (name === 'laptop') notes.push(`laptop: copy shape: headings ${r.headWords} words on average (aim for 6 to 10, with an outcome, a fact or the buyer's problem in each), sentences ${r.sentWords} (Flock 13), paragraphs ${r.paraWords} (Flock 11), first screen ${r.firstWords} words (Flock 66; keep it under about 80)`);
    if (name === 'laptop') {
      // Review 13, 19 Nov: a paying customer's live page took sign-ups through
      // a form; the new page had none, and six buttons still pointed at the
      // old page's #assinar, so they go nowhere once this page replaces it.
      let sf = {}; try { sf = JSON.parse(fs.readFileSync(path.join(dir, 'inputs', 'site-facts.json'), 'utf8')); } catch (e) {}
      const live = Array.isArray(sf.live_forms) ? sf.live_forms : Array.isArray(sf.forms) ? sf.forms.filter(f => (f.fields || []).length >= 2) : [];
      if (live.length && !r.leadForms) { const f = live[0]; const flds = f.asks || f.fields || []; const btn = f.submit || f.button || ''; faults.push(`laptop: their live page takes enquiries through a form (it asks: ${flds.slice(0, 6).join(', ')}${btn ? `; button "${btn}"` : ''}). This page has no form: keep one that asks the same, where a buyer decides`); }
      // 24 Nov (agency builds): the new page must keep what their live page
      // already does well (live-parts.json, from live-craft.cjs). GenConnect
      // lost its first-screen form, its FAQ and its "100+" reviews; LawWorks
      // lost "33 Google reviews". Each check is skipped when the file is missing.
      let lp = null; try { lp = JSON.parse(fs.readFileSync(path.join(SITE, 'live-parts.json'), 'utf8')); } catch (e) {}
      if (lp && !lp.blocked) {
        let plan = ''; try { plan = fs.readFileSync(path.join(SITE, 'plan.md'), 'utf8'); } catch (e) {}
        if (lp.form_on_first_laptop_screen && (r.formTop == null || r.formTop > 900) && !/form moved:/i.test(plan)) faults.push(`laptop: their live page has its enquiry form on the first screen; this page's form is ${r.formTop == null ? 'missing' : `at ${r.formTop} px`}. Put the form on the first screen, beside the headline, or, if their live first-screen fields are not an enquiry form, write "Form moved: <the reason>" in plan.md`);
        if ((lp.faq_count || 0) >= 3 && !r.faqCount && !/faq left out:/i.test(plan)) faults.push(`laptop: their live page answers ${lp.faq_count} questions (${(lp.faq || []).slice(0, 3).join(' | ')}); this page has no question-and-answer section. Keep one near the form, or write "FAQ left out: <the reason>" in plan.md`);
        const nums = new Set(); const grab = t => { for (const m of String(t || '').matchAll(/(?<![\d\-.)(])(\d[\d,]*)\+?\s+(?:[a-z-]+\s+){0,3}reviews?/gi)) nums.add(m[1].replace(/,/g, '')); };
        (lp.review_figures || []).forEach(grab); grab((lp.review_widget_text || '').slice(0, 300));
        if (!nums.size) (lp.review_markup || []).forEach(grab);
        const shown = [...nums].some(n => new RegExp(`\\b${n.replace(/\B(?=(\d{3})+$)/g, ',?')}\\+?\\s+(?:[a-z-]+\\s+){0,3}reviews?`, 'i').test(r.bodyText) || new RegExp(`\\b${n}(?!\\d)[^.]{0,40}reviews?`, 'i').test(r.bodyText));
        if (nums.size && !shown && !/reviews left out:/i.test(plan)) faults.push(`laptop: their live page shows ${[...nums].map(n => n + ' reviews').join(' and ')}; this page shows none of those figures. Show the count and its source beside the main button, or, if a rule in their trade stops it, write "Reviews left out: <the reason>" in plan.md`);
        if ((lp.logo_rows || []).length) notes.push(`laptop: their live page has a row of small images (${lp.logo_rows[0].alts.slice(0, 5).join(', ')}). If they are client logos, awards or badges, show them as images, not as a line of text. If they are suppliers or brands they install or sell, leave them out: a buyer reads them as clients`);
      }
      r.linesOverHeads.forEach(x => faults.push(`laptop: ${x}; move it off the text or remove it`));
      // 24 Nov (Subaru rebuild): judged against their live page, the build
      // wrote that comparison onto the page: "Our old payment tool showed $0 a
      // month", "So our search says No vehicles matched", "This list does the
      // job of our search filters". A buyer reads about cars, never the site.
      const meta = new Set(); META_LINES.forEach(re => (r.bodyText.match(new RegExp(re.source, 'gi')) || []).forEach(x => meta.add(x.trim().slice(0, 90)))); meta.forEach(x => faults.push(`laptop: a line talks about their website or this page instead of the offer ("${x}"). Rewrite it for the buyer, or remove it`));
      // A seam is a 1 or 2 px column of a different colour that runs through a
      // heading: GenConnect's hero photo began 1 px left of its dark overlay,
      // so a bright line ran down through the headline. No element is thin
      // there, so this reads the pixels of each heading's band.
      try {
        const bands = await p.evaluate(() => [...document.querySelectorAll('h1,h2')].filter(h => h.getBoundingClientRect().height > 20).slice(0, 10).map(h => { const rc = h.getBoundingClientRect(); return { t: h.textContent.replace(/\s+/g, ' ').trim().slice(0, 50), x: Math.max(0, Math.round(rc.left - 40)), y: Math.max(0, Math.round(rc.top + scrollY) - 24), w: Math.round(Math.min(rc.width + 80, 1440 - Math.max(0, rc.left - 40))), h: Math.round(rc.height) + Math.min(24, Math.round(rc.top + scrollY)) + 24, m: Math.min(24, Math.round(rc.top + scrollY)) }; }));
        for (const bd of bands) {
          const png = await p.screenshot({ clip: { x: bd.x, y: bd.y, width: bd.w, height: bd.h }, fullPage: true });
          const xs = await p.evaluate(async ([b64, M]) => { const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; const W = c.width, H = c.height; const L = (x, y) => { const i = (y * W + x) * 4; return 0.3 * d[i] + 0.59 * d[i + 1] + 0.11 * d[i + 2]; }; const hits = [];
            // A seam runs on above and below the heading (24 px each way), where
            // no letter reaches: a letter's 1 px stroke (l, I, t) never does.
            const hit = (x, w, y) => { const a = L(x - 1, y), m = (L(x, y) + L(x + w - 1, y)) / 2, z = L(x + w, y); return (m - a > 14 && m - z > 14) || (a - m > 14 && z - m > 14); };
            for (let x = 1; x < W - 3; x++) for (const w of [1, 2]) { let top = 0, mid = 0, bot = 0; for (let y = 0; y < H; y++) { if (!hit(x, w, y)) continue; if (y < M) top++; else if (y >= H - 24) bot++; else mid++; } if ((M < 8 || top >= M * 0.9) && bot >= 24 * 0.9 && mid >= (H - M - 24) * 0.5) { hits.push(x); break; } }
            return hits; }, [png.toString('base64'), bd.m]);
          if (xs.length && xs.length <= 3) faults.push(`laptop: a 1 to 2 px seam runs down through "${bd.t}" at x ${bd.x + xs[0]} px (often a photo or panel edge that does not meet its overlay); line the edges up or move the edge off the text`);
        }
      } catch (e) { notes.push('laptop: the seam check did not run (' + String((e && e.message) || e).slice(0, 80) + ')'); }

      const key = u => { try { const x = new URL(u); return (x.origin + x.pathname.replace(/\/+$/, '')).toLowerCase(); } catch (e) { return null; } };
      const dec = x => { try { return decodeURIComponent(x); } catch (e) { return x; } };
      const own = sf.url ? key(sf.url) : null; const ids = new Set(r.ids); const dead = {};
      for (const { href, t } of r.hrefs) {
        let id = null;
        if (/^#[^#]+$/.test(href) && !/^#top$/i.test(href)) id = dec(href.slice(1));
        else if (own && /^https?:/i.test(href) && href.includes('#')) { const [base, h] = href.split('#'); if (h && key(base) === own) id = dec(h); }
        if (id && !ids.has(id)) (dead[id] ??= []).push(t || href.slice(0, 40));
      }
      for (const [id, labels] of Object.entries(dead).slice(0, 4)) faults.push(`laptop: ${labels.length} link${labels.length > 1 ? 's go' : ' goes'} to #${id}, which is on no part of this page (once this page replaces theirs, ${labels.length > 1 ? 'they go' : 'it goes'} nowhere): ${[...new Set(labels)].slice(0, 3).join(' | ')}. Build that part here with id="${id}", or point ${labels.length > 1 ? 'them' : 'it'} at a part of this page`);

      // Does the page work? (28 Nov, the test plan, item 3.)
      let planText = ''; try { planText = fs.readFileSync(path.join(SITE, 'plan.md'), 'utf8'); } catch (e) {}
      // (1) Repeated lines. Run 15 had "your visit, diagnosis and written estimate are free" all over the page.
      // A sentence 3 times, or the same 6 words in 4 blocks, reads as filler. A review figure may show 3 times (near each button).
      const norm = t => t.toLowerCase().replace(/(\d)[.,](?=\d)/g, '$1').replace(/[‘’]/g, "'").replace(/[^a-z0-9$%' ]+/g, ' ').replace(/\s+/g, ' ').trim();
      const sentences = t => t.split(/(?<=[.!?])(?<!\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|No|vs|Inc|Co|Ltd|Ave|Rd|Mt|Ft)\.)\s+/); // "Mr. Rooter" is one sentence
      const sentN = {}; const sixN = {};
      for (const blk of r.prose) {
        for (const s of sentences(blk)) { const n = norm(s); if (n.split(' ').length >= 5) sentN[n] = (sentN[n] || 0) + 1; }
        const w = norm(blk).split(' '); const once = new Set(); for (let i = 0; i + 6 <= w.length; i++) once.add(w.slice(i, i + 6).join(' '));
        once.forEach(k => { sixN[k] = (sixN[k] || 0) + 1; });
      }
      const threes = s => { const w = s.split(' '); const o = new Set(); for (let i = 0; i + 3 <= w.length; i++) o.add(w.slice(i, i + 3).join(' ')); return o; };
      const overlaps = (a, b) => { const A = threes(a); return [...threes(b)].some(x => A.has(x)); };
      const repeats = [];
      const hours = k => /\b\d{1,2}( \d\d)? ?(am|pm)\b/.test(k); // opening hours on each location card are data (Hiatus, 8 spas)
      for (const [k, n] of [...Object.entries(sentN).filter(([k, n]) => !hours(k) && n >= (/review|rating|stars?\b|★/.test(k) ? 4 : 3)), ...Object.entries(sixN).filter(([k, n]) => !hours(k) && n >= 4)].sort((a, b) => b[1] - a[1])) {
        if (repeats.some(([s]) => overlaps(s, k))) continue; repeats.push([k, n]); if (repeats.length >= 3) break; }
      const original = k => { for (const t of r.prose) for (const s of sentences(t)) if (norm(s).includes(k)) return s.slice(0, 100); return k; };
      (r.woven || []).slice(0, 3).forEach(t => faults.push(`laptop: one sentence joins pieces of reviews with words of your own: "${t}". It reads machine-made. Quote one whole sentence from one review, with the name, or say it in your own words without quote marks`));
      r.cutQuotes.slice(0, 3).forEach(t => faults.push(`laptop: a review quote is cut in the middle with "...": "${t}". A buyer reads a cut as stitched words. Quote whole sentences that sit together in the review, or a shorter quote`));
      repeats.forEach(([k, n]) => faults.push(`laptop: the same words are on the page ${n} times: "${original(k)}". Say it once, where the buyer decides, and give the other places a new fact`));
      // (2) Phone numbers. Every call link dials their number and shows that number. The live page's numbers
      // are in site-facts.json. A number the owner gave goes in plan.md as "Phone: <number>".
      const dig = x => String(x || '').replace(/\D/g, '');
      const same = (a, b) => { const n = Math.min(a.length, b.length, 10); return n >= 7 && a.slice(-n) === b.slice(-n); };
      const known = [...new Set([...(sf.phones || []), ...(sf.phone_numbers || []).map(x => x.digits), ...(planText.match(/^\W*phone:.*$/gim) || [])].map(dig).filter(x => x.length >= 7))];
      const telLinks = r.hrefs.filter(h => /^tel:/i.test(h.href)); const badTel = new Set();
      for (const { href, t } of telLinks) { const d = dig(href); const td = dig(t);
        if (known.length && !known.some(k => same(k, d))) badTel.add(`a call link dials ${href}${t ? ` ("${t}")` : ''}, which is not a number on their live page (${known.join(', ')})`);
        else if (td.length >= 7 && !same(td, d)) badTel.add(`a call link shows "${t}" but dials ${href}`); }
      if (known.length) for (const m of r.bodyText.matchAll(/(?<![\d$])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)/g)) { if (!known.some(k => same(k, dig(m[0])))) badTel.add(`the page shows the number ${m[0].trim()}, which is not on their live page (${known.join(', ')})`); }
      [...badTel].slice(0, 4).forEach(x => faults.push(`laptop: ${x}. Use their number, or write the number the owner gave you in plan.md as "Phone: <number>"`));
      if (!known.length && telLinks.length) notes.push(`laptop: the page has call links (${[...new Set(telLinks.map(h => h.href))].slice(0, 2).join(', ')}) but their live page shows no phone number. Check the number with the owner before it goes live`);
      // 1 Dec blind test, 4 checks.
      // (a) A form. A page for a business that takes enquiries needs a form (or a booking tool inside the page),
      // not only a phone number and a button to another page. Only a page that sells online may leave it out.
      if (!r.leadForms && !r.bookEmbed && !/^\W*no form:\s*(?:online shop|shop|checkout|e-?commerce|buy online)/im.test(planText)) faults.push('laptop: the page has no form. A buyer who will not call must be able to ask for a visit or a quote here, without leaving the page: add a short form (name, phone, what they need, and their zip or city when they serve several places) beside the strongest proof, near the top and again where a buyer decides. "Book online" may stay as a second way in. Only a page that sells online may leave the form out (plan.md: "No form: online shop")');
      // (b) Their spelling. A US business writes "license", not "licence" (1 Dec, the HVAC site).
      const siteText = (() => { const rd = f => { try { return fs.readFileSync(path.join(SITE, f), 'utf8'); } catch (e) { return ''; } };
        let t = rd('inputs/site-page-text.md') + '\n' + rd('inputs/site-page-text-phone.md') + '\n' + rd('live-parts.json') + '\n' + rd('inputs/text-nodes.json') + '\n' + rd('inputs/live.html').replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ');
        try { for (const f of fs.readdirSync(path.join(SITE, 'inputs', 'pages'))) t += '\n' + rd(path.join('inputs', 'pages', f)); } catch (e) {}
        return t.replace(/&nbsp;|\s+/g, ' '); })();
      const usSite = /^en-us\b/i.test(sf.lang || '') || known.some(k => k.length === 10 || (k.length === 11 && k[0] === '1')) || /\b(?:AZ|NV|TX|CA|FL|NC|SC|GA|VA|NY|OH|PA|IL|CO|WA|OR|TN|AL|MD|NJ|MA|MI|MN|MO|IN|WI|KY|LA|OK|UT|IA|KS|AR|MS|NM|NE|ID|WV|NH|ME|RI|DE|MT|SD|ND|AK|HI|VT|CT|DC)\s+\d{5}\b/.test(siteText);
      if (usSite) { const UK = { licence: 'license', licences: 'licenses', colour: 'color', colours: 'colors', favourite: 'favorite', centre: 'center', centres: 'centers', honour: 'honor', neighbour: 'neighbor', neighbours: 'neighbors', neighbourhood: 'neighborhood', labour: 'labor', organise: 'organize', organised: 'organized', metre: 'meter', metres: 'meters', programme: 'program', cheque: 'check', enquiry: 'inquiry', enquiries: 'inquiries', enquire: 'inquire', catalogue: 'catalog', mould: 'mold', aluminium: 'aluminum', storey: 'story', tyre: 'tire', tyres: 'tires', grey: 'gray', practise: 'practice', specialised: 'specialized', prioritise: 'prioritize', apologise: 'apologize', realise: 'realize', recognised: 'recognized', minimise: 'minimize', analyse: 'analyze', fibre: 'fiber', behaviour: 'behavior' };
        const hitsUK = [...new Set((r.bodyText.match(new RegExp(`\\b(?:${Object.keys(UK).join('|')})\\b`, 'gi')) || []).map(x => x.toLowerCase()))].filter(w => !new RegExp(`\\b${w}\\b`, 'i').test(siteText));
        if (hitsUK.length) faults.push(`laptop: British spelling on a US business's page: ${hitsUK.map(w => `"${w}" (write "${UK[w]}")`).join(', ')}. Use their spelling: US English`); }
      // (c) Every rating comes from their own site. 1 Dec (a roofing test site): "4.8 from 748 reviews on GAF", 4 times,
      // and their site shows no rating at all. A rating found only off their site goes to the owner, not the page.
      { const rate = /(?:\b([1-5][.,]\d)\b(?=[^.\n]{0,40}(?:★|stars?\b|rating|rated|reviews?\b|google|yelp|bbb|facebook|out of 5))|(?:★+|stars?|rating|rated)\D{0,20}\b([1-5][.,]\d)\b)/gi;
        const found = new Map(); for (const m of r.bodyText.matchAll(rate)) { const v = (m[1] || m[2]).replace(',', '.'); if (!found.has(v)) found.set(v, r.bodyText.slice(Math.max(0, m.index - 30), m.index + 60).replace(/\s+/g, ' ').trim()); }
        for (const [v, ctx] of found) { const onSite = new RegExp(`(?<![\\d.])${v.replace('.', '[.,]')}(?![\\d])`).test(siteText); if (!onSite) faults.push(`laptop: the page shows the rating ${v} ("${ctx}"), and their own site never shows it. Every rating on the page must be one their site shows. Take it off the page; facts.md "## Outside proof" keeps it for the owner, who can add it to their site first`); } }
      // (d) One idea of its own below the hero, made from a fact only this business has (build-lean.md rule 14).
      if (!VA) { const oi = r.ownIdea || []; const fold = 900;
        const factsText = (() => { try { return fs.readFileSync(path.join(SITE, 'facts.md'), 'utf8'); } catch (e) { return ''; } })().replace(/\s+/g, ' ');
        const nrm = t => t.toLowerCase().replace(/[‘’]/g, "'").replace(/[^a-z0-9$%' ]+/g, ' ').replace(/\s+/g, ' ').trim();
        if (!oi.length) faults.push('laptop: no section carries an idea of its own. Below the hero, the page runs the usual stack (review cards, steps, offer cards, FAQ) that every competitor has. Turn one section into an idea only this business could show, built from one fact in facts.md (the way a "$0 work order" card turned a free visit into something a buyer remembers), and mark it with data-own-idea="<that fact, word for word>"');
        else if (oi.length > 1) faults.push(`laptop: ${oi.length} sections carry data-own-idea; mark the one strongest idea only`);
        else { const o = oi[0]; const fw = nrm(o.fact).split(' ').filter(Boolean); const src = nrm(factsText + ' ' + siteText); const txt = nrm(o.text);
          const grams = n => { const g = []; for (let i = 0; i + n <= fw.length; i++) g.push(fw.slice(i, i + n).join(' ')); return g; };
          const nums = (o.fact.match(/\$?\d[\d,.]*%?/g) || []);
          const inFacts = fw.length >= 4 ? grams(4).some(g => src.includes(g)) : nums.some(n => src.includes(nrm(n)));
          const onPage = nums.some(n => txt.includes(nrm(n))) || grams(3).some(g => txt.includes(g));
          if (o.top < fold) faults.push(`laptop: the own idea ("${o.label}") sits in the first screen. The hero has its own job: the idea goes below it, where the template stack would be`);
          if (!inFacts) faults.push(`laptop: data-own-idea="${o.fact.slice(0, 80)}" is not a fact from facts.md or their site. Name the fact the idea is built on, word for word`);
          else if (!onPage) faults.push(`laptop: the own idea ("${o.label}") does not show its fact ("${o.fact.slice(0, 60)}") on the page. The buyer must see the fact itself`);
          if (o.h < 240) faults.push(`laptop: the own idea ("${o.label}") is ${o.h}px tall: a small card is not an idea a buyer remembers. Give it a section of its own`);
          if (o.cards >= 3) faults.push(`laptop: the own idea ("${o.label}") is a set of ${o.cards} like cards, the template it must replace. Make it one thing: a document, a map, a timeline, a receipt, a photo with the fact on it`); } }
      // (3) Web links. A link to a site their live page never links to may be made up: a note. A link that
      // answers 404, or a host that does not exist, is a fault. Each address is fetched once a day
      // (.links-checked.json). No network, or any other answer, passes.
      const host = u => { try { return new URL(u).hostname.replace(/^www\./, '').toLowerCase(); } catch (e) { return ''; } };
      const liveLinks = [...(sf.buttons || []), ...((sf.phone && sf.phone.actions && sf.phone.actions.buttons) || [])].map(x => x.href || '').filter(h => /^https?:/i.test(h));
      const liveHosts = new Set(liveLinks.map(host)); const ownHost = host(sf.final_url || sf.url || '');
      const web = [...new Set(r.hrefs.map(h => h.href.split('#')[0]).filter(h => /^https?:\/\//i.test(h)))];
      const newHosts = [...new Set(web.map(host).filter(h => h && h !== ownHost && !liveHosts.has(h) && !/(^|\.)(google|goo\.gl|facebook|instagram|youtube|linkedin|yelp|bbb|twitter|x|tiktok|nextdoor|angi|homeadvisor|trustpilot)\.[a-z.]*$/.test(h)))];
      if (sf.url && newHosts.length) notes.push(`laptop: links go to ${newHosts.slice(0, 4).join(', ')}, which their live page does not link to. Check each one is their real booking or form page before it goes live`);
      if (typeof fetch === 'function' && web.length) {
        const cacheF = path.join(SITE, '.links-checked.json'); let cache = {}; try { cache = JSON.parse(fs.readFileSync(cacheF, 'utf8')); } catch (e) {}
        const day = 864e5; const todo = web.filter(u => !(cache[u] && Date.now() - cache[u].at < day)).slice(0, 15);
        let online = Object.values(cache).some(v => typeof v.status === 'number'); const noHost = [];
        await Promise.all(todo.map(async u => { const ac = new AbortController(); const tm = setTimeout(() => ac.abort(), 6000);
          try { const res = await fetch(u, { redirect: 'follow', signal: ac.signal, headers: { 'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36' } }); cache[u] = { at: Date.now(), status: res.status }; online = true; }
          catch (e) { if (((e && e.cause && e.cause.code) || '') === 'ENOTFOUND') noHost.push(u); }
          finally { clearTimeout(tm); } }));
        // "No such host" counts only when another address answered: with no network every host fails that way.
        if (online) noHost.forEach(u => { cache[u] = { at: Date.now(), status: 'no such host' }; });
        try { fs.writeFileSync(cacheF, JSON.stringify(cache)); } catch (e) {}
        const deadWeb = web.filter(u => cache[u] && (cache[u].status === 404 || cache[u].status === 410 || cache[u].status === 'no such host'));
        deadWeb.slice(0, 4).forEach(u => { const t = (r.hrefs.find(h => h.href.split('#')[0] === u) || {}).t; faults.push(`laptop: the link${t ? ` "${t}"` : ''} goes to ${u}, which answers ${cache[u].status === 'no such host' ? '"no such site"' : cache[u].status}. Point it at a real page from their live site`); });
      }
      // (4) Page weight: page.html and every file from this folder the browser loaded. Run 15 was 0.9 MB.
      let weight = fs.statSync(src).size; const files = [];
      for (const u of loaded) { let f = ''; try { f = decodeURIComponent(new URL(u).pathname); } catch (e) { continue; } if (path.resolve(f) === path.resolve(tmp) || !fs.existsSync(f) || !fs.statSync(f).isFile()) continue; const s = fs.statSync(f).size; weight += s; files.push([s, path.relative(dir, f)]); }
      const mb = x => (x / 1048576).toFixed(1); files.sort((a, b) => b[0] - a[0]); facts.weight_mb = +mb(weight);
      if (weight > 4 * 1048576) faults.push(`laptop: the page and its files weigh ${mb(weight)} MB, and over 4 MB loads slowly on a phone signal. The biggest: ${files.slice(0, 3).map(([s, f]) => `${f} (${mb(s)} MB)`).join(', ')}. Save each photo at the width it shows (1600 px or less) as .webp`);
    }
    if (r.overflow > 2) faults.push(`${name}: page is ${r.overflow}px wider than the screen`);
    (r.stray || []).slice(0, 3).forEach(x => faults.push(`${name}: a separator (· • | /) starts or ends a line when the text wraps: ${x}. Put each item in its own element with a gap (display: flex; flex-wrap: wrap; gap), or keep each item and its separator together (white-space: nowrap)`));
    if (name === 'laptop' && r.body && r.body < 17) faults.push(`laptop: body text median is ${r.body}px (17px or more)`);
    if (name === 'laptop' && fs.existsSync(near('brand.md'))) {
      await p.addStyleTag({ content: 'img,video,picture,svg image{visibility:hidden!important} *{background-image:none!important}' });
      const shot = path.join(dir, '.colour.png'); await p.screenshot({ path: shot, fullPage: true });
      const r2 = require('child_process').spawnSync('python3', [path.join(__dirname, 'colourshare.py'), shot, near('brand.md')], { encoding: 'utf8' });
      let line = (r2.stdout || '').trim();
      if (!line) {
        // Pure-Playwright fallback when python3 or Pillow is absent on a buyer's computer.
        try {
          const hexes = [...new Set((fs.readFileSync(near('brand.md'), 'utf8').match(/#[0-9a-fA-F]{6}\b/g) || []))].slice(0, 6);
          const b64 = fs.readFileSync(shot).toString('base64');
          line = await p.evaluate(async ([img64, hx]) => {
            const hls = (r, g, b) => { r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2; if (mx === mn) return [0, l, 0]; const d = mx - mn, s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn); const h = mx === r ? ((g - b) / d + (g < b ? 6 : 0)) : mx === g ? ((b - r) / d + 2) : ((r - g) / d + 4); return [h * 60, l, s]; };
            const bh = hx.map(h => hls(parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16))).filter(([, , s]) => s > 0.2).map(([h, l]) => [h, l]);
            if (!bh.length) return 'COLOUR: no brand hexes found in brand.md';
            const im = new Image(); im.src = 'data:image/png;base64,' + img64; await im.decode();
            const scale = Math.min(1, 360 / im.width, 4000 / im.height);
            const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(im.width * scale)); c.height = Math.max(1, Math.round(im.height * scale));
            const g = c.getContext('2d'); g.drawImage(im, 0, 0, c.width, c.height);
            const d = g.getImageData(0, 0, c.width, c.height).data; let on = 0, off = 0; const offc = {};
            for (let i = 0; i < d.length; i += 4) { const [h, l, s] = hls(d[i], d[i + 1], d[i + 2]); if (s < 0.18 || l < 0.06 || l > 0.96) continue; const ok = bh.some(([x, bl]) => Math.min(Math.abs(h - x), 360 - Math.abs(h - x)) <= 20 && (Math.abs(l - bl) <= 0.3 || l > 0.85)); if (ok) on++; else { off++; const k = Math.floor(h / 30) * 30; offc[k] = (offc[k] || 0) + 1; } }
            const t = on + off; const share = t ? Math.round(100 * on / t) : 100;
            const top = Object.entries(offc).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([k]) => `${k}deg`);
            return `COLOUR: ${share}% of the coloured area (photos hidden) is in their brand hues ${hx.join(', ')}; off-brand hues near ${top.join(', ') || 'none'}`;
          }, [b64, hexes]);
        } catch (e) {}
      }
      if (line) console.log(line);
      fs.unlinkSync(shot); }
    await p.close(); }
  // 1 Dec: the page with their own tags on it, as it will run live: a chat bubble or pop-up from their tag
  // manager must not cover the headline, the form or the call button (widgets.cjs).
  try { const W = require(path.join(__dirname, 'widgets.cjs'));
    for (const [name, vp] of [['phone', { width: 390, height: 844 }], ['laptop', { width: 1440, height: 900 }]]) {
      const res = await W.check(b, { html, file: tmp, SITE, name, viewport: vp }); res.faults.forEach(f => faults.push(f)); res.notes.forEach(n => notes.push(n)); if (!res.ran) break; }
  } catch (e) { notes.push('the check with their tags did not run (' + String((e && e.message) || e).slice(0, 80) + ')'); }
  // 4 Dec: contrast, keyboard focus, sticky broken by overflow-x, text hidden until a script runs,
  // button labels that wrap on a phone, and motion with no reduced-motion rule (a11y.cjs). Hallmark's
  // linter found these on 7 of 7 recent builds; this guard named none of them.
  try { const A = require(path.join(__dirname, 'a11y.cjs'));
    for (const [name, vp] of [['laptop', { width: 1440, height: 900 }], ['phone', { width: 390, height: 844 }]]) {
      const res = await A.check(b, { file: tmp, name, viewport: vp }); res.faults.forEach(f => faults.push(f)); res.notes.forEach(n => notes.push(n)); }
  } catch (e) { notes.push('the access check did not run (' + String((e && e.message) || e).slice(0, 80) + ')'); }
  await b.close(); fs.unlinkSync(tmp);
  // Review 14, K5 (21 Nov): the marks of an AI-made page, by the old
  // builder's own scan (slop.cjs, built from the worker's slop.ts), on the
  // page as written. Build f5fc9fe0 shipped with 13 of them and this guard
  // named none. A mark their live page has too (.live-marks.json, from
  // live-craft.cjs), a font their brand names, or one the style the owner
  // picked shows (references/style.md) is their look, so it is named and
  // stays. No model call.
  const ai = (() => {
    try {
      const slop = require(path.join(__dirname, 'slop.cjs'));
      const read = f => { try { return fs.readFileSync(path.join(SITE, f), 'utf8'); } catch (e) { return ''; } };
      let live = []; try { live = JSON.parse(read('.live-marks.json') || '[]'); } catch (e) {}
      if (VA && read('inputs/live.html')) try { live = live.concat(slopNames(read('inputs/live.html'))); } catch (e) {}
      const brandText = read('brand.md') + '\n' + read('inputs/brand-pack.json');
      let rawHtml = fs.readFileSync(src, 'utf8');
      // Strip unused @font-face blocks (e.g. a site's own Mono font in pasted inputs/fonts.css that no element uses)
      // so slopMarks never false-positives on a declared-but-unrendered font face.
      const styleOutsideFaces = rawHtml.replace(/@font-face\s*\{[^}]*\}/gi, '');
      rawHtml = rawHtml.replace(/@font-face\s*\{[^}]*\}/gi, (blk) => {
        const fm = (blk.match(/font-family\s*:\s*["']?([^;"'}]+)/i) || [])[1];
        if (!fm) return blk;
        const escFm = fm.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        return new RegExp(`font-family\\s*:[^;{}]*\\b${escFm}\\b`, 'i').test(styleOutsideFaces) ? blk : '';
      });
      const marks = slop.slopMarks(rawHtml, slop.brandHexes(brandText, read('kit.css')));
      // Resolve the chosen style's works/notes from directions/choice.md + library/index.json
      // (falling back to references/style.md) so style-sanctioned choices are never false-flagged.
      let styleNotes = read('references/style.md');
      if (!styleNotes) {
        const choice = read('directions/choice.md');
        const dom = ((choice.split('\n')[0] || '').match(/style\s*\d+\s*,\s*([^\s,]+)/i) || [])[1];
        if (dom) {
          const cleanDom = dom.replace(/\.+$/, '').replace(/^www\./, '').toLowerCase();
          const os = require('os');
          const libFiles = [
            path.join(process.env.PPCIO_HOME || path.join(os.homedir(), '.ppcio'), 'library', 'index.json'),
            path.join(__dirname, '..', 'library', 'index.json'),
          ];
          for (const lf of libFiles) {
            try {
              const idx = JSON.parse(fs.readFileSync(lf, 'utf8'));
              const hit = (Array.isArray(idx) ? idx : idx.pages || []).find(p => String(p.domain || p.url || '').toLowerCase().includes(cleanDom));
              if (hit) {
                const works = Array.isArray(hit.works) ? hit.works.join('\n') : String(hit.works || hit.notes || '');
                if (works) { styleNotes = works; break; }
              }
            } catch (e) {}
          }
        }
      }
      return slop.marksToReport(marks, Array.isArray(live) ? live : [], slop.styleWorksOf(styleNotes), brandText);
    } catch (e) { return { error: String((e && e.message) || e).slice(0, 120) }; }
  })();
  // Version A: split the faults into new ones (block) and ones their live page has too (stay).
  let theirs = [];
  if (process.env.PPCIO_GUARD_BASE) { console.log(JSON.stringify({ base: faults })); process.exit(0); }
  if (VA) {
    const live = path.join(SITE, 'inputs', 'live.html'); const cache = path.join(SITE, '.live-guard.json');
    let base = null;
    if (!fs.existsSync(live)) console.log('version a: there is no inputs/live.html (capture.cjs writes it), so every fault blocks');
    else {
      try { const c = JSON.parse(fs.readFileSync(cache, 'utf8')); if (c.mtime === fs.statSync(live).mtimeMs) base = c.base; } catch (e) {}
      if (!base) {
        const r = require('child_process').spawnSync(process.execPath, [__filename, path.relative(SITE, live)], { encoding: 'utf8', env: { ...process.env, SITE_DIR: SITE, PPCIO_GUARD_BASE: '1' }, timeout: 240000 });
        try { base = JSON.parse((r.stdout || '').trim().split('\n').filter(l => l.startsWith('{"base"')).pop()).base; fs.writeFileSync(cache, JSON.stringify({ mtime: fs.statSync(live).mtimeMs, base })); }
        catch (e) { console.log('version a: the check of their live page did not run, so every fault blocks'); }
      }
    }
    if (base) {
      const key = f => f.replace(/\d+(?:\.\d+)?/g, '#').replace(/\s+/g, ' ').trim().toLowerCase();
      // These block even when their live page has them: the page must work on a phone, show its photos,
      // show the main button on the first phone screen, send its form, and call their real number.
      const MUST = /wider than the screen|broken image|no filled main button|opens the mail app|sends nothing|goes to https?:|use their number|the page has no form|their tags add|British spelling|the page shows the rating/i;
      const had = new Set(base.map(key));
      theirs = faults.filter(f => had.has(key(f)) && !MUST.test(f));
      const keep = faults.filter(f => !theirs.includes(f)); faults.length = 0; faults.push(...keep);
    }
  }
  console.log(JSON.stringify({ measured: facts, faults: faults.length }, null, 0)); faults.forEach(f => console.log('- ' + f));
  if (theirs.length) { console.log(`their own page has these too, so they stay unless the audit names one (${theirs.length}):`); theirs.forEach(f => console.log('  . ' + f)); }
  if (VA && !ai.error) { let lm = []; try { lm = slopNames(fs.readFileSync(path.join(SITE, 'inputs', 'live.html'), 'utf8')); } catch (e) {}
    const own = ai.fix.filter(m => lm.includes(m.mark)); ai.fix = ai.fix.filter(m => !lm.includes(m.mark)); ai.theirs = [...new Set([...(ai.theirs || []), ...own.map(m => m.mark)])]; }
  if (ai.error) console.log(`ai marks: the scan did not run (${ai.error})`);
  else {
    if (LEAN) { ai.fix.forEach(m => console.log(`note (taste, not a rule): looks AI-made? ${m.mark}: ${m.found}. Change it only when it makes the page weaker than the examples.`)); ai.fix = []; }
    ai.fix.forEach(m => console.log(`- ai mark: ${m.mark}: ${m.found}. Fix: ${m.fix}`));
    if (ai.theirs.length) console.log(`ai marks that are their own look (their live page or their brand has them), so they stay: ${ai.theirs.join(', ')}`);
    if (ai.style.length) console.log(`ai marks the style the owner picked shows, so they stay: ${ai.style.join(', ')}`);
    console.log(ai.fix.length ? `ai marks: ${ai.fix.length} to fix. Each "- ai mark" line makes the page look AI-made: fix it in this round.` : 'ai marks: none to fix');
  }
  notes.forEach(n => console.log('note (taste, not a rule): ' + n.replace(/^laptop: /, ''))); console.log(faults.length || (ai.fix && ai.fix.length) ? 'FAIL: fix every line above, then run the guard again.' : 'CLEAN');
  process.exit(faults.length || (ai.fix && ai.fix.length) ? 1 : 0);
})();
