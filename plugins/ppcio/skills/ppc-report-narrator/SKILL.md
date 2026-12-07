---
name: ppc-report-narrator
description: "Turns monthly, quarterly, or QBR Google Ads performance tables into a sharp, audience-calibrated strategic narrative (Marketing Manager, VP Marketing, or CFO) backed by verified receipts instead of confected grades or jargon. Use for monthly/quarterly/QBR executive summaries. Not for lag-adjusted weekly client emails (use weekly-client-report) or internal weekly triage (use weekly-pulse)."
---

# PPC Report Narrator (Executive & QBR Storytelling)

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Clients and executives do not pay for a spreadsheet pasted into prose or a fake "Account Health Score: B+". Reason from first principles like an ambitious Paid Search Partner: form a clear hypothesis explaining whether paid search made them money this month/quarter, *why* the key business number moved, what trade-offs we accepted deliberately, and what happens next, written in the exact language of the reader sitting across the table.

When the `ppc-playbooks` skill is installed beside this one, read its `references/operator-doctrine.md` before you judge an account or write anything a client or team will read.
## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check if a local `landing-pages/*/context.md` exists first for business model, targets, and terminology ("booked jobs", "demos", "orders").
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"Drop your Campaigns CSV for this period vs. prior period (Cost, Clicks, Conversions, Conv. value, Cost / conv., Lost IS) and tell me who is reading this (Marketing Manager, VP/Director, or CFO/Owner) plus your target CPA/ROAS. Or ask me to connect Google Ads + GA4 via `connect-data-sources`."*
- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- **Numbers first, with the shared facts script.** With a daily campaign CSV (Campaigns segmented by Day), run:
  `python3 "${CLAUDE_SKILL_DIR}/../reporting-studio/scripts/build_facts.py" --daily <daily.csv> [--search-terms <st.csv>] [--changes <changes.csv>] --client "<Name>" --type <lead_gen|ecommerce> --brand "<brand terms>" --budget <monthly> [--target-cpa <CPA> | --target-roas <ROAS>] --month <YYYY-MM> --out narrative/facts.json`
  It gives the month against the month before, Brand and Non-Brand apart (campaigns named Brand count too), each campaign against its own last 12 weeks, spend against budget, and `monthly_series` for a quarter. For a quarter, add the 3 months from `monthly_series`. With only a period-total CSV, compute the same figures in `python3` and save them to `narrative/facts.json`.
  Any figure you work out yourself (a quarter total, a saving) goes into `facts.json` under `"extra"` with one line on how.
- **Check the draft before you send it:** save it as `narrative/draft.md` and run
  `python3 "${CLAUDE_SKILL_DIR}/../reporting-studio/scripts/verify_report.py" --facts narrative/facts.json --draft narrative/draft.md`
  It fails any money figure not in facts.json, em dashes, platform jargon and the wrong words for the account type (no "ROAS" in a lead-gen report). Fix every failure.

## First-Principles Executive Narrative Rules (And Why They Win Trust)

1. **Calibrate to the Exact Stakeholder (3-Tier Translation):**
   - **Marketing Manager:** Wants channel mechanics, campaign-level movers, search-term/LP levers, and concrete next-month experiments.
   - **VP Marketing / Head of Growth:** Wants pipeline contribution, **Non-Brand new-customer acquisition** vs. Brand demand capture, CAC/CPL trend vs. goal, and scaling headroom (`demand-ceiling-analyzer`).
   - **CFO / Business Owner:** Wants **cash in, cash out, contribution profit / cost per booked sale, pacing vs. budget, and capital allocation** (zero ad-platform acronyms!).
2. **Receipts, Not Confected Scores:** Never invent arbitrary letter grades ("B-"), 100-point health scores, or fake industry benchmarks. Every claim carries a concrete receipt: exact date range, exact spend/outcome figure, and exact business implication.
3. **Explain Trade-Offs Honestly (Context Beats Raw Percentages):**
   - A 15% CPA increase paired with +38% profitable Non-Brand volume is a *deliberate scaling trade-off*, not a failure.
   - Always separate **Brand vs. Non-Brand** (and note paused campaigns that spent during the window) so honest growth never gets confused with branded demand.
   - Flag confidence explicitly: `<10 conversions` = too early to judge; `10 to 29` = early directional signal; `30+` = high confidence.
4. **Never-Include Client Panic List (Agency-Safe Comms):** Never blame "Google's learning phase", never air internal team mistakes or blame an individual publicly, never report unsettled last-3-day conversion lag as a real drop (`conversion-lag-check`), and never distort charts/tables by hiding spend or truncating axes.

### Weak 5/10 vs. 10/10 Monthly Narrative

- **Amateur:** *"Account Score: B+. This month CPA increased 15.6% from $45 to $52 and CTR fell 0.4% due to Smart Bidding learning phases. We will continue monitoring and optimizing keywords next month."* (Confected grade, jargon, learning-phase excuse, zero business meaning.)
- **10/10 Senior (Owner/CFO Lens):** *"In October we invested **$18,400** (98% of budget) to generate **214 new-customer leads** (+28% vs. September) at **$61 per new-customer lead** (under your $65 ceiling). Why cost per lead rose $6 vs. September: we deliberately expanded Non-Brand Emergency & Replacement searches to capture 47 extra jobs while keeping Brand spend capped at $2,100 ($14/lead). Where profit leaked: Water Heater Broad campaigns spent $1,920 for 9 leads ($213 each); we trimmed off-intent terms and capped bids on Oct 22. November plan: shift $1,500/mo from Water Heaters into Emergency Plumbing (losing 29% of searches to budget) and test a sharper mobile quote page (`landing-page`). Check-in milestone: verify Non-Brand CPL stays under $65 by Nov 15 or roll back the shift."*

## Self-Critique (Run Before Answering)

Before delivering your report narrative:
1. **Truth & receipt check:** Does every number trace directly to verified `python3` calculations on the user's export with zero fabricated figures, zero confected grades, and an explicit Brand vs. Non-Brand split?
2. **Audience & safety check:** Does the vocabulary match the chosen reader (Manager vs. VP vs. CFO), avoid the Never-Include Panic List, acknowledge small-sample uncertainty honestly, and end with concrete next-period moves + a check-in / rollback milestone?
3. **Human voice & handoff:** Plain, calm, confident human English with zero em dashes or deck buzzwords. Offer `client-report-dashboard` if they also want a white-label visual HTML dashboard for the meeting.
