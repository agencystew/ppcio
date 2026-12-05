#!/usr/bin/env python3
"""PPC.io City & Postcode Waste Sniper ($0 Local Math).

Reads real Google Ads UI location exports (skipping title rows and Total rows),
aggregates multi-day rows per (Campaign, Location) before judging, enforces the
noise floor FIRST, NEVER excludes any converting location, matches allowed areas
by whole location names or exact Location IDs (never substrings like 'ca' in
'Chicago'), and never fabricates a campaign named 'Account'.
"""
import argparse
import csv
import io
import json
import pathlib
import re
from collections import defaultdict

HEADER_HINTS = {"campaign", "location", "matched location", "city", "region", "postal code", "cost", "clicks", "conversions", "impr."}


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
        if str(col(r, ["Campaign"])).strip().lower().startswith("total"):
            continue
        rows.append(r)
    return rows


def location_matches_allowed(loc_name, loc_id, allowed_set):
    """Match whole location segments (e.g. 'Austin', 'Texas', 'US') or exact Location ID - never substrings."""
    if not allowed_set:
        return True
    if loc_id and loc_id.strip().lower() in allowed_set:
        return True
    norm_full = " ".join(str(loc_name or "").lower().split())
    if norm_full in allowed_set:
        return True
    segments = [seg.strip() for seg in re.split(r"[,;/()]+", norm_full) if seg.strip()]
    return any(seg in allowed_set for seg in segments)


# Region-level names. Excluding one of these can switch off a campaign that targets a
# city inside it (review 1 Dec 2026: an Austin campaign got "United States" excluded).
BROAD_REGIONS = {
    "united states", "usa", "us", "united kingdom", "uk", "england", "scotland", "wales", "northern ireland",
    "canada", "australia", "new zealand", "ireland", "germany", "france", "spain", "italy", "netherlands",
    "belgium", "sweden", "norway", "denmark", "finland", "switzerland", "austria", "portugal", "poland",
    "india", "mexico", "brazil", "south africa", "singapore", "united arab emirates", "japan",
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware",
    "florida", "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky",
    "louisiana", "maine", "maryland", "massachusetts", "michigan", "minnesota", "mississippi", "missouri",
    "montana", "nebraska", "nevada", "new hampshire", "new jersey", "new mexico", "new york",
    "north carolina", "north dakota", "ohio", "oklahoma", "oregon", "pennsylvania", "rhode island",
    "south carolina", "south dakota", "tennessee", "texas", "utah", "vermont", "virginia", "washington",
    "west virginia", "wisconsin", "wyoming", "district of columbia", "ontario", "quebec", "british columbia",
    "alberta", "manitoba", "saskatchewan", "nova scotia", "new south wales", "victoria", "queensland",
}


def _segments(name):
    return [seg.strip() for seg in re.split(r"[,;/()]+", " ".join(str(name or "").lower().split())) if seg.strip()]


