#!/usr/bin/env python3
"""PPC.io Offer Unit Economics & Margin Affordability Engine ($0 Local Math).

Calculates whether a proposed marketing offer (discount, free inspection/audit,
bonus, or guarantee cost) is genuinely profitable given real deal value, gross
margin, lead-to-close rate, and LTV multiplier. Flags MARGIN_BREACH before a
business accidentally gives away its margin.
"""
import argparse
import json


def evaluate_offer(deal_value, gross_margin_pct, close_rate_pct, target_profit_pct=20.0, ltv_mult=1.0, offer_direct_cost=0.0, discount_pct=0.0, expected_cvr_lift_pct=0.0, currency="$"):
    dv = max(1.0, float(deal_value))
    gm = max(0.05, min(0.98, float(gross_margin_pct) / 100.0 if float(gross_margin_pct) > 1.0 else float(gross_margin_pct)))
    cr = max(0.01, min(1.0, float(close_rate_pct) / 100.0 if float(close_rate_pct) > 1.0 else float(close_rate_pct)))
    tp = max(0.0, min(0.8, float(target_profit_pct) / 100.0 if float(target_profit_pct) > 1.0 else float(target_profit_pct)))
    ltv_m = max(1.0, float(ltv_mult))
    disc = max(0.0, min(0.8, float(discount_pct) / 100.0 if float(discount_pct) > 1.0 else float(discount_pct)))
    oc = max(0.0, float(offer_direct_cost))

    base_gp = dv * gm
    net_rev_after_disc = dv * (1.0 - disc)
    cogs = dv * (1.0 - gm)
    first_order_gp_after_offer = net_rev_after_disc - cogs - oc
    ltv_gp_after_offer = first_order_gp_after_offer + (base_gp * (ltv_m - 1.0))

    max_cac_first_order = max(0.0, first_order_gp_after_offer * (1.0 - tp))
    max_cac_ltv = max(0.0, ltv_gp_after_offer * (1.0 - tp))
    allowable_cpl_first_order = round(max_cac_first_order * cr, 2)
    allowable_cpl_ltv = round(max_cac_ltv * cr, 2)
    break_even_roas = round(net_rev_after_disc / first_order_gp_after_offer, 2) if first_order_gp_after_offer > 0 else None

    flags = []
    verdict = "PROFITABLE_OFFER"
    if first_order_gp_after_offer <= 0:
        verdict = "MARGIN_BREACH"
        flags.append(f"MARGIN_BREACH: Offer discount ({disc*100:.0f}%) + direct cost ({currency}{oc:,.0f}) wipes out gross profit ({currency}{first_order_gp_after_offer:,.0f} per sale).")
    elif first_order_gp_after_offer < base_gp * 0.45 and ltv_m <= 1.2:
        verdict = "THIN_MARGIN_WARNING"
        flags.append("THIN_MARGIN_WARNING: Offer eats >55% of first-order gross profit with low repeat LTV. Prefer a risk-reversal guarantee or high-value low-cost bonus instead of a cash discount.")

    return {
        "currency": currency,
        "verdict": verdict,
        "flags": flags,
        "unit_economics": {
            "deal_value": round(dv, 2),
            "base_gross_profit": round(base_gp, 2),
            "net_revenue_after_discount": round(net_rev_after_disc, 2),
            "first_order_gp_after_offer": round(first_order_gp_after_offer, 2),
            "ltv_gp_after_offer": round(ltv_gp_after_offer, 2),
            "max_allowable_cac_first_order": round(max_cac_first_order, 2),
            "max_allowable_cac_ltv": round(max_cac_ltv, 2),
            "allowable_cpl_first_order": allowable_cpl_first_order,
            "allowable_cpl_ltv": allowable_cpl_ltv,
            "break_even_roas": break_even_roas,
        },
        "plain_advice": (
            f"At {gm*100:.0f}% margin and {cr*100:.0f}% close rate, this offer leaves {currency}{first_order_gp_after_offer:,.0f} first-order gross profit "
            f"(max allowable CPL: {currency}{allowable_cpl_first_order:,.0f} first-order, {currency}{allowable_cpl_ltv:,.0f} on LTV)."
        ),
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Offer Margin & Affordability Engine")
    p.add_argument("--deal-value", type=float, required=True)
    p.add_argument("--gross-margin", type=float, required=True, help="Gross margin % (e.g. 60 or 0.60)")
    p.add_argument("--close-rate", type=float, default=100.0, help="Lead-to-sale close rate % (100 for ecommerce)")
    p.add_argument("--target-profit", type=float, default=20.0)
    p.add_argument("--ltv-mult", type=float, default=1.0)
    p.add_argument("--offer-cost", type=float, default=0.0)
    p.add_argument("--discount-pct", type=float, default=0.0)
    p.add_argument("--currency", default="$")
    args = p.parse_args()
    print(json.dumps(evaluate_offer(
        args.deal_value, args.gross_margin, args.close_rate,
        args.target_profit, args.ltv_mult, args.offer_cost, args.discount_pct, currency=args.currency,
    ), indent=2))


if __name__ == "__main__":
    main()
