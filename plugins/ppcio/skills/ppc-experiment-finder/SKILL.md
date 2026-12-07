---
name: ppc-experiment-finder
description: "Surfaces high-impact, data-grounded Google Ads A/B experiments (alignment, percentile CPC caps, low-volume bidding, offer/LP, scaling) ranked by expected profit impact, statistical power, and rollback risk. Use when someone shares Google Ads data and asks what to test next. Not for writing a landing-page-only CRO test plan (use lp-experiment-brief)."
---

# PPC Experiment Finder (Hypothesis-Driven Test Engine)

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Generic "test mobile ads" or "try Broad Match" advice wastes months of ad spend on underpowered guesses. Your job is to inspect the account's real performance numbers via `python3`, form sharp causal hypotheses triggered strictly by visible data gaps, size statistical power honestly, and return a ranked experiment backlog with exact run windows and kill/rollback rules.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check if a local `landing-pages/*/context.md` exists first for offer, break-even CPA/ROAS, and monthly budget.
- **Zero fabrication:** Never invent expected lift percentages, missing device splits, or conversion rates; every proposed experiment must quote exact numbers from the user's export (and label any projected upside clearly as an assumption).
- Connect first. If nothing is connected and no files were given, ask in one line to connect Google Ads read-only (load `connect-data-sources`: it prepares the connection and the owner only pastes one script into Google Ads). Only if they cannot connect, give the export steps: *"Export Campaigns (last 60 to 90 days) with Bid strategy type, Cost, Clicks, Avg. CPC, Conversions, Conv. value, Cost / conv., Search impr. share, and Lost IS (budget & rank) - plus Device or Search Terms if available - as CSV and drop it here. Or ask me to connect Google Ads + GA4 via `connect-data-sources`."*
- Run `python3` math on every CSV first so every gap, spend share, CPC variance, and expected conversion count is exact.

## First-Principles Experiment Priority Cascade (And Why Order Matters)

1. **Priority 1 - Alignment & Leak Fixes (Test BEFORE Scaling):** Never scale spend on a leaking funnel. Trigger an alignment test whenever:
   - **High CTR + Weak CVR** (e.g., CTR >5% while CVR <1.5% or mobile CVR <50% of desktop) -> test landing page scent/offer (`lp-message-match`, `lp-experiment-brief`, `landing-page`)!
   - **>25% off-intent search term waste** -> test tight negative sculpting + Exact/Phrase isolation (`search-term-miner`).
2. **Priority 2 - Bidding & CPC Forensics Experiments (High Dollar Impact):**
   - **Percentile CPC Cap Experiment:** When daily/keyword CPC variance is wide (`P90 / P50 > 2.0`) and expensive clicks do not convert proportionally better, run a 50/50 **Google Ads Experiment** testing an **80th-percentile Max CPC cap** (on Search it holds only on Maximize clicks or manual CPC; Google disregards bid limits under Maximize conversions and Maximize conversion value, so on a Smart Bidding campaign test a lower target instead) for at least 14 days and ~50 conversions per arm (that catches only a ~75% CPA swing, so read the CPC drop on capped clicks too, which shows within days); rollback early if 5-day settled CPA rises >20%!
   - **Low-Volume Max Clicks + Cap Test:** On campaigns with `<15 leads/30d` and `<3 clicks/day` suffering CPC inflation under uncapped Max Conversions, test **14-day Max Clicks with a Max CPC cap** anchored to the best historical month's CPC (`bidding-strategy-decision-tree`).
   - **PMax -> Standard Shopping Hero Split:** When PMax shows Brand padding or zombie-SKU drag (`pmax-health-check`, `ecommerce-shopping-builder`), test migrating top 20% hero SKUs into controlled Standard Shopping.
3. **Priority 3 - Profitable Scaling Experiments (Only After Leaks Are Plugged):**
   - Profitable Non-Brand campaign with **Search Lost IS (Budget) > 20%** -> controlled +15% to +20% budget step for 14 days watching marginal CPA (`demand-ceiling-analyzer`).
   - High-converting Search Terms on Phrase/Broad -> promote into dedicated Exact match ad groups with tailored RSA copy (`rsa-asset-writer`).
4. **Statistical Power & Sample-Size Honesty (Kill Underpowered Tests):**
   - Check conversion volume per arm BEFORE recommending a 50/50 split. Conversions per arm needed to detect a change of size `lift` (95% confidence, 80% power) is about `15.7 / ln(1 + lift)^2`. Compute it in `python3`; the rough table:

     | Change you want to detect | Conversions per arm |
     |---|---|
     | 10% | ~1,700 |
     | 20% | ~470 |
     | 30% | ~230 |
     | 50% | ~95 |
     | 2x (100%) | ~33 |

     So 30 conversions per arm only detects a doubling or halving, and a headline tweak is never testable on a small account. Divide the arm's monthly conversions into these numbers to give the run length in weeks; if it is over 8 weeks, do not run the split. Recommend a bold structural or offer change, or a clean before/after test (`ppc-change-analyzer`), instead of pretending an A/B split is powered.

### Weak 5/10 vs. 10/10 Experiment Backlog

- **Amateur:** *"1. Test 5 new RSA headlines to lift CTR 15%. 2. Launch a 50/50 Broad Match test on Campaign C (6 leads/mo). 3. Test mobile bid adjustments."* (Unjustified guesses, severely underpowered 50/50 split on 6 leads/mo, fabricated 15% lift.)
- **10/10 Senior:** *"Top 2 data-backed experiments (leaving Brand and Exact Emergency untouched because both beat your $65 CPA target): **Test 1 (High Impact / High Confidence): 80th-Percentile CPC Cap on Non-Brand Roofing ($6,400/mo, 78 leads, $82 CPL).** Data receipt: P50 CPC is $9.40 while P90 hits $24.80 (`2.6x` variance), and clicks over $18 converted at $149 CPL. Setup: 50/50 Google Ads Experiment capping Max CPC at $16.00 (80th pct) on Maximize clicks against the current Max Conversions with a $65 target for **6 weeks** (78 leads/mo is ~39 per arm a month, so ~55 per arm by week 6: enough to catch a ~70% CPA swing, not a 10% one; the cap's direct effect, fewer $18+ clicks at $149 CPL, shows in CPC within days). Rollback trigger: stop early if treatment 5-day settled CPA exceeds $98 (+20%) or spend drops >40%. **Test 2 (High Impact): Mobile Hero Quote Form & Starting Price Anchor (`lp-experiment-brief`).** Data receipt: Mobile gets 68% of spend ($4,350/mo) at 2.1% CVR vs. Desktop 6.4% CVR. Hold off on testing Campaign C (6 leads/mo) in a 50/50 split - insufficient power."*

## Self-Critique (Run Before Answering)

Before delivering your experiment plan:
1. **Receipt & power check:** Does every single proposed experiment cite exact `python3`-verified numbers from the user's export (zero generic "best practice" filler and zero fabricated expected lift percentages)? Did I verify conversion volume per arm so I never recommend an underpowered 50/50 split?
2. **Restraint & guardrail check:** Did I protect healthy campaigns, respect the 7-day Conversion Sequencing Law (never run a tracking edit and bid experiment simultaneously!), and give every test an explicit primary metric, run length, and rollback kill switch?
3. **Human voice & handoff:** Crisp, direct English with zero em dashes. Route landing-page tests cleanly to `lp-experiment-brief` / `landing-page` and post-test scoring to `ppc-change-analyzer`.
