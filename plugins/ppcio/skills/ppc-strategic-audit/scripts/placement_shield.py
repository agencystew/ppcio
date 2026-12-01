#!/usr/bin/env python3
"""PPC.io PMax & Display Junk-App Placement Shield ($0 Local Math).

Scans Display / YouTube / PMax placement exports, automatically flags kids' mobile
game apps (mobileapp::), gaming/cartoon YouTube channels, and zero-conversion spam
domains, and emits an Account-Level Placement Exclusion CSV.
"""
import argparse
import csv
import json
import pathlib
import re

JUNK_PATTERNS = [
    ("MOBILE_APP_GAME", re.compile(r"(mobileapp::|solitaire|puzzle|candy|clash|roblox|minecraft|coloring|game|casino|slots|wordsearch)", re.I)),
    ("KIDS_YOUTUBE", re.compile(r"(cocomelon|peppa|nursery|rhymes|cartoon|kids|toy|baby shark)", re.I)),
    ("SPAM_OR_PARKED_TLD", re.compile(r"\.(xyz|top|click|info|club|buzz|ru|tk)\b", re.I)),
]


def num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    return float(s) if s and s not in ("-", ".") else 0.0


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def scan_placements(csv_path, out_csv="", min_waste_spend=25.0):
    flagged = []
    protected = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            pl = str(col(r, ["Placement", "Where ads showed", "Domain", "URL"])).strip()
            if not pl:
                continue
            cost = num(col(r, ["Cost", "Spend"]))
            conv = num(col(r, ["Conversions", "Conv."]))
            if conv > 0:
                protected.append({"placement": pl, "cost": round(cost, 2), "conversions": round(conv, 1)})
                continue
            cat = ""
            for label, rx in JUNK_PATTERNS:
                if rx.search(pl):
                    cat = label
                    break
            if not cat and cost >= min_waste_spend:
                cat = "HIGH_SPEND_ZERO_CONV"
            if cat:
                flagged.append({"placement": pl, "category": cat, "cost": round(cost, 2), "conversions": 0})

    flagged.sort(key=lambda x: -x["cost"])
    if out_csv and flagged:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Placement", "Criterion Type", "Category", "Wasted Cost"])
            for x in flagged:
                w.writerow([x["placement"], "Account Negative Placement", x["category"], f"{x['cost']:.2f}"])

    return {
        "flagged_count": len(flagged),
        "total_junk_spend": round(sum(x["cost"] for x in flagged), 2),
        "converting_placements_protected": len(protected),
        "flagged": flagged[:50],
        "exclusion_csv": out_csv if (out_csv and flagged) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io PMax & Display Junk-App Placement Shield")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-csv", default="")
    p.add_argument("--min-spend", type=float, default=25.0)
    args = p.parse_args()
    print(json.dumps(scan_placements(args.csv, args.out_csv, args.min_spend), indent=2))


if __name__ == "__main__":
    main()
