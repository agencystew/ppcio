#!/usr/bin/env python3
"""PPC.io 90-Day Account Launch & Consolidated Structure Builder ($0 Local Math).

Enforces budget consolidation mathematically so small budgets never split into 10
data-starved campaigns, locks Presence-only geo targeting + Search Partners OFF +
Display Expansion OFF, lints every RSA headline (<=30 chars) and description
(<=90 chars), and emits a ready-to-import google-ads-editor-LAUNCH.csv plus a
Week 1 / Day 30 / Day 90 maturity roadmap.
"""
import argparse
import csv
import json
import pathlib


STARTER_NEGATIVES = [
    "free", "jobs", "hiring", "salary", "career", "diy", "youtube", "pdf",
    "reddit", "template", "course", "training", "internship", "wikipedia",
]


def max_campaigns_for_budget(monthly_budget):
    b = float(monthly_budget)
    if b < 2500:
        return 2
    if b < 8000:
        return 4
    if b < 20000:
        return 6
    return 10


def build_launch_plan(spec, out_csv=""):
    biz = str(spec.get("business_name") or "Client").strip()
    budget = max(300.0, float(spec.get("monthly_budget") or 2000.0))
    daily_total = round(budget / 30.4, 2)
    location = str(spec.get("location") or "United States").strip()
    url = str(spec.get("final_url") or "https://example.com").strip()
    services = spec.get("services") or [{"name": "Core Service", "keywords": ["core service near me", "hire core service"]}]

    cap = max_campaigns_for_budget(budget)
    warnings = []
    if len(services) > cap:
        warnings.append(
            f"CONSOLIDATION_ENFORCED: Monthly budget (${budget:,.0f}) supports at most {cap} campaign(s) so conversion data does not fragment. "
            f"Consolidated {len(services)} services into {cap} tightly themed campaign(s)."
        )

    # Group services cleanly into <= cap campaigns
    campaigns = []
    per_camp_daily = round(daily_total / min(cap, max(1, len(services))), 2)
    for i in range(min(cap, len(services))):
        campaigns.append({"name": f"Search - {services[i]['name']} - Exact & Phrase", "daily_budget": per_camp_daily, "ad_groups": []})
    for idx, svc in enumerate(services):
        c_idx = idx % len(campaigns)
        headlines = [h[:30] for h in (svc.get("headlines") or [
            f"{svc['name'][:18]} Experts",
            f"Local {svc['name'][:22]}",
            "Get a Written Quote Today",
        ])]
        descs = [d[:90] for d in (svc.get("descriptions") or [
            f"Fast, reliable {svc['name']} in {location}. Request a transparent written quote today.",
            f"Trusted local {biz} specialists. Clear upfront pricing with zero hidden fees.",
        ])]
        lint_errors = [h for h in (svc.get("headlines") or []) if len(h) > 30] + [d for d in (svc.get("descriptions") or []) if len(d) > 90]
        if lint_errors:
            warnings.append(f"RSA_CHAR_TRIMMED: Trimmed {len(lint_errors)} line(s) exceeding 30/90-char Google Ads limits.")
        campaigns[c_idx]["ad_groups"].append({
            "name": svc["name"],
            "keywords": svc.get("keywords") or [svc["name"].lower()],
            "final_url": svc.get("final_url") or url,
            "headlines": headlines,
            "descriptions": descs,
        })

    rows = []
    for c in campaigns:
        rows.append(["Campaign", c["name"], "Paused", f"{c['daily_budget']:.2f}", "Search", "Disabled", "Disabled", "Presence", location, "", "", "", "", ""])
        for neg in STARTER_NEGATIVES:
            rows.append(["Campaign Negative", c["name"], "", "", "", "", "", "", "", "", neg, "Phrase", "", ""])
        for ag in c["ad_groups"]:
            rows.append(["Ad group", c["name"], "Enabled", "", "", "", "", "", "", ag["name"], "", "", "", ""])
            for kw in ag["keywords"]:
                rows.append(["Keyword", c["name"], "Enabled", "", "", "", "", "", "", ag["name"], kw, "Exact", ag["final_url"], ""])
                rows.append(["Keyword", c["name"], "Enabled", "", "", "", "", "", "", ag["name"], kw, "Phrase", ag["final_url"], ""])
            rows.append([
                "Responsive search ad", c["name"], "Enabled", "", "", "", "", "", "", ag["name"],
                " | ".join(ag["headlines"]), " | ".join(ag["descriptions"]), ag["final_url"], "",
            ])

    if out_csv:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([
                "Row Type", "Campaign", "Status", "Budget", "Campaign Type",
                "Search Partners", "Display Network", "Location Option", "Target Location",
                "Ad Group", "Keyword / Headlines", "Match Type / Descriptions", "Final URL", "Notes",
            ])
            w.writerows(rows)

    roadmap = {
        "week_1": "Verify primary conversion tracking fires once per real lead/sale (never page views). Launch Paused campaigns only after tracking passes.",
        "days_14_to_30": "Mine search terms weekly for obvious waste; DO NOT change bid strategy or cut core services on < 15 conversions.",
        "days_31_to_90": "Once a campaign hits >= 25 to 30 real conversions/30d, graduate to Target CPA/ROAS and scale winners in <= +20% steps.",
    }
    return {
        "business_name": biz,
        "monthly_budget": budget,
        "daily_budget_total": daily_total,
        "campaigns_created": len(campaigns),
        "max_campaigns_allowed": cap,
        "settings_locked": {"location_option": "Presence", "search_partners": "Disabled", "display_network": "Disabled", "launch_status": "Paused (enable after tracking check)"},
        "starter_negatives_count": len(STARTER_NEGATIVES),
        "warnings": warnings,
        "roadmap": roadmap,
        "launch_csv": out_csv,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io 90-Day Account Launch & Structure Builder")
    p.add_argument("--spec-json", required=True)
    p.add_argument("--out-csv", default="")
    args = p.parse_args()
    spec = json.loads(pathlib.Path(args.spec_json).read_text(encoding="utf-8"))
    print(json.dumps(build_launch_plan(spec, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
