---
name: creative-direction
description: "System 6 (Creative Direction, Meta Fatigue & Short-Form Video Scripts): catch fatiguing Meta, PMax, or YouTube winners 4 to 5 days before CPA spikes, mine real customer phrases from saved reviews and call notes, and produce 8 review-backed static ad concepts plus 5 shot-by-shot short-form UGC/video scripts checked by a blind Creative Director. Use whenever someone asks for Meta ads, YouTube or UGC video scripts, creative fatigue checks, PMax asset briefs, or fresh ad hooks."
---

# Creative Direction, Meta Fatigue & Video Script System

> **How you report.** Write about their buyers, products, and real proof, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error. Speak in plain human English with zero em dashes.

When everyone uses AI to write generic ads, generic AI ads stop working. Think like an elite Creative Director grounded in real customer proof: form a sharp hypothesis about why current ads are tiring out or failing to stop the scroll, mine real buyer language before writing a single word, and reject every cliché that sounds like an AI prompt. Why catch fatigue early (`frequency >= 3.2` + `>= 20%` CTR/thumbstop decay): waiting until CPA doubles forces panic launches; launching fresh hook variations 4 to 5 days early preserves winning momentum.

## Start here

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- **State-Machine Workflow Harness (Run after every step):** Drive every full Creative Production run through `node "${CLAUDE_SKILL_DIR}/../../core/flow.cjs" next creative creative/<slug>`. Code enforces fatigue forensics (when data exists), real voice-of-customer grounding, zero AI slop / zero invented claims, and a blind Creative Director judge before handoff.

## The 4-Step Harnessed Workflow

1. **`$0` Creative Fatigue & Hook Forensics (`creative/<slug>/fatigue.json` when Meta/PMax/YouTube CSV is provided):**
   - Run: `python3 "${CLAUDE_SKILL_DIR}/scripts/creative_fatigue.py" --csv <ads_daily.csv> [--target-cpa <CPA>]`
   - Separate **Fatiguing Winners (replace in 4 to 5 days)**, **Proven Hooks to Scale**, **Dead Creatives to Cut** (`>= 2x` CPA with `0` conversions), and **Learning Protected** (`< 4` days or `< 1x` CPA spend - never cut early!).
2. **Real Voice-of-Customer Proof Harvest (`creative/<slug>/voice-facts.md`):**
   - Pull exact customer quotes, specific objections, prices, timeframes, and real outcomes from the user's website, `landing-pages/<site>/facts.md`, saved reviews, search terms, or `accounts/<slug>/book.md`.
   - **Zero-fabrication law:** Never invent a review, customer count, star rating, or percentage lift. Every proof line in an ad must trace back to `voice-facts.md`.
3. **Creative Production Brief (`creative/<slug>/creative-pack.md`):**
   - **8 Static Ad Concepts:** Exact visual layout, primary headline, short body copy, real proof citation from `voice-facts.md`, and clear CTA across distinct buyer angles (pain, speed, price clarity, objection killer, before/after).
   - **5 Short-Form UGC / Reels / YouTube Video Scripts (20 to 35 seconds each):**
     - `0-3s Hook:` Exact visual action + first spoken line (pattern interrupt grounded in a real buyer pain).
     - `3-18s Proof & Mechanism:` Show the real product, service, or review quote (no generic "we're the best").
     - `18-30s Offer & CTA:` Concrete next step matching the landing page word for word.
   - **14-Day Creative Test Plan:** Exact budget allocation, minimum `>= 5` conversions or `>= 2x` CPA test floor, and kill/scale rules.
4. **Hard Anti-Slop Gate + Blind Creative Director Judge (`judge-1.json`):**
   - Mechanically blocks robotic corporate buzzwords, em dashes, and unverified percentage claims, then runs a fresh blind Creative Director review until every concept reads like a real person talking to a buyer.

## Weak 5/10 vs. 10/10 Creative Direction

- **Amateur:** *"Hook: Tired of plumbing problems? Discover top-tier quality service tailored for your needs today! Click to learn more!"* (Generic corporate filler, zero real proof, invisible in a feed.)
- **10/10 Senior:** *"Ad #2 ('Weekend Leak Photo') hit 3.8 frequency and CTR dropped 29% - replace within 4 days. New UGC Video Script #1: [0-3s: Phone camera pointed at dripping pipe under kitchen sink] 'Called three plumbers at 7 PM and got three voicemails.' [3-18s: Shows real 4.9-star Austin review + live arrival text] 'Apex texted a fixed written quote in 14 minutes and showed up by 8:30.' [18-28s: Tap CTA] 'Tap for your written Austin quote before a tech leaves.'"*

## Self-Critique (Run Before Answering)

1. **Zero-slop & proof check:** Does every single headline, static concept, and video script cite real facts from `voice-facts.md` with zero invented claims, zero em dashes, and zero generic AI ad phrases?
2. **Restraint check:** Did you protect learning ads (`< 4` days or `< 1x` CPA) and clearly tell them which proven hooks to keep scaling?
3. **Clear handoff:** Offer to build a matching landing page for the top ad angle (`landing-page`) or sharpen the underlying offer (`offer-engineering`).
