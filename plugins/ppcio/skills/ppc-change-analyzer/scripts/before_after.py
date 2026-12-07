#!/usr/bin/env python3
"""Before vs. after math for one Google Ads change, from a daily campaign export.

Equal windows on each side of the change day, the change day itself left out,
the last unsettled (lagging) days left out, and the noise floor applied. Prints
JSON. It gives the numbers; the verdict is the reader's.

  python3 before_after.py --csv daily.csv --date 2026-12-01 [--campaign "Search - X"]
      [--lag-days 3] [--max-days 14] [--change-type budget|negatives|ads|bids|other]
"""
import argparse
import csv
import datetime as dt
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


def load(path):
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    hdr = next((i for i, l in enumerate(lines[:15]) if re.match(r'^"?(day|date)"?,', l.strip(), re.I)), None)
    if hdr is None:
        sys.exit(json.dumps({"ok": False, "error": "NO_DAY_COLUMN: export the report segmented by Day (first column Day)."}))
    out = []
    for r in csv.DictReader(lines[hdr:]):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        d = r.get("day") or r.get("date") or ""
        try:
            day = dt.date.fromisoformat(d[:10])
        except ValueError:
            continue  # Total rows and blank lines
        out.append({"day": day, "campaign": r.get("campaign", ""), "cost": num(r.get("cost")),
                    "clicks": num(r.get("clicks")), "impr": num(r.get("impressions") or r.get("impr.")),
                    "conv": num(r.get("conversions")), "value": num(r.get("conv. value"))})
    return out


def summarize(rows, start, end):
    sel = [r for r in rows if start <= r["day"] <= end]
    c = {k: round(sum(r[k] for r in sel), 2) for k in ("cost", "clicks", "impr", "conv", "value")}
    c["days"] = (end - start).days + 1
    c["from"], c["to"] = start.isoformat(), end.isoformat()
    c["cpa"] = round(c["cost"] / c["conv"], 2) if c["conv"] else None
    c["cvr_pct"] = round(100 * c["conv"] / c["clicks"], 2) if c["clicks"] else None
    c["cpc"] = round(c["cost"] / c["clicks"], 2) if c["clicks"] else None
    c["ctr_pct"] = round(100 * c["clicks"] / c["impr"], 2) if c["impr"] else None
    c["cost_per_day"] = round(c["cost"] / c["days"], 2)
    return c


