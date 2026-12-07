#!/usr/bin/env python3
"""Search headroom per campaign from a Google Ads Campaigns export with impression share.

Reads Google's own values ("> 90%", "< 10%", "--"), strips Brand, and for each
Non-Brand campaign prints how many impressions, clicks and dollars the budget is
leaving on the table, and what a step up would cost at a higher marginal CPC.
Lost IS (rank) is reported, never turned into "headroom": budget cannot buy it.

  python3 is_headroom.py --csv campaigns.csv [--days 30] [--brand "acme|acmee"]
      [--target-cpa 60] [--marginal-cpc-uplift 1.3]
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path


def num(v):
    s = re.sub(r"[^\d.\-]", "", str(v or ""))
    try:
        return float(s) if s not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


def share(v):
    """Google writes "< 10%" and "> 90%" when the real figure is hidden. Keep the bound and say so."""
    s = str(v or "").strip()
    if not s or s == "--":
        return None, ""
    if s.startswith("<"):
        return num(s) / 100 / 2, "under"  # midpoint of 0..bound
    if s.startswith(">"):
        return (num(s) + 100) / 2 / 100, "over"
    return num(s) / 100, ""


def load(path):
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    hdr = next((i for i, l in enumerate(lines[:15]) if "campaign" in l.lower() and "impr" in l.lower()), None)
    if hdr is None:
        sys.exit(json.dumps({"ok": False, "error": "NO_HEADER: export Campaigns with Search impr. share, Search lost IS (budget) and Search lost IS (rank)."}))
    rows = []
    for r in csv.DictReader(lines[hdr:]):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        name = r.get("campaign", "")
        if not name or name.lower().startswith("total"):
            continue
        rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--brand", default="")
    ap.add_argument("--target-cpa", type=float, default=None)
    ap.add_argument("--marginal-cpc-uplift", type=float, default=1.3,
                    help="Extra clicks bought with more budget cost more; 1.3 = 30%% dearer (an assumption, say so)")
    a = ap.parse_args()

    brand_re = r"\bbrand(ed)?\b" + (f"|(?:{a.brand})" if a.brand else "")
    out, warnings = [], []
    for r in load(a.csv):
        name = r["campaign"]
        status = r.get("campaign status", "enabled").lower()
        if "paused" in status or "removed" in status:
            continue
        is_v, is_b = share(r.get("search impr. share"))
        lb_v, lb_b = share(r.get("search lost is (budget)"))
        lr_v, lr_b = share(r.get("search lost is (rank)"))
        if is_v is None:
            warnings.append(f"NO_IS: '{name}' has no Search impr. share (not a Search campaign, or too little traffic).")
            continue
        cost, clicks, impr, conv = (num(r.get(k)) for k in ("cost", "clicks", "impr.", "conversions"))
        if not impr:
            impr = num(r.get("impressions"))
        is_brand = bool(re.search(brand_re, name, re.I))
        ctr = clicks / impr if impr else 0
        cpc = cost / clicks if clicks else 0
        cvr = conv / clicks if clicks else 0
        cpa = cost / conv if conv else None
        rec = {"campaign": name, "is_brand": is_brand, "cost": round(cost, 2), "conversions": round(conv, 2),
               "cpa": round(cpa, 2) if cpa else None,
               "search_is_pct": round(is_v * 100, 1), "lost_budget_pct": round((lb_v or 0) * 100, 1),
               "lost_rank_pct": round((lr_v or 0) * 100, 1),
               "hidden_values": [n for n, b in (("impr. share", is_b), ("lost IS budget", lb_b), ("lost IS rank", lr_b)) if b]}
        if is_brand:
            rec["note"] = "Brand: left out of headroom. Brand IS says nothing about Non-Brand demand."
            out.append(rec)
            continue
        # Impressions the budget missed: impr / IS is the eligible total; lost-budget share of that.
        eligible = impr / is_v if is_v else 0
        miss_impr = eligible * (lb_v or 0)
        miss_clicks = miss_impr * ctr
        m_cpc = cpc * a.marginal_cpc_uplift
        miss_cost = miss_clicks * m_cpc
        miss_conv = miss_clicks * cvr
        m_cpa = (miss_cost / miss_conv) if miss_conv else None
        scale = 30.0 / max(1, a.days)
        rec.update({
            "budget_headroom_per_30d": {"impressions": round(miss_impr * scale), "clicks": round(miss_clicks * scale),
                                        "cost": round(miss_cost * scale, 2), "conversions": round(miss_conv * scale, 1),
                                        "marginal_cpa": round(m_cpa, 2) if m_cpa else None,
                                        "assumes": f"same CTR and conversion rate, CPC x{a.marginal_cpc_uplift}"},
        })
        verdict = []
        if conv == 0 and clicks >= 30:
            verdict.append("ZERO_CONVERSIONS: no profitable headroom to buy; fix or cut before any scale.")
        elif (lb_v or 0) >= 0.15 and (lr_v or 0) < 0.40:
            verdict.append("BUDGET_LIMITED: real unmet demand. Step budget +15 to 20% every 7 to 14 days.")
        elif (lr_v or 0) >= 0.30:
            verdict.append("RANK_LIMITED: more budget will not spend well. Fix ad relevance, page and conversion rate first.")
        if is_v >= 0.80:
            verdict.append("NEAR_CEILING: over 80% share; the last clicks cost far more than average.")
        if a.target_cpa and cpa and m_cpa and m_cpa > a.target_cpa:
            verdict.append(f"MARGINAL_OVER_TARGET: extra conversions would cost ~${m_cpa:.0f} vs ${a.target_cpa:.0f} target.")
        if a.target_cpa and cpa and cpa > a.target_cpa * 1.25:
            verdict.append(f"UNPROFITABLE_NOW: CPA ${cpa:.0f} is already over target; scaling adds loss.")
        rec["verdict"] = verdict
        out.append(rec)

    nb = [r for r in out if not r["is_brand"]]
    # Money that can fund a budget-limited winner before the total budget rises:
    # zero-conversion spend in full; far-over-target campaigns only as trim candidates.
    funders = [r for r in nb if r["conversions"] == 0 and r["cost"] > 0]
    trims = [r["campaign"] for r in nb if a.target_cpa and r["cpa"] and r["cpa"] > a.target_cpa * 1.5]
    print(json.dumps({
        "ok": True, "window_days": a.days, "campaigns": out,
        "zero_conversion_spend_per_30d": round(sum(r["cost"] for r in funders) * 30.0 / max(1, a.days), 2),
        "zero_conversion_campaigns": [r["campaign"] for r in funders],
        "trim_candidates_over_1_5x_target": trims,
        "warnings": warnings,
    }, indent=2))


if __name__ == "__main__":
    main()
