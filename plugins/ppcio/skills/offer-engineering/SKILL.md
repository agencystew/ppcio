---
name: offer-engineering
description: "System 5 (Offer Engineering & Competitive Positioning): capture your live site and top 3 to 5 local or SERP competitors, compute real margin-safe CAC and CPL limits, expose where you sound identical to every rival, and engineer 3 profitable testable offers with matching linted ads and landing page hero blocks. Use whenever someone asks to improve their offer, beat competitors, add a guarantee or risk reversal, fix weak conversion rates across all channels, or differentiate from rivals."
---

# Offer Engineering & Competitive Positioning System

> **How you report.** Write about their business and buyers, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. Speak in plain human English with zero em dashes.

A brilliant Google Ads setup aimed at a weak offer loses every time to an average campaign aimed at an irresistible offer. Think like a senior Growth Strategist diagnosing Layer 1 (Strategy Foundation) before touching Layer 4 (bids and keywords). Form a clear hypothesis: if paid search, paid social, and organic traffic all convert poorly, the offer is the constraint, not the bid strategy. Why run real unit economics first: inventing a 25% discount or expensive freebie that wipes out margin destroys profit even when leads double.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- **State-Machine Workflow Harness (Run after every step):** Drive every full Offer Engineering run through `node "${CLAUDE_SKILL_DIR}/../../core/flow.cjs" next offer offers/<slug>`. Code enforces the step sequence, margin affordability math, zero-fabrication fact checks, plain human voice, and a fresh blind buyer critique before handoff.

## The 5-Step Harnessed Workflow

1. **Live Market Offer Matrix (`offers/<slug>/market-matrix.md`):**
   - Capture the user's live page and 3 to 5 real SERP competitors (reusing `landing-pages/<site>/` captures if already present).
   - Map every competitor side by side across: **Headline promise, Price/Financing anchor, Speed/Timeline promise, Guarantee/Risk reversal, Frictionless entry step (free audit/quote/sample), and Social proof.**
   - Name the exact "sea of sameness" where every business sounds identical, and name the unclaimed white space.
2. **`$0` Unit Economics & Margin Gate (`offers/<slug>/offer-math.json`):**
   - Ask for real average deal value, gross margin %, lead-to-sale close rate % (`100%` for ecommerce), and repeat LTV multiplier (never invent margins; ask if missing).
   - Run: `python3 "${CLAUDE_SKILL_DIR}/scripts/offer_math.py" --deal-value <V> --gross-margin <GM> --close-rate <CR> --ltv-mult <LTV> --offer-cost <COST> --discount-pct <DISC>`
   - **Hard guard:** Reject any offer that triggers `MARGIN_BREACH` (<= 0 first-order GP) or eats >55% of first-order gross profit on low-LTV (`<= 1.2x`) businesses. Prefer high-perceived-value, low-hard-cost offers (speed guarantees, written upfront pricing, zero-obligation diagnostic, risk reversal) over cash discounts.
3. **Engineer 3 Margin-Safe Testable Offers (`offers/<slug>/offers.md`):**
   - **Offer A (Risk Reversal / Guarantee):** Removes the buyer's #1 fear (wasted money, bad workmanship, lock-in).
   - **Offer B (Frictionless Entry Step):** Lowers commitment before the big purchase (e.g., 24-hour written fixed quote, 15-minute diagnostic, sample pack).
   - **Offer C (Value Stack / Speed Differentiator):** Pairs a fast timeline or concrete bonus nobody else in the matrix claims.
   - Include exact allowable CPL/CAC from `offer-math.json`, a concrete 14-day split-test plan (`>= 20` clicks or `>= 5` conversions before calling a winner), and a clear rollback rule.
4. **Matching Ad Headlines & Hero Copy + Hard Gate:**
   - Write 6 RSA headlines (`<= 30` chars verified via `rsa_lint.py`) and 1 ready-to-drop Landing Page Hero block for the winning offer, citing zero invented ratings, credentials, or prices.
5. **Fresh Blind Skeptical-Buyer Critique (`judge-1.json`):**
   - Test the 3 offers against a skeptical buyer judge who compares them side by side with the real competitor matrix and kills any generic cliché.

## Weak 5/10 vs. 10/10 Offer Engineering

- **Amateur:** *"Offer 20% off your first order and say '100% satisfaction guaranteed' to boost conversions by 35%!"* (Unchecked margin destruction, generic cliché, invented % lift.)
- **10/10 Senior:** *"All 4 local roofers say 'Free Estimate' with zero timeline or price clarity. At \$14,000 avg job, 42% margin, and 25% close rate, your allowable CPL is \$1,176, while a 10% cash discount would destroy \$1,400 of profit. Instead, test Offer B: 'Same-Day Drone Roof Photo Report + Fixed Written Quote Good for 30 Days' (\$35 hard cost, keeps 99% of margin, zero rivals offer it). Paired with 6 linted 30-char headlines and a 14-day split test."*

## Self-Critique (Run Before Answering)

1. **Margin & fact honesty:** Did `offer_math.py` confirm every proposed offer stays profitable (`PROFITABLE_OFFER`), with zero invented certifications, reviews, or percentage-lift promises?
2. **Market contrast check:** Does each offer directly exploit a concrete gap observed in the captured competitor matrix rather than generic marketing advice?
3. **Clean handoff:** Plain human English with zero em dashes. Offer naturally to build the winning offer into a live Landing Page (`landing-page`) or Creative Pack (`creative-direction`).
