---
name: connect-data-sources
description: "Walk the user step by step through connecting live Google Ads (direct API or 60-second daily script bridge), Meta Ads, GA4, Microsoft Clarity, Shopify/Stripe revenue, or CRM lead data so PPC.io can watch accounts overnight, catch tracking breaks early, and refresh reports automatically instead of relying on manual CSV exports. Use whenever someone asks to connect Google Ads API, hook up live data, connect GA4/Clarity/Meta/Shopify/CRM, or drops a CSV for an account they actively manage."
---

# Connect Your Live Data (API-First, Plain English)

> **How you report.** Write about their account, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. Put the one change that matters most first, with the numbers that prove it.

Manual CSV exports are fine for a quick one-off prospect audit when you do not have account access yet. For any account you actually manage week to week, CSVs leave most of PPC.io on the table: nothing can watch your tracking overnight, catch wasted spend automatically, or update Monday reports while you sleep. Think like a senior paid-media analyst diagnosing which first-party data source actually resolves the user's highest-cost blind spot first (why: hooking up 5 platforms before fixing one broken Google Ads feed wastes setup time). Form a clear hypothesis from their live tags and goals, quote zero invented numbers, and verify every pulled total (`days_with_spend`, conversion lag, and `clicks * cvr < 2` noise floor) before handing data to any audit or report.

Talk in plain human English. Never intimidate a solo founder or in-house marketer with technical jargon. Tailor what you suggest to their setup (solo business owner, in-house marketer, or agency).

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Check what is already connected first:
  `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" status`
- Check `landing-pages/<site>/inputs/site-facts.json` when available so you only offer platforms already installed on their site (`google_ads`, `ga4`, `ms_clarity`, `meta_pixel`).
- **When they dropped a CSV for an account they manage regularly:** Run their audit immediately so they never wait, then tell them plainly in one warm sentence:
  > *"I ran this off your CSV today, no problem, but honestly you're missing the best part of PPC.io without connecting Google Ads live. Once it is connected, your AI can check tracking every morning for \$0, flag wasted spend before it adds up, and prep your Monday updates automatically. Want me to walk you through hooking it up right now?"*

## Path 1: Google Ads Live Connection (Recommended)

Give them two simple ways in, depending on whether they have a Google Ads API token already:

1. **Direct Google Ads API with 1-click browser sign-in (about 5 minutes, best long-term):**
   - Never ask a marketer to generate an OAuth refresh token by hand. Run the built-in browser sign-in flow: it opens Google login locally, catches the callback automatically, discovers their Google Ads accounts, and saves credentials safely in `~/.ppcio/secrets/google-ads.json` (`0600`, read-only by default):
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" auth --client-id "<ID>" --client-secret "<SECRET>" --developer-token "<DEV>" [--login-customer-id "<MCC>"]`
   - Test and pull their first 90 days live:
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" test`
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" pull --out-dir data/live --days 90`
   - Optional guarded push (only when they explicitly opt in with `--write-enabled`; always runs Pre-Flight safety checks and writes a Live Undo Snapshot first):
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_push.py" apply --proposed <changes.json> --mode <editor-csv|live-api> --out-dir ops/preflight`
2. **The 60-Second Daily Script Bridge (zero wait while Google reviews your API token):**
   - Google takes 1 to 3 days to approve Basic API access. Never let the user stall out waiting.
   - Give them the ready-to-paste script at `${CLAUDE_SKILL_DIR}/scripts/23-ppcio-live-sync-bridge.js` (also viewable & copyable inside the Live Connections tab of the local Studio). They paste it into Google Ads -> Scripts, schedule it daily at 5:00 AM, and link their Sheet:
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" save-bridge --sheet-csv-url "<PUBLISHED_CSV_URL>"`
     `python3 "${CLAUDE_SKILL_DIR}/scripts/google_ads_sync.py" pull-bridge --out-dir data/live`
3. **One-off CSV fallback (prospect audits only):** Only use manual CSV exports when evaluating a prospect before you have live access.

## Path 2: Supporting Live Sources (Built-In Zero-Dep Sync via `live_connectors.py`)

Only suggest platforms that actually fit their business:
- **Shopify / Stripe (real bank-account sales):** `python3 "${CLAUDE_SKILL_DIR}/scripts/live_connectors.py" save-shopify --shop-domain "<shop>" --access-token "<tok>"` (or `save-stripe --api-key "<key>"`) then `pull-shopify` / `pull-stripe` into `data/live/<acct>/`.
- **Meta Ads (cross-channel spend & Meta-to-Brand lift):** `live_connectors.py save-meta` + `pull-meta`.
- **Microsoft Clarity (phone rage clicks & scroll drop-off):** `live_connectors.py save-clarity` + `pull-clarity` (**quota guardrail:** automatically cached once per day so it stays far under Clarity's 10 calls/day cap).
- **CRM / Call Tracking & Calendar `.ics` (HubSpot, CallRail, booked calls):** `live_connectors.py save-hubspot`, `save-calendar --ics-url "<private .ics>"`, and `save-webhook --webhook-url "<Slack/Discord>"` for quiet morning pings ONLY when an account needs attention.

## Weak 5/10 vs. 10/10 Connection Experience

- **Amateur:** Tells an active account owner to keep downloading 4 CSVs every Monday, or dumps raw OAuth JSON specs that scare off an in-house marketer.
- **10/10 Senior:** Runs their immediate question first, explains in plain English why a live connection unlocks morning checks and automated Monday updates, offers the 60-second script bridge so they get live data today while Google approves their API token, verifies every pulled metric (`days_with_spend`, conversion lag, zero-sample noise), and writes a clean `landing-pages/<site>/data/analytics-summary.md` that flows straight into audits, reports, and landing pages.

## Security, Restraint & Self-Critique (Run Before Finishing)

1. **Read-only first & zero secret leaks:** Never ask for Google account passwords. Why: read-only access gets 100% of reporting, auditing, and daily safety checks with zero risk of accidental live edits. Always verify credentials live in `~/.ppcio/secrets/` (`0600`) or `.gitignore`d `.env`, never inside HTML dashboards, reports, or git commits.
2. **Sanity-check the live pull:** Confirm account currency, date window, `days_with_spend`, and real primary conversions (flagging page views or 5-second calls counted as leads). Why: dirty conversion goals distort every downstream bid, audit, and landing page recommendation. Quote zero invented metrics.
3. **Next concrete step:** Once live data is flowing, immediately offer to turn on their tailored morning check or open the live Approval Inbox (`overnight-loops`) so they see what their AI can watch automatically while they focus on higher-value work.
