---
name: agency-os-studio
description: "Agency and in-house Google Ads operations: the Monday triage across many accounts (what broke, what to fix first, what to leave alone), true-or-false alert checks, tracking breaks that block other changes, Google Ads Editor CSVs with a rollback file, and a deep internal audit. Builds the team a working ops board in the agency's own brand, checked on laptop and phone. Use for multi-account or MCC triage, an internal audit, or an agency ops system. Not for reports a client sees (use reporting-studio)."
---

# Agency & In-House PPC Operations / Audit OS Studio

> **How you report.** Write about their account, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. When a script gets a figure wrong, use your own figure from their data and move on. Put the one change that matters most first, with the numbers that prove it.

Agencies running 5 to 100+ accounts, and in-house teams with spend in many regions, get too many false alerts and keep data in scattered spreadsheets. Juniors pause keywords while tracking is broken. Think like a Head of Paid Search Operations. Find the one problem that hurts the most this week: broken tracking, noisy alerts or audits that differ by person. The scripts do the maths, find tracking breaks, block changes that depend on a fix, write the Editor CSVs and run the 6 audit checks. You design the ops board in the agency's brand, so the team can use it every Monday.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- **State-Machine Workflow Harness (Run after every step):** Drive any full account audit or Ops run through `node "${CLAUDE_SKILL_DIR}/../../core/flow.cjs" next audit ops`. It enforces `ops_engine.py`, runs `verify_audit.py` + memory safety locks (blocking traffic cuts while tracking is broken or workhorse pauses) + plain-voice checks automatically, and ensures Pre-Flight `SAFE-APPLY.csv` + `1-Click ROLLBACK.csv` exist before finishing.
- Read [TASTE.md](TASTE.md), [steps/4-versions.md](steps/4-versions.md), [references/agency-os-architecture.md](references/agency-os-architecture.md), and [references/false-alert-truth-checks.md](references/false-alert-truth-checks.md) before designing or auditing. Why: batching by task type and enforcing tracking-first dependency order (`quiet_days >= 2`, `> 3x` normal gap, `>= 2x` CPL, `< 2` expected leads = noise) eliminates 90% of agency false alarms and catastrophic keyword cuts.
- Check for existing local CSVs, audit docs, or `landing-pages/*/context.md` first so you skip redundant questions.

## Delivery Standard

Deliver concrete, ready-to-use files with clickable full paths: `ops/versions/board.html` (4 bespoke branded prototypes side by side), `ops/final/page.html` (polished winning Ops OS), `ops/ops_state.json`, verified `ops/audit-summary.md`, and ready-to-import `ops/editor-exports/*.csv`, plus a plain-English summary of `BROKEN` vs. `AT_RISK` vs. `WIN/FINE` accounts and 7-day (tracking) / 14-day (traffic) rollback checks.

## Step 1. Fast Consultative Ops Discovery

Ask **at most 3 short plain-English questions** (or jump straight to diagnosis if they already dropped an MCC CSV or audit doc):
1. **Team & scale:** Agency or in-house? How many Google Ads accounts/brands, and who executes fixes (PPC managers, web/LP team, tracking/dev)?
2. **Biggest headache today:** Drop an existing audit doc/spreadsheet or name what breaks most (missed tracking drops, noisy alerts, inconsistent audits, or proving opportunity to executives/prospects).
3. **Real brand & data:** Your agency/company website URL (to harvest real brand colors, logo, and fonts automatically) plus a single-account or MCC Google Ads CSV (or connect Google Ads/GA4/Clarity via `connect-data-sources`).

When they share an existing audit doc, critique it honestly first: expose missing Brand separation, menu-path teases (*"Open Google Ads > Campaigns"*), missing tracking-first dependency locks, confected `/100` scores, or low-sample noise.

## Step 2. Harvest Real Brand & Run Deterministic Ops Engine (Or Instant 90-Second MCC Demo)

Never invent generic themes and never hand-wave dependency gating! Run both truth scripts first:
0. **No MCC CSV handy yet? Run the 90-second Real-Brand Instant Demo:** If they want to experience the Agency OS Studio immediately with only their organization's website URL, seed a realistic 4-account MCC dataset (quiet-gap broken tracking, LP leak, Broad waste, healthy winner, labeled `DEMO`):
   `python3 "${CLAUDE_SKILL_DIR}/scripts/demo_seed.py" --mode ops --out-dir ops`
1. **Harvest real website brand tokens:**
   `node "${CLAUDE_SKILL_DIR}/scripts/brand_harvest.cjs" --out-dir ops --org "<Org>" [--url "<https://...>"] [--accent "<#hex>"] [--polarity <light|dark>]`
