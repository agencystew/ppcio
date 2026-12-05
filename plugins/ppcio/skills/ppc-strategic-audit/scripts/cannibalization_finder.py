#!/usr/bin/env python3
"""PPC.io Duplicate-Campaign & Keyword Clash Cleaner ($0 Local Math).

Reads real Google Ads UI Search Terms exports (skipping title rows and Total rows),
finds exact queries triggering 2+ campaigns, emits Negative Exact CSV rows ONLY
when the winning campaign has enough conversions to trust (>= 2 by default), and
skips search terms longer than 10 words or 80 characters (which Google Ads Editor
rejects).
"""
import argparse
import csv
import io
import json
import pathlib
import re
from collections import defaultdict

HEADER_HINTS = {"search term", "query", "campaign", "cost", "clicks", "conversions", "impr."}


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


def find_clashes(csv_path, out_csv="", min_winner_conv=2.0):
    by_term = defaultdict(lambda: defaultdict(lambda: {"cost": 0.0, "clicks": 0.0, "conv": 0.0}))
    for r in read_gads_csv(csv_path):
        term = " ".join(str(col(r, ["Search term", "Query"])).strip().lower().split())
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        if not term or not camp or term.startswith("total") or camp.lower().startswith("total"):
            continue
        m = by_term[term][camp]
        m["cost"] += parse_num(col(r, ["Cost", "Spend"]))
        m["clicks"] += parse_num(col(r, ["Clicks"]))
        m["conv"] += parse_num(col(r, ["Conversions", "Conv."]))

    # Money floors scale with the account's own click cost, so they work in JPY or HUF
    # and in large accounts: 25 clicks for a term, 10 clicks for a losing campaign.
    all_cost = sum(v["cost"] for c in by_term.values() for v in c.values())
    all_clicks = sum(v["clicks"] for c in by_term.values() for v in c.values())
    avg_cpc = (all_cost / all_clicks) if all_clicks > 0 else 0.0
    term_floor = 25 * avg_cpc if avg_cpc > 0 else 50.0
    loser_floor = 10 * avg_cpc if avg_cpc > 0 else 20.0

    clashes = []
    unproven_clashes = []
    skipped_editor_limit = []
    neg_rows = []
    needs_review = []

    for term, camps in by_term.items():
        if len(camps) < 2:
            continue
        tot_cost = sum(v["cost"] for v in camps.values())
        if tot_cost < term_floor:
            continue

        ranked = []
        for cname, v in camps.items():
            cpa = (v["cost"] / v["conv"]) if v["conv"] > 0 else float("inf")
            ranked.append({
                "campaign": cname,
                "cost": round(v["cost"], 2),
                "clicks": int(round(v["clicks"])),
                "conv": round(v["conv"], 1),
                "cpa": None if cpa == float("inf") else round(cpa, 2),
                "_sort": (0 if v["conv"] >= min_winner_conv else 1, cpa, -v["conv"]),
            })
        ranked.sort(key=lambda x: x["_sort"])
        winner = ranked[0]
        for item in ranked:
            item.pop("_sort", None)

        # Require winner to have >= min_winner_conv conversions before emitting negatives!
        if winner["conv"] < min_winner_conv:
            unproven_clashes.append({
                "search_term": term,
                "total_cost": round(tot_cost, 2),
                "reason": f"No campaign has >= {int(min_winner_conv)} conversions yet; no negative written.",
                "all_campaigns": ranked,
            })
            continue

        losers = [x for x in ranked[1:] if x["cost"] >= loser_floor]
        # A converting loser is blocked only when it is small next to the winner:
        # fewer than min_winner_conv conversions, or at most a quarter of the winner's
        # conversions at 1.5x its CPA or worse. Otherwise blocking it can remove more
        # conversions than the winner gains, so a person decides (review, 1 Dec 2026).
        def _safe_to_block(x):
            if x["conv"] < min_winner_conv:
                return True
            w_cpa = winner["cpa"] or 0
            return x["conv"] <= winner["conv"] * 0.25 and x["cpa"] is not None and w_cpa > 0 and x["cpa"] >= w_cpa * 1.5
        converting = [x for x in losers if not _safe_to_block(x)]
        losers = [x for x in losers if _safe_to_block(x)]
        if converting:
            needs_review.append({
                "search_term": term,
                "winner_campaign": winner["campaign"],
                "converting_losers": converting,
                "reason": "These campaigns also convert on this search. No negative written; compare CPA and volume before you block one.",
            })
        if not losers:
            continue

        # Google Ads Editor rejects keywords > 10 words or > 80 characters
        if len(term.split()) > 10 or len(term) > 80:
            skipped_editor_limit.append({"search_term": term, "words": len(term.split()), "chars": len(term), "reason": "Exceeds Google Ads 10-word / 80-char keyword limit."})
            continue

        clashes.append({"search_term": term, "total_cost": round(tot_cost, 2), "winner_campaign": winner["campaign"], "losers": losers, "all_campaigns": ranked})
        for lo in losers:
            neg_rows.append([lo["campaign"], term, "Negative Exact"])

    clashes.sort(key=lambda x: -x["total_cost"])
    if out_csv and neg_rows:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Campaign", "Keyword", "Criterion Type"])
            w.writerows(neg_rows)

    return {
        "clashing_terms_found": len(clashes),
        "unproven_clashes_skipped": len(unproven_clashes),
        "skipped_editor_limit": skipped_editor_limit,
        "total_contested_spend": round(sum(x["total_cost"] for x in clashes), 2),
        "clashes": clashes[:30],
        "unproven_clashes": unproven_clashes[:20],
        "needs_review": needs_review[:30],
        "negative_csv": out_csv if (out_csv and neg_rows) else "",
        "thresholds_used": {
            "avg_cpc": round(avg_cpc, 2),
            "min_term_spend": round(term_floor, 2),
            "min_loser_spend": round(loser_floor, 2),
            "basis": "25 and 10 clicks at the account's average CPC" if avg_cpc > 0 else "fixed 50 and 20 (no clicks column)",
        },
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Duplicate-Campaign & Keyword Clash Cleaner")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-csv", default="")
    p.add_argument("--min-winner-conv", type=float, default=2.0)
    args = p.parse_args()
    print(json.dumps(find_clashes(args.csv, args.out_csv, args.min_winner_conv), indent=2))


if __name__ == "__main__":
    main()
