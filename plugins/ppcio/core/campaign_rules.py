"""One set of campaign rules for every PPC.io audit.

ops_engine.py (many accounts, the ops page) and audit_engine.py (one account, the
deep audit) both call these functions. Before 5 Dec 2026 each had its own copy, and
the same export could get two answers: a campaign with the business name in it was
brand in one and non-brand in the other, and Performance Max could be protected in
one and held in the other. dev/eval_behavioral.py test 41 runs both on one file and
fails if their waste or protect lists differ.
"""
import re

BRAND_MARK = re.compile(r"\b(brand(ed)?|trademark|tm|br)\b", re.I)
NON_BRAND_MARK = re.compile(r"\b(non[\s_-]?brand(ed)?|generic)\b", re.I)
PMAX_MARK = re.compile(r"pmax|performance\s*max", re.I)

# Used only when there is no goal and no conversion at all, so a yardstick exists.
FALLBACK_TARGET = 100.0


def is_brand(name, pattern=""):
    """A campaign is brand only when its name says so ("Brand", "Branded", "TM", "BR").

    The business name alone is not enough. Most small accounts put it in every campaign
    name, and calling that brand hid all the spend from the non-brand checks (a live
    account, 5 Dec 2026). A pattern narrows the marked campaigns; brand_note() drops a
    pattern that matches none of them."""
    name = name or ""
    if NON_BRAND_MARK.search(name) or not BRAND_MARK.search(name):
        return False
    return bool(re.search(pattern, name, re.I)) if pattern else True


def brand_note(names, pattern=""):
    """Returns (pattern to use, note or ""). Says so when the pattern is useless."""
    if not pattern or not names:
        return pattern, ""
    marked = [n for n in names if is_brand(n, "")]
    hits = [n for n in marked if re.search(pattern, n, re.I)]
    if hits:
        return pattern, ""
    every = all(re.search(pattern, n, re.I) for n in names)
    if every:
        head = (f"BRAND_PATTERN_MATCHES_EVERY_CAMPAIGN: '{pattern}' is in all {len(names)} campaign names, "
                "so it is the account's naming, not its brand campaigns. ")
    else:
        head = f"BRAND_PATTERN_MATCHES_NO_CAMPAIGN: '{pattern}' matches no brand campaign name. "
    tail = (f"Counted the campaigns named brand instead: {', '.join(marked)}." if marked
            else "No campaign is counted as brand. Split brand searches from the search terms report.")
    return "", head + tail


def is_pmax(name, ctype=""):
    return bool(PMAX_MARK.search(f"{name} {ctype}"))


def target_for(goal, nonbrand_cpa, total_cpa):
    """The yardstick, and whether it is a real goal or the account's own average."""
    if goal:
        return goal, "goal"
    return (nonbrand_cpa or total_cpa or FALLBACK_TARGET), "account average"


def judge(c, target, nb_cvr, target_roas=None, brand_cvr=None):
    """One campaign's verdict. c needs: cost, clicks, conversions, is_brand, is_pmax,
    and optionally roas. Returns (verdict, expected_leads), verdict one of:
    brand, pmax, noise, waste, protect, close, none.

    - brand: brand searches, judged apart from the rest.
    - pmax: Performance Max is never protected unchecked. Brand searches and button
      taps can make it look cheap (a test run, 5 Dec 2026).
    - noise: under 20 clicks, or no result where fewer than 2 were due and it has
      spent less than the target.
    - waste: no result where 2 or more were due or it spent the target; ROAS more than
      25% under the target; or cost per result 35% over the target on 3 or more.
    - protect: at or under the target on 3 or more results.
    - close: within 15% of the target on 10 or more results. Leave it running.
    """
    rate = (brand_cvr if (c["is_brand"] and brand_cvr is not None) else nb_cvr) or 0.05
    exp = c["clicks"] * rate
    conv, cost = c["conversions"], c["cost"]
    cpa = cost / conv if conv > 0 else None
    roas = c.get("roas")
    if c["is_brand"]:
        return "brand", exp
    if c["clicks"] < 20 or (conv == 0 and exp < 2.0 and cost < target):
        return "noise", exp
    if conv == 0 and (cost >= target or exp >= 2.0):
        return "waste", exp
    if target_roas and roas is not None and roas < target_roas * 0.75:
        return "waste", exp
    if cpa is not None and cpa > target * 1.35 and conv >= 3:
        return "waste", exp
    if c["is_pmax"]:
        return "pmax", exp
    if target_roas:
        # A shop is judged on sales value, never on cost per conversion. Before 7 Dec 2026 a campaign with
        # conversions but no sales value (an "Add to cart" made Primary) had roas None, fell through to the
        # CPA test below and was put on the PROTECT list with £0 in sales (AX run, Harbourline Clearance).
        if roas is not None and roas >= target_roas:
            return "protect", exp
        if roas is not None and roas >= target_roas * 0.85 and conv >= 10:
            return "close", exp
        return "none", exp
    if cpa is not None and cpa <= target and conv >= 3:
        return "protect", exp
    if cpa is not None and cpa <= target * 1.15 and conv >= 10:
        return "close", exp
    return "none", exp
