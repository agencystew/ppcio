#!/usr/bin/env python3
r"""Find wasted spend in a Google Ads search terms report with n-grams judged against YOUR targets.

Usage:
  python st_miner.py search_terms.csv --target-cpa 60 [--campaign-target "Implants=90" ...]
         [--target-roas 4.0] [--protect protect.txt] [--services services.txt]
         [--locations locations.txt] [--exclude-campaign "Brand"] [--min-multiple 1.0]
         [--low-spend 30] [--out candidates.csv]

Reads messy UI downloads (title lines, Total rows, currency signs, UTF-16
or tab-separated files) or MCP rows (search_term_view.search_term,
metrics.cost_micros ...).

Flags an n-gram when it has zero conversions and cost of at least
min-multiple x the spend-weighted target CPA of the queries it appears in
(so a £90 Implants target and a £60 account target are both respected).
With --target-roas, the target CPA is implied: average conversion value /
target ROAS; n-grams that convert but at under half the target ROAS are
listed separately for review.

Protection:
  protect.txt   brand terms, competitor names you bid on, never-negate words.
                An n-gram containing one is never proposed.
  services.txt  what you sell. Never proposed on its own (negate the modifier).
  locations.txt "campaign text: town, town" per line. A query in campaign A
                naming a town only another campaign targets is flagged as a
                campaign-level location negative, never a shared-list one.

An n-gram whose queries are all covered by a bigger candidate already listed
is hidden ("covered by"), so the list shows themes, not fragments.
"""
import argparse
import os
import collections
import csv
import re
import sys

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # sibling imports work under python3 -I too
from gads_io import load_table, num, check_totals, currency_of

ALIASES = {
    "term": ["Search term", "search_term_view.search_term", "Query"],
    "match": ["Match type", "Search terms match type", "segments.search_term_match_type"],
    "campaign": ["Campaign", "campaign.name"],
    "adgroup": ["Ad group", "ad_group.name"],
    "impr": ["Impr.", "Impressions", "metrics.impressions"],
    "clicks": ["Clicks", "metrics.clicks"],
    "cost": ["Cost", "metrics.cost"],
    "cost_micros": ["metrics.cost_micros"],
    "conv": ["Conversions", "Conv.", "metrics.conversions"],
    "value": ["Conv. value", "Conversion value", "metrics.conversions_value"],
    "added": ["Added/Excluded", "search_term_view.status"],
}
# Words that mark a job seeker, a student or a do-it-yourselfer in any trade. A search holding one is the wrong
# buyer at any spend (field notes 6), so it is listed even under the spend floor. Plurals are grouped.
NON_BUYER = {"job", "jobs", "salary", "salaries", "career", "careers", "hiring", "apprentice", "apprenticeship",
             "course", "courses", "class", "classes", "training", "certification", "school", "diy", "yourself",
             "manual", "pdf", "youtube", "reddit", "wiki"}
# A search holding one of these wants to do the job alone or learn how. The phrase outranks a service word in
# the same search: "how to unclog a drain" is a do-it-yourselfer even where "unclog" is a service sold.
INFO_PHRASES = ["how to", "how do i", "how do you", "how can i", "without a"]
# Words for who or how a buyer hires, in any trade. Negating one alone blocks real buyers ("plumbing contractor").
PROVIDER = {"contractor", "contractors", "company", "companies", "service", "services", "specialist", "specialists",
            "expert", "experts", "professional", "professionals", "local", "licensed", "insured", "certified",
            "nearby", "firm", "firms"}
# Customer types that a commercial or business campaign serves. Inside such a campaign they are its buyers.
BUSINESS_TYPES = {"restaurant", "restaurants", "office", "offices", "hotel", "hotels", "business", "businesses",
                  "building", "buildings", "warehouse", "warehouses", "factory", "factories", "retail", "landlord",
                  "landlords", "property", "properties", "apartment", "apartments", "facility", "facilities",
                  "kitchen", "kitchens", "cafe", "cafes", "bar", "bars", "church", "churches", "hospital",
                  "hospitals", "commercial", "industrial", "tenant", "tenants", "hoa", "condo", "condos"}
