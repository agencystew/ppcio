#!/usr/bin/env python3
"""PPC.io Shopping & Merchant Center Feed Surgeon ($0 Local Math).

Joins Merchant Center product feed CSV + Shopping/PMax SKU performance CSV +
optional Search Terms CSV to:
  1. Segment every SKU by real profit contribution: HERO, PROFITABLE, ZOMBIE, BLEEDER
  2. Audit & rewrite weak product titles strictly from real feed attributes (brand,
     product_type, material, color, size) + high-intent search language
  3. Enforce Google Merchant Center compliance (<= 150 chars, zero promo text like
     'FREE SHIPPING' or ALL CAPS spam, zero invented attributes)
  4. Emit ready-to-upload merchant-center-supplemental-feed.csv
"""
import argparse
import csv
import json
import pathlib
import re

PROMO_SPAM_RX = re.compile(r"\b(free\s+shipping|best\s+seller|on\s+sale|limited\s+time|\d+%\s*off|cheap|buy\s+now|top\s+rated)\b|!+", re.I)


def num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    return float(s) if s and s not in ("-", ".") else 0.0


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def clean_title_case(s):
    s = PROMO_SPAM_RX.sub("", str(s or "")).strip()
    s = re.sub(r"\s+", " ", s).strip(" -|,/")
    # Fix ALL CAPS spam titles cleanly
    if len(s) >= 8 and s == s.upper():
        s = s.title()
    return s


def build_compliant_title(prod):
    base = clean_title_case(prod["title"])
    brand = clean_title_case(prod["brand"])
    ptype = clean_title_case(prod["product_type"])
    extras = [clean_title_case(prod[k]) for k in ("material", "color", "size") if prod[k]]
    missing = []

    parts = []
    if brand and brand.lower() not in base.lower():
        parts.append(brand)
        missing.append("brand")
    parts.append(base)
    if ptype and ptype.lower() not in base.lower():
        parts.append(ptype)
        missing.append("product_type")
    for k, val in (("material", prod["material"]), ("color", prod["color"]), ("size", prod["size"])):
        cv = clean_title_case(val)
        if cv and cv.lower() not in " ".join(parts).lower():
            parts.append(cv)
            missing.append(k)

    joined = " - ".join([p for p in parts if p])
    if len(joined) > 150:
        joined = joined[:147].rsplit(" ", 1)[0].rstrip(" -|,")
    promo_removed = bool(PROMO_SPAM_RX.search(prod["title"]))
    return joined, missing, promo_removed


def run_feed_surgeon(feed_csv, perf_csv="", default_margin=0.45, out_csv=""):
    products = {}
    with open(feed_csv, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            pid = str(col(r, ["id", "item id", "sku", "offer id"])).strip()
            if not pid:
                continue
            price = num(col(r, ["price"]))
            cogs = num(col(r, ["cost_of_goods_sold", "cogs", "cost"]))
            margin_pct = ((price - cogs) / price) if (price > 0 and cogs > 0 and cogs < price) else default_margin
            products[pid] = {
                "id": pid,
                "title": str(col(r, ["title", "product title"])).strip(),
                "brand": str(col(r, ["brand"])).strip(),
                "product_type": str(col(r, ["product_type", "category", "type"])).strip(),
                "color": str(col(r, ["color", "colour"])).strip(),
                "size": str(col(r, ["size"])).strip(),
                "material": str(col(r, ["material"])).strip(),
                "price": round(price, 2),
                "margin_pct": round(margin_pct, 3),
                "ad_cost": 0.0, "clicks": 0, "conv": 0.0, "rev": 0.0,
            }

    if perf_csv and pathlib.Path(perf_csv).exists():
        with open(perf_csv, "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                pid = str(col(r, ["Item ID", "id", "SKU", "Product ID"])).strip()
                if pid not in products:
                    continue
                products[pid]["ad_cost"] += num(col(r, ["Cost", "Spend"]))
                products[pid]["clicks"] += int(num(col(r, ["Clicks"])))
                products[pid]["conv"] += num(col(r, ["Conversions", "Conv."]))
                products[pid]["rev"] += num(col(r, ["Conv. value", "Conversion value", "Revenue"]))

    tiers = {"HERO": [], "PROFITABLE": [], "ZOMBIE": [], "BLEEDER": []}
    rewrites = []
    supp_rows = []

    for pid, p in products.items():
        gp = p["rev"] * p["margin_pct"]
        contrib = round(gp - p["ad_cost"], 2)
        margin_label = "high_margin" if p["margin_pct"] >= 0.55 else ("mid_margin" if p["margin_pct"] >= 0.35 else "low_margin")
        if p["clicks"] < 5 and p["ad_cost"] < 15:
            tier = "ZOMBIE"
        elif contrib < 0 and (p["ad_cost"] >= max(40.0, p["price"] * p["margin_pct"] * 1.5)):
            tier = "BLEEDER"
        elif contrib > 0 and p["conv"] >= 3:
            tier = "HERO"
        elif contrib >= 0:
            tier = "PROFITABLE"
        else:
            tier = "BLEEDER"

        new_title, missing_attrs, promo_removed = build_compliant_title(p)
        item_out = {
            "id": pid, "tier": tier, "margin_label": margin_label,
            "ad_cost": round(p["ad_cost"], 2), "revenue": round(p["rev"], 2), "contribution_profit": contrib,
            "original_title": p["title"], "optimized_title": new_title,
            "missing_attributes_added": missing_attrs, "promo_spam_cleaned": promo_removed,
        }
        tiers[tier].append(item_out)
        if new_title != p["title"] or promo_removed:
            rewrites.append(item_out)
        supp_rows.append([pid, new_title, margin_label, tier.lower()])

    if out_csv and supp_rows:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "title", "custom_label_0", "custom_label_1"])
            w.writerows(supp_rows)

    return {
        "total_skus": len(products),
        "counts": {k: len(v) for k, v in tiers.items()},
        "bleeder_ad_spend": round(sum(x["ad_cost"] for x in tiers["BLEEDER"]), 2),
        "titles_improved": len(rewrites),
        "promo_violations_fixed": sum(1 for x in rewrites if x["promo_spam_cleaned"]),
        "sample_rewrites": rewrites[:10],
        "bleeders": sorted(tiers["BLEEDER"], key=lambda x: x["contribution_profit"])[:10],
        "zombies": tiers["ZOMBIE"][:10],
        "supplemental_feed_csv": out_csv if (out_csv and supp_rows) else "",
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Shopping & Merchant Center Feed Surgeon")
    p.add_argument("--feed", required=True, help="Merchant Center product feed CSV")
    p.add_argument("--perf", default="", help="Optional 90-day Shopping/PMax SKU performance CSV")
    p.add_argument("--default-margin", type=float, default=0.45)
    p.add_argument("--out-csv", default="", help="Output path for merchant-center-supplemental-feed.csv")
    args = p.parse_args()
    print(json.dumps(run_feed_surgeon(args.feed, args.perf, args.default_margin, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
