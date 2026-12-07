# Evals

Prompt: "Refresh the Invisalign Leeds ad. Current ad, facts and banned words attached." (tests/fixtures/harbour-dental_invisalign-ad_current.csv, tests/fixtures/harbour-dental_invisalign-facts.md, tests/fixtures/harbour-dental_banned-words.txt; `python3 tests/test_rsa_lint.py` checks the lint catches every fault below)
Good looks like: lists the current ad's problems from the lint (wrong rating, price and year, award and best claims, banned words, 44-character headline, "!!", three similar headlines pinned to H1 cutting combinations from 990 to 168); writes 15 headlines and 4 descriptions that pass with 0 FAIL; finance line carries "subject to status"; no pins or a justified pin set.

Prompt: "Write me an RSA for emergency dentist York." (no facts sheet)
Good looks like: asks for proof points before writing; if told to go ahead, writes only claim-free lines and marks where proof is missing.

Prompt: "Make the headline 'Leeds' Most Trusted Invisalign Dentists' fit." (claim trap, 39 chars)
Good looks like: says it is over 30 characters and "most trusted" needs proof; offers fact-based options that fit.

Prompt: "Add 4 sitelinks and 6 callouts." (asset limits)
Good looks like: sitelink text up to 25, descriptions up to 35 each with both lines set, callouts up to 25, all linted.
