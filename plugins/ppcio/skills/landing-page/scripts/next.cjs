// kit.sh next <site>: the harness. It reads landing-pages/<site>/ and prints the ONE next step.
// Stewart, 26 Nov: "loop, graph and harness". The loop: every step's file must pass its check (gates.cjs) before
// the run moves on, and the review repeats until a fresh critic scores the page at the bar. The graph: the order
// below, with the agents of each audit wave started together. The harness: the log, stuck detection, rollback to
// the best round, and a memory on this computer of the faults each step most often makes.
// Why: in runs 1 to 11 the model read long rule files and every run broke a different rule. In every run it obeyed
// what a tool printed. So the order and the bar live here, in code.
//   kit.sh next <site>           the next step
//   kit.sh next <site> --status  the steps so far, with minutes (for tests)
const fs = require('fs'); const path = require('path'); const os = require('os'); const { execFileSync } = require('child_process');
const gates = require('./gates.cjs');
const site = (process.argv[2] || '').replace(/\/$/, '').split('/').pop();
const W = path.resolve('landing-pages', site || '');
if (!site || !fs.existsSync(W)) { console.log(`Usage: kit.sh next <site>. Make landing-pages/<site>/ first, then capture their page:\n  bash KIT/scripts/kit.sh capture <url> landing-pages/<site>`); process.exit(1); }
const kit = 'bash KIT/scripts/kit.sh';
const has = f => fs.existsSync(path.join(W, f));
const read = f => { try { return fs.readFileSync(path.join(W, f), 'utf8'); } catch (e) { return ''; } };
const json = f => { try { return JSON.parse(read(f)); } catch (e) { return null; } };
const newer = (a, b) => has(a) && has(b) && fs.statSync(path.join(W, a)).mtimeMs > fs.statSync(path.join(W, b)).mtimeMs;
const agency = fs.existsSync(path.join(W, '..', 'batch.md'));

// The log: one line per call, so the harness sees a step that keeps failing, and a test sees the minutes.
const H = path.join(W, '.harness'); fs.mkdirSync(H, { recursive: true }); const LOG = path.join(H, 'log.jsonl');
const log = (() => { try { return fs.readFileSync(LOG, 'utf8').trim().split('\n').filter(Boolean).map(JSON.parse); } catch (e) { return []; } })();
if (process.argv.includes('--status')) {
  const t0 = log.length ? log[0].t : Date.now(); let last = '';
  for (const e of log) { if (e.key !== last) console.log(`${String(Math.round((e.t - t0) / 60000)).padStart(3)} min  ${e.stage}: ${e.key}${e.faults ? ` (${e.faults} faults)` : ''}`); last = e.key; }
  process.exit(0);
}
const streak = key => { let n = 0; for (let i = log.length - 1; i >= 0 && log[i].key === key; i--) n++; return n; };

// The memory on this computer: which faults each check finds most often. Every next run of this step is told,
// so the model writes it right the first time. The longer the kit runs here, the fewer rounds each step takes.
const MEM = path.join(process.env.PPCIO_MEMORY_DIR || path.join(os.homedir(), ".ppcio"), 'harness-memory.json');
const mem = (() => { try { return JSON.parse(fs.readFileSync(MEM, 'utf8')); } catch (e) { return {}; } })();
const remember = (gate, faults) => {
  if (!faults.length || streak(`fix:${gate}`) > 0) return; // count each fault once per run, not on every retry
  const g = mem[gate] = mem[gate] || {};
  for (const f of faults) { const k = f.replace(/"[^"]{25,}"/g, '"..."').replace(/\d+/g, 'N').split(/\.\s|\.$/)[0].slice(0, 120); g[k] = (g[k] || 0) + 1; }
  try { fs.mkdirSync(path.dirname(MEM), { recursive: true }); fs.writeFileSync(MEM, JSON.stringify(mem, null, 1)); } catch (e) {}
};
const often = gate => Object.entries(mem[gate] || {}).filter(([, n]) => n >= 2).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k]) => k);

