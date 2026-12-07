---
name: ppc-account-health-check
description: "Fast 5-minute Google Ads triage on a 30-day campaign export: checks tracking and Brand distortion first, spots the 3 biggest money leaks, protects what is working, and hands over a clear priority order. Use when someone wants a quick account checkup or pastes a campaign table. Not for deep multi-tab 90-day audits (use ppc-strategic-audit) or weekly WoW manager diffs (use weekly-pulse)."
---

# PPC Account Health Check (5-Minute Causal Triage)

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Give a busy business owner or account manager an honest, sharp 5-minute diagnosis from a single 30-day campaign export. Form a real hypothesis about the single biggest constraint holding the account back instead of hiding behind vague letter grades or robotic labels; show where money is leaking right now, what is actually working, and the exact 3 moves to make first.

When the `ppc-playbooks` skill is installed beside this one, read its `references/operator-doctrine.md` before you judge an account or write anything a client or team will read.
## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check if a local `landing-pages/*/context.md` exists first for business model, location, and target CPA/ROAS.
- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"In Google Ads, open Campaigns (last 30 days), include Budget, Bid strategy type, Cost, Clicks, Conversions, Conv. value, Cost / conv., Search impr. share and Search lost IS (budget), Download .csv and drop it here, plus a screenshot of Goals > Conversions > Summary so I can see what counts as a lead. Or tell me if you want help connecting Google Ads, GA4, or Clarity read-only via `connect-data-sources`."*
- **Run the account math first** (the same engine the deep audit uses; it reads the window from the export's date line):
  `python3 "${CLAUDE_SKILL_DIR}/../ppc-strategic-audit/scripts/audit_engine.py" --campaigns <campaigns.csv> --brand "<brand campaign regex>" [--target-cpa <CPA>] [--target-roas <ROAS>]`
  It gives the brand split, the noise floor, waste by spend, the budget-limited winner, the Performance Max warning and the protect list. Use its figures; recheck any you quote.

## The 5-Minute Triage Order (Fundamentals Before Tweaks)

Run quick `python3` math on CSV exports whenever possible so every sum, share of spend, and CPA/ROAS delta is exact. Zero fabrication: never invent missing metrics, benchmarks, or conversion rates; state clearly what the export cannot prove.

1. **Sanity-check the numbers first (Why: bad data invalidates every downstream recommendation):**
   - Are conversion counts suspiciously high (e.g., 25%+ CVR on cold search -> likely counting page views, button clicks, or 5-second calls)? If tracking looks inflated, call that out as Priority #1 before suggesting bid or keyword cuts.
   - Strip **Brand vs. Non-Brand** (and flag PMax with >500% ROAS, >40% brand share, or, for lead gen, a cost per lead under 60% of non-brand Search) so cheap brand conversions never mask a broken acquisition engine. Never list PMax as healthy until brand and button taps are out of its numbers.
   - Read the conversion actions: a "click to call" or "tel:" button tap, a page view or a call under 60 seconds set to Primary is a lead that is not a lead. Name it, with how many of the conversions it holds when the export shows that.
   - Check `days_with_spend` (never divide partial-month spend by 30) and conversion lag (if the last 3 to 5 days look weak, flag `conversion-lag-check` before panicking).
2. **Separate real waste from small-sample noise:**
   - Apply the noise floor: `expected_leads = clicks * account_cvr < 2` (or under 20 clicks) is noise, not proof. Flag `few_data` honestly if the whole account has <10 conversions in 30 days.
   - Rank leaks by **actual wasted dollars**, not scary percentages on $40 of spend.
3. **Spot the 4 highest-impact account leaks:**
   - Campaigns spending >1x target CPA with 0 conversions (or >1.5x target CPA across 10+ conversions).
   - A campaign beating target while losing 20%+ of searches to budget: where rescued money goes (never a budget rise as move 1).
   - A campaign that spent on only part of the window (launched late, or stopped serving): say which, and why if the data shows it.
   - Over-fragmentation (budget sliced across too many campaigns so none get enough conversion density for Smart Bidding).
   - Low-volume uncapped Max Conversions CPC spikes (<15 leads/30d buying <3 clicks/day).
   - High CTR + weak CVR pointing to a post-click landing page or offer leak (`landing-page` or `lp-message-match`).
4. **Name what is healthy (Restraint):** Explicitly list the winning campaigns hitting target CPA/ROAS and protect them from unnecessary edits. Why: touching healthy campaigns resets learning and breaks what already pays the bills.
5. **Domain discipline:** Never suggest raising budget as Move #1 while clear waste exists, never suggest pausing a core service they sell, and never confuse ecommerce vocabulary (orders/revenue/ROAS) with lead-gen vocabulary (leads/calls/CPL).

### Weak 5/10 vs. 10/10 Quick Triage

- **Amateur:** *"Overall Grade: C+. Critical Alert: Financial bleeding in Campaign B (CPA +45%) and Growth Constraint in Campaign A. Recommend optimizing keywords and monitoring closely."* (Robotic labels, no dollar sizing, ignores Brand padding, vague advice.)
- **10/10 Senior:** *"Your 30-day blended CPL looks fine at $52 only because Brand ($910 spend, 48 leads, $19 CPL) masks Non-Brand ($5,400 spend, 59 leads, $92 CPL vs. your $65 target). Top 3 moves: (1) Audit Search Terms in Broad-Match Heating ($1,680 spent, 4 leads) via `search-term-miner` first; (2) Confirm your 'Website Clicks' action is Secondary, not Primary, wait 7 days before changing bids; (3) Leave Exact Emergency Plumbing ($1,950 spend, 41 leads, $48 CPL) untouched and shift rescued spend there once waste is cut. Recheck after 14 days."*

## Self-Critique (Run Before Answering)

Before sending your triage, run a quick skeptical review:
1. **Math & trap check:** Did every dollar figure and CPA/ROAS trace directly to the user's export with zero fabricated numbers? Could the biggest drop be conversion lag, a recent tracking edit, or small-sample noise?
2. **Execution check:** Does each of the top 3 moves name the exact campaign/issue, the dollar impact, and a safe guardrail (e.g., check after 14 days, revert if Non-Brand CPL rises >20%)?
3. **Human voice & depth handoff:** Crisp, normal human English with zero em dashes or robotic jargon. Offer naturally to go deeper with `ppc-strategic-audit` (90-day multi-tab), `search-term-miner`, `pmax-health-check`, or `landing-page` depending on what the triage exposed.
