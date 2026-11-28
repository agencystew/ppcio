#!/usr/bin/env python3
"""Cross-Channel Attribution, Blended MER & CFO Contribution Profit Engine.

Exposes the exact gap between platform-claimed ROAS (Google Ads + Meta Ads double-counting)
and actual bank-account revenue (Shopify/Stripe/CRM), calculates Blended MER, Acquisition MER
(aMER), nCAC, True Contribution Profit after COGS & payment fees, and detects Meta-to-Google-Brand
halo correlation so teams never pause top-of-funnel demand engines by mistake.
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path


def parse_num(v):
    if v is None:
        return 0.0
    s = str(v).strip().replace(",", "").replace("%", "")
    s = re.sub(r"^[£$€¥]+", "", s)
    if not s or s in ("--", "-", "N/A", "nan"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def load_csv(path):
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    start = 0
    for i, line in enumerate(lines[:10]):
        low = line.lower()
        if sum(1 for k in ("campaign", "day", "date", "cost", "amount spent", "revenue", "reporting starts") if k in low) >= 2:
            start = i
            break
    rows = []
    for r in csv.DictReader(lines[start:]):
        if not r:
            continue
        first_vals = " ".join(str(v or "") for v in list(r.values())[:3]).lower()
        if first_vals.startswith("total"):
            continue
        rows.append(r)
    return rows


def col(row, candidates):
    lmap = {k.strip().lower(): v for k, v in row.items() if k}
    for c in candidates:
        cl = c.lower()
        if cl in lmap and str(lmap[cl] or "").strip():
            return lmap[cl]
    for c in candidates:
        cl = c.lower()
        for k, v in lmap.items():
            if cl in k and str(v or "").strip():
                return v
    return ""


def norm_date(s):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", str(s or ""))
    return m.group(1) if m else ""


def pearson(xs, ys):
    n = len(xs)
    if n < 7:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 3)


def analyze_mer(
    google_rows,
    meta_rows=None,
    rev_rows=None,
    brand_pattern="",
    gross_margin=None,
    payment_fee_pct=0.029,
    ltv_multiplier=1.0,
    currency="$",
):
    brand_rx = re.compile(brand_pattern, re.I) if brand_pattern else re.compile(r"\bbrand(ed)?\b", re.I)
    meta_rows = meta_rows or []
    rev_rows = rev_rows or []

    g_spend = g_rev = g_conv = 0.0
    g_brand_spend = g_brand_rev = g_brand_clicks = 0.0
    g_nb_spend = g_nb_rev = 0.0
    daily_g_brand_clicks = defaultdict(float)
    daily_g_brand_rev = defaultdict(float)
    daily_g_brand_spend = defaultdict(float)

    for r in google_rows:
        camp = col(r, ["Campaign", "Campaign name"])
        cost = parse_num(col(r, ["Cost", "Spend"]))
        rev = parse_num(col(r, ["Conv. value", "Conversion value", "Revenue"]))
        conv = parse_num(col(r, ["Conversions", "Conv."]))
        clicks = parse_num(col(r, ["Clicks"]))
        d = norm_date(col(r, ["Day", "Date"]))
        g_spend += cost
        g_rev += rev
        g_conv += conv
        if brand_rx.search(camp):
            g_brand_spend += cost
            g_brand_rev += rev
            g_brand_clicks += clicks
            if d:
                daily_g_brand_clicks[d] += clicks
                daily_g_brand_rev[d] += rev
                daily_g_brand_spend[d] += cost
        else:
            g_nb_spend += cost
            g_nb_rev += rev

    m_spend = m_rev = m_conv = 0.0
    daily_m_spend = defaultdict(float)
    for r in meta_rows:
        cost = parse_num(col(r, ["Amount spent", "Spend", "Cost"]))
        rev = parse_num(col(r, ["Purchases conversion value", "Purchase conversion value", "Conv. value", "Revenue"]))
        conv = parse_num(col(r, ["Purchases", "Website purchases", "Results", "Conversions"]))
        d = norm_date(col(r, ["Day", "Date", "Reporting starts"]))
        m_spend += cost
        m_rev += rev
        m_conv += conv
        if d:
            daily_m_spend[d] += cost

    actual_total_rev = actual_new_rev = actual_new_cust = actual_ret_rev = 0.0
    for r in rev_rows:
        actual_total_rev += parse_num(col(r, ["Total revenue", "Total sales", "Gross sales", "Net sales", "Revenue", "Bank revenue"]))
        actual_new_rev += parse_num(col(r, ["New customer revenue", "New customer sales", "First-order revenue", "New revenue"]))
        actual_new_cust += parse_num(col(r, ["New customers", "First-time buyers", "New orders"]))
        actual_ret_rev += parse_num(col(r, ["Returning revenue", "Returning customer sales", "Repeat revenue"]))

    total_ad_spend = g_spend + m_spend
    platform_claimed_rev = g_rev + m_rev
    platform_roas = round(platform_claimed_rev / total_ad_spend, 2) if total_ad_spend > 0 else 0.0
    flags = []
    margin_known = gross_margin is not None
    if not margin_known:
        flags.append("MARGIN_NOT_GIVEN: profit and break-even use a 55% placeholder margin. Ask the owner for their real gross margin before you quote either.")
        gross_margin = 0.55
    net_margin = max(0.05, gross_margin - payment_fee_pct)
    break_even_mer = round(1.0 / net_margin, 2)

    if actual_total_rev > 0:
        blended_mer = round(actual_total_rev / total_ad_spend, 2) if total_ad_spend > 0 else 0.0
        overclaim_dollars = round(platform_claimed_rev - actual_total_rev, 2)
        overclaim_pct = round(((platform_claimed_rev / actual_total_rev) - 1.0) * 100.0, 1) if actual_total_rev > 0 else 0.0
        if platform_claimed_rev > actual_total_rev:
            flags.append(
                f"ATTRIBUTION_DOUBLE_COUNT_ALERT: Ad platforms claim {currency}{platform_claimed_rev:,.0f} vs "
                f"{currency}{actual_total_rev:,.0f} actual total revenue (+{overclaim_pct:.1f}% / +{currency}{overclaim_dollars:,.0f} phantom double-counted revenue)."
            )
        elif platform_claimed_rev > actual_total_rev * 0.85:
            flags.append(
                f"ATTRIBUTION_OVERCLAIM_WARNING: Platforms claim {round(platform_claimed_rev / actual_total_rev * 100, 1)}% of all store revenue (leaving <15% for organic/direct/email)."
            )
        contrib_profit = round(actual_total_rev * net_margin - total_ad_spend, 2)
    else:
        blended_mer = None
        overclaim_dollars = None
        overclaim_pct = None
        contrib_profit = None  # platform revenue double-counts, so no profit figure without real revenue (review, 28 Nov)
        flags.append("MISSING_ACTUAL_REVENUE_CSV: Attach Shopify/Stripe/CRM total revenue CSV to expose true Blended MER & attribution double-counting.")

    amer = round(actual_new_rev / total_ad_spend, 2) if (actual_new_rev > 0 and total_ad_spend > 0) else None
    ncac = round(total_ad_spend / actual_new_cust, 2) if actual_new_cust > 0 else None
    first_order_aov = round(actual_new_rev / actual_new_cust, 2) if actual_new_cust > 0 else None
    first_order_gp = round(first_order_aov * net_margin, 2) if first_order_aov else None
    ltv_gp = round(first_order_gp * ltv_multiplier, 2) if first_order_gp else None
    ltv_to_ncac = round(ltv_gp / ncac, 2) if (ltv_gp and ncac and ncac > 0) else None
    first_order_contrib = round(actual_new_rev * net_margin - total_ad_spend, 2) if actual_new_rev > 0 else None

    # Meta -> Google Brand halo correlation check (uses Brand clicks, falling back to Brand rev or Brand spend)
    brand_days = set(daily_g_brand_clicks.keys()) | set(daily_g_brand_rev.keys()) | set(daily_g_brand_spend.keys())
    common_days = sorted(set(daily_m_spend.keys()) & brand_days)
    halo_r = None
    if len(common_days) >= 7:
        m_series = [daily_m_spend[d] for d in common_days]
        for bmap in (daily_g_brand_clicks, daily_g_brand_rev, daily_g_brand_spend):
            r_try = pearson(m_series, [bmap[d] for d in common_days])
            if r_try is not None:
                halo_r = r_try
                break
    if halo_r is not None and halo_r >= 0.45:
        flags.append(
            f"META_BRAND_HALO_DETECTED (r={halo_r}): Meta spend correlates strongly with Google Brand Search clicks across {len(common_days)} days. "
            "This is a same-day link, not proof that Meta causes brand searches. Before you cut Meta prospecting, test it: pause it in one region for 2 weeks and compare brand searches there with the rest."
        )

    if actual_new_rev > 0 and amer is not None and amer < break_even_mer and (ltv_to_ncac is None or ltv_to_ncac < 2.5):
        verdict = "STOP_BLEEDING_CASH"
    elif blended_mer is not None and blended_mer < break_even_mer:
        verdict = "STOP_BLEEDING_CASH"
    elif any("ATTRIBUTION_DOUBLE_COUNT" in f for f in flags):
        verdict = "HOLD_AND_FIX_ATTRIBUTION"
    elif blended_mer is None or not margin_known:
        verdict = "NEEDS_REAL_REVENUE_AND_MARGIN"
    else:
        verdict = "SCALE_SAFELY_WITHIN_MER_GUARDRAIL"

    return {
        "currency": currency,
        "verdict": verdict,
        "spend": {
            "total_paid": round(total_ad_spend, 2),
            "google_total": round(g_spend, 2),
            "google_brand": round(g_brand_spend, 2),
            "google_non_brand": round(g_nb_spend, 2),
            "meta_total": round(m_spend, 2),
        },
        "platform_claimed": {
            "google_revenue": round(g_rev, 2),
            "google_non_brand_revenue": round(g_nb_rev, 2),
            "google_roas": round(g_rev / g_spend, 2) if g_spend > 0 else 0.0,
            "google_non_brand_roas": round(g_nb_rev / g_nb_spend, 2) if g_nb_spend > 0 else 0.0,
            "meta_revenue": round(m_rev, 2),
            "meta_roas": round(m_rev / m_spend, 2) if m_spend > 0 else 0.0,
            "combined_claimed_revenue": round(platform_claimed_rev, 2),
            "combined_platform_roas": platform_roas,
        },
        "bank_account_truth": {
            "actual_total_revenue": round(actual_total_rev, 2) if actual_total_rev > 0 else None,
            "actual_new_customer_revenue": round(actual_new_rev, 2) if actual_new_rev > 0 else None,
            "actual_new_customers": round(actual_new_cust, 1) if actual_new_cust > 0 else None,
            "blended_mer": blended_mer,
            "acquisition_mer_amer": amer,
            "ncac": ncac,
            "first_order_aov": first_order_aov,
            "break_even_mer": break_even_mer,
            "net_margin_pct": round(net_margin * 100.0, 1),
            "blended_contribution_profit": contrib_profit,
            "first_order_contribution_profit": first_order_contrib,
            "ltv_to_ncac": ltv_to_ncac,
            "overclaim_dollars": overclaim_dollars,
            "overclaim_pct": overclaim_pct,
        },
        "halo_check": {
            "common_days": len(common_days),
            "meta_to_google_brand_r": halo_r,
            "halo_detected": bool(halo_r is not None and halo_r >= 0.45),
        },
        "flags": flags,
    }


def main():
    ap = argparse.ArgumentParser(description="Cross-Channel MER, Attribution Over-Claim & CFO Profit Truth Engine")
    ap.add_argument("--google", required=True, help="Google Ads campaign/daily CSV")
    ap.add_argument("--meta", default="", help="Optional Meta Ads campaign/daily CSV")
    ap.add_argument("--revenue", default="", help="Optional actual Shopify/Stripe/CRM revenue CSV")
    ap.add_argument("--brand", default="", help="Brand regex for isolating Google Brand")
    ap.add_argument("--gross-margin", type=float, default=None, help="Gross margin fraction (e.g. 0.55)")
    ap.add_argument("--payment-fee-pct", type=float, default=0.029, help="Payment processing fee fraction")
    ap.add_argument("--ltv-multiplier", type=float, default=1.0, help="12-month LTV multiplier on first order")
    ap.add_argument("--currency", default="$")
    ap.add_argument("--out", default="", help="Optional output JSON file")
    ap.add_argument("--json", action="store_true", help="Print JSON output to stdout")
    args = ap.parse_args()

    res = analyze_mer(
        load_csv(args.google),
        load_csv(args.meta) if args.meta else [],
        load_csv(args.revenue) if args.revenue else [],
        brand_pattern=args.brand,
        gross_margin=args.gross_margin,
        payment_fee_pct=args.payment_fee_pct,
        ltv_multiplier=args.ltv_multiplier,
        currency=args.currency,
    )
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(res, indent=2))
        return

    c = res["currency"]
    bt = res["bank_account_truth"]
    pc = res["platform_claimed"]
    print(f"VERDICT: {res['verdict']}")
    print(f"Total Paid Spend: {c}{res['spend']['total_paid']:,.0f} (Google {c}{res['spend']['google_total']:,.0f} | Meta {c}{res['spend']['meta_total']:,.0f})")
    print(f"Platform-Claimed Revenue: {c}{pc['combined_claimed_revenue']:,.0f} ({pc['combined_platform_roas']:.2f}x combined ROAS)")
    if bt["actual_total_revenue"] is not None:
        print(f"Actual Bank Revenue: {c}{bt['actual_total_revenue']:,.0f} | Blended MER: {bt['blended_mer']:.2f}x (Break-even MER: {bt['break_even_mer']:.2f}x)")
        print(f"Blended Contribution Profit: {c}{bt['blended_contribution_profit']:,.0f}")
    if bt["acquisition_mer_amer"] is not None:
        print(f"New-Customer aMER: {bt['acquisition_mer_amer']:.2f}x | nCAC: {c}{bt['ncac']:,.2f} | First-Order Profit: {c}{bt['first_order_contribution_profit']:,.0f}")
    for f in res["flags"]:
        print(f"FLAG: {f}")


if __name__ == "__main__":
    main()
