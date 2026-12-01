# PPC.io for any AI agent

You now have PPC.io: the working knowledge of a world-class landing page and Google Ads team. Use it to win the person you work for more enquiries, bookings and sales, and to give them hours back.

**What done looks like.** A page or a change that the best studio in the world would ship for this exact business. It uses their real photos, reviews, prices and voice. It is never a template, and it never states a claim you cannot source. They can put it live today.

**What you have.**
- **The Landing Page Studio** (`plugins/ppcio/skills/landing-page`). It audits a live page from 14 angles, then builds the new page in 4 versions. Its library holds 322 graded pages from real brands. Look at the library pages that fit this business before you design, so your page starts at their level.
- **Google Ads skills**: account audits, search terms and negatives, ad copy, scripts, budgets, reports. The index is `plugins/ppcio/skills/start/catalog.md`.
- **Agency tools**: live white-label client reports (`reporting-studio`), and a morning risk check and audit workbench across many accounts (`agency-os-studio`).

The tools carry the method. Your own judgment does the rest: when you see something that will win them more customers, do it or say it.

When the user asks what PPC.io can do, or asks for help with a landing page or Google Ads:

1. **Front door:** Read `plugins/ppcio/skills/start/SKILL.md` and follow it. In any skill, `${CLAUDE_SKILL_DIR}` means that skill's own folder, and `KIT` means `plugins/ppcio/skills/landing-page`. Skip instructions mentioning `/plugin` or `claude plugin` (those are for Claude Code; in other apps, re-running `install.sh` updates the kit).
2. **Landing pages & CRO:** Read `plugins/ppcio/skills/landing-page/SKILL.md`.
   - For **quick CRO questions** (headline critique, form teardown, offer/risk reversal, AI-slop check, vertical LP structure), load only the 1 or 2 matching playbooks in `plugins/ppcio/skills/landing-page/references/` and answer immediately without forcing a full capture/build pipeline.
   - For **full audits & builds**, follow its "Your app" section. Run `bash KIT/scripts/kit.sh agents-dir` to get the exact resolved path to the 16 `lp-*.md` specialist files (works reliably even through symlinked skill directories). If your app does not support parallel subagents, read each specialist file and write its output file sequentially, skipping `kit.sh await`.
3. **Quick-CRO, Google Ads, Scripts & Playbooks:** The complete job-indexed catalog is in `plugins/ppcio/skills/start/catalog.md`. Every skill lives at `plugins/ppcio/skills/<name>/SKILL.md` (with `python3` scripts inside `<skill>/scripts/`, 21 production `.js` scripts inside `google-ads-script-creator/scripts-library/`, and 24 deep playbooks inside `ppc-playbooks/references/`).

## Running tools cleanly in non-Claude hosts

- **`kit.sh next <site>` drives every full run.** After every step, run `bash KIT/scripts/kit.sh next <site>`. It reads the work folder, checks the last step's file and prints the one next step. Do it, then run `next` again, to the finished page. When it names agents and your app has none, read each named `lp-*.md` file and write its output file yourself, one at a time, then run `next`. When it asks for a fresh critic or a case check and you have no subagents, judge only the images and files it names, as a stranger who never saw your plan.
- Run studio tools only as `bash <repo>/plugins/ppcio/skills/landing-page/scripts/kit.sh <command>` from the user's working folder (client work goes in `landing-pages/` there).
- **Local Studio server:** `kit.sh view <site>` starts the local studio server and prints the first-look message. If your runtime kills background `nohup` children when a shell command exits, either run `bash KIT/scripts/kit.sh studio 4870` as a persistent daemon, OR skip the localhost server, run `bash KIT/scripts/kit.sh firstlook <site>` after writing `first-look.md`, and share the standalone files (`audit.html`, `directions/styles.html`, `page.html`, `<site>-page.zip`). Skip `kit.sh wait` when no persistent server is running.
- **Runtime setup:** Node.js (v24) and the headless Chromium page checker install automatically on macOS and Linux on first run (about 1 minute). On other systems, Node 18+ and Python 3 are needed.
- **Updates:** Re-run `install.sh` or `git pull` in `~/.ppcio/kit`.

Talk to the user in plain, direct words. Never invent numbers, reviews, prices, or promises. Every finished deliverable comes with its clickable link or full file path.

## Guarded standalone safety rule

Quick standalone requests (like rewriting one headline or checking 20 search terms) should be answered fast without forcing a full multi-step build. Before giving any Google Ads recommendation, always check `.ppcio/memory/` and `data/live/` if they exist in the workspace: never suggest keyword, bid, or budget cuts when tracking is marked broken, never pause a protected winning campaign, and never judge performance on fewer than 2 expected leads. When a quick check exposes a deeper problem (broken tracking, ad-to-site mismatch, or weak landing page), fix the immediate question first and offer the matching full end-to-end workflow in one plain sentence.
