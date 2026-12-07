---
name: demand-ceiling-analyzer
description: "Diagnose whether Google Search still has profitable headroom to scale or has hit its demand ceiling using Search Impression Share, Lost IS (Budget vs. Rank), marginal CPA/ROAS curves, and SEO-PPC overlap. Use when someone asks if they can spend more on Search, why scale is stalling, or before raising budgets. Not for comparing new platforms like Meta or LinkedIn (use channel-expansion-planner)."
---

# Demand Ceiling & Marginal Scale Analyzer

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Raising Google Ads budgets blindly on a saturated Search campaign does not buy more cheap customers; it forces Smart Bidding to pay double for bottom-of-the-barrel marginal clicks and broad-match junk. Your job is to test a clear hypothesis about **where real profitable Search headroom actually exists** using impression share and marginal return math, so the business knows whether to scale Search, improve CVR/Rank first, or expand to new channels.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check if a local `landing-pages/*/context.md` exists first for business model, target CPA/ROAS, contribution margin, and geography.
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"In Google Ads, open Campaigns (last 30 to 90 days, plus a prior spend tier if you scaled recently), include Cost, Clicks, Conversions, Conv. value, Cost / conv., Search impr. share, Search lost IS (budget), and Search lost IS (rank), Download .csv and drop it here. Or ask me to help connect Google Ads + Search Console via `connect-data-sources`."*

## First-Principles Scaling Math (Average CPA Lies; Marginal CPA Decides)

Run exact arithmetic via `python3` whenever given CSV exports; never eyeball headroom or marginal return, and never fabricate industry benchmarks.

**Run the headroom math first** (script path: if `${CLAUDE_SKILL_DIR}` is empty, use the folder containing this `SKILL.md`):
`python3 "${CLAUDE_SKILL_DIR}/scripts/is_headroom.py" --csv <campaigns.csv> --days <days in export> [--brand "<brand terms>"] [--target-cpa <CPA>] [--marginal-cpc-uplift 1.3]`
It reads Google's hidden values (`< 10%`, `> 90%`, `--`) as bounds and lists them under `hidden_values` (say "under 10%", never a made-up exact figure), strips Brand, and per Non-Brand campaign gives the impressions, clicks, cost and conversions the budget missed: `missed impressions = impressions / IS x Lost IS (budget)`. The marginal CPC uplift is an assumption: say so, and show the result at 1.2 and 1.5 when the verdict flips between them. Never sum or average impression share across campaigns or days; it only weights by eligible impressions. Use a campaign-level (not daily) export.

1. **Read the 3-way Impression Share Split (Non-Brand ONLY; always strip Brand first):**
   - **High Search Lost IS (Budget) (>15% to 20%) on profitable Non-Brand campaigns:** Genuine unmet demand. Why: Google already wins the auction cheaply and simply runs out of daily budget. Scale in controlled 15% to 20% steps every 7 to 14 days while watching marginal CPA.
   - **High Search Lost IS (Rank) (>30% to 40%) with low Lost IS (Budget):** Raising budget alone will NOT spend or will spike CPC. Why: you are losing auctions on Ad Rank (Quality Score x Bid x Landing Page CVR), not budget. Fix `quality-score-repair`, `landing-page`, or `bidding-strategy-decision-tree` before adding budget.
   - **Already >=75% to 85% Search Impression Share on core Non-Brand:** You are near the auction ceiling! Squeezing out the last 10% to 15% of Search IS almost always costs 1.5x to 2.5x your average CPA.
2. **Marginal Return Check:** Compare incremental spend vs. incremental conversions across spend tiers (`Marginal CPA = Delta Cost / Delta Conversions`). Even if blended CPA looks acceptable, stop scaling Search if **marginal CPA exceeds break-even CPA** (see `ppc-playbooks/references/scaling.md` and `ppc-playbooks/references/unit-economics.md`).
3. **Check for Organic / SEO Cannibalization & Conversion Ceiling:**
   - Before pouring extra Search budget into keywords where the business already ranks Organic #1 to #3 with low competition, note the 10% to 30% organic click cannibalization risk (cross-check Search Console via `connect-data-sources`).
   - Remember: lifting landing page CVR from 3% to 4.5% (`landing-page`) expands profitable Search headroom by 50% automatically because you can afford higher Ad Rank at the same CPA.
4. **Fund winners from losers before raising the total:** If one Non-Brand campaign is budget-limited at a good CPA while another spends with zero conversions (`zero_conversion_campaigns`) or runs over 1.5x target, move that money first. The buyer gets more leads at the same total spend, which beats any budget raise.
5. **Small-sample & restraint discipline:** Never judge headroom on <20 clicks or <10 conversions, never raise an unspent budget, and never recommend raising spend on a leaking account before waste is cut (`ppc-strategic-audit`).

### Weak 5/10 vs. 10/10 Scaling Verdict

- **Amateur:** *"Your Search Impression Share is 58%, so you have 42% room to grow. Double your daily budget to capture the rest!"* (Ignores whether the 42% loss is Rank vs. Budget, ignores Brand padding, ignores marginal CPC spike.)
- **10/10 Senior:** *"Non-Brand Core Search sits at 58% IS, with 34% Lost IS (Rank) and only 8% Lost IS (Budget), at $64 CPA vs. $70 target. Doubling budget will barely spend or will inflate CPCs. True budget headroom right now is only ~$450/mo (+12%). To open another $3,000/mo of profitable Search volume: (1) raise LP mobile CVR from 2.1% to 3.5%+ (`landing-page`), (2) fix 4 spend-carrying keywords with Below Average Ad Relevance (`quality-score-repair`), and (3) step tCPA up 10% for 14 days only after tracking/LP wins land; revert if marginal CPA crosses $75."*

## Self-Critique (Run Before Answering)

Before delivering your ceiling verdict, challenge your own math and assumptions:
1. **Trap & math check:** Did I strip Brand campaigns before judging Search IS? Did I verify Budget-lost vs. Rank-lost separately with exact math and zero invented benchmarks? Could recent lag (`conversion-lag-check`) make marginal CPA look artificially worse?
2. **Guardrail check:** Does the scaling plan use controlled 15% to 20% budget/target steps with a clear 14-day marginal CPA rollback threshold?
3. **Human voice & handoff:** Crisp, direct English with zero em dashes. Route to `channel-expansion-planner` ONLY when core Non-Brand Search is genuinely capped, or to `landing-page` / `quality-score-repair` when Rank/CVR is the true bottleneck.
