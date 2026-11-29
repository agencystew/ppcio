# Build one client report, at the level of the best agency in the world

Use this path when the buyer wants the report itself now: "build the report I send this client", "make my monthly report", or when no one can answer questions. It makes one finished report, not 4 versions.

## 1. Brand (2 minutes)

- When you know the agency's website, the report wears the agency's brand, with "Prepared for <client>" and the client's logo small.
- When you do not know it, the report wears the client's brand, from the client's website (their ads' final URL is in ads.csv). A client who opens a report in their own colours, fonts and logo feels it was made for them.
- Run `node "${CLAUDE_SKILL_DIR}/scripts/brand_harvest.cjs" --out-dir reports/<slug> --org "<name>" --url "<site>"`. Open `inputs/brand-site-desktop.png` and `inputs/brand.md`. Use their real logo, colours, fonts and voice.
- Never put a name or email address in the report that the buyer did not give you. When you do not know the agency's name, leave the "Prepared by" line out.

## 2. Facts (5 minutes)

- Work out every figure with a script from their CSVs, and save the figures to `reports/<slug>/facts.json`. When there is a daily CSV, use `scripts/build_facts.py`. Otherwise compute the totals yourself in Python. Never type a figure by hand.
- Read the account like a senior PPC manager before you design. Find the one thing that limits results (budget, searches, click cost, the page or tracking) and prove it with 2 numbers.
- Read every search term. A term for a different buyer is waste even when it looks relevant: "stag" for a hen business, "jobs" or "free" for a paid service, a city they do not serve. Name each one with its cost.
- Read every live ad against their website. A price, offer, date or place in an ad that the site does not match costs trust and money: quote both ("Ad: from £150pp. Site: from £299pp").
- Before you design, sweep 6 things and write what you find in `reports/<slug>/findings.md`. Each one goes in the report when it costs money or trust:
  1. Wrong-buyer search terms, with their cost.
  2. Every live ad against the site: prices, offers, dates ("2026 Dates Booking Fast"), places it names that the account does not serve, and claims the site does not make. Also check each ad's final URL against its ad group: an Edinburgh ad group whose ad sends people to the Highlands page is a fault to name.
  3. Tracking: do conversions count real enquiries? A conversion value that is a round placeholder (for example £200 on 33 conversions) means the account cannot see revenue. Say so and say the fix.
  4. Dead ad groups and keywords with no impressions, and why.
  5. Ads against each other in the same ad group: name the winner with both conversion rates ("new Bath ad 25%, old ad 7%").
  6. How much of the spend the search terms report shows. When it is under 80%, say what share you can see.
- Act, do not watch. A search term that is clearly for another buyer is added as a negative keyword now, and the report says so. "Watching" is only for a term that could still convert.
- Name each campaign and ad group as it is named in the account, then say in plain words what it targets only when the data shows it.
- Say what you changed or will change, and what the client must decide. One decision, with the cost and the expected result.

## 3. Design (the most important step)

The report is the agency's best sales tool. The client should open it, understand the month in 10 seconds and want to show it to their boss. Generic dashboard cards, a grid of equal boxes and a wall of tables look like every AI report from 2024. That is the failure to avoid.

- One idea carries the first screen: the month's result and the one reason for it, in big type, in their brand. Example: "33 enquiries at £22.83. The budget ran out on 61% of days people searched."
- One signature chart made for this account, drawn in SVG: for example the searches you showed for against the searches you missed, or cost per enquiry by area. Big, labelled in plain words, with the source beside it.
- Then at most 4 short sections: what worked, what we fix, the decision we need from you, the detail table at the end.
- Use their photos or logo, their colours and fonts, generous space, and confident type. Body text 16 px or more. Nothing under 13 px.
- It must work at 390 px on a phone. Nothing wider than the screen.
- Every figure says where it comes from ("Google Ads, 29 Oct to 27 Nov").
- Write for the business owner, not a PPC manager: "enquiries", "people searching", "cost per enquiry". Explain any Google Ads term in the same line.

## 4. Check with fresh eyes, until 9

1. Render the report at 1440x900 and 390x844, first screen and full page: `node "${CLAUDE_SKILL_DIR}/scripts/studio_board.cjs" shot <report.html> <out-dir>`. Look at every image and fix what is weak. Do this at least twice.
2. Start a NEW subagent each round as an outside judge. Give it only `${CLAUDE_SKILL_DIR}/steps/judge-report.md`, the 4 render paths and `facts.json`. It writes `critique-N.md`.
3. Fix the worst points first. Cutting is the strongest fix. Render and look again.
4. Repeat until a judge scores 9 or more overall, or after 3 rounds. Keep the best round.
5. Run `python3 "${CLAUDE_SKILL_DIR}/scripts/verify_report.py" --facts <facts.json> --draft <report.html>` when facts.json came from build_facts.py. Otherwise check each figure against your script's output.

## 5. Hand over

Reply with the path to the report, then 3 lines: the month in one sentence, the decision the client must make, and anything the agency must confirm (a figure that may still change, a name you guessed).
