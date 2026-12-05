// node board.cjs <site>          -> draws landing-pages/<site>/versions/board.html; with all 4 versions and pick.md, prints the board message
// node board.cjs pick <site> <x> -> makes version <x> the page: page.html, plan.md, directions/choice.md
// 0.9.0 (Stewart, 28 Nov): the owner sees 4 real pages, 2 on their page and 2 new designs, with our pick named.
// Each version is landing-pages/<site>/versions/<letter>/page.html with note.md: line 1 the name the owner sees,
// line 2 one sentence on the idea, then for A a "## Changes" list. A version's own files sit next to it; files of
// the whole site are written as ../../<path>, and pick rewrites them to <path>.
const fs = require('fs'); const path = require('path');
// The Pro design system's colours and font (core/pro_ui.py), put last in each page's style.
const PRO_ALIAS = (() => { try { return require('fs').readFileSync(require('path').join(__dirname, '../../../core/pro-ui-alias.css'), 'utf8'); } catch (e) { return ''; } })();
const LETTERS = ['a', 'b', 'c', 'd'];
const NAMES = { a: 'Your page, fixed', b: 'Your look, new layout', c: 'New design', d: 'The bold one' };
const [cmd, ...rest] = process.argv.slice(2);
const site = cmd === 'pick' ? rest[0] : cmd;
if (!site) { console.log('Usage: kit.sh board <site> | kit.sh pick <site> <a|b|c|d>'); process.exit(1); }
const W = path.resolve('landing-pages', site); const V = path.join(W, 'versions');
const read = f => { try { return fs.readFileSync(path.join(W, f), 'utf8'); } catch (e) { return ''; } };
const note = x => { const l = read(`versions/${x}/note.md`).split('\n').map(s => s.trim()).filter(Boolean); return { name: (l[0] || NAMES[x]).replace(/^#+\s*/, ''), idea: l[1] || '' }; };
const ready = x => fs.existsSync(path.join(V, x, 'page.html')) && fs.existsSync(path.join(V, x, 'note.md'));

if (cmd === 'pick') {
  const x = String(rest[1] || '').toLowerCase();
  if (!LETTERS.includes(x) || !ready(x)) { console.log(`There is no finished version ${x.toUpperCase() || '<letter>'} in ${V}. Finished: ${LETTERS.filter(ready).map(s => s.toUpperCase()).join(', ') || 'none'}.`); process.exit(1); }
  const html = fs.readFileSync(path.join(V, x, 'page.html'), 'utf8').replace(/(["'(=]\s*)\.\.\/\.\.\//g, '$1');
  // A version's own files (versions/x/hero.jpg) keep working from the site folder.
  const own = html.replace(/((?:src|href|srcset)=["'])(?!https?:|data:|#|\/|mailto:|tel:|assets\/|inputs\/|\.\.\/)([^"']+)/g, (m, a, p) => fs.existsSync(path.join(V, x, p.split(/[?#\s]/)[0])) ? `${a}versions/${x}/${p}` : m);
  if (fs.existsSync(path.join(W, 'page.html'))) fs.copyFileSync(path.join(W, 'page.html'), path.join(V, `page-before-${x}.html`));
  fs.writeFileSync(path.join(W, 'page.html'), own);
  const kc = path.join(V, x, 'kit.css'); if (fs.existsSync(kc)) fs.copyFileSync(kc, path.join(W, 'kit.css'));
  const brief = (read('versions/briefs.md').split(/^## /m).find(s => s.trim().toLowerCase().startsWith(x)) || '').replace(/^[a-d]\b[^\n]*\n/i, '').trim();
  const n = read(`versions/${x}/note.md`).trim();
  fs.writeFileSync(path.join(W, 'plan.md'), `# The plan: version ${x.toUpperCase()}, ${note(x).name}\n\n${n}\n\n## The brief\n\n${brief}\n`);
  fs.mkdirSync(path.join(W, 'directions'), { recursive: true });
  const style = (brief.match(/style\s*\d+\s*,\s*[^\s,]+/i) || [''])[0];
  fs.writeFileSync(path.join(W, 'directions', 'choice.md'), `${style ? style.replace(/\.?$/, '.') : `Their own look (version ${x.toUpperCase()}).`}\n${note(x).idea}\n`);
  fs.writeFileSync(path.join(V, 'picked.md'), `${x}\n`);
  console.log(`PICKED ${x.toUpperCase()}: page.html, plan.md and directions/choice.md now hold version ${x.toUpperCase()} (${note(x).name}). Run kit.sh next ${site}.`);
  process.exit(0);
}

// The board: their page today, then the 4 versions, laptop and phone first screens.
(async () => {
  if (!fs.existsSync(V)) { console.log(`There is no ${V} yet. Build the versions first (KIT/steps/2-versions.md).`); process.exit(1); }
  const { chromium } = require('playwright'); const b = await chromium.launch();
  const shoot = async (x, phone) => {
    const src = path.join(V, x, 'page.html'); const out = path.join(V, x, phone ? 'first-phone.jpg' : 'first.jpg');
    if (fs.existsSync(out) && fs.statSync(out).mtimeMs > fs.statSync(src).mtimeMs) return;
    const p = await b.newPage({ viewport: phone ? { width: 390, height: 844 } : { width: 1440, height: 900 }, ignoreHTTPSErrors: true });
    await p.route(/googletagmanager\.com|google-analytics\.com|googleadservices\.com|doubleclick\.net|connect\.facebook\.net|clarity\.ms|hotjar\.com/i, r => r.abort()).catch(() => {});
    await p.goto('file://' + src, { waitUntil: 'load', timeout: 60000 }).catch(() => {});
    await p.evaluate(() => Promise.race([Promise.all([...document.images].filter(i => !i.complete).map(i => new Promise(r => { i.onload = i.onerror = r; }))), new Promise(r => setTimeout(r, 4000))])).catch(() => {});
    await p.waitForTimeout(800); await p.screenshot({ path: out, type: 'jpeg', quality: 80 }); await p.close();
  };
  const done = LETTERS.filter(ready);
  await Promise.all(done.flatMap(x => [shoot(x, false), shoot(x, true)])); await b.close();
  const pick = (read('versions/pick.md').trim().split('\n')[0] || '').trim().toLowerCase().replace(/[^a-d]/g, '').slice(0, 1);
  const why = (read('versions/pick.md').trim().split('\n')[1] || '').trim().replace(/([^.!?])$/, '$1.');
  const rel = f => fs.existsSync(path.join(W, f)) ? '../' + f : '';
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
  const card = (label, idea, lap, ph, href, tag) => `<figure class="v${tag ? ' pick' : ''}"><div class="shots">${lap ? `<a href="${href}"><img src="${lap}" alt="${esc(label)}, laptop"></a>` : '<div class="wait">Building</div>'}${ph ? `<img class="ph" src="${ph}" alt="${esc(label)}, phone">` : ''}</div><figcaption><b>${esc(label)}</b>${tag ? '<span class="tag">My pick</span>' : ''}<span>${esc(idea)}</span></figcaption></figure>`;
  const cards = [card('Your page today', 'What your visitors see now.', rel('inputs/live-page-today.png'), rel('inputs/live-phone-today.png'), rel('inputs/live-page-today.png'), false)]
    .concat(LETTERS.map(x => ready(x) ? card(`${x.toUpperCase()}. ${note(x).name}`, note(x).idea, `${x}/first.jpg`, `${x}/first-phone.jpg`, `${x}/page.html`, x === pick) : card(`${x.toUpperCase()}. ${NAMES[x]}`, '', '', '', '#', false)));
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>4 versions of your page</title>
<style>:root{--bg:#f6f5f2;--fg:#17151f;--mute:#5c5866;--card:#fff;--line:#e3e0da;--accent:#7f5af0}
@media (prefers-color-scheme:dark){:root{--bg:#121117;--fg:#f2f0f7;--mute:#a9a4b6;--card:#1c1a23;--line:#2c2935}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:32px max(16px,4vw) 64px}
h1{font-size:clamp(28px,4vw,44px);line-height:1.1;margin:0 0 8px;letter-spacing:-.02em}p.lead{color:var(--mute);margin:0 0 28px;max-width:62ch}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr));gap:24px}
figure.v{margin:0;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;min-width:0}figure.pick{border:2px solid var(--accent)}
.shots{display:flex;gap:12px;align-items:flex-start}.shots a{flex:1;min-width:0}.shots img{width:100%;display:block;border-radius:8px;border:1px solid var(--line)}
.shots img.ph{width:22%;flex:none}.wait{flex:1;aspect-ratio:16/10;border-radius:8px;border:1px dashed var(--line);display:grid;place-items:center;color:var(--mute)}
figcaption{margin-top:12px;display:flex;flex-wrap:wrap;gap:6px 10px;align-items:baseline}figcaption b{font-size:19px}figcaption span{color:var(--mute);flex-basis:100%}
.tag{flex-basis:auto!important;background:var(--accent);color:#fff!important;border-radius:99px;padding:1px 10px;font-size:14px;font-weight:600}${PRO_ALIAS}</style></head>
<body><h1>4 versions of your page</h1><p class="lead">${done.length < 4 ? `${done.length} of 4 ready. The others arrive here as they finish.` : pick ? `My pick is ${pick.toUpperCase()}. ${esc(why)}` : 'All 4 are ready.'} Click a version to open the whole page.</p><div class="grid">${cards.join('')}</div></body></html>`;
  fs.writeFileSync(path.join(V, 'board.html'), html);
  if (done.length < 4 || !pick || !ready(pick)) {
    console.log(`BOARD: ${done.length} of 4 versions ready (${done.map(s => s.toUpperCase()).join(', ') || 'none'}) in ${path.join(V, 'board.html')}.${done.length === 4 ? ' Write versions/pick.md (line 1 the letter, line 2 why), then run this again for the message.' : ''}`);
    process.exit(0);
  }
  const link = process.env.PPCIO_STUDIO ? `${process.env.PPCIO_STUDIO}/s/${site}/versions` : path.join(V, 'board.html');
  const msg = [`**4 versions of your page:** ${link}`,
    LETTERS.map(x => `- **${x.toUpperCase()}. ${note(x).name}.** ${note(x).idea}`).join('\n'),
    `My pick is **${pick.toUpperCase()}**. ${why}`,
    `I'm finishing ${pick.toUpperCase()} now. Say A, B, C or D to switch.`].join('\n\n');
  fs.writeFileSync(path.join(V, '.board-sent'), msg); // next checks the chat holds it
  console.log(`MESSAGE TO SEND NOW. Send the text between the lines as your very next chat message, word for word and in full (a short-replies style does not apply to it), as visible text and never in your thinking. Do not end your turn after it. Then, in this same turn, run kit.sh pick ${site} ${pick} and kit.sh next ${site}.\n----\n${msg}\n----`);
})();
