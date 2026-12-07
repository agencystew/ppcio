---
name: pmax-health-check
description: "Diagnose whether Performance Max is generating real incremental conversions or cannibalizing Brand Search and remarketing, quantify true non-brand economics, and deliver a clear Keep, Fix, or Kill verdict (plus Standard Shopping migration path when appropriate). Use when someone shares PMax data or asks whether PMax is working. Not for general Search-only audits (use ppc-strategic-audit)."
---

# Performance Max (PMax) Health Check

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Performance Max reporting is built to look flattering. Your job is to separate **real incremental profit** from **attribution theater** (stealing cheap Brand Search clicks, harvesting remarketing, or chasing junk lead forms) and give the advertiser an honest **Keep, Fix, or Kill** decision backed by real arithmetic.

When the `ppc-playbooks` skill is installed beside this one, read its `references/operator-doctrine.md` before you judge an account or write anything a client or team will read.
## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Check for a local `landing-pages/*/context.md` first for business model (ecommerce vs. lead gen vs. local SMB vs. B2B), margins, and target CPA/ROAS.
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"In Google Ads, open Campaigns (last 30 to 90 days, ideally comparing pre-PMax vs. post-PMax), include Campaign type, Cost, Conversions, Conv. value, and Conv. value / cost, Download .csv and drop it here, plus the PMax search terms and its Channel performance report. For lead gen, also the PMax row split by Segment > Conversions > Conversion action, so I can see which conversions are real leads. Or ask me to help pull it via `connect-data-sources`."*
- **Run the deterministic incremental ROAS calculator first:**
  `python3 "${CLAUDE_SKILL_DIR}/scripts/pmax_check.py" --campaigns <campaigns.csv> --search-terms <pmax_terms.csv> --brand-pattern "<brand regex>" [--break-even-roas <ROAS>] [--target-cpa <CPA>]`
  It deterministically subtracts Brand spend and value, flags Paused-Brand illusions, and prints exact True Incremental Non-Brand ROAS/CPA.
  To see the Shopping, Display and Video split every week, give them the Google Ads script at `${CLAUDE_SKILL_DIR}/../google-ads-script-creator/scripts-library/21-pmax-insight-engine.js` (pasted into Tools > Scripts).
  For lead gen add `--lead-conversions <PMax conversions from forms and real calls only> --days <days in the export>`: a call-button tap or page view counted as a conversion makes PMax look several times cheaper than it is, and brand stripping alone does not show it. Add `--channels <channel report.csv>` to see how much went to Display and YouTube. When a CRM export exists, the cost per qualified lead from `lead-gen-quality` is the final word on PMax, above any figure from Google.

## First-Principles PMax Diagnostic (Challenge Assumptions First)

Run exact calculations via `python3` on CSV exports; never eyeball incremental ROAS or brand shares.

1. **Qualification & Business-Model Reality Check:**
   - **Lead Gen WITHOUT verified CRM / Offline Conversion Import (SQL/Closed-Won):** High risk of spam/junk form optimization on Display and YouTube. Even if the campaign is already running, **quantify the real damage** (`surface CPA / real close rate = true customer cost`, e.g., $50 form CPL at 5% close rate = $1,000 true acquisition cost vs. Search at $200) rather than just saying "stop PMax."
   - **Local trades / urgent SMBs (<30 real leads/mo):** Standard Search + Local Services Ads almost always beat PMax because PMax burns thin budgets on low-intent placements.
   - **B2B sales cycles:** 3+ months = high risk; 6+ months = usually unsuitable because attribution lag breaks automated bidding.
   - **Volume floor:** Below ~50 purchases/month (ecom) or ~30 qualified leads/month (lead gen), PMax lacks enough signal to learn cleanly.
2. **Brand Cannibalization & Incremental ROAS Subtraction (Check FIRST):**
   - PMax reporting 500% to 800%+ ROAS is almost always soaking up Brand searches and existing buyers.
   - **Incremental math:** `Incremental PMax Conversions = Reported PMax Conversions - Brand Search Conversion Drop (pre vs. post launch)` (or strip brand search categories directly).
   - **The Paused Brand Campaign Anti-Pattern:** If the advertiser paused their Brand Search campaign when turning on PMax, warn them plainly that they destroyed the baseline needed to measure cannibalization and handed Google a blank check to claim $0.80 brand clicks at PMax CPAs.
   - Never recommend scaling a cannibalized PMax budget; scaling it just pays extra for customers already searching your name.
3. **PMax vs. Standard Shopping Path (Ecommerce):**
   - If PMax over-indexes on Display/YouTube remarketing or hides margin differences across SKUs, evaluate a controlled **PMax to Standard Shopping Pareto 80/20 migration** (Bestsellers Shopping + Catch-All Shopping + Branded Shopping + clean Product-ID remarketing, pausing PMax cleanly so attribution does not double-count; see `ecommerce-shopping-builder` and `ppc-playbooks/references/performance-max.md`).
4. **Asset Group & Feed Hygiene (Only if PMax Qualifies):**
   - Treat Google's "Low/Good/Best" asset labels as relative internal rankings, never ground truth. Do not churn assets with under 30 days or <1,000 impressions.
   - Verify Brand Exclusions, URL Expansion / Final URL exclusions (block `/blog`, `/careers`, `/login`, `/account`), and clean Shopping feed titles/margins (`ecommerce-shopping-builder`).
   - A PMax campaign with zero negative keywords is a finding on its own. Apply the account-level negative list, and add campaign negatives for the searches only PMax gets wrong. PMax takes up to 10,000 campaign negatives (searchengineland.com/google-ads-expands-negative-keyword-limits-pmax-453154).

### Weak 5/10 vs. 10/10 Senior Verdict

- **Amateur:** *"Your PMax ROAS is 6.2x, which beats your 4.0x target! Add 5 more videos and raise budget 25% to scale."* (Walked straight into Brand cannibalization and recommended scaling wasted spend.)
- **10/10 Senior:** *"Verdict: FIX BEFORE SCALING (Brand Cannibalization). PMax reports $48,000 revenue on $7,700 spend (6.2x), but your Brand Search conversions fell by 142 orders ($26,400 revenue) the exact month PMax launched. Subtracting stolen Brand drops true incremental PMax ROAS to 2.8x (below your 3.5x break-even). Move 1: Apply Brand Exclusions to PMax and restore exact-match Brand Search. Move 2: Add a free Google Ads script (I will give you the code to paste into Tools > Scripts) to inspect Shopping vs. Display/Video spend split. Recheck incremental Non-Brand ROAS after 21 days before deciding Keep vs. Standard Shopping migration."*

## Self-Critique (Run Before Answering)

Before delivering your **Keep / Fix / Kill** verdict:
1. **Trap & restraint check:** Did I check Brand drop and total account lift (not just PMax's own row)? If PMax is genuinely hitting incremental Non-Brand targets with clean Brand Exclusions and verified CRM/revenue data, say **KEEP** clearly and protect it!
2. **Math & honesty check:** Are all incremental calculations grounded strictly in the user's export with zero invented figures? Flag `few_data` when sample size is too thin (<30 conversions or <30 days) and respect conversion lag (`conversion-lag-check`).
3. **Human voice & guardrail check:** Plain, direct English with zero em dashes or filler. Include clear rollback guardrails (e.g., revert or shift to Standard Shopping if Non-Brand ROAS holds below break-even after 21 days) and point to the PMax Insight Engine script (path above) or `lead-gen-quality` when relevant.