2. **Build `ops_state.json` + Batch Queue & Google Ads Editor CSV Exports:**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/ops_engine.py" --csv <mcc_or_campaigns.csv> [--account "<Name>"] [--target-cpa <CPA>] [--targets-json <targets.json>] [--currency "$"] [--brand "<brand regex>"] --export-dir ops/editor-exports --out ops/ops_state.json`

## Step 3. Design 4 Bespoke Branded Ops OS Prototypes & Run Visual + 6-Gate Critic

Follow [steps/4-versions.md](steps/4-versions.md) and [TASTE.md](TASTE.md) completely:
1. **Author 4 genuinely distinct interactive Ops & Audit web apps** (`ops/versions/a..d/page.html`) natively inside `ops/inputs/brand.md` powered verbatim by `ops_state.json` (A: Morning Ops Command Cockpit; B: 6-Tab Causal Deep Audit Workbench; C: Revenue Opportunity Pitch Board; D: Bold Unified Agency OS). Never fall back to `scripts/render_ops_prototypes.py` unless running in a zero-browser emergency environment.
2. **Build the desktop + phone visual comparison board & name your pick:**
   `node "${CLAUDE_SKILL_DIR}/scripts/studio_board.cjs" board ops --title "<Org>: 4 PPC Operations & Audit OS Prototypes"`
3. **Promote the pick and run up to 3 Visual + Mechanical Critic rounds:**
   - `node "${CLAUDE_SKILL_DIR}/scripts/studio_board.cjs" pick ops <a|b|c|d>`
   - `node "${CLAUDE_SKILL_DIR}/scripts/studio_board.cjs" shot ops/final/page.html ops/final/shots`
   - `node "${CLAUDE_SKILL_DIR}/scripts/studio_board.cjs" verify-dom ops/final/page.html --state ops/ops_state.json`
   - `python3 "${CLAUDE_SKILL_DIR}/scripts/verify_audit.py" --draft ops/final/page.html --state ops/ops_state.json --type <lead_gen|ecommerce|saas>`
   Open `ops/final/shots/desktop.png` and `phone.png`, score every `TASTE.md` dimension, and iterate until every score clears 9/10. Also compile `ops/audit-summary.md` through `verify_audit.py`.
4. **Pre-Flight Safety Gate & Shared Memory:** Before exporting live changes, simulate negatives/pauses/budgets with `python3 "${CLAUDE_SKILL_DIR}/scripts/preflight_guard.py" --proposed <changes.json> --search-terms <st.csv> --state ops/ops_state.json --out-dir ops/preflight` (emits both `SAFE-APPLY.csv` and `1-CLICK ROLLBACK.csv`), sync verified facts into `.ppcio/memory` via `account_memory.py`, and launch the Live Unified Studio (`node "${CLAUDE_SKILL_DIR}/scripts/studio_serve.cjs" . --focus ops`).

### Weak 5/10 vs. 10/10 Agent-to-Agent Ops OS Delivery

- **Amateur:** Runs a static Python template with invented colors, never opens a screenshot, prints 40 noisy green cards, cuts keywords on a broken-tracking account, and drops a menu-path checklist.
- **10/10 Senior:** Harvests the agency's real brand, catches a quiet-gap tracking break and physically locks PPC traffic tweaks in `Waiting on tracking`, exports valid Google Ads Editor CSVs, authors 4 bespoke brand-true Ops web apps in parallel, verifies 0 JS errors + all 6 audit gates + 9+/10 visual polish in Chromium, and gives the team an ops board they use every Monday.

## Self-Critique (Run Before Answering)

1. **Dependency & compiler gate check:** Did `ops_engine.py`, `verify_audit.py` (all 6 gates), AND `studio_board.cjs verify-dom` pass with `0` failures, `0` JS errors, and working live multi-account switching? Are traffic edits strictly locked whenever tracking is broken?
2. **Brand fidelity, noise & restraint check:** Did you open `ops/final/shots/desktop.png` and `phone.png` to confirm genuine brand alignment, collapsed `FINE` noise, explicit **Protect First** winners, and clear 7-day (tracking) / 14-day (bid/keyword) verification & rollback guardrails?
3. **Human voice & handoff:** Crisp, blame-free English with zero em dashes. Share clickable full paths to `ops/versions/board.html`, `ops/final/page.html`, and `ops/editor-exports/`, and offer to switch versions (`A/B/C/D`), pair with `reporting-studio` (client reporting), or fix Batch 2 post-click leaks via `landing-page`.
