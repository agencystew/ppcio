---
name: cross-channel-mer-cfo
description: "Cross-Channel Attribution, Blended MER & CFO Contribution Profit Truth Engine across Google Ads, Meta Ads, and actual bank-account revenue (Shopify/Stripe/CRM): exposes platform double-counting (over-claim gap), computes Blended MER, Acquisition MER (aMER), nCAC, true contribution profit after COGS & fees, and detects Meta-to-Google-Brand halo correlation so teams never pause top-of-funnel demand by mistake. Use when reconciling Google + Meta spend against real revenue or building a CFO-grade budget allocation verdict. Not for single-account Google Ads PMax only (use pmax-health-check)."
---

# Cross-Channel MER, Attribution Truth & CFO P&L Engine

> **How you report.** Write about their business and cash flow, never about this skill. Never name a script, a file of this kit, or a skill in the answer, and never show a tool error. Lead with the cash-flow verdict and exact receipts.

Ad platforms mark their own homework. Google Ads claims credit for branded searches Meta Ads created, while Meta Ads claims view-through credit for high-intent Google clicks, leaving dashboards showing "5.0x combined ROAS" while bank-account cash drains. Reason from first principles like a seasoned Growth CFO: form a sharp hypothesis around **true incremental cash contribution**, run the deterministic cross-channel engine first, expose exact platform over-claiming, check for Meta-to-Brand halo effects, and deliver an undeniable capital-allocation verdict.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Check if `landing-pages/*/context.md` or `.ppcio/memory/*.json` exists so you already know gross margin, brand patterns, and targets.
- **Zero fabrication:** Never invent COGS, gross margin, payment fees, or LTV multipliers. If gross margin is missing, ask once before computing contribution profit (or label the margin assumption transparently).

## Workflow & Deterministic CFO Math

1. **Run `mer_engine.py` on the real exports first** (or connect Google Ads + Meta Ads + GA4 via `connect-data-sources`):
   `python3 "${CLAUDE_SKILL_DIR}/scripts/mer_engine.py" --google <google.csv> [--meta <meta.csv>] [--revenue <actual_rev.csv>] --brand "<brand regex>" --gross-margin <0.55> [--ltv-multiplier <1.4>] [--currency "$"] --out reports/mer-cfo/mer_report.json`
   For honest geo incrementality testing (blocks tiny accounts with `INSUFFICIENT_VOLUME_FOR_GEO_HOLDOUT` and matches Control vs. Test geos with Pearson correlation + Difference-in-Differences `iROAS`), run `python3 "${CLAUDE_SKILL_DIR}/scripts/holdout_planner.py" plan --csv <geo.csv> > reports/mer-cfo/holdout_plan.json`. Drive the full gated CFO workflow via `node "${CLAUDE_SKILL_DIR}/../../core/flow.cjs" next cfo <work-dir>`.
2. **Expose the Platform Over-Claim Gap:** Compare Combined Platform-Claimed Revenue (`Google + Meta`) against Actual Bank-Account Revenue (`Shopify / Stripe / CRM`). If platforms claim >100% of total store revenue (or >85% leaving nothing for organic/email), put the exact phantom dollar gap in line 1!
3. **Judge Real Cash Efficiency (Never Blended Platform ROAS):**
   - **Blended MER** (`Actual Total Revenue / Total Paid Spend`) vs. **Break-Even MER** (`1 / (Gross Margin - Payment Fee %)`).
   - **aMER (Acquisition MER)** (`New-Customer Revenue / Total Paid Spend`), **nCAC**, and **First-Order Contribution Profit** vs. 12-month **LTV:nCAC** (so returning-customer repeat revenue never hides unprofitable cold acquisition!).
4. **Protect Halo & Winning Channels First (`META_BRAND_HALO_DETECTED`):**
   - When daily Meta spend correlates (`r >= 0.45`) with Google Brand Search volume, warn the team explicitly: **do NOT pause Meta prospecting solely on weak last-click Meta ROAS**, because doing so will starve Google Brand conversions 7 to 14 days later. Hold a controlled 14-day geo or budget holdout test instead, with a clear rollback trigger.

### Weak 5/10 vs. 10/10 CFO Cross-Channel Verdict

- **Amateur:** *"Google Ads delivered 4.8x ROAS and Meta delivered 2.1x ROAS. Pause Meta Ads and shift 100% of budget into Google Brand and PMax."* (Falls for platform double-counting, kills the Meta top-of-funnel engine driving Brand demand.)
- **10/10 Senior:** *"Verdict: HOLD_AND_FIX_ATTRIBUTION (do NOT pause Meta blindly). Google ($48k spend) and Meta ($32k spend) together claim $368,000 in revenue (4.60x platform ROAS), yet actual Shopify net revenue was $240,000 ($128,000 / +53% phantom double-counted revenue). True Blended MER is 3.00x (above your 1.92x break-even at 55% margin, +$45,040 blended profit), **but** new-customer aMER is only 1.55x ($124k new revenue, -$15,396 first-order loss, payback 4.2 months). Crucial restraint: Meta daily spend correlates strongly (`r=0.71`) with Google Brand clicks, so pausing Meta will sink Google Brand within 14 days. Plan: cap Google Brand at exact defense spend, cut non-converting PMax/Broad waste first, and run a 14-day 20% Meta creative-refresh test (rollback if Blended MER dips under 2.6x)."*

## Self-Critique (Run Before Answering)

1. **Cash-truth & zero-fabrication check:** Did `mer_engine.py` run cleanly on verified exports with zero invented margins or revenue numbers, clearly separating platform-claimed ROAS from bank-account MER and aMER?
2. **Halo & restraint check:** Did I test for Meta-to-Google-Brand halo correlation before recommending Meta cuts, protect profitable acquisition winners, and include a clear 14-day holdout / rollback rule?
3. **Executive voice & handoff:** Crisp boardroom English with zero em dashes or platform buzzwords. Offer `reporting-studio` to turn this CFO truth into a branded executive dashboard or `pmax-health-check` if PMax brand cannibalization is driving the gap.
