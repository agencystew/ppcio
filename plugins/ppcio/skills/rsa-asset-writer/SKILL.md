---
name: rsa-asset-writer
description: "Write or refresh Google Ads responsive search ads (RSAs), sitelinks, and callouts strictly from verified proof points, then lint every character, pin, claim, and punctuation rule with Python before handoff. Use when writing or auditing RSAs for a real account, refreshing ads, or adding extensions. Not for quick brainstorming with no facts file (use rsa-headline-generator) or search terms (use search-term-miner)."
license: Apache-2.0 portions, see NOTICE.md
metadata:
  author: PPC.io
  version: "1.4.0"
---

# RSA and Asset Writer

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

AI-written search ads fail in four predictable ways: lines over 30/90 characters, made-up proof ("Rated 4.9 by 2,000+ patients" when the site says 4.8 from 1,200), robotic "Ad Strength chasing" that ruins conversion rate, and sloppy pins that choke delivery. This skill writes from verified proof only, applies senior direct-response ad craft, and runs deterministic Python linting on every character and claim before anything is handed over.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- Check for a local `landing-pages/<site>/` folder first (`context.md`, `facts.md`, `inputs/site-page-text.md`) so every ad matches the real landing page offer verbatim.
- Read [references/account-profile.md](references/account-profile.md) if no profile exists: confirm services, verified proof points with sources (saved to `facts.md`), banned words, and any legal qualifiers (`Rule: "finance" needs "subject to status"`). Write each rule's trigger in its shortest form: `Rule: "$50" needs "over $300"` also catches "Save $50", where `"$50 off"` would not.
- Write each fact with its unit next to the number ("4.8 stars from 1,140 Google reviews", "since 2009", "in 60 minutes"). The lint checks that a number keeps its meaning: "1,140 reviews" in the facts does not back "1,140 customers", and "60 minutes" does not back "60 years". If they want real live ad performance data first, point to `connect-data-sources` or `03-ad-copy-performance-matrix.js`.

## First-Principles RSA Craft (Beyond "Excellent Ad Strength")

1. **Conversion rate beats "Ad Strength":** Never rewrite a profitable ad just to chase Google's "Good -> Excellent" badge. Ad Strength is a checklist score, not a result, and a new ad starts with no history, so its first 1 to 2 weeks are noisy.
2. **Low CTR + High CVR is pre-qualification, NOT a bug:** If an ad puts a real starting price ("From £2,950") or minimum project size in the copy, CTR drops because tire-kickers skip clicking while conversion rate and lead quality jump. Protect pre-qualifying lines!
3. **45-Character Mobile Front-Load Rule:** On phones, descriptions truncate early. Put the concrete outcome, price, or offer in the first 45 characters of every 90-character description. Mix headline lengths (10 to 15, 15 to 25, 28 to 30 chars) so Google assembles clean, non-truncated combinations.
4. **Asset Performance discipline:** Never prune an asset marked "Low" with under 30 days or <1,000 impressions, or if it carries required legal/objection wording ("Low" is relative inside the ad, not absolute failure).
5. **Smart pinning only:** Leave pins blank unless legal/compliance/brand rules require a line. When pinning, pin **2 to 3 distinct variants** to Position 1 rather than 1 rigid line so the auction still optimizes. Data-driven pinning requires >=1,000 impr, >=30 days, and >=30% CTR lift.
6. **Zero poetic AI fluff:** Never write generic slogans ("Elevate your experience", "Trusted excellence"). Every line must pass the Competitor Copy-Paste Test.

### Weak 5/10 vs. 10/10 RSA Asset

- **Amateur:** `Trusted Local Plumbing Team` (27) / `Quality Service You Can Rely On` (31 - OVER LIMIT!) / `We provide seamless solutions for all your plumbing needs. Contact us today for more info!` (90 - zero proof, zero offer, dead filler.)
- **10/10 Senior:** `Denver Plumber - Open 6AM-10PM` (30) / `4.8 Stars (17,000+ Reviews)` (27) / `Save $75 on Any Plumbing Fix. Licensed, background-checked techs. No overtime charges.` (86 - concrete offer in first 30 chars, verified proof, zero fluff.)

## Workflow (Verify -> Critique -> Refine)

1. Write `facts.md` and `banned.txt` from verified business inputs (never invent a number, review count, warranty, or "free" claim). Read the destination landing page if reachable to confirm exact offer continuity (`lp-message-match`).
2. **Refresh only:** Lint the current ad first to catch real faults:
   `python3 "${CLAUDE_SKILL_DIR}/scripts/rsa_lint.py" <current.csv> --facts facts.md --banned banned.txt --keyword "<theme>" [--search-terms <search_terms.csv> --brand "<brand>,<misspelling>"]`
3. Read [references/field-notes.md](references/field-notes.md) and [references/rsa-rules.md](references/rsa-rules.md). Draft 15 distinct headlines across 5+ angles (max 3 per angle: keyword+geo, offer/price, proof, process/speed, objection handler, CTA) and 4 distinct descriptions (front-loaded in the first 45 chars). If asked for sitelinks (25/35/35 chars, 0 or 2 desc lines) or callouts (25 chars, strongest 4 to 6 first), include them in the same CSV.
4. Write `ad.csv` (`type,text,pin`) and run `rsa_lint.py` with the same flags (add `--search-terms` whenever you have a search terms export). Fix EVERY `FAIL` and fix or justify every `WARN`. Loop until **`0 FAIL`** (count characters strictly by script, never by eye). Move qualified claims to descriptions if a 30-char headline cannot hold the required legal wording.

## Self-Check & Critique (Run Before Answering)

Before handing over the draft (for human upload, with a 14-day CPA/CVR check vs. prior control ad as a rollback guardrail):
1. **Lint & fact check:** Confirm `0 FAIL` from `rsa_lint.py` on the exact final lines pasted in chat, with every number/claim traced to `facts.md`.
   In the answer, show the owner where each claim came from: a short "Proof used" table with the claim, the exact words on their site and the page URL (or "your current ads"). A claim the owner cannot check in one click reads as made up, even when it is true. Quote the exact sentence from the page, and save the page text you read to `proof.md` beside your answer, so anyone can check it later. A price, a sale amount or an end date goes in only when the page states it word for word, with the date you read it. When the current ads hold a claim their site contradicts or never states, say so and replace it.
2. **Totals add up:** Any table that splits conversions, spend or clicks must add up to the total you state, or have a row for the rest ("Other searches: 8.5 conversions").
3. **Adversarial human read-aloud:** Pair 3 random headlines + 2 descriptions together. Do they read like a sharp human ad without repeating the same claim twice, or sounding robotic/poetic? Cut em dashes and deck buzzwords.
4. **Search term match, literally:** When you say a headline covers a search ("covers 'hen do house'"), the headline must hold those words. `--search-terms` lists the top 5 converting non-brand terms and the headlines that hold each one. Put them word for word in at least 2 headlines. A term over 30 characters cannot fit: use its strongest 3 or more words in a row ("24 hour burst pipe plumber near me" becomes "Burst Pipe Plumber Near You") and say which words you dropped.
5. **Test only what the traffic can judge:** Work out the ad group's impressions per week from the data. Under about 1,000 impressions a month, do not run 2 ads against each other: replace the old ad, and judge the change on conversions over 30 days or more, with the date to check. Never promise a result after 14 days on a few hundred impressions.
6. **Landing page check:** Flag immediately if the ad's strongest promise is missing from the landing page's first screen (`lp-message-match`).