def analyze_geo(csv_path, allowed_regions="", out_csv=""):
    allowed_set = {" ".join(x.strip().lower().split()) for x in allowed_regions.split(",") if x.strip()}
    agg = defaultdict(lambda: {"campaign": "", "location": "", "location_id": "", "cost": 0.0, "clicks": 0.0, "conv": 0.0})
    tot_cost = tot_conv = tot_clicks = 0.0
    missing_campaign_rows = 0

    for r in read_gads_csv(csv_path):
        loc = str(col(r, ["Matched location", "Location", "City", "Region", "Postal code"])).strip()
        if not loc or loc.lower().startswith("total"):
            continue
        loc_id = str(col(r, ["Location ID", "Criterion ID", "Country/Territory ID"])).strip()
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        if not camp:
            missing_campaign_rows += 1
        cost = parse_num(col(r, ["Cost", "Spend"]))
        clicks = parse_num(col(r, ["Clicks"]))
        conv = parse_num(col(r, ["Conversions", "Conv."]))
        key = (camp, loc.lower(), loc_id)
        item = agg[key]
        item["campaign"] = camp
        item["location"] = loc
        item["location_id"] = loc_id
        item["cost"] += cost
        item["clicks"] += clicks
        item["conv"] += conv
        tot_cost += cost
        tot_conv += conv
        tot_clicks += clicks

    avg_cpa = (tot_cost / tot_conv) if tot_conv > 0 else 0.0
    avg_cvr = (tot_conv / tot_clicks) if tot_clicks > 0 else 0.0
    out_of_area, high_waste, converting_protected = [], [], []
    parent_protected = []
    noise_protected = 0
    # Every region that holds a target or a converting location, per campaign.
    # "Austin, Texas, United States" converting makes Texas and United States parents.
    parents = defaultdict(set)
    for item in agg.values():
        if item["conv"] > 0:
            parents[item["campaign"]].update(_segments(item["location"])[1:])
    for a in allowed_set:
        for camp in {i["campaign"] for i in agg.values()}:
            parents[camp].update(_segments(a)[1:])

    for item in sorted(agg.values(), key=lambda x: -x["cost"]):
        r_out = {
            "campaign": item["campaign"],
            "location": item["location"],
            "location_id": item["location_id"],
            "cost": round(item["cost"], 2),
            "clicks": int(round(item["clicks"])),
            "conv": round(item["conv"], 1),
        }
        # Never exclude a converting location!
        if item["conv"] > 0:
            converting_protected.append(r_out)
            continue

        # Never exclude a region that may hold the target: a parent of a target or a
        # converting row, or any region-level name. A person decides those.
        segs = _segments(item["location"])
        full = " ".join(segs)
        if full in parents[item["campaign"]] or (segs and segs[0] in parents[item["campaign"]]) or full in BROAD_REGIONS or (len(segs) == 1 and segs[0] in BROAD_REGIONS):
            parent_protected.append({**r_out, "reason": "REGION_LEVEL: may contain the area you target. Excluding it can stop the campaign. Not written to the CSV."})
            continue

        # Apply noise floor FIRST before judging waste or out-of-area leaks
        exp = item["clicks"] * avg_cvr if avg_cvr > 0 else 0.0
        if exp < 2.0 and (avg_cpa == 0 or item["cost"] < avg_cpa * 2.0):
            noise_protected += 1
            continue

        if allowed_set and not location_matches_allowed(item["location"], item["location_id"], allowed_set) and item["cost"] > 0:
            out_of_area.append({**r_out, "reason": "OUT_OF_SERVICE_AREA (0 conversions; Presence-or-Interest leak)"})
            continue

        if avg_cpa > 0 and item["cost"] >= avg_cpa * 2.0:
            high_waste.append({**r_out, "reason": f"Zero conversions after {item['cost']:.2f} spend (normal CPA {avg_cpa:.2f})"})

    exclusions = out_of_area + high_waste
    csv_rows = [e for e in exclusions if e["campaign"]]
    if out_csv and csv_rows:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Campaign", "Location", "Criterion Type"])
            for e in csv_rows:
                w.writerow([e["campaign"], e["location"], "Campaign Negative Location"])

    warnings = []
    if missing_campaign_rows:
        warnings.append(f"MISSING_CAMPAIGN_COLUMN: {missing_campaign_rows} row(s) had no Campaign name and were omitted from the Campaign Negative Location CSV.")

    return {
        "total_out_of_area_spend": round(sum(x["cost"] for x in out_of_area), 2),
        "total_bleeder_geo_spend": round(sum(x["cost"] for x in high_waste), 2),
        "out_of_area_leaks": out_of_area,
        "high_waste_locations": high_waste,
        "converting_locations_protected": len(converting_protected),
        "noise_locations_protected": noise_protected,
        "region_rows_not_excluded": parent_protected,
        "warnings": warnings,
        "exclusion_csv": out_csv if (out_csv and csv_rows) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io City & Postcode Waste Sniper")
    p.add_argument("--csv", required=True)
    p.add_argument("--allowed", default="", help="Comma-separated allowed whole city/state/region names or Location IDs")
    p.add_argument("--out-csv", default="")
    args = p.parse_args()
    print(json.dumps(analyze_geo(args.csv, args.allowed, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
