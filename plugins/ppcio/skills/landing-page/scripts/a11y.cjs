// a11y.cjs: six faults the guard missed on every recent build (4 Dec).
// Hallmark's sloplint rendered 7 kit builds (lean6 x5, kit11, kit12) and found
// these on most of them. The guard named none. Each check is measured in the
// browser, has a fixed threshold and does not depend on the brand.
//   1. Text below 4.5:1 contrast on a plain background (3:1 for large text).  7 of 7 builds
//   2. No visible keyboard focus on the page's links and buttons.             7 of 7
//   3. overflow-x: hidden on html or body while the page has a sticky bar.    6 of 7
//   4. Text that stays invisible until a script runs (scroll reveals).        4 of 7
//   5. A button label or phone number that breaks over 2 lines on a phone.   2 of 7
//   6. Animation with no prefers-reduced-motion rule.                         2 of 7
// Called by guard.cjs like widgets.cjs: check(browser, { file, name, viewport }).
// A live page (check.cjs) goes in as its address; a built page as its file.
const url = f => /^https?:\/\//.test(f) ? f : 'file://' + f;

async function check(b, { file, name, viewport, consent }) {
  const faults = []; const notes = [];
  const p = await b.newPage({ viewport });
  await p.goto(url(file), { waitUntil: 'load' }).catch(() => {});
  await p.waitForTimeout(600);
  // check.cjs closes a live page's cookie banner first, as a visitor would.
  if (consent) { await p.evaluate(consent).catch(() => {}); await p.waitForTimeout(600); }
  // Scroll once so scroll reveals run, then measure the settled page.
  await p.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); });
  await p.waitForTimeout(700);

  const r = await p.evaluate((name) => {
    const out = { contrast: [], sticky: '', wraps: [], motion: false, reduced: false };
    const rgb = s => { const m = (s || '').match(/[\d.]+/g); return m ? m.map(Number) : null; };
    const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    // Live pages hide menus and skip links off screen or in a 1 px box (Law Tigers, Mr. Rooter, 4 Dec): not seen, not measured.
    const vis = el => { const s = getComputedStyle(el); const rc = el.getBoundingClientRect(); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity <= 0.05 || rc.width <= 2 || rc.height <= 2) return false;
      if (rc.right <= 0 || rc.left >= document.documentElement.scrollWidth || rc.bottom + scrollY <= 0) return false;
      for (let a = el; a && a !== document.body; a = a.parentElement) { const c = getComputedStyle(a); if (+c.opacity <= 0.05 || c.visibility === 'hidden') return false; const q = a.getBoundingClientRect(); if (/hidden|clip/.test(c.overflow) && (q.width <= 2 || q.height <= 2)) return false; }
      return !el.closest('select,option,[aria-hidden=true],[hidden]'); };
    // The colour behind an element: the first solid background up the tree. A photo, gradient or
    // see-through layer on the way means the real backdrop is unknown, so the element is skipped.
    const behind = el => { for (let n = el; n; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
      // A band painted by ::before or ::after (Law Tigers' header gradient, 4 Dec): the backdrop is unknown.
      for (const ps of ['::before', '::after']) { const q = getComputedStyle(n, ps); if (q.content !== 'none' && q.position === 'absolute' && ((q.backgroundImage && q.backgroundImage !== 'none') || (rgb(q.backgroundColor) || [0, 0, 0, 0])[3] !== 0)) return null; }
      const c = rgb(s.backgroundColor); if (c && (c.length < 4 || c[3] > 0.95)) return c; if (c && c[3] > 0.05) return null; }
      return [255, 255, 255]; };
    // A header or band often paints its colour on a separate layer under the text, not on a parent
    // (Law Tigers' dark header, 4 Dec). For text on screen, read the layers under its centre.
    const layer = el => { const q = el.getBoundingClientRect(); const x = q.left + q.width / 2, y = q.top + q.height / 2;
      if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return null;
      const stack = document.elementsFromPoint(x, y); const i = stack.indexOf(el); if (i < 0) return null;
      for (const n of stack.slice(i + 1)) { if (n.contains(el)) { const c = rgb(getComputedStyle(n).backgroundColor); if (c && (c.length < 4 || c[3] > 0.95)) return c; continue; }
        if (/^(IMG|VIDEO|CANVAS|PICTURE|SVG)$/i.test(n.tagName)) return 'media'; const s = getComputedStyle(n); if (s.backgroundImage && s.backgroundImage !== 'none') return 'media';
        const c = rgb(s.backgroundColor); if (c && (c.length < 4 || c[3] > 0.95)) return c; }
      return null; };
    // 1. Contrast. Text over a photo, video or canvas is skipped: the photo is often a separate <img>
    // behind the text, not a parent's background (a roofing test site's hero, 4 Dec, a false 1.11:1).
    const media = [...document.querySelectorAll('img,video,canvas,picture,svg')].map(m => m.getBoundingClientRect()).filter(q => q.width * q.height > 15000);
    const onMedia = el => { const q = el.getBoundingClientRect(); return media.some(m => q.left < m.right && q.right > m.left && q.top < m.bottom && q.bottom > m.top); };
    const seen = new Set();
    document.querySelectorAll('body *').forEach(el => {
      if (out.contrast.length >= 8 || !vis(el)) return;
      const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').replace(/\s+/g, ' ').trim();
      if (own.length < 2) return;
      const s = getComputedStyle(el); if (s.backgroundClip === 'text' || s.webkitBackgroundClip === 'text') return;
      const fg = rgb(s.color); if (!fg || (fg.length > 3 && fg[3] < 0.95)) return;
      if (/^(IMG|SVG|PICTURE|VIDEO|CANVAS|IFRAME|OBJECT)$/i.test(el.tagName)) return; // Mr. Rooter's logo <img> held stray text (4 Dec)
      const ly = layer(el); if (ly === 'media') return; const bg = ly || behind(el); if (!bg || onMedia(el)) return;
      const size = parseFloat(s.fontSize); const bold = +s.fontWeight >= 700;
      // Star ratings and other symbols are graphics: 3:1, like an icon.
      const need = (size >= 24 || (size >= 18.66 && bold) || /^[★☆✓✔•·\s]+$/.test(own)) ? 3 : 4.5;
      const k = ratio(fg, bg);
      if (k < 1.1) return; // text the same colour as its backdrop is hidden on purpose (Law Tigers' form label, 4 Dec)
      const key = own.slice(0, 30);
      // A button keeps its brand fill: the fix is a bigger, bolder label (19px bold counts as large text, 3:1).
      const cb = el.closest('a,button'); const btn = cb && cb.getBoundingClientRect().height < 80 && getComputedStyle(cb).backgroundColor !== 'rgba(0, 0, 0, 0)'; // a card link is not a button (a roofing test site's dated cards, 4 Dec)
      if (k < need - 0.05 && !seen.has(key)) { seen.add(key); out.contrast.push(`"${own.slice(0, 40)}" ${k.toFixed(2)}:1 (needs ${need}:1${btn && need > 3 && k >= 2.95 ? '; a button: keep the brand fill and set the label 19px bold' : ''})`); }
    });
    // 3. overflow-x hidden with a sticky element
    const hid = ['html', 'body'].filter(t => getComputedStyle(document.querySelector(t)).overflowX === 'hidden');
    const stickies = [...document.querySelectorAll('body *')].filter(e => getComputedStyle(e).position === 'sticky');
    if (hid.length && stickies.length) out.sticky = `${hid.join(' and ')} has overflow-x: hidden, and ${stickies.length} element${stickies.length > 1 ? 's are' : ' is'} sticky (${stickies[0].tagName.toLowerCase()}${stickies[0].className && typeof stickies[0].className === 'string' ? '.' + stickies[0].className.trim().split(/\s+/)[0] : ''})`;
    // 5. Button labels that wrap on a phone
    if (name === 'phone') document.querySelectorAll('a[href^="tel:"], button, a.btn, a[class*="btn"], a[class*="button"], input[type=submit]').forEach(el => {
      if (out.wraps.length >= 4 || !vis(el)) return;
      const t = (el.innerText || el.value || '').replace(/\s+/g, ' ').trim(); if (!t || t.length > 32) return;
      // A choice tile in a form may wrap ("Gas line, septic or well pump", run 11, 4 Dec): only call buttons and the submit count.
      if (el.closest('form') && !el.matches('[type=submit], button:not([type])')) return;
      // Or a grid of choice tiles outside a form: 3 or more buttons side by side in one parent.
      if (!el.matches('a[href^="tel:"]') && el.parentElement && [...el.parentElement.children].filter(c => c.tagName === el.tagName).length >= 3) return;
      // A FAQ question is a button too, and a long one may wrap (Mr. Rooter, 4 Dec). Only a phone number or a filled button counts.
      if (!el.matches('a[href^="tel:"]') && /rgba\(0, 0, 0, 0\)|transparent/.test(getComputedStyle(el).backgroundColor)) return;
      // Lines of text only: an icon beside the label is not a second line (Mr. Rooter call button, 4 Dec).
      // Two words in two sizes on one line overlap vertically ("Houston Tanglewood", 4 Dec); a wrapped line does not.
      const rs = []; const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let n = tw.nextNode(); n; n = tw.nextNode()) { if (!n.textContent.trim()) continue; const range = document.createRange(); range.selectNodeContents(n);
        [...range.getClientRects()].filter(q => q.width > 2 && q.height > 2).forEach(q => rs.push(q)); }
      const lines = rs.some(a => rs.some(c => c.top >= a.bottom - 1)) ? 2 : 1;
      if (lines > 1) out.wraps.push(`"${t.slice(0, 40)}"`);
    });
    // 6. Motion with no reduced-motion rule
    out.motion = [...document.querySelectorAll('body *')].some(e => { const s = getComputedStyle(e); return s.animationName && s.animationName !== 'none' && parseFloat(s.animationDuration) > 0; })
      || /IntersectionObserver|\.animate\(|gsap|requestAnimationFrame/.test([...document.scripts].map(s => s.textContent).join('\n'));
    const rules = []; for (const sh of document.styleSheets) { try { for (const ru of sh.cssRules) rules.push(ru.cssText || ''); } catch (e) {} }
    out.reduced = rules.some(t => /prefers-reduced-motion/.test(t)) || [...document.scripts].some(s => /prefers-reduced-motion/.test(s.textContent));
    return out;
  }, name);

  if (r.contrast.length) faults.push(`${name}: text below the contrast floor: ${r.contrast.slice(0, 5).join('; ')}. Darken the text or the background until it passes`);
  if (r.sticky && name === 'laptop') faults.push(`laptop: ${r.sticky}. That stops sticky working. Use overflow-x: clip, or remove it`);
  if (r.wraps.length) faults.push(`phone: a button label or phone number breaks over 2 lines: ${r.wraps.join(', ')}. Shorten the label, let the button run full width, or keep the number on one line (white-space: nowrap)`);
  if (name === 'laptop' && r.motion && !r.reduced) faults.push('laptop: the page animates but has no prefers-reduced-motion rule. Add one that shows every element in its end state with no movement');

  // 2. Keyboard focus: tab through the first 8 controls. Each must look different when focused.
  if (name === 'laptop') {
    await p.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
    const none = [];
    for (let i = 0; i < 8; i++) {
      await p.keyboard.press('Tab');
      const f = await p.evaluate(() => {
        const el = document.activeElement; if (!el || el === document.body) return null;
        if (el.tagName === 'IFRAME') return { label: 'IFRAME', changed: true }; // a chat widget's frame draws its own focus (Sunrun, 4 Dec)
        // Styles while focused by the keyboard, then the same element unfocused. A ring, shadow,
        // border, fill or underline that only shows on focus counts as visible focus.
        const look = s => ({ o: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 ? s.outlineStyle + s.outlineColor + s.outlineWidth : '', b: s.boxShadow, c: s.borderColor, bg: s.backgroundColor, d: s.textDecorationLine });
        const on = look(getComputedStyle(el)); el.blur(); const off = look(getComputedStyle(el)); el.focus();
        const changed = on.o !== off.o || on.b !== off.b || on.c !== off.c || on.bg !== off.bg || on.d !== off.d;
        return { label: (el.innerText || el.getAttribute('aria-label') || el.tagName).replace(/\s+/g, ' ').trim().slice(0, 30), changed: !!changed };
      });
      if (!f) break; if (!f.changed) none.push(`"${f.label}"`);
    }
    if (none.length >= 2) faults.push(`laptop: no visible keyboard focus on ${none.slice(0, 4).join(', ')}. Add a :focus-visible ring in the brand colour, 2px, with 3:1 contrast`);
  }
  await p.close();

  // 4. Text hidden until a script runs: load once with scripts off and count the text a visitor cannot see.
  if (name === 'laptop') {
    const ctx = await b.newContext({ viewport, javaScriptEnabled: false }); const q = await ctx.newPage();
    await q.goto(url(file), { waitUntil: 'load' }).catch(() => {});
    const h = await q.evaluate(() => {
      let all = 0, hidden = 0; const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let n = tw.nextNode(); n; n = tw.nextNode()) { const t = n.textContent.trim().length; if (!t || !n.parentElement) continue;
        const pe = n.parentElement; if (pe.closest('script,style,noscript,template,[hidden],[aria-hidden=true],nav,dialog,details:not([open])')) continue;
        let gone = false; for (let e = pe; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none') { gone = null; break; } if (+s.opacity < 0.05 || s.visibility === 'hidden') { gone = true; break; } }
        if (gone === null) continue; all += t; if (gone) hidden += t; }
      return { all, hidden };
    });
    await ctx.close();
    const pct = h.all ? Math.round(100 * h.hidden / h.all) : 0;
    if (pct >= 10) faults.push(`laptop: ${pct}% of the page's text is invisible until a script runs (scroll reveals hidden at rest). Make text visible by default and add the hidden state only from the script, e.g. under html.js`);
  }
  return { faults, notes, ran: true };
}
module.exports = { check };
