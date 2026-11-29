#!/usr/bin/env python3
"""PPC.io Shadow Account 30-Day Budget & Bid Simulator ($0 Local Math).

Models conservative / expected / downside 30-day outcomes BEFORE raising budget,
using a campaign's own Lost Impression Share (Budget), current CPA, and empirical
diminishing-returns elasticity. Warns plainly when extra spend will mostly inflate
CPCs instead of buying new volume, and recommends better reallocation targets.
"""
import argparse
import json
import math


def simulate_budget_change(campaign_name, current_monthly_spend, current_conversions, lost_is_budget_pct, add_monthly_budget, alt_campaigns=None):
    spend = max(1.0, float(current_monthly_spend))
    conv = max(0.1, float(current_conversions))
    cpa = spend / conv
    lost_b = max(0.0, min(95.0, float(lost_is_budget_pct)))
    add = float(add_monthly_budget)
    new_spend = max(1.0, spend + add)
    pct_inc = (add / spend) * 100.0

    # Empirical headroom ratio: if Lost IS (Budget) is 40%, you have ~67% headroom before hitting CPC wall.
    # If Lost IS (Budget) is only 8%, extra spend hits diminishing returns almost immediately!
    headroom_spend = spend * (lost_b / max(10.0, 100.0 - lost_b))
    excess_ratio = max(0.0, (add - headroom_spend) / max(1.0, spend)) if add > 0 else 0.0

    # Marginal CPA inflation penalty when pushing past budget-lost headroom
    expected_marginal_mult = 1.0 + (0.18 * (pct_inc / 100.0)) + (1.15 * excess_ratio)
    best_marginal_mult = max(1.0, expected_marginal_mult * 0.85)
    worst_marginal_mult = expected_marginal_mult * 1.25

    def scenario(mult):
        marg_cpa = cpa * mult
        delta_conv = add / marg_cpa if add >= 0 else add / cpa
        tot_conv = max(0.0, conv + delta_conv)
        blended_cpa = new_spend / tot_conv if tot_conv > 0 else 0.0
        return {
            "projected_monthly_spend": round(new_spend, 2),
            "projected_monthly_conversions": round(tot_conv, 1),
            "incremental_conversions": round(delta_conv, 1),
            "marginal_cpa": round(marg_cpa, 2),
            "blended_cpa": round(blended_cpa, 2),
        }

    exp = scenario(expected_marginal_mult)
    cons = scenario(worst_marginal_mult)
    opt = scenario(best_marginal_mult)

    verdict = "SAFE_TO_SCALE"
    plain_advice = (
        f"Adding ${add:,.0f}/mo to '{campaign_name}' looks healthy (Lost IS Budget is {lost_b:.0f}%). "
        f"Start with a safe +20% step and check results in 14 days."
    )
    if add > 0 and (lost_b < 15.0 or exp["marginal_cpa"] > cpa * 1.35):
        verdict = "WARNING_CPC_INFLATION_WALL"
        plain_advice = (
            f"Do NOT add ${add:,.0f}/mo to '{campaign_name}' yet: it only has {lost_b:.0f}% Lost IS (Budget), "
            f"so extra budget is projected to push marginal CPA from ${cpa:,.0f} to ${exp['marginal_cpa']:,.0f}."
        )

    better_target = None
    if alt_campaigns and add > 0:
        best_score = -1.0
        for alt in alt_campaigns:
            a_sim = simulate_budget_change(
                alt["campaign"], alt["monthly_spend"], alt["conversions"],
                alt["lost_is_budget_pct"], add, alt_campaigns=None,
            )
            a_inc = a_sim["scenarios"]["expected"]["incremental_conversions"]
            if a_inc > exp["incremental_conversions"] * 1.15 and a_inc > best_score:
                best_score = a_inc
                better_target = {
                    "campaign": alt["campaign"],
                    "lost_is_budget_pct": alt["lost_is_budget_pct"],
                    "projected_extra_conversions": a_inc,
                    "projected_marginal_cpa": a_sim["scenarios"]["expected"]["marginal_cpa"],
                    "gain_vs_original": round(a_inc - exp["incremental_conversions"], 1),
                }
        if better_target:
            plain_advice += (
                f" Better move: putting that same ${add:,.0f}/mo into '{better_target['campaign']}' "
                f"({better_target['lost_is_budget_pct']:.0f}% Lost IS Budget) projects "
                f"+{better_target['projected_extra_conversions']:.1f} extra leads at ${better_target['projected_marginal_cpa']:,.0f} marginal CPA "
                f"(+{better_target['gain_vs_original']:.1f} more leads for the exact same budget)."
            )

    return {
        "campaign": campaign_name,
        "baseline": {
            "monthly_spend": round(spend, 2),
            "monthly_conversions": round(conv, 1),
            "current_cpa": round(cpa, 2),
            "lost_is_budget_pct": round(lost_b, 1),
        },
        "proposed_add_budget": round(add, 2),
        "safe_first_step_budget": round(min(add, spend * 0.20), 2) if add > 0 else round(add, 2),
        "verdict": verdict,
        "scenarios": {"conservative": cons, "expected": exp, "optimistic": opt},
        "better_reallocation_target": better_target,
        "plain_advice": plain_advice,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io 30-Day Shadow Account Budget Simulator")
    p.add_argument("--campaign", required=True)
    p.add_argument("--spend", type=float, required=True)
    p.add_argument("--conversions", type=float, required=True)
    p.add_argument("--lost-is-budget", type=float, required=True)
    p.add_argument("--add-budget", type=float, required=True)
    p.add_argument("--alts-json", default="", help="Optional JSON file of alternative campaigns to compare")
    args = p.parse_args()

    alts = json.loads(open(args.alts_json, encoding="utf-8").read()) if args.alts_json else None
    out = simulate_budget_change(args.campaign, args.spend, args.conversions, args.lost_is_budget, args.add_budget, alts)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
