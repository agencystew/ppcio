#!/usr/bin/env python3
"""PPC.io Paid-vs-Organic Overlap Finder ($0 Local Math).

Reads real Google Ads Search Terms exports (skipping title rows and Total rows,
parsing both US "1,234.56" and European "1.234,56" formats) and Google Search
Console Queries CSVs to surface safe bid-trim candidates and SEO page targets.
Never labels export-window spend as "monthly".
"""
import argparse
import csv
import io
import json
import pathlib
import re

HEADER_HINTS = {"search term", "query", "top queries", "search query", "cost", "clicks", "conversions", "impr.", "ctr", "position"}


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


def read_export_csv(csv_path):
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


def analyze_overlap(ads_csv, gsc_csv):
    gsc = {}
    for r in read_export_csv(gsc_csv):
        q = str(col(r, ["Top queries", "Query", "Search query"])).strip().lower()
        if not q or q.startswith("total"):
            continue
        ctr_raw = str(col(r, ["CTR"])).strip()
        ctr = parse_num(ctr_raw)
        if "%" not in ctr_raw and ctr <= 1.0:
            ctr *= 100.0
        gsc[q] = {"pos": parse_num(col(r, ["Position", "Avg. position"])), "clicks": parse_num(col(r, ["Clicks"])), "ctr": round(ctr, 1)}

    agg_ads = {}
    for r in read_export_csv(ads_csv):
        q = str(col(r, ["Search term", "Query"])).strip().lower()
        if not q or q.startswith("total"):
            continue
        cur = agg_ads.setdefault(q, {"cost": 0.0, "conv": 0.0})
        cur["cost"] += parse_num(col(r, ["Cost", "Spend"]))
        cur["conv"] += parse_num(col(r, ["Conversions", "Conv."]))

    trim_candidates, seo_goldmines = [], []
    for q, m in agg_ads.items():
        cost, conv = m["cost"], m["conv"]
        og = gsc.get(q)
        if og and 0 < og["pos"] <= 2.0 and og["ctr"] >= 25.0 and cost >= 100.0:
            trim_candidates.append({
                "query": q, "paid_cost": round(cost, 2), "paid_conversions": round(conv, 1),
                "organic_position": og["pos"], "organic_ctr_pct": og["ctr"],
                "note": "Test lowering paid bids or running a short holdout only if no competitors bid on this query.",
            })
        elif conv >= 2.0 and (not og or og["pos"] > 10.0):
            seo_goldmines.append({
                "query": q, "paid_cost": round(cost, 2), "paid_conversions": round(conv, 1),
                "organic_position": og["pos"] if og else None,
                "note": "Proven paid converter with weak or no organic rank -> priority SEO page target.",
            })

    trim_candidates.sort(key=lambda x: -x["paid_cost"])
    seo_goldmines.sort(key=lambda x: -x["paid_conversions"])
    return {
        "safe_trim_candidates": trim_candidates[:25],
        "potential_trim_spend_in_export_window": round(sum(x["paid_cost"] for x in trim_candidates), 2),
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