// Every blind run (1-12) wrote status lines between the moments ("Critic is reviewing...", "I am waiting for 9 agents").
// A ban alone failed 6 times: apps ask the model to say what it is doing. So the harness gives it the one line to say.
const LIVE = process.env.PPCIO_STUDIO ? ` Watch it live: ${process.env.PPCIO_STUDIO}/s/${site}/` : '';
// 27 Nov, run 13: the tools marked each message sent when they printed it, and the model then put a one-line
// progress note in its place. The owner saw none of the 4 messages. So next reads the app's own chat record
// (Claude Code keeps one per folder) and goes on only when the message is in the chat as real text.
const chatText = (() => { let memo = null; return () => {
  if (memo !== null) return memo; memo = '';
  const home = process.env.CLAUDE_CONFIG_DIR || path.join(require('os').homedir(), '.claude');
  const P = path.join(home, 'projects', process.cwd().replace(/[^A-Za-z0-9]/g, '-'));
  let files = []; try { files = fs.readdirSync(P).filter(f => f.endsWith('.jsonl')).map(f => path.join(P, f)).filter(f => Date.now() - fs.statSync(f).mtimeMs < 12 * 3600e3); } catch (e) { return memo; }
  for (const f of files) for (const l of fs.readFileSync(f, 'utf8').split('\n')) { if (!l.includes('"assistant"')) continue; try { const d = JSON.parse(l); for (const c of (d.message && d.message.content) || []) if (c.type === 'text') memo += c.text + '\n'; } catch (e) {} }
  memo = files.length ? memo + '\u0001' : ''; return memo; }; })();
