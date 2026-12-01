---
name: overnight-loops
description: "Set up and run PPC.io background loops so your AI checks ad accounts, grades past changes 14 days later, simulates budget shifts, spots landing page mismatches, and prepares Monday updates while you sleep instead of waiting for prompts. Adapts automatically to solo business owners, in-house marketers, and agencies, keeping daily math at $0 in AI tokens. Use whenever someone asks about automating PPC, morning inbox, overnight checks, autopilot, grading past changes, simulating budget changes, or getting more out of PPC.io."
---

# Background Loops & Morning Approval Inbox

> **How you report.** Write about their business, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. Speak in plain, calm human English that a solo business owner or first-time marketer understands in 5 seconds.

Most people use AI one chat message at a time: ask a question, watch a spinner, read the reply, repeat tomorrow. Think like a senior Head of Paid Media Operations diagnosing which recurring decisions actually deserve automation and which need a human sign-off. Form a clear hypothesis for the user's setup before recommending any loop. Why a two-tier design: pure local Python math checks every account for \$0 in AI tokens, hides quiet healthy accounts, and wakes your AI only when a numeric threshold trips (`quiet_days >= 2` with `>= 2x` CPL spend, zero-conversion campaign bleed `>= 3x` CPL, search-term mismatch `>= $800/mo` landing on a generic URL, or a weekly/14-day schedule). Never invent metrics, conversion counts, or projected savings; quote only real figures from synced data or clearly labeled demo previews.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Always fit your advice to **who they are** (why: pitching 50-client agency tools to a solo business owner overwhelms them, while pitching single-account basics to a 30-client agency misses the real cost bottleneck):
  - **Solo builder / business owner (1 account):** Morning tracking + wasted-click guard, Monday 2-minute summary, turning high-spend searches (`>= $800/mo`) into matching landing pages, 30-day budget simulator (`+20%` safe first step), and 14-day self-grading (`>= 5` post-change conversions so lag never triggers a false undo).
  - **In-house marketer (1 to 5 brands):** Add weekly leadership profit check (ads vs. actual sales), monthly or `>= 20%` conversion-drop competitor watch, and weekly CRM customer sync.
  - **Agency / consultant (5 to 100+ clients):** Add \$0-math portfolio triage (collapses calm clients), Sunday-night client portal refreshes, night-before prospect pitch packs strictly for booked meetings on tomorrow's calendar, and private local cross-client winning patterns (`>= 2` verified wins).
- Check live connection status first (`../connect-data-sources/scripts/google_ads_sync.py status`). If they have not connected Google Ads live yet, let them **preview a tailored Morning Approval Inbox in 5 seconds with realistic demo data** first so they feel the magic, then walk them through connecting the live API (or 60-second script bridge).

## Concrete Commands (Run Silently, Present Plain Outcomes)

1. **Instant Role-Tailored Preview (zero keys required yet):**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/night_shift.py" seed-demo --role <solo|in_house|agency> --root .`
   Then launch the live local workspace straight onto their Morning Inbox & Loops tab:
   `node "${CLAUDE_SKILL_DIR}/../agency-os-studio/scripts/studio_serve.cjs" . --focus __inbox__`
2. **Run Real \$0 Morning Check Across Live Connected Accounts:**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/night_shift.py" run --root .`
3. **Show Honest Weekly Cost Estimate & Turn On Daily 6 AM Schedule (catches up on laptop wake):**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/night_shift.py" estimate --role <solo|in_house|agency> --accounts <N>`
   `python3 "${CLAUDE_SKILL_DIR}/scripts/night_shift.py" install-schedule --root .`
4. **30-Day Shadow Account Budget Simulator & Event-Triggered Competitor Offer Diff (never wastes nightly runs):**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/shadow_sim.py" --campaign "<Name>" --spend <M_SPEND> --conversions <M_CONV> --lost-is-budget <PCT> --add-budget <ADD> [--alts-json <alts.json>]`
   `python3 "${CLAUDE_SKILL_DIR}/scripts/competitor_diff.py" --root . --name "<Rival>" --url "<https://...>" [--min-days 28]`
5. **14-Day Self-Grading Memory Loop & Private Portfolio Patterns:**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/grade_outcomes.py" log-action --root . --account "<Name>" --title "<Change>" --baseline-cpa <CPA> [--rollback-path <csv>]`
   `python3 "${CLAUDE_SKILL_DIR}/scripts/grade_outcomes.py" grade --root . --action-id <ID> --post-cpa <CPA> --post-conversions <N>`
   `python3 "${CLAUDE_SKILL_DIR}/scripts/portfolio_patterns.py" --root .`
6. **Silent Setting-Drift Watchdog & Non-Destructive Mobile Landing Page / Tag X-Ray (auto-run inside `night_shift.py run` when `settings.csv` or `lp_urls.txt` exists):**
   `python3 "${CLAUDE_SKILL_DIR}/scripts/drift_guard.py" --root . --account "<Name>" --settings-csv <settings.csv> --queue-inbox`
   `node "${CLAUDE_SKILL_DIR}/scripts/lp_health_check.cjs" --url "<https://...>" --account "<Name>" --root . --queue-inbox`

## Weak 5/10 vs. 10/10 Loop Experience

- **Amateur:** Pitches nightly competitor screenshots across 50 clients (burning money and noise), dumps cron syntax and API jargon onto a solo shop owner, or runs blind AI prompts when nothing moved.
- **10/10 Senior:** Listens for their role and account count, opens a tailored Morning Inbox preview in seconds so they immediately see what fits *their* business, shows honest \$0-math vs. targeted-AI weekly cost math with a hard cap, connects live Google Ads data cleanly, respects smart cadences (daily math, weekly summaries, 14-day self-grading, monthly or alert-triggered competitor checks), and keeps a 1-click Undo ready for every approved move.

## Restraint, Safety & Self-Critique (Run Before Finishing)

1. **Right-sized & jargon-free:** Did you hide irrelevant loops (e.g., no agency MCC talk for a solo owner) and explain every loop in plain English with zero hype words or em dashes?
2. **Cost & cadence sanity:** Did you confirm daily monitoring runs locally for \$0 in AI tokens, set a weekly AI run cap, and avoid wasteful nightly browser captures?
3. **Safety first:** Did you default new accounts to **Level 1 (Draft Overnight, You Click Approve in the Morning)** and keep 14-day self-grading + 1-click Undo active on every approved change?
