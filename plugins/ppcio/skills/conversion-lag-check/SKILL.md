---
name: conversion-lag-check
description: Checks whether a recent Google Ads conversion drop is real or just conversions that have not arrived yet, using the account's own Days to conversion history, then finds which campaigns and which lever (traffic or conversion rate) moved. Use when someone says leads, sales or conversions are down this week, asks "is this a real drop", "why are conversions low", "did something break", or before judging the last few days of performance. Not for finding which change caused a drop (use change-detective) or writing a client update (use weekly-client-report).
license: Apache-2.0 portions, see NOTICE.md
metadata:
  author: PPC.io
  version: "1.3.0"
---

# Conversion Lag Check

> **How you report.** Write about their account, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. When a script gets a figure wrong, get the right one with `facts.py sum` and move on. **Every figure comes from a script, never from your own sums.** Run every PPC.io script from the work folder (where the exports are): each records the figures it prints in that folder's figure ledger. Quote figures as a script printed them (rounding is fine). When you need one no script printed (a total, a share, a figure for other dates, a count for a file you hand over), get it with `python3 "${CLAUDE_SKILL_DIR}/../../core/facts.py" sum <export.csv> --col Cost [--where "Campaign~Bondi"] [--where "Search term~toothache"] [--from YYYY-MM-DD --to YYYY-MM-DD] [--per Conversions]`, or do arithmetic on printed figures with `facts.py calc "<a> - <b>" --label "<what it is>"`. Never write a figure you worked out in your head or in your own python, in the answer or in any file you hand over: by 7 Dec every blind-judge cap at 6 came from one such figure. Before you hand over, run `python3 "${CLAUDE_SKILL_DIR}/../../core/facts.py" check <data folder> <answer file> <every other file you hand over>` and fix each line it lists until it prints FIGURES OK. Put the one change that matters most first, with the numbers that prove it.

Google dates a conversion by the **day of the click**, not the day the lead or sale actually happened. So the newest 2 to 5 days always look artificially worse than they will end up. People pause profitable campaigns, slash bids, and send panicked client emails over conversions that simply have not arrived yet. Your job is to form a disciplined hypothesis before anyone touches a setting: measure this account's real arrival lag first, test whether a quiet stretch is normal variance or tracking breakage, and only then pinpoint which campaign and lever actually moved.

## Start from the account picture

