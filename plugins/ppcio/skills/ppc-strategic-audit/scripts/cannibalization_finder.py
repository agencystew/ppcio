#!/usr/bin/env python3
"""PPC.io Duplicate-Campaign & Keyword Clash Cleaner ($0 Local Math).

Scans search terms across ALL campaigns to find exact queries triggering 2+ campaigns
(cannibalization), proves which campaign converts each query cheaper, and emits a
ready-to-upload cross-campaign Exact Negative CSV.
"""
import argparse
import csv
import json
import pathlib
import re
from collections import defaultdict


def num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    return float(s) if s and s not in ("-", ".") else 0.0


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def find_clashes(csv_path, out_csv=""):
    by_term = defaultdict(lambda: defaultdict(lambda: {"cost": 0.0, "clicks": 0.0, "conv": 0.0}))
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            term = str(col(r, ["Search term", "Query"])).strip().lower()
            camp = str(col(r, ["Campaign"])).strip()
            if not term or not camp:
                continue
            m = by_term[term][camp]
            m["cost"] += num(col(r, ["Cost", "Spend"]))
            m["clicks"] += num(col(r, ["Clicks"]))
            m["conv"] += num(col(r, ["Conversions", "Conv."]))

    clashes = []
    neg_rows = []
    for term, camps in by_term.items():
        if len(camps) < 2:
            continue
        tot_cost = sum(v["cost"] for v in camps.values())
        if tot_cost < 50.0:
            continue
        ranked = []
        for cname, v in camps.items():
            cpa = (v["cost"] / v["conv"]) if v["conv"] > 0 else float("inf")
            ranked.append({"campaign": cname, "cost": round(v["cost"], 2), "clicks": int(v["clicks"]), "conv": round(v["conv"], 1), "cpa": None if cpa == float("inf") else round(cpa, 2), "_sort": (0 if v["conv"] > 0 else 1, cpa, -v["conv"])})
        ranked.sort(key=lambda x: x["_sort"])
        winner = ranked[0]
        losers = [x for x in ranked[1:] if x["cost"] >= 20.0]
        if not losers:
            continue
        for r in ranked:
            r.pop("_sort", None)
        clashes.append({"search_term": term, "total_cost": round(tot_cost, 2), "winner_campaign": winner["campaign"], "losers": losers, "all_campaigns": ranked})
        for lo in losers:
            neg_rows.append([lo["campaign"], term, "Campaign Negative Exact", f"Route to winner '{winner['campaign']}'"])

    clashes.sort(key=lambda x: -x["total_cost"])
    if out_csv and neg_rows:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Campaign", "Keyword", "Criterion Type", "Reason"])
            w.writerows(neg_rows)

    return {
        "clashing_terms_found": len(clashes),
        "total_contested_spend": round(sum(x["total_cost"] for x in clashes), 2),
        "clashes": clashes[:30],
        "negative_csv": out_csv if (out_csv and neg_rows) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Duplicate-Campaign & Keyword Clash Cleaner")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-csv", default="")
    args = p.parse_args()
    print(json.dumps(find_clashes(args.csv, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
