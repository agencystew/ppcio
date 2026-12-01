# PPC.io

PPC.io gives your AI agent the skills of a senior Google Ads, reporting and landing page team. It works in **Claude Code**, **Cursor**, **Codex**, **Antigravity**, **Windsurf** and **Gemini CLI**.

Talk to it like you would talk to that team. Send a website or a Google Ads export, and it does the work:

- **More enquiries from the page your ads send people to.** It studies your page and your local competitors like your buyers do, then builds a finished, on-brand page you can put live today.
- **Less wasted ad spend.** It finds the searches, ads and settings that cost money and bring no leads, checks which leads were real, and says exactly what to change in Google Ads.
- **Client reports that look like your own work.** Reports in your brand or your client's, from their real numbers, with a plain diagnosis and the one decision the client must make.
- **Real profit from your ads.** It compares what Google Ads and Meta claim with the revenue in your shop or CRM, optimizes Merchant Center product feeds, and checks whether a geo holdout test has enough volume before you spend.
- **Stronger offers, fresh creative, and clean launches.** Check your unit margins before building a new offer, spot fatiguing ads early to write new hooks and short video scripts, or export a budget-sized Google Ads Editor launch file.
- **Checks that work while you sleep.** Connect Google Ads live (direct API or a 60-second daily script bridge) and local checks watch your accounts every morning at zero AI cost, catching silent setting drift, broken mobile landing pages, and wasted spend in your Morning Inbox. Tailored automatically for solo business owners, in-house marketers, or agencies.
- **Ready-to-paste Google Ads scripts and deep PPC playbooks**, for when you want to do it yourself.
---

## Install in 2 Lines (Claude Code - Recommended)

Claude Code gives the fullest experience (parallel specialist agents, zero-friction permissions, and live preview). In Claude Code (the **Code** tab in Claude Desktop, or terminal), run:

```
/plugin marketplace add https://github.com/agencystew/ppcio.git
/plugin install ppcio@ppcio
```

Start a new chat and ask:

```
what can PPC.io do for me?
```

Give it a real job in your own words: rebuild a landing page, audit an account, check what your ads really made, or build your client reports.

If you have a PPC.io Pro licence key (starts with `PPCIO-`), paste it into the chat at any time.

---

## Install in 1 Line (Cursor, Codex, Antigravity, Windsurf & Gemini CLI)

Paste this single line into your terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh
```

It clones PPC.io into `~/.ppcio/kit`, installs PPC.io into every AI tool detected on your machine (`~/.cursor/skills`, `~/.agents/skills` for Codex, `~/.gemini/antigravity/skills`, `~/.codeium/windsurf/skills`, `~/.gemini/skills`), and prepares the browser checker automatically.

Open your AI tool in any project folder and ask: `what can PPC.io do for me?`
Re-run the same command any time to pull updates.

---

## Your first 5 minutes: 5 prompts to try

You never have to look up a workflow name. Just type any of these in plain English:

1. **Rebuild your landing page:** *"Rebuild https://mybusiness.com for my Google Ads traffic."* It studies your buyers and competitors, then builds and checks a finished page in your brand.
2. **Exact Google Ads Waste & Brand Check:** Drop any 90-day Campaigns or Search Terms CSV and say *"Audit this account, separate Brand from Non-Brand, and show me where money is leaking."*
3. **30-Second Quick CRO Rewrite:** *"Compare my Google Ads against my landing page opening and rewrite the headline without inventing claims."*
4. **Your client report:** Drop a Google Ads export and say *"Build the report I send this client for the month."* You get one finished report in your brand or the client's, with every figure checked against the data.
5. **Your Monday triage (agencies and in-house teams):** Drop an export with all your accounts and say *"Which of my accounts need me this week, and what do I fix first?"* You get one table for the week, the faults checked against the data, and each false alarm marked as false.

*(Also works for **Agency Batch Mode**: "Run audits and new pages for these 5 client URLs", **Thank-you/quiz funnels**, and **Conversion Lag / Change Detection** when leads dip.)*

## Run your agency on it

Set these up once and run them every week. Most agencies change a few rules to fit how they work: every skill is plain text you can fork and edit.

- **Agency pulse:** every account on one page each Monday, false alerts filtered out.
- **Client reporting system:** a report for each client in their brand, from their real numbers, plus a weekly email and a portal.
- **Call notes and account book:** paste a call transcript and it files every promise, writes the follow-up email and preps your next call.
- **Checks while you sleep:** morning checks, a grade for each change 14 days later, a short list to approve.
- **Agency sales:** a sales brief from one prospect URL, and an audit turned into a pitch deck in your colours.
- **Your own process as a skill:** describe how your team does a task and it builds a skill that does it your way.


## Every postclick prompt, open

`plugins/ppcio/skills/landing-page/postclick/` holds the 53 prompts that ran [postclick](https://postclick.ppc.io), word for word: 24 audit experts, the 27-prompt build team (brief, art direction, copy, images, sections, critic, fact check, thank-you pages and funnels) and the A/B test forge. Its README says what each one does and where the kit uses it.

---

## Free vs. PPC.io Pro

| Capability | Free | PPC.io Pro |
|---|---|---|
| Quick CRO workflows & all 6 paid-search CRO playbooks | ✓ | ✓ |
| Every Google Ads, reporting, agency and quick-CRO skill, with the scripts and playbooks | ✓ | ✓ |
| First look at your page (first 3 buyer blockers in ~2 min) | ✓ | ✓ |
| Full 14-angle landing page audit | 1 website | Unlimited websites |
| 9-style board, full custom page build, fresh review loop & go-live zip | | ✓ |
| Agency batch mode (multiple clients in parallel) | | ✓ |
| Full 322-page graded style library (144 niches) | Best page per niche | All 322 pages |

---

## Requirements & Privacy

- **Platform:** macOS or Linux (Windows via WSL). Node.js and the headless Chromium page checker install automatically on first run (about 1 minute), with nothing to configure manually.
- **Privacy:** Everything runs locally on your computer inside your own AI tool. Your client pages, copy, and Google Ads CSV exports are never sent to PPC.io servers. With a Pro licence key, the 322-page style library downloads once from PPC.io; that request sends only your licence key.
- **If your AI app stops mid-run** (a usage limit, a closed laptop): open a new chat in the same folder and say *"carry on with my landing page"*. The kit reads the files it already wrote and starts at the step it stopped on.
- **The style library** holds screenshots of public landing pages, graded for study and inspiration. PPC.io does not copy their words, logos or photos into your page. If you own a page in the library and want it removed, email support@ppc.io and we take it out in the next update.

## Updates

Every update raises the version number and adds a line to `plugins/ppcio/CHANGELOG.md` that says what changed.

- **Claude Code:** Type `/plugin`, open **Marketplaces**, select `ppcio`, and enable auto-update (or ask *"update PPC.io"*).
- **Other AI tools:** Re-run `curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh`.

