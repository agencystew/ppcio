#!/usr/bin/env python3
"""PPC.io PMax & Display Junk-App Placement Shield ($0 Local Math).

Reads real Google Ads UI placement exports (skipping title rows and Total rows),
reads "Placement URL" first (not display name), aggregates duplicate rows, uses
strict word-boundary patterns so "toy" never matches toyota.com, applies a spend
floor even on pattern matches, protects converting placements, and writes a clean
Google Ads Editor Negative Placement CSV.
"""
import argparse
import csv
import io
import json
import pathlib
import re
from collections import defaultdict

HEADER_HINTS = {"placement url", "placement", "where ads showed", "campaign", "cost", "clicks", "conversions", "impr."}

JUNK_PATTERNS = [
    ("MOBILE_APP_GAME", re.compile(r"(mobileapp::|\b(solitaire|puzzle|candy\s*crush|clash\s+of|roblox|minecraft|coloring\s+book|casino|slots|wordsearch)\b)", re.I)),
    ("KIDS_YOUTUBE", re.compile(r"\b(cocomelon|peppa\s*pig|nursery\s*rhymes?|cartoon\s*network|kids\s*toys?|baby\s*shark|kids\s*songs?)\b", re.I)),
    ("SPAM_OR_PARKED_TLD", re.compile(r"\.(xyz|top|click|club|buzz|tk)(?:$|/)", re.I)),
]


