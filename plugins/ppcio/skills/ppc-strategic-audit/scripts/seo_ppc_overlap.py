#!/usr/bin/env python3
"""PPC.io Paid-vs-Organic Overlap Arbitrage Finder ($0 Local Math).

Joins Google Ads Search Terms CSV with Google Search Console Queries CSV to surface:
  1. SAFE_TRIM_CANDIDATES: Queries where organic already ranks #1-#2 with high organic
     CTR (>=25%) and low paid efficiency (or zero paid competitor pressure).
  2. SEO_CONTENT_GOLDMINES: High-converting paid search terms where organic ranks >10
     or does not rank at all -> instant SEO hit list backed by real paid conversions.
"""
import argparse
import csv
import json
import re


def num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    return float(s) if s and s not in ("-", ".") else 0.0


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def analyze_overlap(ads_csv, gsc_csv):
    gsc = {}
    with open(gsc_csv, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            q = str(col(r, ["Top queries", "Query", "Search query"])).strip().lower()
            if not q:
                continue
            ctr_raw = str(col(r, ["CTR"])).strip()
            ctr = num(ctr_raw)
            if "%" not in ctr_raw and ctr <= 1.0:
                ctr *= 100.0
            gsc[q] = {"pos": num(col(r, ["Position", "Avg. position"])), "clicks": num(col(r, ["Clicks"])), "ctr": round(ctr, 1)}

    trim_candidates, seo_goldmines = [], []
    with open(ads_csv, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            q = str(col(r, ["Search term", "Query"])).strip().lower()
            if not q:
                continue
            cost = num(col(r, ["Cost", "Spend"]))
            conv = num(col(r, ["Conversions", "Conv."]))
            og = gsc.get(q)
            if og and 0 < og["pos"] <= 2.0 and og["ctr"] >= 25.0 and cost >= 100.0:
                trim_candidates.append({
                    "query": q, "paid_cost": round(cost, 2), "paid_conversions": round(conv, 1),
                    "organic_position": og["pos"], "organic_ctr_pct": og["ctr"],
                    "note": "Test lowering paid bids or running a 14-day holdout only if no competitors bid on this query.",
                })
            elif conv >= 2.0 and (not og or og["pos"] > 10.0):
                seo_goldmines.append({
                    "query": q, "paid_cost": round(cost, 2), "paid_conversions": round(conv, 1),
                    "organic_position": og["pos"] if og else None,
                    "note": "Proven paid converter with weak/no organic rank -> priority SEO page target.",
                })

    trim_candidates.sort(key=lambda x: -x["paid_cost"])
    seo_goldmines.sort(key=lambda x: -x["paid_conversions"])
    return {
        "safe_trim_candidates": trim_candidates[:25],
        "potential_monthly_trim_spend": round(sum(x["paid_cost"] for x in trim_candidates), 2),
        "seo_content_goldmines": seo_goldmines[:25],
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Paid-vs-Organic Overlap Finder")
    p.add_argument("--ads", required=True)
    p.add_argument("--gsc", required=True)
    args = p.parse_args()
    print(json.dumps(analyze_overlap(args.ads, args.gsc), indent=2))


if __name__ == "__main__":
    main()
