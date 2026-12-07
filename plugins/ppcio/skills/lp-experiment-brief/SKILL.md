---
name: lp-experiment-brief
description: "Turn a landing page conversion finding into a clear, buildable developer/designer handoff brief or single-variable A/B test spec with honest statistical power, low-traffic guidance, and QA/rollback guardrails. Use when scoping a landing page test or writing a CRO ticket. Not for finding Google Ads campaign experiments (use ppc-experiment-finder instead)."
---

# Landing Page Experiment & Developer Brief

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

Most CRO tests fail before they even launch: teams bundle five unrelated changes into one messy redesign, run a split test on 80 visitors a week where math can never reach significance, break GTM conversion tracking during the build, or hand a designer vague feedback like *"make the hero pop"*. Your job is to turn a sharp conversion hypothesis into one clean, verifiable change that any designer or developer can ship cleanly and measure honestly.

## Start here

- Check if a local `landing-pages/<site>/` folder exists. If so, read `context.md`, `audit.md`, `audit/leaks.json`, `facts.md`, and `inputs/site-facts.json` (especially platform and tracking tags) first.
- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- No folder but a URL: capture the page first, so the brief is built on the real phone screen and the real tracking tags: `bash "${CLAUDE_SKILL_DIR}/../landing-page/scripts/kit.sh" setup`, then `bash "${CLAUDE_SKILL_DIR}/../landing-page/scripts/kit.sh" capture <url> landing-pages/<site> --quick`. Read `inputs/live-phone-today.png`, `inputs/site-page-text-phone.md` and `inputs/site-facts.json` (its `tags`, `forms`, `phone_numbers` and `platform` are your keep list). If the capture fails, ask for a phone screenshot and say the tag list is unchecked.
- If the user has traffic and conversion numbers from GA4 or Google Ads, size the test with code, never by feel:
  `python3 "${CLAUDE_SKILL_DIR}/scripts/test_runtime.py" --visitors <per month> --conversions <per month> [--lift 20]`
  It gives the visitors and conversions each version needs and the weeks it takes (95% confidence, 80% power), with a verdict: `SPLIT_TEST_OK` (8 weeks or less), `SPLIT_TEST_SLOW` (8 to 16), `SHIP_AND_WATCH` (over 16). Quote its weeks figure. If they have no numbers, ask for monthly page visitors and monthly conversions (or offer to pull them via `connect-data-sources`) before estimating runtime.

## First-Principles Testing & Handoff Rules

1. **Separate the Evidence Contract from the Build Direction:** Lock verified business claims, prices, phone numbers, legal copy, and tracking tags as immutable facts because designers and developers otherwise accidentally invent a stat or drop GTM/Google Ads conversion tags. Zero fabricated numbers, testimonials, or lift promises are ever allowed.
2. **One primary lever per test:** Isolate ONE buyer problem and ONE coherent change so results stay interpretable. (Wait: changing a headline AND its matching subhead + hero button is one coherent message-match lever; changing the hero, rewriting pricing, and swapping the form simultaneously is a blind gamble.)
3. **Be ruthlessly honest about sample size & traffic:**
   - Never pretend a low-traffic SMB page can run a clean A/B test. As a rough guide, a page at a 5% conversion rate with **300 conversions a month** needs about 12 weeks to find a 20% change and about 21 weeks to find a 15% change. A page with 42 leads a month needs well over a year. Run `test_runtime.py` for the real figure.
   - Below that threshold, tell them straight: **ship the obvious high-confidence fix directly** (with strict desktop/mobile/form/tracking QA and a clear rollback snapshot) instead of wasting months on an underpowered split test, and note plainly that simple before/after comparisons cannot isolate seasonality or ad-mix shifts on their own.
   - Remember: an audit score is NOT a conversion rate, and raw button clicks are NOT revenue. Always anchor success on **qualified leads, bookings, or sales** (plus guardrail metrics like bounce rate, lead close rate, or mobile page speed).

### Weak 5/10 vs. 10/10 Senior Brief

- **Amateur:** *"Test a cleaner hero with better social proof and a stronger CTA button to lift conversions by 20% over the next two weeks."* (Bundles multiple guesses, invents a fake 20% lift promise, skips mobile specs, ignores traffic math and tracking protection.)
- **10/10 Senior:** *"Hypothesis: Mobile Google Ads clicks (1,800/mo, 42 leads/mo) miss the $75 off offer and 17,000+ Google reviews because both sit off-screen on 390px devices. At a 2.3% lead rate, a clean split test would need about 18,000 visitors per version, which is 87 weeks of this traffic, so ship direct with a rollback checkpoint. Change: Insert verified 4.8-star/17,000+ badge and '$75 off any service' directly above the existing 'Call Now: (303) 555-0148' button on mobile. Keep: GTM, Google Ads call-swap script, phone href, and form action untouched. Check: Verify DNI phone swap, form submit, and 0px mobile overflow before launch; track answered calls over 60 seconds and valid forms over 14 to 28 days."*

## Flexible Output Structure

Adapt depth cleanly to what the user needs (a sharp 1-screen ticket for a solo dev, or a complete Jira/agency client spec when requested), always covering:
- **Hypothesis & Target Problem:** The exact buyer blocker, backed by real page/analytics evidence.
- **Exact Change (Desktop & 390px Mobile):** Paste-ready copy, proof placement, and layout specifics with zero ambiguity.
- **Immutable Keep List (Guardrails):** Claims, prices, disclaimers, working form endpoints, DNI phone scripts, and tracking tags (`GTM`, `GA4`, `Google Ads`) that MUST stay intact.
- **Ship vs. A/B Test Decision & Math:** Honest runtime estimate (if traffic supports a split test) OR direct-ship recommendation with a clear rollback trigger (e.g., once the new version has had enough clicks to expect 20 qualified leads at the old rate, revert if it brought 13 or fewer with a stable traffic mix). A trigger on a few hundred clicks at a 2% to 5% rate is noise.
- **Pre-Launch QA & Success Metric:** Exact primary metric (qualified enquiries/sales), guardrail metric, and 4-point QA check (desktop, 390px phone, test submission/call, tag firing check).

## Self-Critique (Run Before Answering)

Before handing over the brief, challenge it like a picky lead engineer and CRO director:
1. **Ambiguity test:** Could a developer build this cleanly tomorrow morning without Slack-messaging five follow-up questions?
2. **Truth & math test:** Did I promise a fake percentage lift? Did I recommend an A/B test on too few conversions? Did I protect tracking tags and form endpoints explicitly?
3. **Voice check:** Clear, direct, plain human prose with zero em dashes or marketing fluff.

Pair naturally with `lp-copy-rewrite` to draft exact test copy, `lp-buyer-objections` to sharpen the hypothesis, or `ppc-experiment-finder` when the bigger test belongs inside Google Ads campaigns.
