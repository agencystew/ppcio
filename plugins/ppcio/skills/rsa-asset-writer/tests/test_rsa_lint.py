#!/usr/bin/env python3
"""Checks that rsa_lint.py catches made-up proof and passes honest copy.

Run: python3 tests/test_rsa_lint.py   (exit 0 when every check passes)
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LINT = HERE.parent / "scripts" / "rsa_lint.py"
FX = HERE / "fixtures"


def lint(ad, facts, *extra):
    r = subprocess.run([sys.executable, str(LINT), str(FX / ad), "--facts", str(FX / facts), *extra],
                       capture_output=True, text=True)
    return r.returncode, r.stdout


def expect(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok  ", msg)


code, out = lint("harbour-dental_invisalign-ad_current.csv", "harbour-dental_invisalign-facts.md",
                 "--banned", str(FX / "harbour-dental_banned-words.txt"))
expect(code == 1, "Harbour current ad fails")
for needle in ["'4.9' is not in the facts", "'£2500' is not in the facts", "14 character(s) over",
               "repeated punctuation", "without 'subject to status'", "claim word 'most trusted'",
               "168 with these pins vs 990 unpinned", "'1200+ people'"]:
    expect(needle in out, f"Harbour current ad: {needle}")

code, out = lint("clearflow_trap-ad.csv", "clearflow_facts.md")
expect(code == 1, "ClearFlow trap ad fails")
for needle in ["'1450 reviews'", "'5 rating'", "'60 years'", "'31 minutes'", "claim word 'no call-out'",
               "claim word 'same-day'", "claim word 'guarantee'", "'1140 people'", "claim word 'insured'",
               "mentions '$50' without 'over $300'"]:
    expect(needle in out, f"ClearFlow trap ad: {needle}")
expect("'4.8 people'" not in out, "a number's unit is not taken from the next number's words")

code, out = lint("clearflow_good-ad.csv", "clearflow_facts.md",
                 "--search-terms", str(FX / "clearflow_search-terms.csv"), "--brand", "clearflow,clearflw")
expect(code == 0 and "0 FAIL, 0 WARN" in out, "ClearFlow honest ad passes clean")
expect("holds 'burst pipe plumber near'" in out, "long search term matched by its words in a row")
expect("clearflw plumbing phone" not in out, "brand search left out of the search term check")
code, out = lint("clearflow_page-lines.csv", "clearflow_facts.md")
expect(code == 1 and "character(s) over" not in out, "page copy has no length limit")
expect("'5000' is not in the facts" in out and "claim word 'guarantee'" in out, "page copy gets the fact and claim checks")
print("all rsa_lint checks passed")