COMMERCIAL_CAMPAIGN = re.compile(r"commercial|business|b2b|industrial|corporate", re.I)
STOPWORDS = {"a", "an", "the", "to", "for", "of", "in", "on", "and", "or", "my", "me", "near", "is",
             "how", "with", "at", "by", "uk", "all", "are", "much", "what", "best", "do", "does", "can", "i"}


def words_of(text):
    return re.findall(r"[\w'&+-]+", text.lower())


def stem(w):
    """Crude singular form used only for comparisons (see same_word)."""
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def same_word(a, b):
    """True for the same word or a simple plural/singular pair:
    course/courses, denture/dentures, box/boxes, clinic/clinics, city/cities."""
    if a == b:
        return True
    for x, y in ((a, b), (b, a)):
        if y == x + "s" or y == x + "es" or (x.endswith("y") and y == x[:-1] + "ies"):
            return True
    return False


def contains_phrase(text_words, phrase):
    pw = phrase.split()
    n = len(pw)
    return any(all(same_word(t, p) for t, p in zip(text_words[i:i + n], pw))
               for i in range(len(text_words) - n + 1))


def load(path):
    meta, cm, rows, totals = load_table(path, ["term", "conv"], ALIASES)
    if not cm["cost"] and not cm["cost_micros"]:
        sys.exit("No Cost column.")
    out = []
    for r in rows:
        term = r.get(cm["term"], "").strip()
        if not term:
            continue
        cost = num(r[cm["cost"]]) if cm["cost"] else num(r[cm["cost_micros"]]) / 1e6
        out.append(dict(term=term.lower(), cost=cost,
                        clicks=num(r.get(cm["clicks"])) if cm["clicks"] else 0,
                        conv=num(r[cm["conv"]]),
                        value=num(r.get(cm["value"])) if cm["value"] else 0,
                        campaign=(r.get(cm["campaign"]) or "").strip() if cm["campaign"] else "",
                        adgroup=(r.get(cm["adgroup"]) or "").strip() if cm["adgroup"] else "",
                        added=(r.get(cm["added"]) or "").strip() if cm["added"] else ""))
    return meta, cm, rows, totals, out


