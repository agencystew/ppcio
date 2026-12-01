#!/usr/bin/env python3
"""PPC.io Hour-of-Day & Day-of-Week Money Map ($0 Local Math).

Finds exact hours/days burning budget with zero or terrible CPA (respecting minimum
sample-size noise floor so 2 clicks never trigger a cut) and exports a Google Ads
Editor Ad Schedule Bid Adjustment CSV + 1-Click Undo CSV.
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


def analyze_schedule(csv_path, out_dir=None):
    by_slot = defaultdict(lambda: {"cost": 0.0, "clicks": 0.0, "conv": 0.0})
    tot_cost = tot_conv = tot_clicks = 0.0
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            day = str(col(r, ["Day of week", "Day of the week", "Day"]) or "All").strip()
            hr = str(col(r, ["Hour of day", "Hour", "Start hour"]) or "0").strip()
            c = num(col(r, ["Cost", "Spend"]))
            cl = num(col(r, ["Clicks"]))
            cv = num(col(r, ["Conversions", "Conv."]))
            by_slot[(day, hr)]["cost"] += c
            by_slot[(day, hr)]["clicks"] += cl
            by_slot[(day, hr)]["conv"] += cv
            tot_cost += c; tot_conv += cv; tot_clicks += cl

    avg_cpa = (tot_cost / tot_conv) if tot_conv > 0 else 0.0
    avg_cvr = (tot_conv / tot_clicks) if tot_clicks > 0 else 0.0
    waste_slots, win_slots, noise_skipped = [], [], 0

    for (day, hr), m in sorted(by_slot.items(), key=lambda kv: -kv[1]["cost"]):
        exp_leads = m["clicks"] * avg_cvr if avg_cvr > 0 else 0.0
        if exp_leads < 2.0 and (avg_cpa == 0 or m["cost"] < avg_cpa * 2.0):
            noise_skipped += 1
            continue
        if m["conv"] == 0 and avg_cpa > 0 and m["cost"] >= avg_cpa * 2.0:
            waste_slots.append({"day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": 0, "recommended_bid_adj": "-50%"})
        elif m["conv"] > 0 and avg_cpa > 0:
            cpa = m["cost"] / m["conv"]
            if cpa >= avg_cpa * 1.6:
                waste_slots.append({"day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": round(m["conv"], 1), "cpa": round(cpa, 2), "recommended_bid_adj": "-30%"})
            elif cpa <= avg_cpa * 0.7 and m["conv"] >= 3:
                win_slots.append({"day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": round(m["conv"], 1), "cpa": round(cpa, 2), "recommended_bid_adj": "+15%"})

    apply_csv = undo_csv = ""
    if out_dir and (waste_slots or win_slots):
        od = pathlib.Path(out_dir)
        od.mkdir(parents=True, exist_ok=True)
        ap = od / "ad-schedule-SAFE-APPLY.csv"
        rb = od / "ad-schedule-ROLLBACK.csv"
        with ap.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Day of week", "Hour", "Bid adj.", "Reason"])
            for s in waste_slots + win_slots:
                w.writerow([s["day"], s["hour"], s["recommended_bid_adj"], f"Cost ${s['cost']}, Conv {s['conversions']}"])
        with rb.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Day of week", "Hour", "Bid adj."])
            for s in waste_slots + win_slots:
                w.writerow([s["day"], s["hour"], "0%"])
        apply_csv, undo_csv = str(ap), str(rb)

    return {
        "baseline": {"total_cost": round(tot_cost, 2), "total_conversions": round(tot_conv, 1), "avg_cpa": round(avg_cpa, 2)},
        "waste_slots": waste_slots,
        "peak_win_slots": win_slots,
        "noise_slots_protected": noise_skipped,
        "caution_note": "Always ask whether the client answers calls or books leads after hours before cutting evening/weekend slots.",
        "apply_csv": apply_csv,
        "rollback_csv": undo_csv,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Hour-of-Day & Day-of-Week Money Map")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-dir", default="")
    args = p.parse_args()
    print(json.dumps(analyze_schedule(args.csv, args.out_dir or None), indent=2))


if __name__ == "__main__":
    main()