def parse_num(v):
    s = str(v or "").strip()
    if not s or s in ("--", "-", "N/A"):
        return 0.0
    s = re.sub(r"[^0-9.,\-]", "", s)
    if not s or s in ("-", ".", ","):
        return 0.0
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", s) and "%" not in str(v):
        # "1.234" in a Google Ads export is a thousands separator: costs, rates and
        # conversions there carry 2 decimals (review, 1 Dec 2026).
        s = s.replace(".", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def read_gads_csv(csv_path):
    raw = pathlib.Path(csv_path).read_bytes()
    text = raw.decode("utf-16") if (raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff")) else raw.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    delim = "\t" if any("\t" in ln for ln in lines[:6]) else ","
    header_idx = 0
    for i, ln in enumerate(lines[:10]):
        cols = [c.strip().lower() for c in next(csv.reader([ln], delimiter=delim))]
        if sum(1 for c in cols if c in HEADER_HINTS) >= 2:
            header_idx = i
            break
    rows = []
    for r in csv.DictReader(io.StringIO("\n".join(lines[header_idx:])), delimiter=delim):
        vals = [str(v or "").strip() for v in r.values()]
        if not any(vals):
            continue
        first_ne = next((v for v in vals if v), "")
        if first_ne.lower().startswith("total"):
            continue
        rows.append(r)
    return rows


def scan_placements(csv_path, out_csv="", min_waste_spend=None, pattern_min_spend=None):
    agg = defaultdict(lambda: {"campaign": "", "placement": "", "display_name": "", "cost": 0.0, "conv": 0.0})
    rows = read_gads_csv(csv_path)
    for r in rows:
        # Always read Placement URL first, falling back to Placement / Domain only if URL column is absent
        pl_url = str(col(r, ["Placement URL", "URL", "Domain", "Placement", "Where ads showed"])).strip()
        disp = str(col(r, ["Placement", "Where ads showed"])).strip()
        if not pl_url or pl_url.lower().startswith("total"):
            continue
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        key = (camp, pl_url.lower())
        item = agg[key]
        item["campaign"] = camp
        item["placement"] = pl_url
        item["display_name"] = disp or pl_url
        item["cost"] += parse_num(col(r, ["Cost", "Spend"]))
        item["conv"] += parse_num(col(r, ["Conversions", "Conv."]))
        item["clicks"] = item.get("clicks", 0.0) + parse_num(col(r, ["Clicks"]))

    # Money floors scale with the account's own click cost (50 and 10 clicks), so
    # they work in any currency. A value passed on the command line wins.
    all_cost = sum(x["cost"] for x in agg.values())
    all_clicks = sum(x.get("clicks", 0.0) for x in agg.values())
    avg_cpc = (all_cost / all_clicks) if all_clicks > 0 else 0.0
    basis = "50 and 10 clicks at the account's average CPC" if avg_cpc > 0 else "fixed 25 and 5 (no clicks column)"
    if min_waste_spend is None:
        min_waste_spend = 50 * avg_cpc if avg_cpc > 0 else 25.0
    else:
        basis = "set on the command line"
    if pattern_min_spend is None:
        pattern_min_spend = 10 * avg_cpc if avg_cpc > 0 else 5.0

    flagged = []
    protected = []
    below_spend_floor = 0

    for item in agg.values():
        if item["conv"] > 0:
            protected.append({"campaign": item["campaign"], "placement": item["placement"], "cost": round(item["cost"], 2), "conversions": round(item["conv"], 1)})
            continue
        cat = ""
        search_target = f"{item['placement']} {item['display_name']}"
        for label, rx in JUNK_PATTERNS:
            if rx.search(search_target):
                if item["cost"] >= pattern_min_spend:
                    cat = label
                else:
                    below_spend_floor += 1
                break
        if not cat and item["cost"] >= min_waste_spend:
            cat = "HIGH_SPEND_ZERO_CONV"
        if cat:
            flagged.append({"campaign": item["campaign"], "placement": item["placement"], "category": cat, "cost": round(item["cost"], 2), "conversions": 0})

    flagged.sort(key=lambda x: -x["cost"])
    if out_csv and flagged:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        has_camp = any(x["campaign"] for x in flagged)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if has_camp:
                w.writerow(["Campaign", "Placement", "Criterion Type"])
                for x in flagged:
                    if x["campaign"]:
                        w.writerow([x["campaign"], x["placement"], "Campaign Negative Placement"])
            else:
                w.writerow(["Placement", "Criterion Type"])
                for x in flagged:
                    w.writerow([x["placement"], "Account Negative Placement"])

    # The Performance Max placement report has impressions only: no cost, no
    # conversions. And campaign-level negative placements do not apply to PMax
    # (review, 1 Dec 2026). Say so instead of returning a silent zero.
    has_cost = any(any((k or "").strip().lower() in ("cost", "spend") for k in r.keys()) for r in rows)
    warnings = []
    if not has_cost:
        warnings.append("NO_COST_COLUMN: this export has no cost, so nothing can be judged as waste. The Performance Max placement report has impressions only; use it to spot junk apps by name, then add them to the account-level placement exclusion list.")
    warnings.append("PMAX_NOT_COVERED_BY_CAMPAIGN_NEGATIVES: campaign negative placements do not apply to Performance Max. To block a placement in PMax, use the account-level placement exclusion list.")
    return {
        "warnings": warnings,
        "flagged_count": len(flagged),
        "total_junk_spend": round(sum(x["cost"] for x in flagged), 2),
        "converting_placements_protected": len(protected),
        "below_spend_floor_skipped": below_spend_floor,
        "thresholds_used": {"avg_cpc": round(avg_cpc, 2), "min_waste_spend": round(min_waste_spend, 2), "pattern_min_spend": round(pattern_min_spend, 2), "basis": basis},
        "flagged": flagged[:50],
        "exclusion_csv": out_csv if (out_csv and flagged) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io PMax & Display Junk-App Placement Shield")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-csv", default="")
    p.add_argument("--min-spend", type=float, default=None, help="Default: 50 clicks at the account's average CPC")
    p.add_argument("--pattern-min-spend", type=float, default=None, help="Default: 10 clicks at the account's average CPC")
    args = p.parse_args()
    print(json.dumps(scan_placements(args.csv, args.out_csv, args.min_spend, args.pattern_min_spend), indent=2))


if __name__ == "__main__":
    main()