def read_list(path):
    """A file with one item per line, or an inline comma list ("drain cleaning, water heater").
    A locations file keeps its "campaign: town, town" lines, so only a path that is not a file is split."""
    if not path:
        return []
    if not os.path.isfile(path):
        if "," in path or not os.path.splitext(path)[1]:
            return [x.strip().lower() for x in path.split(",") if x.strip()]
        sys.exit(f"File not found: {path}")
    return [l.strip().lower() for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")]


def same_service_by_place(camps):
    """True when the campaign names are one service split by place: the same text once the part that differs
    (the first or last ' - ' segment) is taken out, e.g. 'Bondi - Implants' / 'Manly - Implants'."""
    parts = [[x.strip().lower() for x in re.split(r"\s+[-|:]\s+", c)] for c in camps]
    if any(len(p) < 2 for p in parts):
        return False
    generic = {"search", "pmax", "performance max", "shopping", "display", "video", "dsa", "uk", "us", "gb", "au",
               "nb", "non-brand", "nonbrand", "generic"}
    for common in ({tuple(p[1:]) for p in parts}, {tuple(p[:-1]) for p in parts}):
        if len(common) == 1 and not set(next(iter(common))) <= generic:
            return True
    return False


def main():
    try:  # record every printed figure in the folder's ledger (core/facts.py): answers quote only these
        import importlib.util as _ilu, os as _os
        _sp = _ilu.spec_from_file_location("ppcio_facts", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "..", "core", "facts.py"))
        _fx = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_fx); _fx.capture(__file__)
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--target-cpa", type=float)
    ap.add_argument("--campaign-target", action="append", default=[])
    ap.add_argument("--target-roas", type=float, help="e.g. 4.0 for 400%%")
    ap.add_argument("--protect")
    ap.add_argument("--services")
    ap.add_argument("--locations")
    ap.add_argument("--exclude-campaign", help="regex, e.g. brand campaigns")
    ap.add_argument("--min-multiple", type=float, default=1.0)
    ap.add_argument("--low-spend", type=float, default=0.0)
    ap.add_argument("--n", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--out")
    ap.add_argument("--negatives-out", help="write a draft negatives.txt for simulate_negatives.py")
    a = ap.parse_args()
    if not a.target_cpa and not a.target_roas:
        sys.exit("Give --target-cpa or --target-roas. Waste is only waste against a target.")

    meta, cm, raw_rows, totals, rows = load(a.csv)
    cur = currency_of(raw_rows, [cm["cost"]])
    for m in meta:
        print(f"File header: {m}")
    for t in totals:
        label = list(t.values())[0]
        c = num(t.get(cm["cost"])) if cm["cost"] else 0
        print(f"Export total row '{label}': cost {cur}{c:,.2f}")
    allcost = sum(r["cost"] for r in rows)
    print(f"Sum of listed search terms: {cur}{allcost:,.2f} ({len(rows)} rows). If an account total is higher, "
          "the gap is spend on terms Google does not list; it cannot be mined.")
    # 5 Dec, a test run: one search bought in Emergency at $8.73 a click and in a broad Drain campaign at $19 a
    # click went unseen. Check every campaign, brand included, before brand rows are set aside.
    by_term = collections.defaultdict(list)
    for r in rows:
        by_term[r["term"]].append(r)
    shared, draft = [], []
    geo_split = set()
    for t, rs in by_term.items():
        camps = {r["campaign"] for r in rs}
        if len(camps) < 2 or sum(r["cost"] for r in rs) <= 0:
            continue
        if same_service_by_place(camps):
            # "Bondi - Implants" and "Manly - Implants": one service split by area. Each campaign serves its own
            # area, so the same search in both is not a clash, and blocking it in all but one would switch off
            # every other clinic (AX run, 7 Dec 2026, Brightwell). Only one ad per advertiser enters an auction.
            geo_split.add(t)
            continue
        best = max(rs, key=lambda r: (r["conv"] / r["cost"]) if r["cost"] else 0)
        shared.append((t, best, [r for r in rs if r is not best]))
    if shared:
        print("\n== Same search bought by 2+ campaigns: add it as an [exact] negative in the weaker campaign, never account-wide")
        for t, best, others in sorted(shared, key=lambda x: -sum(r["cost"] for r in x[2])):
            def cpc(r):
                return f"{cur}{r['cost'] / r['clicks']:,.2f}/click" if r["clicks"] else "no clicks"
            for o in others:
                print(f"   {t:<36} keep in {short(best['campaign'])} ({cpc(best)}, {best['conv']:.0f} conv); "
                      f"block in {short(o['campaign'])} ({cur}{o['cost']:,.2f}, {cpc(o)}, {o['conv']:.0f} conv)")
                draft.append(f"campaign={o['campaign'].lower()} | [{t}]")

    if geo_split:
        print(f"\n(Not clashes: {len(geo_split)} searches are bought by campaigns that split one service by area, e.g. "
              f"'{sorted(geo_split)[0]}'. Each serves its own area; leave them.)")

    every_row = rows  # the wrong-buyer check below reads brand rows too: "<brand> careers" is a job seeker
    if a.exclude_campaign:
        before = len(rows)
        rows = [r for r in rows if not re.search(a.exclude_campaign, r["campaign"], re.I)]
        print(f"Excluded {before - len(rows)} rows in campaigns matching {a.exclude_campaign!r}")
    if not rows:
        sys.exit("No rows left to analyse.")

    def target_for(r):
        for t in a.campaign_target:
            k, _, v = t.rpartition("=")
            if k and k.lower() in r["campaign"].lower():
                return float(v)
        if a.target_cpa:
            return a.target_cpa
        conv = sum(x["conv"] for x in rows)
        aov = sum(x["value"] for x in rows) / conv if conv else 0
        return aov / a.target_roas if a.target_roas and aov else None

    if a.target_roas and not a.target_cpa:
        t0 = target_for({"campaign": ""})
        print(f"Implied target CPA from target ROAS {a.target_roas:g}: {cur}{t0:,.2f} (average conversion value / ROAS)")

    protect = read_list(a.protect)
    services = read_list(a.services)
    locs = {}
    for line in read_list(a.locations):
        if ":" in line:
            k, v = line.split(":", 1)
            locs[k.strip()] = [x.strip() for x in v.split(",") if x.strip()]
    all_towns = sorted({t for v in locs.values() for t in v})

    tot_cost = sum(r["cost"] for r in rows)
    tot_conv = sum(r["conv"] for r in rows)
    tot_clicks = sum(r["clicks"] for r in rows)
    print(f"Analysed: {cur}{tot_cost:,.2f}, {tot_clicks:,.0f} clicks, {tot_conv:,.2f} conversions, {len(rows)} search terms")

    # Location check per campaign.
    loc_flags = []
    for i, r in enumerate(rows):
        mine = next((v for k, v in locs.items() if k in r["campaign"].lower()), None)
        if mine is None:
            continue
        w = words_of(r["term"])
        for town in all_towns:
            if town not in mine and contains_phrase(w, town):
                loc_flags.append((i, town))

    agg = collections.defaultdict(lambda: dict(cost=0.0, clicks=0.0, conv=0.0, value=0.0, ids=set(), tcost=0.0))
    for i, r in enumerate(rows):
        w = words_of(r["term"])
        seen = set()
        for n in a.n:
            for j in range(len(w) - n + 1):
                g = " ".join(w[j:j + n])
                if g in seen or (n == 1 and g in STOPWORDS) or \
                        (all(x in STOPWORDS for x in g.split()) and g not in INFO_PHRASES):
                    continue
                seen.add(g)
                d = agg[g]
                for k in ("cost", "clicks", "conv", "value"):
                    d[k] += r[k]
                d["ids"].add(i)
                t = target_for(r) or 0
                d["tcost"] += r["cost"] / t if t else 0     # cost / target = target-CPA units

    conv_stems = {stem(w) for r in rows if r["conv"] > 0 for w in words_of(r["term"])}
    sold_words = {w for sv in services for w in sv.split()}

    def is_info(gw):
        return any(contains_phrase(gw, p) for p in INFO_PHRASES)

    def protected_reason(g, ids):
        gw = g.split()
        for p in protect:
            if contains_phrase(gw, p) or contains_phrase(p.split(), g):
                return f"protected ({p})"
        if is_info(gw):
            return ""
        if any(x in PROVIDER for x in gw):
            return "names who they hire, not waste"
        if all(COMMERCIAL_CAMPAIGN.search(rows[i]["campaign"] + " " + rows[i].get("adgroup", "")) for i in ids):
            if any(x in BUSINESS_TYPES for x in gw):
                return "a customer type this commercial campaign serves"
            if all(set(words_of(rows[i]["term"])) & (BUSINESS_TYPES - {"commercial", "industrial"}) for i in ids):
                return "a business buyer in the commercial campaign; judge it by hand"
        names = {w for i in ids for w in words_of(rows[i]["campaign"] + " " + rows[i].get("adgroup", ""))}
        rest = [x for x in gw if x not in STOPWORDS and not any(same_word(x, y) for y in sold_words | names)]
        if len(gw) > 1 and rest and all(stem(x) in conv_stems for x in rest):
            return "every other word in it converts in other searches"
        if all(any(contains_phrase([x], s) or contains_phrase(s.split(), x) for s in services) or x in STOPWORDS for x in gw):
            return "service word on its own"
        if any(contains_phrase(gw, t) for t in all_towns):
            return "contains a target town"
        return ""

    def own_offer(g, ids):
        """Every word of g names the campaign or ad group its searches ran in.
        "commercial" in "Commercial Plumbing" is that campaign's own offer, not waste."""
        gw = [x for x in g.split() if x not in STOPWORDS]
        for i in ids:
            names = words_of(rows[i]["campaign"] + " " + rows[i].get("adgroup", ""))
            sold = [w for sv in services for w in sv.split()]
            if not gw or not all(any(same_word(x, n) for n in names + sold) for x in gw):
                return ""
        return "names the campaign's own offer"

    cands = []
    for g, d in agg.items():
        if d["conv"] > 0:
            continue
        # spend-weighted target for this n-gram's queries
        tgt = d["cost"] / d["tcost"] if d["tcost"] else None
        if not tgt or d["cost"] < a.min_multiple * tgt:
            continue
        reason = protected_reason(g, d["ids"]) or ("" if is_info(g.split()) else own_offer(g, d["ids"]))
        cands.append(dict(gram=g, n=len(g.split()), tgt=tgt, x=d["cost"] / tgt, reason=reason, **d))
    cands.sort(key=lambda c: (-c["cost"], c["n"]))
    shown, covered = [], {}
    for c in cands:
        if c["reason"]:
            continue
        cover = next((s for s in shown if c["ids"] <= s["ids"]), None)
        if cover:
            covered[c["gram"]] = cover["gram"]
            continue
        shown.append(c)

    print(f"\n== Candidate negative themes (0 conversions, cost >= {a.min_multiple:g}x the target CPA of their queries)")
    print(f"{'n-gram':<28} {'queries':>7} {'clicks':>7} {'cost':>10} {'xTarget':>8}  campaigns  note")
    for c in shown:
        camps = sorted({short(rows[i]["campaign"]) for i in c["ids"]})
        note = "LOW SPEND, low confidence" if c["cost"] < a.low_spend else ""
        print(f"{c['gram']:<28} {len(c['ids']):>7} {c['clicks']:>7,.0f} {c['cost']:>10,.2f} {c['x']:>8.1f}  "
              f"{', '.join(camps)}  {note}")
        for i in sorted(c["ids"], key=lambda i: -rows[i]["cost"])[:4]:
            print(f"      - {rows[i]['term']}  ({cur}{rows[i]['cost']:,.2f}, {short(rows[i]['campaign'])})")
    hidden = [c for c in cands if c["reason"] and not any(c["ids"] <= sh["ids"] for sh in shown)]
    if hidden:
        print("\nNot proposed (protected): " + "; ".join(f"{c['gram']} [{c['reason']}]" for c in hidden[:15])
              + (" ..." if len(hidden) > 15 else ""))
    if covered:
        print("Covered by a bigger theme above: " + "; ".join(f"{k} -> {v}" for k, v in list(covered.items())[:15]))

    watch = []
    for i, r in enumerate(rows):
        t = target_for(r)
        if r["conv"] == 0 and t and 0.5 * t <= r["cost"] < a.min_multiple * t and \
                not any(i in c["ids"] for c in shown):
            watch.append(r)
    if watch:
        print(f"\n== Watch list: zero-conversion searches at 0.5x to {a.min_multiple:g}x target (not enough spend to judge yet)")
        for r in sorted(watch, key=lambda r: -r["cost"]):
            print(f"   {r['term']:<40} {cur}{r['cost']:>8,.2f}  {short(r['campaign'])}")

    nb = collections.defaultdict(lambda: dict(cost=0.0, clicks=0.0, rows=[], forms=set()))
    for r in every_row:
        if r["conv"] > 0:
            continue
        for w in set(words_of(r["term"])):
            if w in NON_BUYER:
                key = stem(w) if stem(w) in NON_BUYER else w
                d = nb[key]
                d["cost"] += r["cost"]; d["clicks"] += r["clicks"]; d["rows"].append(r); d["forms"].add(w)
                break
    if nb:
        conv_words = {w for r in rows if r["conv"] > 0 for w in words_of(r["term"])}
        sold = {w for x in services + protect for w in words_of(x)}
        print("\n== Usually the wrong buyer at any spend (jobs, training, DIY, manuals), 0 conversions. "
              "Negate every form shown, unless the business sells it.")
        for k, d in sorted(nb.items(), key=lambda kv: -kv[1]["cost"]):
            warn = ("  CHECK: a converting search uses this word" if d["forms"] & conv_words else
                    "  CHECK: in your services or protected words" if d["forms"] & sold else "")
            print(f"   {' + '.join(sorted(d['forms'])):<24} {len(d['rows']):>3} searches {d['clicks']:>6,.0f} clicks "
                  f"{cur}{d['cost']:>9,.2f}{warn}")
            for r in sorted(d["rows"], key=lambda r: -r["cost"])[:4]:
                print(f"      - {r['term']}  ({cur}{r['cost']:,.2f}, {short(r['campaign'])})")
            if not warn:
                draft.extend(sorted(d["forms"]))
        tot = {id(r): r["cost"] for d in nb.values() for r in d["rows"]}
        print(f"   Together: {cur}{sum(tot.values()):,.2f} (each search counted once)")

    if loc_flags:
        print("\n== Wrong location for the campaign (town targeted by another campaign): campaign-level negatives only")
        for i, town in loc_flags:
            r = rows[i]
            print(f"   {r['term']:<40} {cur}{r['cost']:>8,.2f}  {r['conv']:.0f} conv  in {short(r['campaign'])} -> "
                  f"'{town}' is not this campaign's area")
            draft.append(f"campaign={r['campaign'].lower()} | \"{town}\"")

    print("\n== Converting words that look like waste (do NOT negate; listed so nobody does)")
    for w in ("free", "cheap", "cost", "price", "how much", "near me", "nhs", "jobs", "diy"):
        d = agg.get(w)
        if d and d["conv"] > 0:
            print(f"   '{w}': {d['conv']:.0f} conversions from {len(d['ids'])} queries ({cur}{d['cost']:,.2f})")

    if a.target_roas:
        print("\n== Converting n-grams under half the target ROAS (review, not automatic negatives)")
        for g, d in sorted(agg.items(), key=lambda kv: -kv[1]["cost"]):
            if d["conv"] > 0 and d["cost"] and d["value"] / d["cost"] < a.target_roas / 2 and d["cost"] >= 2 * (target_for(rows[next(iter(d['ids']))]) or 0):
                print(f"   {g:<28} ROAS {d['value'] / d['cost']:.2f} on {cur}{d['cost']:,.2f}")

    if a.out:
        with open(a.out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ngram", "queries", "clicks", "cost", "x_target", "campaigns"])
            for c in shown:
                w.writerow([c["gram"], len(c["ids"]), int(c["clicks"]), round(c["cost"], 2), round(c["x"], 2),
                            "; ".join(sorted({rows[i]["campaign"] for i in c["ids"]}))])
        print(f"\nWrote {a.out}")
    if a.negatives_out:
        for c in shown:
            if c["cost"] >= a.low_spend:
                for camp in sorted({rows[i]["campaign"] for i in c["ids"]}):
                    draft.append(f"campaign={camp.lower()} | \"{c['gram']}\"")
        seen = set()
        lines = [x for x in draft if not (x in seen or seen.add(x))]
        with open(a.negatives_out, "w") as f:
            f.write("# Draft only. Read every line, cut what the business sells, then run simulate_negatives.py.\n")
            f.write("\n".join(lines) + "\n")
        print(f"Wrote a draft of {len(lines)} negatives to {a.negatives_out}")
    print("\nANSWER ORDER: negatives come LAST. First the Monday check's faults (a conversion counting fault, brand"
          " hiding the true cost, the winner held back by budget, a negative blocking a live campaign), then the"
          " negatives as one item with the file. Each change gets its check day and its undo step. A negative that"
          " depends on what only the owner knows (a service they may sell, a town they may cover) stays out of the"
          " file: list it as 'add only if', with its cost.")
    print("\nNext: write the negatives you want into negatives.txt and run simulate_negatives.py to see exactly "
          "what they block (Google negatives do not match plurals or close variants).")


def short(c):
    parts = [p.strip() for p in c.split("|")]
    return " | ".join(parts[-2:]) if len(parts) > 2 else c


if __name__ == "__main__":
    main()
