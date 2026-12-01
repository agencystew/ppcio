#!/usr/bin/env python3
"""PPC.io City & Postcode Waste Sniper ($0 Local Math).

Catches out-of-area "Presence or Interest" location leaks and bleeding postcodes/cities
(respecting expected_leads >= 2 noise floor) and emits a Google Ads Editor Location
Exclusion CSV.
"""
import argparse
import csv
import json
import pathlib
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


def analyze_geo(csv_path, allowed_regions="", out_csv=""):
    allowed = [x.strip().lower() for x in allowed_regions.split(",") if x.strip()]
    rows = []
    tot_cost = tot_conv = tot_clicks = 0.0
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            loc = str(col(r, ["Matched location", "Location", "City", "Region", "Postal code"])).strip()
            if not loc:
                continue
            camp = str(col(r, ["Campaign"]) or "Account").strip()
            cost = num(col(r, ["Cost", "Spend"]))
            clicks = num(col(r, ["Clicks"]))
            conv = num(col(r, ["Conversions", "Conv."]))
            rows.append({"campaign": camp, "location": loc, "cost": cost, "clicks": clicks, "conv": conv})
            tot_cost += cost; tot_conv += conv; tot_clicks += clicks

    avg_cpa = (tot_cost / tot_conv) if tot_conv > 0 else 0.0
    avg_cvr = (tot_conv / tot_clicks) if tot_clicks > 0 else 0.0
    out_of_area, high_waste, noise_protected = [], [], 0

    for r in sorted(rows, key=lambda x: -x["cost"]):
        loc_l = r["location"].lower()
        if allowed and not any(a in loc_l for a in allowed) and r["cost"] > 0:
            out_of_area.append({**r, "reason": "OUT_OF_SERVICE_AREA (Presence-or-Interest leak)"})
            continue
        exp = r["clicks"] * avg_cvr if avg_cvr > 0 else 0.0
        if exp < 2.0 and (avg_cpa == 0 or r["cost"] < avg_cpa * 2.0):
            noise_protected += 1
            continue
        if r["conv"] == 0 and avg_cpa > 0 and r["cost"] >= avg_cpa * 2.0:
            high_waste.append({**r, "reason": f"Zero conversions after ${r['cost']:,.0f} spend (normal CPA ${avg_cpa:,.0f})"})

    exclusions = out_of_area + high_waste
    if out_csv and exclusions:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Campaign", "Location", "Criterion Type", "Reason"])
            for e in exclusions:
                w.writerow([e["campaign"], e["location"], "Negative Location", e["reason"]])

    return {
        "total_out_of_area_spend": round(sum(x["cost"] for x in out_of_area), 2),
        "total_bleeder_geo_spend": round(sum(x["cost"] for x in high_waste), 2),
        "out_of_area_leaks": out_of_area,
        "high_waste_locations": high_waste,
        "noise_locations_protected": noise_protected,
        "exclusion_csv": out_csv if (out_csv and exclusions) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io City & Postcode Waste Sniper")
    p.add_argument("--csv", required=True)
    p.add_argument("--allowed", default="", help="Comma-separated allowed cities/states/regions")
    p.add_argument("--out-csv", default="")
    args = p.parse_args()
    print(json.dumps(analyze_geo(args.csv, args.allowed, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
