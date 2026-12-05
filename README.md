# PPC.io

Google Ads agents for the AI you already use. PPC.io works in **Claude Code**, **Cursor**, **Codex**, **Antigravity**, **Windsurf** and **Gemini CLI**.

Each agent does one whole job, from your website or your Google Ads account to a finished result. Skills are what the agents know. Ask for the job in your own words:

- **Rebuild a landing page.** It studies your buyers and your local competitors, then builds a finished page in your brand that you can put live today.
- **Audit an account.** It finds what limits the account this week and lists every change in order of money, with the Google Ads Editor file to make them.
- **Month-end client reports.** One report for each client, in your brand or theirs, with every figure checked against the data.
- **The Monday check.** Every account you run on one page: what broke, what to fix first, and which alerts are false.
- **What the ads really made.** What Google Ads and Meta claim, checked against the revenue in your shop or CRM.
- **Offers, creative and launches.** It checks the margin on an offer before you build it, spots tired ads early and writes new hooks, and builds the Google Ads Editor file for a launch.
- **Checks while you sleep.** Connect Google Ads read-only and local checks run every morning at no AI cost. They catch setting changes, broken mobile pages and wasted spend, and you get a short list to approve.

The free skills cover the everyday jobs: search terms, negative keywords, ad copy, PMax checks, Google Ads scripts and account audits. [PPC.io Pro](https://ppc.io/pro) adds every agent, for every client, for one payment.

---

## Install in Claude Code (2 lines)

Claude Code runs the agents best: their steps run side by side, and you see the page while it builds. In Claude Code (the **Code** tab in Claude Desktop, or the terminal), run:

```
/plugin marketplace add https://github.com/agencystew/ppcio.git
/plugin install ppcio@ppcio
```

Start a new chat and ask:

```
what can PPC.io do for me?
```

Then give it a real job: rebuild a landing page, audit an account, check what your ads really made, or build your client reports.

If you have a PPC.io Pro key (it starts with `PPCIO-`), paste it into the chat at any time.

---

## Install in other AI tools (1 line)

Paste this line into your terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh
```

It downloads PPC.io to `~/.ppcio/kit`, adds it to every AI tool it finds on your machine (`~/.cursor/skills`, `~/.agents/skills` for Codex, `~/.gemini/antigravity/skills`, `~/.codeium/windsurf/skills`, `~/.gemini/skills`), and sets up the page checker.

Open your AI tool in any project folder and ask: `what can PPC.io do for me?`
Run the same line again any time to get updates.

---

## 5 jobs to try first

You don't need to know any skill names. Type any of these:

1. **Rebuild your landing page:** *"Rebuild https://mybusiness.com for my Google Ads traffic."* It studies your buyers and competitors, then builds and checks a finished page in your brand.
2. **Find the waste:** drop a 90-day Campaigns or Search Terms CSV and say *"Audit this account, split brand from non-brand, and show me where the money goes."*
3. **Match the ad to the page:** *"Compare my Google Ads with my landing page and rewrite the headline without inventing claims."*
4. **Your client report:** drop a Google Ads export and say *"Build the report I send this client for the month."* You get one finished report in your brand or the client's, with every figure checked against the data.
5. **Your Monday check:** drop an export with all your accounts and say *"Which of my accounts need me this week, and what do I fix first?"* You get one table for the week, each fault checked against the data and each false alarm marked as false.

It also runs audits and new pages for a list of client URLs at once, builds thank-you pages and quiz funnels, and checks for conversion lag or a recent change when leads dip.

## For agencies

Set these up once and run them every week. Every skill is plain text, so you can change any rule to fit how you work.

- **Monday check:** every account on one page each Monday, with false alerts taken out.
- **Client reports:** a report for each client in their brand, from their real numbers, plus a weekly email and a portal.
- **Call notes and account book:** paste a call transcript and it files every promise, writes the follow-up email and preps your next call.
- **Checks while you sleep:** morning checks, a grade for each change 14 days later, and a short list to approve.
- **Sales:** a sales brief from one prospect URL, and an audit turned into a pitch deck in your colours.
- **Your own process as a skill:** describe how you do a task and it builds a skill that does it your way.

## Every postclick prompt, open

`plugins/ppcio/skills/landing-page/postclick/` holds the 53 prompts that ran [postclick](https://postclick.ppc.io), word for word: 24 audit experts, the 27 build prompts (brief, art direction, copy, images, sections, critic, fact check, thank-you pages and funnels) and the A/B test forge. Its README says what each one does and where PPC.io uses it.

---

## Free and PPC.io Pro

| | Free | PPC.io Pro |
|---|---|---|
| The everyday skills: search terms, negatives, ad copy, PMax, scripts, account audits | ✓ | ✓ |
| Landing page first look and full audit | 1 website | Every website |
| Landing page agent: new designs, the finished page and the go-live files | | ✓ |
| Style library of graded landing pages | Best page per niche | All 322 pages |
| Client reports agent, in your brand or the client's | | ✓ |
| Monday check across every account | | ✓ |
| What the ads really made, and which leads were junk | | ✓ |
| Checks while you sleep, live data connections, call notes | | ✓ |
| Tracking, bidding, Shopping, Quality Score and keyword workshops | | ✓ |
| 24 PPC playbooks | | ✓ |
| A 1-on-1 call with Stewart | | ✓ |
| Price | Free | One payment, see [ppc.io/pro](https://ppc.io/pro) |

---

## Requirements and privacy

- **Platform:** macOS or Linux (Windows via WSL). Node.js and the headless Chromium page checker install by themselves on the first run (about 1 minute).
- **Privacy:** everything runs on your computer, inside your own AI tool. Your client pages, copy and Google Ads data stay with you, and the Google Ads connection is read-only. With a Pro key, the Pro agents and the style library download from PPC.io, and that request sends only your key.
- **If your AI app stops mid-run** (a usage limit, a closed laptop): open a new chat in the same folder and say *"carry on with my landing page"*. PPC.io reads the files it already wrote and starts at the step it stopped on.
- **The style library** holds screenshots of public landing pages, graded for study. PPC.io doesn't copy their words, logos or photos into your page. If you own a page in the library and want it removed, email support@ppc.io and we take it out in the next update.

## Updates

Every update raises the version number and adds a line to `plugins/ppcio/CHANGELOG.md` that says what changed.

- **Claude Code:** type `/plugin`, open **Marketplaces**, select `ppcio` and turn on auto-update, or ask *"update PPC.io"*.
- **Other AI tools:** run `curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh` again.

## How this repo is built

- `plugins/ppcio/skills/start/`: the first answer and `catalog.md`.
- `plugins/ppcio/skills/landing-page/`: the landing page agent, its `references/` CRO playbooks, `steps/`, `scripts/` and `library/`.
- `plugins/ppcio/skills/google-ads-script-creator/scripts-library/`: 21 production Google Ads scripts, with client data removed.
- `plugins/ppcio/tiers.json`: which skills are free and which come with Pro.
- `plugins/ppcio/agents/`: the agent definitions (`dev/build_agents.py` syncs the 13 audit prompts).
- Keys: `node dev/mint_key.cjs <pro|team> <YYYY-MM-DD>` with the private key in `~/.config/ppc/licence-private.pem`.
