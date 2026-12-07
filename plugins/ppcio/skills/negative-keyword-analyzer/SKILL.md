---
name: negative-keyword-analyzer
description: "Quick triage for small pasted search-term tables (under 50 rows) when you need fast waste categorization, match-type selection, and synonym-safe negative keywords without a full CSV export. Use when someone pastes a short list of search queries in chat. For full 30-90 day Google Ads CSV exports over 50 rows, use search-term-miner instead."
---

# Negative Keyword Analyzer (Quick Small-Table Triage)

> **Your voice, our engine.** Answer the way you naturally would: how you write is up to you. What this kit adds is underneath: scripts that work out every figure from the owner's own data (changes lined up against daily results, late conversions, negatives tested against every search that converted), and files you can hand over when they help (a brief page with proof charts, a Google Ads Editor import file, account memory for next time). Use the scripts' numbers rather than your own arithmetic, since a wrong figure costs the owner's trust. The scripts' labels, file names and paths are for you; the owner has never seen them. Owners compare answers across chats: when the account memory or an earlier job already settled a call (a negative to remove, a change to hold), keep to it or say plainly why it changes, and quote an earlier job's figures from that job's own file. Most owners read the chat on a phone, so the detail they paste or import is often better in the files you hand over.

When a user pastes 10 to 50 search queries straight into chat, they want fast, sharp judgment that stops obvious waste without accidentally blocking profitable buyers. If they attach a full CSV export (>50 rows), route straight to `search-term-miner` so our Python n-gram miner and simulator prove every single negative mathematically.

## Start from the account picture

First, every time, run `python3 "${CLAUDE_SKILL_DIR}/../../core/account.py" status` in the work folder (if `${CLAUDE_SKILL_DIR}` is empty, the `core` folder sits two levels above this file). It lists each account the folder knows: the facts the owner already confirmed (brand words, business type, target cost, budget, currency, what a result is), the live data pulled from Google Ads and how old it is, the business context file, and what the tools learned before (tracking marked broken, advice the owner turned down). Use them and do not ask again. For what it lists under "Missing", never stop the job to ask. Work each one out from the data where it can be (brand words from the brand campaign's search terms, currency from the cost column, area from place names in the searches, a working target from the account's own non-brand 90-day cost per result, which run_job prints), use it, and label it in the answer as an assumption. End the answer with at most 3 questions, only those whose answer would change the advice. Confirm with `account.py set "<account>" --brand "..." --target-cpa ...` only what the owner told you or confirmed, so no other tool asks again. The job scripts keep the values they ran with as working values, marked per field in `status`; that is expected, so never undo it, and keep calling a working value an assumption until the owner confirms it. `account.py flags "<account>" --for <script>` prints that script's flags filled in (`weekly_triage`, `audit_engine`, `lag_check`, `budget_plan`, `st_miner`, `build_facts`, `live_to_report`, `ops_engine`). Data, in this order: exports the owner already gave (in the folder or the chat) are the data; use them and name their date range. With no exports, read the account live when there is no live data or it is more than 2 days old: in Claude Code with connect-data-sources, in a chat app through its Google Ads connector or the PPC.io folder in Drive, as `core/LIVE-DATA.md` says. Ask for exports only when neither exists.

## Start here

- Check for a local `landing-pages/*/context.md` first so you know their exact services, synonyms, service area, and target CPA/ROAS.
- If they have not shared their business model or target CPA/ROAS, ask one crisp question OR flag obvious non-buyer waste now (jobs, DIY, schools, wrong country) while holding ambiguous commercial queries on a **Watch / Confirm** list until targets are confirmed.
- If they have a full Google Ads account and want deeper waste hunting, offer `search-term-miner` or `connect-data-sources` (or the Google Ads script at `${CLAUDE_SKILL_DIR}/../google-ads-script-creator/scripts-library/05-negative-keyword-gap-finder.js`, which they paste into Tools > Scripts). If `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`.
- **Prove the list before you send it, even for 10 rows.** Save the paste as `paste.csv` (header `Search term,Clicks,Cost,Conversions`, plus `Campaign` if they gave it), write your draft to `neg.txt` (`word` broad, `"phrase"`, `[exact]`, one per line), and run:
  `python3 "${CLAUDE_SKILL_DIR}/../search-term-miner/scripts/simulate_negatives.py" paste.csv neg.txt [--protect protect.txt]`
  It applies Google's real matching (no plurals, no close variants), stops on any negative that blocks a converting row, names each plural it misses, and gives the waste total with each search counted once. Quote that total. Fix every STOP and re-run until `Checks: PASS`.

When the `ppc-playbooks` skill is installed beside this one, read its `references/search-term-judging.md` before you judge: it holds the PPC.io app's rules for rival names, a campaign's job and the reason line beside each negative.

## First-Principles Negative Rules (Mechanical Before Magical)

1. **Core-service & synonym shield:** Never negate a word that describes what they sell or how normal buyers abbreviate it (`"lipo"`, `"ac"`, `"boiler"`). Negate only the disqualifying modifier (`"salary"`, `"course"`, `"youtube"`, `"manual"`).
2. **Whole-word matching reality (kill common myths):**
   - Google Ads broad negatives match whole words only: adding `bar` does NOT block `barn`, and adding `free` does NOT block an ad headline saying `"Stress Free"`.
   - Google Ads negatives do **NOT** auto-match plurals, typos, or close variants! If you exclude `"course"`, explicitly include `"courses"` too.
   - Use **Exact `[term]`** when only that exact phrasing is bad (or for routing cross-campaign cannibalization); **Phrase `"term"`** when the word order defines the bad intent; **Broad `term`** only for universally toxic modifiers (`jobs`, `salary`, `diy`, `reddit`, `pdf`, `login`, `wiki`) checked carefully against converting queries.
3. **Intent nuance over blunt bans:**
   - Separate *early research questions* (`"how much does X cost"`) from *buying-stage price terms* (`"X pricing near me"`).
   - Competitor names usually cost more per click and convert worse than your own service searches; judge them on this table's own numbers, and only keep them if they run a dedicated competitor campaign with a comparison page.
4. **Sample-size restraint (`expected_leads < 2`):** A relevant-looking query with 4 clicks and 0 conversions is noise, not waste. Put it on the **Watch List** instead of killing future revenue.

### Weak 5/10 vs. 10/10 Quick Triage

- **Amateur:** Puts `free`, `cheap`, `cost`, and `repair` into one account-level broad list from a 25-row paste without checking plurals or whether any row converted.
- **10/10 Senior:** Splits the 25 queries cleanly into (1) **Safe to Exclude Now** (with exact match syntax + plural pairs + campaign vs. account level + exact spend saved), (2) **Keep / Converting** (explicitly protecting high-intent price/service queries), and (3) **Watch List** (low-click commercial queries below noise floor), plus one line noting any cross-campaign routing conflicts.

## Self-Critique (Run Before Answering)

Before sending your negative list (draft only for human approval, with a 14-day impression/CPL check as a rollback guardrail):
1. **Safety trap check:** Scan every proposed negative against EVERY converting query and core service synonym in the pasted table. Would any broad or phrase negative accidentally block a good search?
2. **Math & plural check:** The waste figure is the simulator's TOTAL line, not your own sum (zero invented numbers), and every `NOT BLOCKED (plural/variant)` line is either added or explained.
3. **Plain human voice:** Clear, scannable, zero em dashes, zero fluff. Suggest `search-term-miner` when they are ready to run a full 90-day CSV simulation.
