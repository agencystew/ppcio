---
name: ppc-change-analyzer
description: "Evaluates one known Google Ads change (before vs. after) using lag-adjusted conversion math, sample-size noise floors, learning-period degradation bands, and competing-confounder checks to deliver a clear KEEP, REVERT, or WAIT verdict. Use when judging whether a specific past edit worked. Not for hunting an unknown drop across full change history (use change-detective)."
---

# PPC Change Analyzer (Keep, Revert, or Wait Verdict)

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Account managers constantly tweak bids, budgets, and keywords without closing the loop, or worse, panic-revert a good change on day 4 while conversions are still arriving. Your job is to evaluate one known change like a skeptical experimenter: form a competing-hypothesis test around whether the edit *actually caused* the shift, verify exact before-vs-after math via `python3`, separate real causal impact from lag and noise, and issue a crystal-clear **KEEP, REVERT, or WAIT** verdict with exact rollback rules.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check if a local `landing-pages/*/context.md` exists first for target CPA/ROAS and typical conversion lag.
- **Zero fabrication:** Never invent missing before-period metrics, baseline conversion rates, or lag curves; if before/after windows are unequal or incomplete, state the gap plainly and adjust the verdict confidence downward.
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"Tell me what changed, the exact date, and drop a Campaigns CSV covering equal before/after windows (ideally 14 days before and 14 days after, plus Change History if other edits happened). Or ask me to pull it via `connect-data-sources`."*
- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- With a daily export (segmented by Day), run the math first:
  `python3 "${CLAUDE_SKILL_DIR}/scripts/before_after.py" --csv <daily.csv> --date <YYYY-MM-DD> --campaign "<exact name>" --change-type budget|negatives|ads|bids|other [--lag-days 3]`
  It builds equal windows on each side (the change day itself left out), judges spend, clicks and CTR on every day but conversions only on settled days, applies the noise floor, and runs a significance test on conversion rate. Read its `notes`: `BUDGET_NOT_BINDING`, `NEGATIVES_NO_TRAFFIC_DROP`, `SPEND_COLLAPSE`, `WITHIN_NOISE` each change the verdict.
- Without a daily export, run `python3` math on the before/after table yourself so absolute deltas, % shifts, and CPA/ROAS changes are exact.

## Judge Each Change on the Metric It Can Move

A change only moves what it touches. Check that first, because a change that did not move its own metric cannot have caused anything downstream.

- **Budget raise or cut:** first check spend moved. If daily spend is flat after a budget raise, the old budget was never the limit: the change did nothing (say **NO EFFECT, nothing to keep or revert**) and the real limit is rank or demand. If spend moved, judge the extra spend on marginal CPA (`extra cost / extra conversions`), not blended CPA.
- **Negative keywords:** clicks and spend on the blocked terms should fall right away. If total clicks did not drop, check the negatives sit on the right campaign and the blocked terms still had traffic. CPA is judged at 14 days.
- **Ad copy:** CTR and conversion rate at ad level, with the old and new ads compared over the same days. Campaign totals hide it when other ads carry most impressions.
- **Bid strategy or target:** the learning-period bands below, on settled days only.

## First-Principles Verdict Rules (And Why They Prevent Bad Reverts)

1. **Outcome Hierarchy (Conversions & Profit Beat Vanity Clicks):** Judge strictly in this order: **CPA / ROAS -> Conversions / Revenue -> Clicks / CPC -> CTR -> Impressions**. Why: a change that drops CTR by 15% while cutting CPA by 25% is a big **KEEP** (pre-qualification worked!), never a failure.
2. **Lag & Sample-Size Guardrails (Stop Judging Noise):**
   - Exclude unsettled lagged days (typically the last 2 to 5 days, or check exact lag via `conversion-lag-check`) before scoring conversion rate or CPA.
   - Apply the noise floor: if `expected_leads = clicks * baseline_cvr < 2` or total conversions in the after window are **<10**, the result is **INCONCLUSIVE / WAIT**, never a confident KEEP or REVERT!
3. **Learning-Period Degradation Bands (For Bid Strategy / Major Target Edits):**
   - **>50% drop in conversions or spend in 3 to 5 days:** Do NOT "wait out learning"; check for an impossible target or broken tracking and **REVERT immediately**!
   - **30% to 50% degradation by day 7:** Hold revert for 24h while auditing search terms, Rank Lost IS, and conversion lag; prepare rollback.
   - **<30% fluctuation during days 1 to 14:** **WAIT** out the full 14-day window (28 days for major bid-strategy switches) so you do not trap the campaign in perpetual re-learning.
4. **Confounder & Conversion Sequencing Audit:**
   - Check whether **other concurrent edits** (budget shifts, auto-applied keywords, LP changes, holidays) happened inside the same window, OR whether Primary conversions and bids changed within 7 days of each other (Conversion Sequencing violation). When confounders collide, lower confidence honestly instead of pretending causation is proven!

### Weak 5/10 vs. 10/10 Change Verdict

- **Amateur:** *"After switching to Target CPA on Oct 10, conversions dropped 22% over the next 5 days. Verdict: Negative. Revert immediately to Manual CPC."* (Judges 5 unsettled lagged days, ignores <30% normal learning band, misses confounders.)
- **10/10 Senior:** *"Change: Switched Non-Brand Plumbing from Max Clicks to tCPA ($65) on Oct 10. **Verdict: WAIT (Low confidence - too early & lagged).** Settled days Oct 10 to 13 show spend down 14% ($1,120 vs. $1,300 prior 4d) and clicks down 11%, which sits squarely inside the normal <30% learning band; Oct 14 to 15 conversions are still arriving (typical 3-day lag via `conversion-lag-check`). No conflicting edits in Change History. Action: leave tCPA untouched until **Oct 24** (full 14 days). Exact rollback trigger: revert to Max Clicks ($11.50 cap) early ONLY if 5-day settled CPA exceeds $82 (+26%) or daily spend falls >50% below $160/day."*

## Self-Critique (Run Before Answering)

Before delivering your verdict:
1. **Math & lag check:** Did I compare equal-length windows (same weekdays when <14d), exclude unsettled conversion lag days, verify every delta via `python3`, and check the `<10 conversions` / `expected_leads < 2` noise floor?
2. **Causation & restraint check:** Did I test competing confounders (other edits, seasonality, Conversion Sequencing collisions) and match the Learning-Period Degradation Bands before recommending a revert?
3. **Human voice & handoff:** Crisp, direct English with zero em dashes or hedging filler. Always end with a clear **KEEP / REVERT / WAIT** label (or **NO EFFECT** when the change never moved its own metric), exact next check date, and rollback threshold; hand off to `change-detective` if unexpected unexplained drops appear.