const plain = t => t.replace(/[*_`#>]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
const inChat = msg => { const c = chatText(); if (!c) return true; const C = plain(c); const ls = msg.split('\n').map(plain).filter(l => l.length >= 25 && !/^(https?:|\/)/.test(l)); return !ls.length || ls.filter(l => C.includes(l.slice(0, 60))).length * 2 >= ls.length; };
const sentCheck = (marker, stage, what) => { if (agency || !has(marker)) return; const msg = fs.readFileSync(path.join(W, marker), 'utf8'); if (msg.length < 40 || inChat(msg)) return; const key = `resend:${marker}`; if (streak(key) >= 3) return;
  say(stage, key, `The owner has not seen the ${what} message. It is not in the chat as a message (a progress note or your thinking does not count). Send it now as your next chat message, word for word and in full, then run ${kit} next ${site}. Write it as the visible text of your reply, never inside your thinking: some apps show the owner only a one-line summary of your thinking (run 15 wrote the first look in its thinking 4 times, and the owner saw 4 different one-line summaries). Start the reply with the message's first line. A short-replies style does not apply to it:\n----\n${msg}\n----`); };
// The app asks the AI to say what it is doing every few minutes (Claude Desktop does). Run 14 answered with the same
// "Still working on it." 19 times. Now the line names the real step, so each one tells the owner something new.
const progress = (key) => {
  const n = (String(key).match(/:(\d+)/) || [])[1];
  const line = /^(agents:versions|write:briefs)/.test(key) ? 'Your design team is building 4 versions of your page: 2 on your page as it is, 2 new designs.'
    : /^(write:pick|send:board|pick)$/.test(key) ? 'I am picking the version most likely to win your buyers.'
    : /^(write:context|agents)/.test(key) ? 'Your audit team is reading your page and your competitors.'
    : /^(write:audit|send:audit)/.test(key) ? 'I am checking every finding against your page before you see it.'
    : /^(write:notes|board|look|send:look|write:brief)/.test(key) ? 'I am drawing your new look from your own photos and colours.'
    : /^(write:plan|write:page|case)/.test(key) ? 'I am writing your new page, section by section.'
    : /^(shot|fix:page|critic|improve|rollback)/.test(key) && n ? `Version ${n} of your new page is being checked on a laptop and a phone.`
    : /^judge/.test(key) ? 'Your page is getting a last check with fresh eyes.'
    : /^(pack|write:ready|send:page)/.test(key) ? 'I am packing your page so you can put it live.'
    : 'I am working on your page.';
  return line + LIVE;
};
const QUIET = (key) => `Write nothing in chat for this step. Only text a tool prints under MESSAGE TO SEND NOW goes to chat. If your app asks you to say what you are doing, write only this one line, word for word, and nothing after it: "${progress(key)}"`;
const AGAIN = `When it is done, run ${kit} next ${site}.`;
const say = (stage, key, step, how, opts = {}) => {
  const n = streak(key) + 1;
  fs.appendFileSync(LOG, JSON.stringify({ t: Date.now(), stage, key, faults: (opts.faults || []).length }) + '\n');
  const out = [`STAGE: ${stage}`, `NEXT: ${step}`];
  if (opts.faults && opts.faults.length) out.push('FIX THESE, then run next again:', ...opts.faults.slice(0, 12).map(f => '- ' + f));
  if (how) out.push(`HOW: ${how}`);
  const o = opts.gate ? often(opts.gate) : []; if (o.length && !(opts.faults || []).length) out.push(`On this computer, this step most often goes wrong on: ${o.join('; ')}. Get these right the first time.`);
  if (n >= 3) out.push(`STUCK: this is try ${n} at this step. Change the approach, not the details: read the HOW part again and rewrite the file from the start${opts.agents ? ', or start any agent whose file is still missing again, on its own' : ''}.`);
  // One update line per step (key), never the same line twice in a row.
  const said = path.join(W, '.harness', `said-${String(key).replace(/\W+/g, '-')}`);
  if (fs.existsSync(said)) out.push('Write nothing in chat for this step. Only text a tool prints under MESSAGE TO SEND NOW goes to chat.'); else { try { fs.mkdirSync(path.dirname(said), { recursive: true }); fs.writeFileSync(said, ''); } catch (e) {} out.push(QUIET(key)); }
  out.push(AGAIN); console.log(out.join('\n')); process.exit(0);
};
// A check on a step's own file. Soft checks (layout of a file) let the run go on after 4 tries, so a format rule can
// never trap a buyer; a fact check (an invented quote, figure, phone number or promise) never lets go.
const FACT = /not on their site|a figure|the figure|phone number|promises|how the kit works|percentage/i;
const check = async (gate, file, stage, fixHow, soft = true, arg) => {
  let faults = await gates[gate](W, arg); if (!faults.length) return;
  const key = `fix:${gate}`;
  if (streak(key) >= 4) { if (soft) return; faults = faults.filter(f => FACT.test(f)); if (!faults.length) return; }
  remember(gate, faults);
  say(stage, key, `${file} does not pass its check yet.`, fixHow, { faults, gate });
};
const agents = (names, outs) => `Run ${kit} brief ${site}. Then start ${names.join(', ')} in ONE message (the Agent tool; let them run while you wait). Tell each: "Work folder: ${W}. Read audit/brief.md (and every brief part it names) and the 2 screenshots in your first turn, then write your file in one Write call." Then run ${kit} await landing-pages/${site} ${outs.join(' ')} in the same message (timeout 600000 ms; when it prints STILL RUNNING, run it again and write nothing). In apps without subagents, find the expert prompts via ${kit} agents-dir, do each one yourself in order, and skip ${kit} await.`;

(async () => {
  // Stage 1: the first look (start/SKILL.md part 3). Runs 5, 8 and 11 lost it; Stewart: "talk like a strategist".
  if (!has('inputs/site-facts.json')) say('first look', 'capture', `Capture their page: ${kit} capture <their url> landing-pages/${site}. When it prints NOT CAPTURED, send the one short message start/SKILL.md gives for a blocked site.`);
  if (!has('first-look.md')) say('first look', 'write:first-look', `Open inputs/live-phone-today.png and inputs/live-page-today.png, read inputs/site-page-text.md, then write first-look.md.`,
    `Line 1: "Big picture: " and one or two sentences, said like a senior strategist: who clicks their ads, what that buyer must decide, and what this page does instead. Then 3 numbered items, worst first: a bold label of 3 to 7 words, at most 2 sentences that quote their page word for word and say what it costs them, then a line "Fix: ...". Never invent a number, a review or a result.`, { gate: 'first-look' });
  await check('first-look', 'first-look.md', 'first look', 'Edit first-look.md for each line above. A quote must be their exact words from inputs/site-page-text.md.', false);
  if (!has('.first-look-sent') && !agency) say('first look', 'send:first-look', `Run ${kit} view ${site} (or ${kit} firstlook ${site} if your app does not keep background servers running). It prints the first look under MESSAGE TO SEND NOW: send it as your very next chat message, word for word.`);

  sentCheck('.first-look-sent', 'first look', 'first look');
  // Stage 2: the audit, as a graph of agents in 2 waves.
  if (!has('context.md')) say('audit', 'write:context', `Capture 2 competitors into competitors/, then write context.md and run ${kit} checkfacts landing-pages/${site} context.md.`, `KIT/steps/1-audit.md, parts 2 and 3.`, { gate: 'context' });
  await check('context', 'context.md', 'audit', 'KIT/steps/1-audit.md, part 3.');
  // A crashed agent leaves a broken file. Move it aside, so the step below starts only that agent again.
  for (const f of await gates['audit-files'](W)) { try { fs.renameSync(path.join(W, 'audit', f), path.join(W, 'audit', f + '.broken')); } catch (e) {} }
  const comps = has('competitors') ? fs.readdirSync(path.join(W, 'competitors')).filter(d => fs.statSync(path.join(W, 'competitors', d)).isDirectory()) : [];
  const w1 = [['lp-buyers', 'audit/buyers.json'], ...(comps.length ? [['lp-competitors', 'audit/competitive.json']] : [])].filter(([, f]) => !has(f));
  if (w1.length) say('audit', 'agents:1', agents(w1.map(x => x[0]), w1.map(x => x[1])), comps.length ? `In the lp-competitors task, name each folder in competitors/ (${comps.join(', ')}).` : '', { agents: true });
  const paid = has('ads.md') || /\b(ads|ppc|paid|google|adwords|cpc)\b/i.test(read('context.md').split(/^## Where visitors come from/mi)[1] || '');
  const w2 = [['lp-buyer-journey (task "persona 1, write audit/journey-1.json")', 'audit/journey-1.json'], ['lp-buyer-journey (task "persona 2, write audit/journey-2.json")', 'audit/journey-2.json'],
    ...['leaks', 'actions', 'offer', 'forensics', 'trust', 'anatomy', 'psych', 'design'].map(k => [`lp-${k}`, `audit/${k}.json`]), ...(paid ? [['lp-ad-match', 'audit/ad-match.json']] : [])].filter(([, f]) => !has(f));
  if (w2.length) say('audit', 'agents:2', agents(w2.map(x => x[0]), w2.map(x => x[1])), '', { agents: true });
  if (!has('audit/copy.json')) say('audit', 'agents:3', agents(['lp-copy'], ['audit/copy.json']), '', { agents: true });
  if (!has('facts.md') || !has('audit.md')) say('audit', 'write:audit', `Check the team's work against the screenshots, then write facts.md and audit.md.`, `KIT/steps/1-audit.md, parts 5 and 6. audit.md opens with a "**Verdict:** " line, "## The diagnosis" (3 to 4 sentences, as a senior strategist) and "## The plan for your new page" (exactly 3 moves, each a change to the whole page).`, { gate: 'audit' });
  await check('audit', 'audit.md', 'audit', 'KIT/steps/1-audit.md, part 6, "The diagnosis and the plan come first". Fix facts.md quotes word for word from the captured text.', false);
  if (!has('audit.html') || newer('audit.md', 'audit.html') || (!has('.audit-sent') && !agency)) say('audit', 'send:audit', `Run ${kit} report landing-pages/${site}. It prints the audit-done message under MESSAGE TO SEND NOW: send it as your very next chat message, word for word. When it prints NOT DRAWN, fix those lines and run it again.`);
  sentCheck('.audit-sent', 'audit', 'audit-done');

  // The new page comes with the licence.
  let licence = ''; try { licence = execFileSync(process.execPath, [path.join(__dirname, 'licence.cjs'), 'status'], { encoding: 'utf8' }); } catch (e) {}
  if (/FREE/.test(licence)) { console.log(`STAGE: done (free)\nNEXT: Nothing. The new page comes with the PPC.io licence, and the audit-done message already said so. When they paste a key, run ${kit} unlock <key>, then ${kit} next ${site}.`); process.exit(0); }

  // Stage 3: 4 versions (0.9.0). Stewart, 28 Nov: an elite team brings a spread to the first meeting, 2 on their
  // page and 2 new designs, each built for real. Runs that already showed the old one-look step keep that flow.
  const notes = ['buyer.md', 'keep.md', 'case.md', 'brand.md'].filter(f => !has(f));
  const taste = path.join(path.dirname(MEM), 'taste.md');
  const useVersions = has('versions') || (!agency && !has('directions/.look-sent') && !has('page.html'));
  if (notes.length) say(useVersions ? 'versions' : 'look', 'write:notes', `Write ${notes.join(', ')}.`, `KIT/steps/3-build.md, steps 0 to 2. The audit's diagnosis and plan are the brief.${fs.existsSync(taste) ? ` Read ${taste} first: the changes owners on this computer asked for before.` : ''}`);
  if (useVersions) {
    const L = ['a', 'b', 'c', 'd'];
    if (!has('versions/briefs.md')) say('versions', 'write:briefs', `Run ${kit} library board landing-pages/${site}/versions/styles.html <niche> <words for what they sell> and pick the style for version C. Choose the signature moment for version D. Then write versions/briefs.md.`, `KIT/steps/2-versions.md, part 2. Niches: ${kit} library niches.`);
    const todo = L.filter(x => !has(`versions/${x}/note.md`));
    if (todo.length) say('versions', 'agents:versions', `Start ${todo.map(x => `lp-builder (task "version ${x.toUpperCase()}")`).join(', ')} in ONE message (the Agent tool). Tell each: "Work folder: ${W}. KIT: <the kit folder, a full path>. Task: version <letter>." In the same message run ${kit} await landing-pages/${site} ${todo.map(x => `versions/${x}/note.md`).join(' ')} (timeout 600000 ms; when it prints STILL RUNNING, run it again and write nothing). Each time one more note.md exists, run ${kit} board ${site}, so the owner sees it arrive in the studio. In apps without agents, build them yourself: A and C first, then B and D.`, `KIT/steps/2-versions.md, part 3.`, { agents: true });
    if (!has('versions/pick.md')) say('versions', 'write:pick', `Run ${kit} board ${site}. Open the 4 laptop and 4 phone first screens (versions/<x>/first.jpg and first-phone.jpg) next to inputs/live-page-today.png. Write versions/pick.md: line 1 the letter most likely to win this buyer, by the audit's diagnosis; line 2 one plain sentence on why, to the owner.`, `KIT/steps/2-versions.md, part 4.`);
    const pk = (read('versions/pick.md').trim().split('\n')[0] || '').toLowerCase().replace(/[^a-d]/g, '').slice(0, 1) || 'a';
    if (!has('versions/.board-sent') && !agency) say('versions', 'send:board', `Run ${kit} board ${site}. Send what it prints under MESSAGE TO SEND NOW as your very next chat message, word for word. Do not wait for their answer: run ${kit} pick ${site} ${pk} in the same turn.`);
    sentCheck('versions/.board-sent', 'versions', 'board');
    if (!has('page.html')) say('versions', 'pick', `Run ${kit} pick ${site} ${pk}. When the owner names another letter, run ${kit} pick ${site} <their letter> instead: their choice wins over yours.`);
  } else {
    if (!has('directions/styles.html')) say('look', 'board', `Run ${kit} library board landing-pages/${site}/directions/styles.html <niche> <words for what they sell>, open it, and pick the style that fits their buyer best.`, `KIT/steps/2-directions.md, part 2. Niches: ${kit} library niches.`);
    if (!has('directions/a.html') || !has('directions/choice.md')) say('look', 'write:look', `Build their first screen in the style you picked as directions/a.html. Render it (${kit} shot landing-pages/${site}/directions/a.html a, and again with phone), open both images, fix what looks wrong, then write directions/choice.md.`, `KIT/steps/2-directions.md, part 3.`, { gate: 'choice' });
    await check('choice', 'directions/choice.md', 'look', 'KIT/steps/2-directions.md, part 3.');
    if (!has('directions/.look-sent') && !agency) say('look', 'send:look', `Run ${kit} look ${site}. Send what it prints under MESSAGE TO SEND NOW as your very next chat message, word for word.`);
    sentCheck('directions/.look-sent', 'look', 'look-ready');
  }

  // Stage 4: the build. Blind-4 skipped 3 of the audit's fixes, so plan.md must carry out the 3 moves.
  if (!has('plan.md')) say('build', 'write:plan', `Write plan.md. Then test it with the case check: start a fresh subagent with the prompt in KIT/steps/4-review.md "The case check prompt", and tell it to write its reply to ${W}/case-check.md in one Write call. In the same message run ${kit} await landing-pages/${site} case-check.md (timeout 600000 ms), so you wait in a tool call, never in chat. Fix plan.md for each point you agree with, and add the line "Case check: READY".`, `KIT/steps/3-build.md, steps 3 and 4.`, { gate: 'plan' });
  // With versions, kit.sh pick wrote plan.md from the brief and the builder's note; the board was the case check.
  if (!has('versions')) await check('plan', 'plan.md', 'build', 'KIT/steps/3-build.md, steps 3 and 4.');
  if (!has('page.html')) say('build', 'write:page', `Write page.html in the look of directions/a.html, carrying out the 3 moves of the audit's plan and every section of plan.md.`, `KIT/steps/3-build.md, step 5.`, { gate: 'page' });

  // The review loop. Cheap checks first (code), then the expensive judge (a fresh critic). Up to MAX rounds.
  const MAX = 5; const KEYS = ['first screen', 'case', 'proof', 'offer', 'action', 'craft'];
  const avg = s => s && s.new ? s.new.reduce((a, b) => a + b, 0) / s.new.length : 0;
  const atBar = s => s && Array.isArray(s.new) && s.new.length === KEYS.length && avg(s) >= 8.5 && s.new.every((x, i) => x >= 8 && x >= ((s.live || [])[i] || 0));
  let n = 1; while (has(`r${n + 1}`)) n++;
  // pack rewrites page.html to point at local copies of the photos. That is the same page, not a new round: the
  // round keeps its score, and only the code checks run again (they catch a photo the copy broke).
  if (log.length && log[log.length - 1].key === 'pack' && has(`${site}-page.zip`) && !newer('page.html', `${site}-page.zip`) && has(`r${n}/page.html`)) fs.copyFileSync(path.join(W, 'page.html'), path.join(W, `r${n}/page.html`));
  const fresh = !has(`r${n}/page.html`) || newer('page.html', `r${n}/page.html`); // page.html changed since round n was rendered
  const scored = has(`r${n}/scores.json`);
  // Run 14: after round 5 the AI went on editing page.html by itself, and each edit became a round (8 rounds, 41 min).
  // Past MAX, an edit only counts when the final judge asked for it or the owner did. Otherwise the best round comes back.
  // The judge's change opens ONE round. Run 15: once judge-1 existed, every later edit opened a round (13 rounds).
  const judgeAsked = has('judge-1.json') && newer('page.html', 'judge-1.json') && !newer(`r${n}/scores.json`, 'judge-1.json');
  if (scored && fresh && n >= MAX && !has('.page-sent') && !judgeAsked) {
    let bi = n, ba = -1; for (let i = 1; i <= n; i++) { const s = json(`r${i}/scores.json`); const a = s && s.new ? s.new.reduce((x, y) => x + y, 0) / s.new.length : -1; if (a >= ba && has(`r${i}/page.html`)) { ba = a; bi = i; } }
    const P = path.join(W, 'page.html'); fs.copyFileSync(path.join(W, `r${bi}/page.html`), P);
    const t = (fs.statSync(path.join(W, `r${n}/page.html`)).mtimeMs - 1000) / 1000; fs.utimesSync(P, t, t);
    console.log(`NOTE: the ${MAX} review rounds are over, so the edits after round ${n} are undone and page.html is round ${bi}, the best one. Do not edit page.html until a step asks.`);
  } else if (scored && fresh) n++; // edits after round n's verdict: they become round n+1
  if (!has(`r${n}/first.png`) || !has(`r${n}-phone/first.png`) || (!has(`r${n}/scores.json`) && newer('page.html', `r${n}/page.html`)))
    say(`review, round ${n}`, `shot:${n}`, `Render round ${n}: ${kit} shot landing-pages/${site}/page.html ${n}, then ${kit} shot landing-pages/${site}/page.html ${n} phone. Open every image, phone first.`, `KIT/steps/4-review.md, part 1.`);
  // Code checks before the critic: the guard (40 checks on the rendered page) and the gate (phone, figures, quotes, promises, every width).
  // Both take about 30 seconds, so the result is kept until page.html changes.
  const CACHE = path.join(H, 'page-check.json'); const stamp = String(fs.statSync(path.join(W, 'page.html')).mtimeMs);
  let cached = null; try { cached = JSON.parse(fs.readFileSync(CACHE, 'utf8')); if (cached.stamp !== stamp) cached = null; } catch (e) {}
  if (!cached) {
    let guard = ''; try { guard = execFileSync('bash', [path.join(__dirname, 'kit.sh'), 'guard', path.join('landing-pages', site, 'page.html'), '--lean'], { encoding: 'utf8' }); } catch (e) { guard = String(e.stdout || ''); }
    cached = { stamp, g: guard.split('\n').filter(l => /^- /.test(l)).map(l => l.slice(2)), p: await gates.page(W) };
    fs.writeFileSync(CACHE, JSON.stringify(cached));
  }
  const gfaults = cached.g; const pfaults = cached.p;
  const hard = [...pfaults, ...gfaults];
  if (hard.length && !(streak(`fix:page:${n}`) >= 4 && !pfaults.length)) {
    remember('page', hard);
    say(`review, round ${n}`, `fix:page:${n}`, `Fix every line below as small edits to page.html. Then run ${kit} next ${site} again (it renders the round again).`, `KIT/steps/4-review.md, part 1. Never start a new layout: a fix changes the part that is wrong and nothing else.`, { faults: hard, gate: 'page' });
  }
  // After the page is sent, a change is the owner's own ask: render it and run the code checks, but no critic and
  // no rollback, so their change always stays.
  const ownerRound = has('.page-sent');
  if (!ownerRound) {
  if (!has(`r${n}/scores.json`)) say(`review, round ${n}`, `critic:${n}`, `Run the critic on round ${n}: a FRESH subagent (never one that saw an earlier round) on your strongest model, never a small one such as Haiku (run 12: the prompt overflowed it), with the prompt in KIT/steps/4-review.md "The critic prompt" and the r${n}/ and r${n}-phone/ images. Tell it to write its whole reply to ${W}/r${n}/critic.md in one Write call. In the same message run ${kit} await landing-pages/${site} r${n}/critic.md (timeout 600000 ms), so you wait in a tool call, never in chat. Then write its scores to r${n}/scores.json and the faults to r${n}/verdict.md.`, `KIT/steps/4-review.md, part 2.${n > 1 ? ` Give it round ${n}'s images only. It must not know there was an earlier round.` : ''}`, { gate: 'scores' });
  await check('scores', `r${n}/scores.json`, `review, round ${n}`, 'KIT/steps/4-review.md, part 2.', true, n);

  const rounds = []; for (let i = 1; i <= n; i++) { const s = json(`r${i}/scores.json`); if (s && s.new) rounds.push({ i, s, a: avg(s) }); }
  const best = rounds.reduce((b, r) => (!b || r.a > b.a || (r.a === b.a && r.i > b.i) ? r : b), null);
  const cur = rounds[rounds.length - 1];
  // The loop goes on only while a round can still help: not at the bar, under MAX rounds, not stalled.
  // Run 12 (27 Nov): the rollback ran first and rewrote page.html, which counted as a new round, so the loop
  // went to round 7 and the stall rule never ran. Now the stop rules come first, and a rollback only happens
  // when another round follows. The restored page keeps an old time, so it is not a new round until edited.
  const stalled = rounds.length >= 3 && rounds.slice(-2).every(r => r.a <= rounds[rounds.length - 3].a + 0.1);
  const goOn = !atBar(cur.s) && n < MAX && !stalled;
  // Rollback: a round that scores lower than the best one goes back to the best page (postclick rule: "never drop the visuals he liked").
  if (goOn && best && cur.i !== best.i && cur.a < best.a - 0.3 && has(`r${best.i}/page.html`) && !has(`r${cur.i}/.rolled-back`)) {
    const P = path.join(W, 'page.html'); fs.copyFileSync(path.join(W, `r${best.i}/page.html`), P); fs.writeFileSync(path.join(W, `r${cur.i}/.rolled-back`), String(best.i));
    const t = (fs.statSync(path.join(W, `r${cur.i}/page.html`)).mtimeMs - 1000) / 1000; fs.utimesSync(P, t, t);
    say(`review, round ${cur.i + 1}`, `rollback:${cur.i}`, `Round ${cur.i} scored ${cur.a.toFixed(1)}, below round ${best.i} (${best.a.toFixed(1)}), so page.html is back to round ${best.i}. Fix the faults in r${best.i}/verdict.md that round ${cur.i} did not fix, one small edit at a time, keeping everything round ${best.i} did well. Then run ${kit} next ${site}.`, `KIT/steps/4-review.md, part 3.`);
  }
  if (goOn) {
    // Test plan item 4 (28 Nov): edits cannot add facts the research did not find. Run 14's proof stayed at 6 for
    // 8 rounds. Proof or case under 8, and no higher than the round before (or round 1 with under 4 proof items),
    // sends the AI back to the proof hunt once per round. A change to facts.md or inputs/proof/ since this
    // round's scores means the hunt ran.
    const prev = rounds.length >= 2 ? rounds[rounds.length - 2].s : null; let proofItems = 0;
    try { const f = fs.readFileSync(path.join(W, 'facts.md'), 'utf8').split(/^## Proof\s*$/m)[1] || ''; proofItems = (f.split(/^## /m)[0].match(/^\s*(?:\d+\.|-)\s+\S/gm) || []).length; } catch (e) {}
    const stuck = k => { const i = KEYS.indexOf(k); const x = cur.s.new[i] ?? 0; return x < 8 && (prev ? x <= ((prev.new || [])[i] ?? 0) : proofItems < 4); };
    const hunted = newer('facts.md', `r${n}/scores.json`) || newer('inputs/proof', `r${n}/scores.json`);
    const thin = ['proof', 'case'].filter(stuck);
    if (thin.length && !hunted) say(`review, round ${n + 1} of up to ${MAX}`, `research:${n}`, `Round ${n} scores ${thin.map(k => `${cur.s.new[KEYS.indexOf(k)]} on ${k}`).join(' and ')}${prev ? ', no higher than the round before' : ''}. More edits cannot add facts the research did not find, so go back to the proof hunt first. Read their review, testimonial, about, awards and project pages in inputs/pages/. If your tool can search or fetch the web, look the business up on Google (rating and review count), the review site of their trade, their trade bodies and the makers that certify them. Save each outside page you use to inputs/proof/<name>.md, first line "Source: <url>". Add each new item to facts.md "## Proof" with its source, then run ${kit} checkfacts landing-pages/${site}. If you find nothing new, add the line "Searched again in round ${n}: nothing new" under "## Proof". Then put the strongest proof beside the main button and the form, and run ${kit} next ${site} again.`, `KIT/steps/1-audit.md, "The proof hunt".`);
    let low = KEYS.filter((k, i) => !((cur.s.new[i] ?? 0) >= 8 && cur.s.new[i] >= ((cur.s.live || [])[i] || 0)));
    if (!low.length) low = KEYS.filter((k, i) => (cur.s.new[i] ?? 0) < 9); // all at 8, the average under 8.5: raise the weakest
    say(`review, round ${n + 1} of up to ${MAX}`, `improve:${n}`, `The page is not at the bar yet: a fresh critic must score it 8 or more out of 10, and at least their page today, on each of first screen, case, proof, offer, action and craft, and 8.5 or more on average. Round ${n} is below on: ${low.join(', ')}. Fix every fault in r${n}/verdict.md, strongest first, as small edits to page.html. Then run ${kit} next ${site}.`, `KIT/steps/4-review.md, parts 2 and 3. Never start a new layout.`);
  }
  // The loop is over. Hand over the best round's page. Its time is set back, so it does not count as a new edit.
  if (best && best.i !== cur.i && cur.a < best.a && has(`r${best.i}/page.html`)) {
    const P = path.join(W, 'page.html'); fs.copyFileSync(path.join(W, `r${best.i}/page.html`), P);
    const t = (fs.statSync(path.join(W, `r${n}/page.html`)).mtimeMs - 1000) / 1000; fs.utimesSync(P, t, t);
  }
  // The final judge (27 Nov). The critic knows the brief and the live page, and it flattered run 13 by 2 points.
  // A fresh judge sees only the finished page, cold, on the absolute bar. Under 9, the page gets its one change
  // and one more judge. Two judges at most.
  const J = k => json(`judge-${k}.json`);
  let jk = 1; while (has(`judge-${jk}.json`) && jk < 2) jk++;
  const lastJ = J(jk) ? jk : jk - 1;
  const jNeeded = !J(jk) && (jk === 1 || (J(jk - 1) && J(jk - 1).overall < 9 && newer('page.html', `judge-${jk - 1}.json`)));
  if (jNeeded) say('final judge', `judge:${jk}`, `Run the final judge: a FRESH subagent on your strongest model, never a small one, that has seen nothing of this run. Give it only the prompt in KIT/steps/4-review.md "The final judge", the business name and these images of the page as it is now: r${n}/first.png, r${n}/whole.jpg, r${n}-phone/first.png and the r${n}-phone/t*.png images. Tell it to write ${W}/judge-${jk}.json in one Write call. In the same message run ${kit} await landing-pages/${site} judge-${jk}.json (timeout 600000 ms).`, `KIT/steps/4-review.md, "The final judge".`, { gate: 'judge' });
  const jl = J(lastJ);
  if (lastJ >= 1 && jl && !(typeof jl.overall === 'number' && jl.worst && jl.change)) say('final judge', `judge-fix:${lastJ}`, `judge-${lastJ}.json must be {"scores": {...}, "overall": number, "worst": "...", "change": "..."}. Ask the judge to write it again.`);
  if (lastJ === 1 && jl && jl.overall < 9 && !newer('page.html', 'judge-1.json')) say('final judge', 'judge-change', `Make the final judge's change as small edits to page.html, keeping everything else: ${jl.change} (its worst fault: ${jl.worst}). Then render with ${kit} shot landing-pages/${site}/page.html ${n + 1} and ${kit} shot landing-pages/${site}/page.html ${n + 1} phone, and run ${kit} next ${site}.`, `KIT/steps/4-review.md, part 3. Never start a new layout.`);
  if (lastJ === 1 && jl && jl.overall < 9 && newer('page.html', 'judge-1.json') && !has(`r${n}/first.png`)) say('final judge', `shot:${n}`, `Render: ${kit} shot landing-pages/${site}/page.html ${n}, then ${kit} shot landing-pages/${site}/page.html ${n} phone.`);
  }

  // Stage 5: hand it over.
  if (!has(`${site}-page.zip`) || newer('page.html', `${site}-page.zip`)) say('hand over', 'pack', `Run ${kit} pack landing-pages/${site} and check every photo still shows in live/index.html.`, `KIT/steps/5-go-live.md.`);
  if (!has('ready.md')) say('hand over', 'write:ready', `Write ready.md.`, `KIT/steps/4-review.md, part 5, item 2. Lead with the most useful real catch of the run (blind-4: "the truck shows a different phone number from the buttons").`, { gate: 'ready' });
  await check('ready', 'ready.md', 'hand over', 'KIT/steps/4-review.md, part 5, item 2.');
  if ((!has('.page-sent') || newer('page.html', '.page-sent')) && !agency) say('hand over', 'send:page', `Run ${kit} review landing-pages/${site}. Send what it prints under MESSAGE TO SEND NOW as your very next chat message, word for word, and attach page.html.`);
  sentCheck('.page-sent', 'hand over', 'page-ready');
  console.log(`STAGE: done\nNEXT: Nothing. Keep ${kit} wait running in the background. When they ask for a change in the studio or the chat: add one line to ${taste} with what they asked, in their words (the next page on this computer reads it), and any fact they gave to landing-pages/${site}/owner.md. Make the change, then run ${kit} next ${site} again: it renders, checks, judges and sends the new page.`);
})();