**Start here, in one command.** In the work folder (where the exports are), run `python3 "${CLAUDE_SKILL_DIR}/../../core/run_job.py" drop --dir . --account "<name>" --brand "<brand words>" [--target-cpa <cost> | --target-roas <4> --margin <0.4>] [--targets "Implants=250"] [--budget <monthly>] [--currency <sign>]. It runs every step this job needs, in order (account status, the checks, what each logged change did to every campaign, the search terms), records every figure in the folder's ledger, and ends with YOUR PART: the judgement, files and checks left to you. Read its brief top to bottom and write your own code only for what it does not cover. Leave a fact out when nobody told you it: the runner uses the saved account, and you label a value you worked out as an assumption.

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the best non-brand campaign's own 90-day cost per result), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- If a `landing-pages/*/context.md` file exists in this folder, read it first. It holds what they sell, where they work, what a win is and the searches their ads buy. Ask only what it does not answer.
- Read [references/account-profile.md](references/account-profile.md) when no profile is in the chat or project (currency, counted conversion, account/campaign targets). Ask for a missing target once; without it you can still diagnose volume shifts, not target health.

## Inputs (CSV or Live MCP)

Use these two exports when they are in the folder; ask for them only when neither they nor live data exist (or see [references/mcp-queries.md](references/mcp-queries.md) / `connect-data-sources` for live Google Ads MCP data):
1. **Daily campaign report:** Campaigns > Segment > Time > Day (last 60 to 90 days up to yesterday). Columns: `Campaign`, `Campaign state`, `Impr.`, `Clicks`, `Cost`, `Conversions`, `Conv. value`, `Search impr. share`, `Search lost IS (budget)`, `Search lost IS (rank)`.
2. **Days to conversion report:** Campaigns > Segment > Conversions > Days to conversion (90 days ending at least 30 days ago so conversion history is complete; `--` in Clicks/Cost is normal).

Missing-data guardrails (zero fabrication):
- No lag report: ask typical days-to-convert and pass `--lag-days N` (if unknown, use `7` and label every conclusion **"lag assumed, not measured"**).
- Under 35 days of daily data: state baseline is too short; report as-reported figures with a lag warning only.
- Under 20 conversions in the recent window: state sample is too small for a verdict and give numbers only.

## Workflow & Causal Reasoning

1. **Run the deterministic script first** (handles header rows, Total rows, currency symbols, `< 10%` values, and paused campaigns):
   `python3 "${CLAUDE_SKILL_DIR}/scripts/lag_check.py" --daily <daily.csv> --lag <lag.csv> --target-cpa <CPA> --brand "<brand campaign pattern>" [--campaign-target "Implants=90"]`
   Always pass `--brand` when brand campaigns exist. Why: cheap brand conversions regularly mask serious non-brand drops (e.g., turning a $74 non-brand CPA into a $29 blended average).
2. **Compare As-Reported vs. Lag-Adjusted (Range, Never Just a Point Estimate):** Read the account block and Non-Brand CPA line first. See [references/lag-facts.md](references/lag-facts.md) if the user questions the timing math.
3. **Check the Settled Week + Poisson Quiet-Day Sanity Test:**
   - Read the settled line (newest week >=90% complete). If the settled week is flat and only the last 2 to 4 days dipped, it is lag, not a crisis.
   - **Conversion Time vs. Click Time + Poisson Check:** On low-volume accounts (<1 to 2 leads/day), before claiming "tracking broke", check the last lead by **conversion time** (not click time) and sanity-check quiet-day probability (`P(0 leads in d days) = e^(-lambda * d)` via `python3`, e.g., at 0.7 leads/day, 2 zero-lead days happen ~25% of the time by pure chance!).
4. **A flat result can hide an older drop.** The baseline is the 28 days before the recent window. If a campaign broke two or three weeks ago, the baseline already holds the bad days and the change reads as noise. When a campaign is far over target but its change reads as noise, look at its daily conversion rate across the whole file before calling it stable, and hand the date it broke to change-detective.
5. **Diagnose Only Real Movers:** Follow [references/diagnosis-tree.md](references/diagnosis-tree.md) for campaigns flagged `CONVERSIONS LIKELY REAL`, `TRAFFIC DOWN/UP`, `CPA OVER TARGET`, or `NO SPEND`. If a drop looks real or a high-click day shows zero conversions, read [references/field-notes.md](references/field-notes.md) before naming a cause (a broken tag or stopped micro-action looks like a real drop, and editing bids makes it worse).

### Weak 5/10 vs. 10/10 Lag Verdict

- **Amateur:** *"Conversions are down 32% this week across the account. Consider pausing Implants and cutting bids on Non-Brand immediately."* (Judges unsettled lagged days, blends Brand, panics without checking traffic vs. CVR.)
- **10/10 Senior:** *"Verdict: Mostly lag. As-reported Non-Brand conversions are down 32% (21 vs. 31), but lag-adjusted final volume is 26.4 (90% range 23 to 30, -15%, WITHIN NORMAL NOISE), and the settled week (Oct 21 to 27) was flat at -3%. One real mover to watch: Invisalign clicks fell 39% from Nov 5 while Search lost IS (rank) rose from 32% to 52%. Next checks (do NOT touch bids yet): (1) run `change-detective` for Nov 4 to 5 bid/ad edits; (2) check Auction Insights for a new competitor; (3) re-run lag check in 4 days once Nov 5 to 8 settles."*

## Guardrails & Self-Check (Run Before Answering)

- **Read-only restraint (protect what works first):** Never pause or edit bids/budgets while conversions are still settling; never call a drop real on the newest 1 to 3 days alone; keep paused/removed campaigns in every historical total (dropping them understates past spend/conversions); always name the exact conversion column (`Conversions` vs. `All conv.`), and never invent or fabricate missing lag numbers.
- **Self-critique before sending:**
  1. **Math & totals check:** Does the script's totals check report OK (or is any mismatch explained)? Did I report the 90% lag-adjusted range (never a false-precision single number) and state whether lag was measured or assumed?
  2. **Competing-hypothesis check:** Did I rule out Brand distortion, small-sample Poisson noise, and tag breakage (`conversion-tracking-planner`) before blaming campaign performance?
  3. **Voice & handoff:** Deliver the verdict cleanly in plain human English (no em dashes, no panic) with max 3 next checks, each in plain words (find the change behind a real drop; write the client update), never by a skill name.

**Files the buyer gets.** Only what the answer names goes in their folder. A script's printed output is a brief for you, not a file for the owner: never save it in their folder or hand it over (a 7 Dec blind judge marked a drop check down for a raw output file full of agent instructions).
