---
name: google-ads-audit-sales-presentation
description: "Turn Google Ads audit findings (JSON, CSV exports, or audit notes) into a single-file, white-label HTML client pitch deck in your agency's own fonts, colours and logo. Use when presenting a Google Ads audit to win a new client or run a QBR pitch. Not for ongoing weekly/monthly KPI dashboards (use client-report-dashboard) or raw account auditing first (use ppc-strategic-audit)."
---

# Google Ads Audit Sales Presentation

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Turn real Google Ads audit findings into a zero-dependency, single-file HTML sales deck that wins deals on clarity and receipts rather than agency hype. Every deck wears **your agency's own fonts, colours and logo** on the Pro layout. With no brand given it uses the Pro default, never an invented colour.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

When the `ppc-playbooks` skill is installed beside this one, read its `references/operator-doctrine.md` before you judge an account or write anything a client or team will read.

## Start here

- Check if a local `landing-pages/*/context.md`, `audit.md`, or prior Google Ads audit output exists in this folder so you build from verified facts instead of re-asking questions.
- **Data:** If they only have raw Google Ads exports, run a sharp causal audit (`ppc-strategic-audit` or `ppc-account-health-check`) first, or ask in one line: *"In Google Ads, open Campaigns (last 90 days), include Cost, Clicks, Conversions, Cost / conv., and Search impr. share, Download .csv and drop it here. Or tell me if you want help connecting Google Ads, GA4, or Clarity read-only via `connect-data-sources`."*
- **Brand (never invented):** With the agency's website, run `node "${CLAUDE_SKILL_DIR}/../reporting-studio/scripts/brand_harvest.cjs" --out-dir decks/<prospect> --url <agency site>` (add `--accent`, `--display-font`, `--body-font`, `--logo` when they give a brand guide). Put `inputs/brand.json` in whole as `brand` in `deck-data.json`, plus `agency_name`. Fonts, colour, corners and logo all come from it. No brand: leave `brand` out.
- **Deterministic Deck Renderer (preferred - zero broken HTML):** Write verified audit receipts to `deck-data.json` (`brand`, `prospect_name`, `period`, `audit_date`, `executive_headline`, and `slides[]` with `kicker`, `title`, `lead`, `metrics[]`, `bullets[]`, `callout`) and run:
  `python3 "${CLAUDE_SKILL_DIR}/scripts/render_deck.py" deck-data.json --out decks/<prospect>-audit.html`
  (If `${CLAUDE_SKILL_DIR}` is empty in Codex, Cursor, Windsurf, Antigravity, or Gemini CLI, replace it with the folder containing this `SKILL.md`; custom HTML layouts are also available in `templates/slide-templates-and-controller.md`.)

## First-Principles Sales Deck Philosophy (Receipts, Not Hype)

Prospects sit through five agency pitches full of made-up "42/100 Health Scores" and vague promises to "scale 3x". You win the room by showing exact receipts from their own account in plain human English.

1. **Lead with the verified money problem, never a vanity grade:** Name the exact dollars wasted on off-intent searches, Brand-padded PMax, broken tracking, or a leaking landing page before showing any roadmap.
2. **Never blame past managers or the prospect:** State plainly what the data shows (*"Search terms for DIY and jobs spent $2,480 with 0 conversions over 90 days"*), because blaming people makes internal stakeholders defensive and kills the deal.
3. **Worst-case honest math over fake guarantees:** Frame projections as conservative, arithmetic-backed ranges (*"Reallocating $2,480/mo of zero-conversion waste at your existing $62 Non-Brand CPL equals roughly 25 to 40 additional leads/month before any landing page gains"*). Never invent fake benchmarks, percentages, or guaranteed ROAS lifts.
4. **Include at least 1 post-click / offer move:** Prospects lose as many leads after the click as inside Google Ads. Pair account fixes with one sharp landing page or offer finding (`landing-page` or `lp-buyer-objections`) so you sound like a revenue partner, not a button-pusher.
5. **Tailor the language to the buyer in the room:**
   - **Founder / CFO:** Zero PPC jargon. Talk investment, wasted spend, real leads/orders, and payback.
   - **VP Marketing / In-House Lead:** Trajectory, Brand vs. Non-Brand split, tracking integrity, and 90-day sequence.
   - **Spot red flags early:** If the account has <10 conversions/month, broken tracking, or a weak offer, state honestly that Phase 1 is fixing measurement and the offer before raising spend.

### Weak 5/10 vs. 10/10 Audit Pitch Deck

- **Amateur:** *"Slide 2: Your account scores 54/100. We will restructure your campaigns, add negative keywords, and scale your ROAS by 3x in 90 days."* (Confected score, zero receipts, unbelievable claim.)
- **10/10 Senior:** *"Slide 2: $4,120 of last quarter's $18,400 spend went to 3 fixable leaks (Brand-padded PMax, broad-match DIY terms, and a mobile landing page hiding your phone number). Slide 8: What is already working (Exact-Match Core Services hits $41 CPL across 118 leads - we protect this first). Slide 11: Conservative 90-day plan with tracking fixed in Week 1 before touching bids."*

## Flexible Narrative Arc (Adapt Slide Count to the Prospect, Typically 10 to 14 Slides)

1. **Cover:** Prospect name, audit window, agency brand & logo.
2. **Executive Takeaway:** One blunt sentence naming the biggest verified dollar leak and the biggest verified strength.
3. **The Money Problem (Receipts):** Exact wasted spend or Brand vs. Non-Brand distortion with real campaign/search-term examples.
4. **Top 3 Root Causes (3 slides):** Each backed by exact CSV numbers, causal explanation, and concrete fix (including at least 1 landing page / tracking / offer leak when present).
5. **What Is Working (Restraint Slide):** Explicitly show what you will NOT break so the prospect trusts your judgment.
6. **Conservative 90-Day Roadmap:** Phase 1 (Fix tracking & stop waste, Days 1 to 14) -> Phase 2 (Reallocate to proven winners & sharpen ads/LP, Days 15 to 45) -> Phase 3 (Controlled expansion only after targets hold, Days 46 to 90), with clear verification & rollback guardrails.
7. **Transparent Scope & Next Step:** Separate agency fee cleanly from ad spend paid direct to Google, plus one clear next step.

## Verification & Self-Critique (Run Before Delivering)

1. **Math & receipt audit:** Compute every figure with `python3` and save them to `decks/<prospect>/audit-facts.json` (`"totals"` for the period, then each figure you quote, with one line on how). Then run
   `python3 "${CLAUDE_SKILL_DIR}/../reporting-studio/scripts/verify_report.py" --facts decks/<prospect>/audit-facts.json --draft deck-data.json [--also ad-site-check.json]`
   It fails any money figure that is not in your facts, plus em dashes and jargon. Watch for double counting: a search term sits inside a campaign, so never add a waste term's cost to its own campaign's cost (found 5 Dec 2026: a "$1,474 wasted" headline that was truly $1,340).
2. **Skeptical prospect check:** Read every slide headline alone from Slide 1 to the end. Does the story make sense without spoken narration? Would a skeptical CFO challenge any projection as hype? Tighten any vague slide.
3. **Brand & voice check:** Confirm the HTML uses the user's chosen brand colours/theme (zero hardcoded default yellow accents or rival agency branding), works offline in one self-contained `.html` file, and reads in crisp normal human English with zero em dashes or deck buzzwords. Give the clickable full file path.
