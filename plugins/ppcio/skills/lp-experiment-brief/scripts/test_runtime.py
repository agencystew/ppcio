#!/usr/bin/env python3
"""How long a 50/50 landing page split test needs, before anyone promises one.

Usage:
  python3 test_runtime.py --visitors <per month> --conversions <per month> [--lift 20] [--share 100]

--visitors     visitors to the page per month (paid clicks, if only paid traffic goes there)
--conversions  qualified leads, bookings or sales from the page per month
--lift         the smallest change worth finding, in percent of the current rate (default 20)
--share        percent of the page's traffic that goes into the test (default 100)

Standard two-proportion test, 95% confidence, 80% power. Prints JSON with the
visitors and conversions each version needs, the weeks it takes, and a verdict:
  SPLIT_TEST_OK       8 weeks or less
  SPLIT_TEST_SLOW     8 to 16 weeks: only for a change worth waiting for
  SHIP_AND_WATCH      over 16 weeks: ship the fix, compare before and after
"""
import argparse
import json
import math

Z_ALPHA = 1.959964  # 95% two-sided
Z_BETA = 0.841621   # 80% power


def runtime(visitors, conversions, lift_pct=20.0, share_pct=100.0):
    if visitors <= 0 or conversions <= 0 or conversions > visitors:
        raise SystemExit("Need visitors > 0 and 0 < conversions <= visitors (both per month).")
    p1 = conversions / visitors
    p2 = p1 * (1 + lift_pct / 100.0)
    if p2 >= 1:
        raise SystemExit("That lift would push the rate over 100%. Use a smaller --lift.")
    pbar = (p1 + p2) / 2
    n = ((Z_ALPHA * math.sqrt(2 * pbar * (1 - pbar)) + Z_BETA * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / (p2 - p1) ** 2
    n = math.ceil(n)
    weekly = visitors * (share_pct / 100.0) * 12 / 52
    weeks = 2 * n / weekly
    verdict = "SPLIT_TEST_OK" if weeks <= 8 else ("SPLIT_TEST_SLOW" if weeks <= 16 else "SHIP_AND_WATCH")
    return {
        "conversion_rate_pct": round(p1 * 100, 2),
        "lift_to_detect_pct": lift_pct,
        "visitors_per_version": n,
        "conversions_per_version": math.ceil(n * p1),
        "weeks_needed": round(weeks, 1),
        "verdict": verdict,
        "plain": (f"At {p1 * 100:.1f}% of visitors converting, finding a {lift_pct:g}% change needs about "
                  f"{n:,} visitors per version ({math.ceil(n * p1):,} conversions each), which is about "
                  f"{weeks:.0f} weeks at the current traffic."),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--visitors", type=float, required=True)
    ap.add_argument("--conversions", type=float, required=True)
    ap.add_argument("--lift", type=float, default=20.0)
    ap.add_argument("--share", type=float, default=100.0)
    a = ap.parse_args()
    print(json.dumps(runtime(a.visitors, a.conversions, a.lift, a.share), indent=2))


if __name__ == "__main__":
    main()