def pct(a, b):
    return round(100 * (a - b) / b, 1) if b else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--date", required=True, help="Day the change was made (YYYY-MM-DD)")
    ap.add_argument("--campaign", default="", help="Exact campaign name; blank = whole account")
    ap.add_argument("--lag-days", type=int, default=3, help="Recent days whose conversions are still arriving")
    ap.add_argument("--max-days", type=int, default=14)
    ap.add_argument("--change-type", default="other", choices=["budget", "negatives", "ads", "bids", "other"])
    a = ap.parse_args()

    rows = load(a.csv)
    if a.campaign:
        rows = [r for r in rows if r["campaign"] == a.campaign]
        if not rows:
            sys.exit(json.dumps({"ok": False, "error": f"NO_ROWS: no rows for campaign '{a.campaign}'."}))
    change = dt.date.fromisoformat(a.date)
    last = max(r["day"] for r in rows)
    first = min(r["day"] for r in rows)
    settled_end = last - dt.timedelta(days=a.lag_days)
    after_start = change + dt.timedelta(days=1)  # the change day is half old, half new
    n_settled = (settled_end - after_start).days + 1
    n_spend = (last - after_start).days + 1
    notes = []
    # Spend, clicks and CTR do not lag, so they use every day after the change.
    n_spend = max(0, min(n_spend, a.max_days, (change - first).days))
    spend_after = summarize(rows, after_start, after_start + dt.timedelta(days=n_spend - 1)) if n_spend else None
    spend_before = summarize(rows, change - dt.timedelta(days=n_spend), change - dt.timedelta(days=1)) if n_spend else None
    n_settled = max(0, min(n_settled, a.max_days, (change - first).days))
    conv_after = summarize(rows, after_start, after_start + dt.timedelta(days=n_settled - 1)) if n_settled else None
    conv_before = summarize(rows, change - dt.timedelta(days=n_settled), change - dt.timedelta(days=1)) if n_settled else None

    if n_spend == 0:
        notes.append("NO_AFTER_DATA: no full day after the change yet.")
    if n_settled < 7:
        notes.append(f"SHORT_WINDOW: only {max(n_settled, 0)} settled day(s) after the change (lag {a.lag_days}d left out). Conversion figures are not judgeable yet.")
    if n_settled and n_settled % 7:
        notes.append("WEEKDAY_MIX: windows are not whole weeks, so weekday mix differs; read small shifts as noise.")
    verdict_hint = "WAIT"
    if conv_after and conv_before:
        base_cvr = (conv_before["conv"] / conv_before["clicks"]) if conv_before["clicks"] else 0
        expected = conv_after["clicks"] * base_cvr
        if conv_after["conv"] < 10 or expected < 2:
            notes.append(f"NOISE_FLOOR: {conv_after['conv']:g} conversions after (expected {expected:.1f} at the old rate). Under 10, a CPA change is noise.")
        elif n_settled >= 7:
            verdict_hint = "JUDGE"
            # Two-proportion z-test on conversion rate: is the shift bigger than chance?
            c1, n1, c2, n2 = conv_before["conv"], conv_before["clicks"], conv_after["conv"], conv_after["clicks"]
            pooled = (c1 + c2) / (n1 + n2) if (n1 + n2) else 0
            se = (pooled * (1 - pooled) * (1 / n1 + 1 / n2)) ** 0.5 if (n1 and n2 and 0 < pooled < 1) else 0
            z = ((c2 / n2) - (c1 / n1)) / se if se else 0
            if abs(z) < 1.96:
                notes.append(f"WITHIN_NOISE: the conversion rate shift (z={z:.2f}) is within normal chance at this volume. "
                             "Do not call it a win or a loss yet; extend the window.")
                verdict_hint = "WAIT"
            else:
                notes.append(f"REAL_SHIFT: the conversion rate shift (z={z:.2f}) is bigger than chance. Still rule out other edits in the same window.")
    if spend_after and spend_before and spend_before["cost"]:
        d_cost = pct(spend_after["cost"], spend_before["cost"])
        d_clicks = pct(spend_after["clicks"], spend_before["clicks"])
        if a.change_type == "budget" and abs(d_cost or 0) < 5:
            notes.append(f"BUDGET_NOT_BINDING: spend moved {d_cost}% after a budget change. The old budget was not limiting, so the change had no effect.")
            verdict_hint = "NO_EFFECT"
        if a.change_type == "negatives" and (d_clicks or 0) > -3:
            notes.append(f"NEGATIVES_NO_TRAFFIC_DROP: clicks moved {d_clicks}% after adding negatives. Check the blocked terms still had traffic, and that the negatives sit on this campaign.")
        if spend_before["cost_per_day"] and spend_after["cost_per_day"] < 0.5 * spend_before["cost_per_day"]:
            notes.append("SPEND_COLLAPSE: spend fell over 50%. Check for a too-tight target, a paused element or a tracking break now; do not wait out learning.")

    deltas = {}
    if conv_after and conv_before:
        for k in ("conv", "cpa", "cvr_pct"):
            if conv_after.get(k) is not None and conv_before.get(k) is not None:
                deltas[k + "_change_pct"] = pct(conv_after[k], conv_before[k])
    if spend_after and spend_before:
        for k in ("cost", "clicks", "cpc", "ctr_pct", "impr"):
            if spend_after.get(k) is not None and spend_before.get(k):
                deltas[k + "_change_pct"] = pct(spend_after[k], spend_before[k])

    print(json.dumps({
        "ok": True, "campaign": a.campaign or "(whole account)", "change_date": a.date, "change_type": a.change_type,
        "data_through": last.isoformat(), "lag_days_left_out": a.lag_days,
        "traffic_windows": {"before": spend_before, "after": spend_after},
        "settled_conversion_windows": {"before": conv_before, "after": conv_after},
        "deltas": deltas, "verdict_hint": verdict_hint, "notes": notes,
    }, indent=2))


if __name__ == "__main__":
    main()
