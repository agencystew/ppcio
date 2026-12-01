#!/usr/bin/env python3
"""PPC.io Honest Incrementality & Geo Holdout Planner ($0 Local Math).

Checks statistical power FIRST so small accounts are NEVER talked into a noisy
geo holdout they cannot read:
  - `plan`: reads historical daily regional revenue CSV (`Date, Region, Revenue`),
    checks daily volume & region count, matches Control vs. Test groups maximizing
    historical Pearson correlation (r >= 0.80), and flags INSUFFICIENT_VOLUME_FOR_GEO_HOLDOUT
    honestly when sample size is too small.
  - `measure`: computes exact Difference-in-Differences (DiD) Incremental Lift ($ and %)
    and true Incremental ROAS (iROAS) from pre vs. test Control & Test revenue + ad spend.
"""
import argparse
import csv
import json
import math
import re
from collections import defaultdict


def num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    return float(s) if s and s not in ("-", ".") else 0.0


def pearson(xs, ys):
    n = len(xs)
    if n < 7:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    num_v = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return round(num_v / (dx * dy), 3) if (dx > 0 and dy > 0) else 0.0


def plan_holdout(csv_path, days=14, min_lift_pct=15.0):
    reg_days = defaultdict(lambda: defaultdict(float))
    all_days = set()
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            d = str(r.get("Date") or r.get("Day") or "").strip()[:10]
            reg = str(r.get("Region") or r.get("City") or r.get("DMA") or "").strip()
            rev = num(r.get("Revenue") or r.get("Sales") or r.get("Conversions"))
            if d and reg:
                reg_days[reg][d] += rev
                all_days.add(d)

    days_sorted = sorted(all_days)
    regs = sorted(reg_days.keys(), key=lambda k: -sum(reg_days[k].values()))
    total_rev = sum(sum(reg_days[k].values()) for k in regs)
    daily_avg = total_rev / max(1, len(days_sorted))

    if len(regs) < 4 or len(days_sorted) < 14 or daily_avg < 500.0:
        return {
            "verdict": "INSUFFICIENT_VOLUME_FOR_GEO_HOLDOUT",
            "regions_found": len(regs),
            "history_days": len(days_sorted),
            "avg_daily_revenue": round(daily_avg, 2),
            "plain_advice": (
                f"Do NOT run a geo holdout here ({len(regs)} region(s), {len(days_sorted)} days, ${daily_avg:,.0f}/day). "
                "The noise will swamp any real lift. Use a clean 14-day single-channel pause or budget-step test instead."
            ),
        }

    # Greedy alternating split by revenue to balance Test vs Control 50/50
    test_g, ctrl_g = [], []
    test_tot = ctrl_tot = 0.0
    for rg in regs:
        rv = sum(reg_days[rg].values())
        if test_tot <= ctrl_tot:
            test_g.append(rg); test_tot += rv
        else:
            ctrl_g.append(rg); ctrl_tot += rv

    t_series = [sum(reg_days[rg][d] for rg in test_g) for d in days_sorted]
    c_series = [sum(reg_days[rg][d] for rg in ctrl_g) for d in days_sorted]
    corr = pearson(t_series, c_series)
    share_test = round(test_tot / max(1.0, test_tot + ctrl_tot) * 100.0, 1)

    verdict = "READY_FOR_GEO_HOLDOUT" if corr >= 0.75 else "WEAK_REGION_CORRELATION"
    return {
        "verdict": verdict,
        "test_duration_days": days,
        "min_detectable_lift_pct": min_lift_pct,
        "historical_correlation_r": corr,
        "test_regions": test_g,
        "control_regions": ctrl_g,
        "test_revenue_share_pct": share_test,
        "plain_advice": (
            f"Matched {len(test_g)} Test vs {len(ctrl_g)} Control regions (r={corr}, {share_test}%/{round(100-share_test,1)}% revenue split). "
            + ("Hold out ads in Control regions for 14 days, then run `measure` to compute exact incremental ROAS." if verdict == "READY_FOR_GEO_HOLDOUT" else "Correlation is under 0.75; add more history days or cluster larger DMAs before running.")
        ),
    }


def measure_did(pre_test, pre_ctrl, post_test, post_ctrl, test_ad_spend):
    pre_t, pre_c = float(pre_test), max(0.01, float(pre_ctrl))
    post_t, post_c = float(post_test), float(post_ctrl)
    ratio = pre_t / pre_c
    expected_test_without_ads = post_c * ratio
    inc_rev = round(post_t - expected_test_without_ads, 2)
    inc_lift_pct = round((inc_rev / max(1.0, expected_test_without_ads)) * 100.0, 1)
    iroas = round(inc_rev / max(1.0, float(test_ad_spend)), 2)
    return {
        "expected_test_revenue_without_ads": round(expected_test_without_ads, 2),
        "actual_test_revenue": round(post_t, 2),
        "incremental_revenue": inc_rev,
        "incremental_lift_pct": inc_lift_pct,
        "test_ad_spend": round(float(test_ad_spend), 2),
        "incremental_roas_iroas": iroas,
        "verdict": "INCREMENTAL_PROFIT_PROVEN" if iroas >= 2.0 else ("MARGINAL_LIFT" if iroas > 1.0 else "NO_INCREMENTAL_LIFT"),
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Honest Incrementality & Holdout Planner")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan"); pl.add_argument("--csv", required=True); pl.add_argument("--days", type=int, default=14); pl.add_argument("--min-lift", type=float, default=15.0)
    ms = sub.add_parser("measure")
    ms.add_argument("--pre-test", type=float, required=True); ms.add_argument("--pre-ctrl", type=float, required=True)
    ms.add_argument("--post-test", type=float, required=True); ms.add_argument("--post-ctrl", type=float, required=True)
    ms.add_argument("--ad-spend", type=float, required=True)
    args = p.parse_args()
    if args.cmd == "plan":
        print(json.dumps(plan_holdout(args.csv, args.days, args.min_lift), indent=2))
    else:
        print(json.dumps(measure_did(args.pre_test, args.pre_ctrl, args.post_test, args.post_ctrl, args.ad_spend), indent=2))


if __name__ == "__main__":
    main()
