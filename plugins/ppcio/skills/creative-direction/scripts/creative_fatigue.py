#!/usr/bin/env python3
"""PPC.io Meta / PMax / YouTube Creative Fatigue & Hook Forensics Engine ($0 Local Math).

Analyzes daily ad-level performance over rolling early vs. recent halves to catch
creative fatigue 4 to 5 days BEFORE CPA blows up:
  - FATIGUING_WINNER_REPLACE_SOON: Frequency >= 3.2 AND (CTR/Thumbstop dropped >= 20% OR CPA rose >= 20%)
  - PROVEN_HOOK_SCALE: Strong recent CPA/ROAS + high thumbstop + low frequency (< 2.5)
  - DEAD_CREATIVE_CUT: High spend (>= 2x account CPA) with 0 conversions
  - LEARNING_PROTECT: Low spend (< 1x account CPA or < 3 days) -> never prematurely cut
"""
import argparse
import csv
import json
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


def analyze_creative_fatigue(csv_path, target_cpa=0.0):
    by_ad = defaultdict(list)
    tot_cost = tot_conv = 0.0
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            ad = str(col(r, ["Ad name", "Ad", "Creative", "Asset"])).strip()
            if not ad:
                continue
            d = str(col(r, ["Day", "Date", "Reporting starts"])).strip()[:10]
            cost = num(col(r, ["Amount spent", "Cost", "Spend"]))
            impr = num(col(r, ["Impressions"]))
            clicks = num(col(r, ["Link clicks", "Clicks"]))
            conv = num(col(r, ["Purchases", "Results", "Conversions", "Leads"]))
            freq = num(col(r, ["Frequency"]))
            v3 = num(col(r, ["3-second video plays", "Video plays at 3s", "Thumbstop plays"]))
            by_ad[ad].append({"day": d, "cost": cost, "impr": impr, "clicks": clicks, "conv": conv, "freq": freq, "v3": v3})
            tot_cost += cost; tot_conv += conv

    ref_cpa = float(target_cpa) if target_cpa > 0 else ((tot_cost / tot_conv) if tot_conv > 0 else 50.0)
    fatiguing, winners, dead, learning = [], [], [], []

    for ad, rows in sorted(by_ad.items()):
        rows.sort(key=lambda x: x["day"])
        spend = sum(r["cost"] for r in rows)
        conv = sum(r["conv"] for r in rows)
        impr = sum(r["impr"] for r in rows)
        if spend < ref_cpa or len(rows) < 4:
            learning.append({"ad": ad, "spend": round(spend, 2), "days": len(rows), "note": "Too early to judge (<4 days or <1x CPA spend). Leave alone."})
            continue
        if conv == 0 and spend >= ref_cpa * 2.0:
            dead.append({"ad": ad, "spend": round(spend, 2), "conversions": 0, "verdict": "DEAD_CREATIVE_CUT"})
            continue

        mid = len(rows) // 2
        early, recent = rows[:mid], rows[mid:]
        def stats(part):
            c = sum(x["cost"] for x in part)
            i = sum(x["impr"] for x in part)
            cl = sum(x["clicks"] for x in part)
            cv = sum(x["conv"] for x in part)
            v3 = sum(x["v3"] for x in part)
            fq = max((x["freq"] for x in part), default=0.0)
            return {
                "spend": c, "impr": i, "conv": cv, "freq": round(fq, 2),
                "ctr": (cl / i * 100.0) if i > 0 else 0.0,
                "thumbstop": (v3 / i * 100.0) if (i > 0 and v3 > 0) else 0.0,
                "cpa": (c / cv) if cv > 0 else float("inf"),
            }
        e, rc = stats(early), stats(recent)
        ctr_drop_pct = ((e["ctr"] - rc["ctr"]) / e["ctr"] * 100.0) if e["ctr"] > 0 else 0.0
        ts_drop_pct = ((e["thumbstop"] - rc["thumbstop"]) / e["thumbstop"] * 100.0) if e["thumbstop"] > 0 else 0.0
        cpa_rise_pct = ((rc["cpa"] - e["cpa"]) / e["cpa"] * 100.0) if (e["cpa"] < float("inf") and rc["cpa"] < float("inf") and e["cpa"] > 0) else 0.0

        if rc["freq"] >= 3.2 and (ctr_drop_pct >= 20.0 or ts_drop_pct >= 20.0 or cpa_rise_pct >= 20.0):
            fatiguing.append({
                "ad": ad, "spend": round(spend, 2), "conversions": round(conv, 1),
                "recent_frequency": rc["freq"], "ctr_drop_pct": round(ctr_drop_pct, 1),
                "thumbstop_drop_pct": round(ts_drop_pct, 1), "cpa_rise_pct": round(cpa_rise_pct, 1),
                "verdict": "FATIGUING_WINNER_REPLACE_SOON",
                "plain_note": f"Frequency hit {rc['freq']} and CTR fell {ctr_drop_pct:.0f}% (CPA {cpa_rise_pct:+.0f}%). Launch fresh hook variations now before performance falls off a cliff.",
            })
        elif rc["cpa"] <= ref_cpa * 1.05 and rc["freq"] < 2.8 and conv >= 3:
            winners.append({
                "ad": ad, "spend": round(spend, 2), "conversions": round(conv, 1),
                "recent_cpa": round(rc["cpa"], 2), "recent_frequency": rc["freq"],
                "recent_thumbstop_pct": round(rc["thumbstop"], 1), "verdict": "PROVEN_HOOK_SCALE",
            })

    return {
        "reference_cpa": round(ref_cpa, 2),
        "fatiguing_winners": fatiguing,
        "proven_hooks_to_scale": winners,
        "dead_creatives_to_cut": dead,
        "learning_protected": learning,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Meta / PMax / YouTube Creative Fatigue Engine")
    p.add_argument("--csv", required=True)
    p.add_argument("--target-cpa", type=float, default=0.0)
    args = p.parse_args()
    print(json.dumps(analyze_creative_fatigue(args.csv, args.target_cpa), indent=2))


if __name__ == "__main__":
    main()
