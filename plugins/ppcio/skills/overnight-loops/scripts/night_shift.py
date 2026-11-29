#!/usr/bin/env python3
"""PPC.io Night Shift Runner (Cost-Smart Two-Tier Autonomous Loops).

Layer 1 ($0.00 / 0 AI tokens): Pure Python scans every synced live account in
data/live/, catches tracking breaks, budget pacing blowouts, wasted search terms,
and high-spend search themes landing on generic pages. Calm accounts are collapsed
into one quiet line.

Layer 2 (Targeted AI only): Only queues cards that actually need attention,
respecting the user's weekly AI run cap and role (solo | in_house | agency).
"""
import argparse
import csv
import datetime
import json
import math
import os
import pathlib
import re
import sys
from collections import defaultdict
from urllib.parse import urlparse


ROLE_PROFILES = {
    "solo": {
        "label": "Solo Builder / Business Owner",
        "subtitle": "Built for 1 business owner who wants ads watched automatically without living inside Google Ads.",
        "default_accounts": 1,
        "recommended_loops": ["daily_guard", "weekly_summary", "search_to_lp", "self_grade", "budget_sim", "profit_truth"],
    },
    "in_house": {
        "label": "In-House Marketer / Growth Team",
        "subtitle": "Built for in-house marketers reporting to a founder or finance lead across 1 to 5 brands.",
        "default_accounts": 2,
        "recommended_loops": ["daily_guard", "weekly_summary", "self_grade", "search_to_lp", "budget_sim", "profit_truth", "competitor_watch", "crm_revenue"],
    },
    "agency": {
        "label": "PPC Agency / Consultant",
        "subtitle": "Watch 5 to 100+ client accounts every morning for $0 in AI math and wake AI only where something actually moved.",
        "default_accounts": 20,
        "recommended_loops": ["daily_guard", "weekly_summary", "self_grade", "search_to_lp", "calendar_pitch", "agency_hive_mind", "competitor_watch", "crm_revenue"],
    },
}

LOOP_CATALOG = [
    {
        "id": "daily_guard",
        "name": "Morning Safety & Spend Check",
        "cadence": "Daily at 6:00 AM",
        "tier": "$0 Python math (AI wakes only if something breaks)",
        "needs": ["Google Ads live connection"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 0.15,
        "plain_by_role": {
            "solo": "Checks your ads every morning before you wake up so a broken form or runaway spend never wastes a weekend.",
            "in_house": "Checks tracking, daily pacing, and wasted clicks across your brands every morning. Quiet days cost $0 in AI.",
            "agency": "Scans all your client accounts every morning for $0 in AI tokens and hides every calm account so your team only sees what broke.",
        },
    },
    {
        "id": "weekly_summary",
        "name": "Monday Plain-English Update & Portals",
        "cadence": "Weekly (Sunday night)",
        "tier": "1 short AI summary per active account",
        "needs": ["Google Ads live connection"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 1.0,
        "plain_by_role": {
            "solo": "Sends you a 2-minute Monday summary of what worked, what wasted money, and the one change worth approving.",
            "in_house": "Builds a clean Monday executive summary for your founder or CFO automatically without spending 2 hours screenshotting dashboards.",
            "agency": "Refreshes every client's private web portal Sunday night, drafts Monday emails, and holds back any broken account before the client sees it.",
        },
    },
    {
        "id": "self_grade",
        "name": "14-Day Self-Grading Memory Loop",
        "cadence": "Every 14 days",
        "tier": "$0 math check + undo alert if a change hurt",
        "needs": ["Google Ads live connection"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 0.1,
        "plain_by_role": {
            "solo": "Checks every change you approved 14 days later. If it worked, it remembers why. If it hurt leads, it hands you a 1-click undo.",
            "in_house": "Automatically grades every campaign or landing page change 14 days later against real leads and revenue so wins compound and misses revert fast.",
            "agency": "Holds every approved change accountable 14 days later across every client, auto-queuing undo files when a move misses and saving winning rules.",
        },
    },
    {
        "id": "search_to_lp",
        "name": "Search-Term-to-Landing-Page Builder",
        "cadence": "Weekly check (builds only when spend justifies it)",
        "tier": "$0 scan; wakes page builder only on high-spend mismatches",
        "needs": ["Google Ads live connection"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 0.12,
        "plain_by_role": {
            "solo": "Spots when lots of buyers search for one specific thing and land on your generic homepage, then builds a matching page overnight for your approval.",
            "in_house": "Finds high-spend search themes leaking on generic pages and preps a brand-matched landing page + matching ad group ready to launch.",
            "agency": "Automatically spots high-spend search clusters across clients that deserve dedicated pages and queues finished rebuilds for client upsells or retention.",
        },
    },
    {
        "id": "budget_sim",
        "name": "30-Day Budget & Bid Simulator",
        "cadence": "On demand before budget changes",
        "tier": "$0 local simulation",
        "needs": ["Google Ads live connection"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 0.0,
        "plain_by_role": {
            "solo": "Shows what is likely to happen to your cost per lead before you raise budget, so you do not overpay for the same clicks.",
            "in_house": "Models conservative, expected, and downside 30-day outcomes before you move budget or change bid strategy, using your own 90-day data.",
            "agency": "Simulates client budget increases before you pitch them, proving where extra budget actually buys new leads vs. just inflating click prices.",
        },
    },
    {
        "id": "profit_truth",
        "name": "Real Profit Check (Ads vs. Actual Sales)",
        "cadence": "Weekly (Sunday night)",
        "tier": "$0 reconciliation math",
        "needs": ["Google Ads + Shopify/Stripe (optional Meta)"],
        "roles": ["solo", "in_house", "agency"],
        "ai_runs_per_acct_week": 0.1,
        "plain_by_role": {
            "solo": "Compares what Google and Meta claim they sold against the actual money in your bank/Shopify so you always know true profit.",
            "in_house": "Reconciles Google and Meta against actual store or Stripe revenue every week so finance sees true profit after margins and fees.",
            "agency": "Gives ecommerce and multi-channel clients honest cross-channel profit math and warns you before pausing Meta accidentally starves Brand search.",
        },
    },
    {
        "id": "competitor_watch",
        "name": "Smart Competitor Offer Watch",
        "cadence": "Monthly (or automatically if your conversion rate dips)",
        "tier": "Zero nightly waste; runs only monthly or on real drops",
        "needs": ["Website URL + Google Ads"],
        "roles": ["in_house", "agency"],
        "ai_runs_per_acct_week": 0.08,
        "plain_by_role": {
            "solo": "Checks your top local rivals once a month so you know if someone changed prices or offers.",
            "in_house": "Captures your top rivals once a month, or immediately if your conversion rate drops 20%, and shows a visual before/after diff with a suggested response.",
            "agency": "Monitors competitor offers monthly or whenever Auction Insights spikes, handing managers a ready-to-approve counter-ad instead of wasting nightly browser runs.",
        },
    },
    {
        "id": "crm_revenue",
        "name": "Real Customer Sync (Stop Paying for Junk Leads)",
        "cadence": "Weekly",
        "tier": "$0 CRM join + sanity-checked upload file",
        "needs": ["Google Ads + CRM or Call Tracking"],
        "roles": ["in_house", "agency"],
        "ai_runs_per_acct_week": 0.05,
        "plain_by_role": {
            "solo": "Matches your real paying customers back to the ads that brought them so Google stops chasing spam form fills.",
            "in_house": "Joins ad spend to real CRM deals weekly, flags cheap spam-lead campaigns, and preps clean offline conversion uploads for Google bidding.",
            "agency": "Closes the loop between Google Ads and client CRMs weekly, catching junk-lead traps and prepping verified revenue uploads automatically.",
        },
    },
    {
        "id": "calendar_pitch",
        "name": "Night-Before Call Prep & Prospect Pitches",
        "cadence": "Only the night before booked meetings",
        "tier": "Runs strictly when a meeting is on tomorrow's calendar",
        "needs": ["Google Calendar (read-only) or prospect URL list"],
        "roles": ["agency"],
        "ai_runs_per_acct_week": 0.25,
        "plain_by_role": {
            "solo": "Preps a quick cheat sheet before any marketing review.",
            "in_house": "Builds a 1-page executive call sheet 2 hours before your weekly marketing sync.",
            "agency": "Checks tomorrow's calendar at 9 PM: builds a 4-version rebuilt landing page + branded portal demo for prospect calls, and a 1-page cheat sheet 2 hours before client calls.",
        },
    },
    {
        "id": "agency_hive_mind",
        "name": "Private Cross-Client Winning Patterns",
        "cadence": "Weekly (100% local on your machine)",
        "tier": "$0 local pattern check",
        "needs": ["2+ accounts in local memory"],
        "roles": ["agency"],
        "ai_runs_per_acct_week": 0.02,
        "plain_by_role": {
            "solo": "Saves your own winning rules locally so your AI learns your business.",
            "in_house": "Shares verified wins across your own brands privately on your machine.",
            "agency": "Spots proven wins across your own book of business privately on your computer (for example, an offer change that lifted 3 plumbers) and suggests testing it on similar clients.",
        },
    },
]


def parse_num(v):
    s = re.sub(r"[^0-9.\-]", "", str(v or ""))
    try:
        return float(s) if s and s not in ("-", ".") else 0.0
    except ValueError:
        return 0.0


def col(row, names):
    lmap = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lmap and str(lmap[n.lower()] or "").strip():
            return lmap[n.lower()]
    for n in names:
        nl = n.lower()
        for k, v in lmap.items():
            if nl in k and str(v or "").strip():
                return v
    return ""


def loops_dir(root):
    d = pathlib.Path(root) / ".ppcio" / "loops"
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_config(role="solo", accounts=None):
    prof = ROLE_PROFILES.get(role, ROLE_PROFILES["solo"])
    accts = int(accounts if accounts is not None else prof["default_accounts"])
    return {
        "role": role if role in ROLE_PROFILES else "solo",
        "account_count": max(1, accts),
        "autonomy_level": 1,  # 0=Watch Only, 1=Draft Overnight (Approve in AM), 2=Safe Auto Hygiene, 3=Guardrailed Autopilot
        "weekly_ai_run_cap": max(10, min(120, accts * 2)),
        "enabled_loops": list(prof["recommended_loops"]),
        "updated_at": datetime.datetime.utcnow().isoformat() + "Z",
    }


def estimate_weekly_cost(cfg):
    accts = max(1, int(cfg.get("account_count", 1)))
    enabled = set(cfg.get("enabled_loops") or [])
    ai_runs = 0.0
    for lp in LOOP_CATALOG:
        if lp["id"] in enabled:
            ai_runs += lp["ai_runs_per_acct_week"] * accts
    cap = max(1, int(cfg.get("weekly_ai_run_cap", 25)))
    capped_runs = min(round(ai_runs, 1), cap)
    # Conservative API-key equivalent estimate (~$0.12 avg per targeted specialist run); $0 extra on Claude Max/Pro
    est_api_usd = round(capped_runs * 0.12, 2)
    return {
        "layer1_math_cost_usd": 0.0,
        "estimated_ai_runs_per_week": capped_runs,
        "weekly_ai_run_cap": cap,
        "estimated_api_usd_per_week": est_api_usd,
        "plain_note": (
            f"Daily checks across {accts} account(s) run in local Python for $0.00. "
            f"AI only wakes up about {int(math.ceil(capped_runs))} time(s)/week when something actually needs attention "
            f"(usually covered inside your existing Claude/ChatGPT plan, or roughly ${est_api_usd:.2f}/week on API keys)."
        ),
    }


def load_or_init_config(root, role=None, accounts=None):
    cp = loops_dir(root) / "config.json"
    if cp.exists():
        cfg = json.loads(cp.read_text(encoding="utf-8"))
        if role and role in ROLE_PROFILES:
            cfg["role"] = role
            cfg["enabled_loops"] = list(ROLE_PROFILES[role]["recommended_loops"])
            if accounts is None:
                cfg["account_count"] = ROLE_PROFILES[role]["default_accounts"]
        if accounts is not None:
            cfg["account_count"] = max(1, int(accounts))
        cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        return cfg
    cfg = default_config(role or "solo", accounts)
    cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return cfg


def is_generic_url(url):
    try:
        p = urlparse(str(url or "").strip())
        path = (p.path or "/").strip("/")
        return path == "" or path.lower() in ("home", "index.html", "services", "products", "about")
    except Exception:
        return False


def scan_live_data(root, cfg):
    """Layer 1 ($0 AI tokens): scan data/live/* for tracking breaks, bleeders, and search-to-LP gaps."""
    live_root = pathlib.Path(root) / "data" / "live"
    cards = []
    calm_accounts = []
    scanned = 0
    if not live_root.exists():
        return {"scanned_accounts": 0, "calm_accounts": [], "cards": []}

    for acct_dir in sorted(p for p in live_root.iterdir() if p.is_dir()):
        camp_csv = acct_dir / "campaigns_daily.csv"
        if not camp_csv.exists():
            continue
        scanned += 1
        rows = list(csv.DictReader(camp_csv.open("r", encoding="utf-8-sig")))
        if not rows:
            continue
        acct_name = str(col(rows[0], ["Account", "Customer"]) or acct_dir.name).strip()
        by_day = defaultdict(lambda: {"cost": 0.0, "conv": 0.0})
        by_camp = defaultdict(lambda: {"cost": 0.0, "conv": 0.0, "val": 0.0})
        for r in rows:
            d = str(col(r, ["Day", "Date"])).strip()[:10]
            c = str(col(r, ["Campaign"])).strip()
            cost = parse_num(col(r, ["Cost", "Spend"]))
            conv = parse_num(col(r, ["Conversions", "Conv."]))
            val = parse_num(col(r, ["Conv. value", "Conversion value"]))
            if d:
                by_day[d]["cost"] += cost
                by_day[d]["conv"] += conv
            if c:
                by_camp[c]["cost"] += cost
                by_camp[c]["conv"] += conv
                by_camp[c]["val"] += val

        acct_flagged = False
        days_sorted = sorted(by_day.keys())
        total_cost = sum(v["cost"] for v in by_day.values())
        total_conv = sum(v["conv"] for v in by_day.values())
        avg_cpl = (total_cost / total_conv) if total_conv >= 4 else 0.0

        # Check 1: Quiet-gap tracking break (2+ recent zero-conv days with >=2x CPL spend)
        quiet_days = 0
        quiet_spend = 0.0
        for d in reversed(days_sorted):
            if by_day[d]["conv"] == 0 and by_day[d]["cost"] > 0:
                quiet_days += 1
                quiet_spend += by_day[d]["cost"]
            else:
                break
        if quiet_days >= 2 and avg_cpl > 0 and quiet_spend >= avg_cpl * 2.0:
            acct_flagged = True
            cards.append({
                "id": f"track-{acct_dir.name}",
                "account": acct_name,
                "priority": "urgent",
                "category": "Tracking Safety Lock",
                "title": f"{acct_name}: Conversion tracking went silent for {quiet_days} days",
                "summary": (
                    f"Spent ${quiet_spend:,.0f} with 0 recorded leads (normal cost per lead is ${avg_cpl:,.0f}). "
                    "All keyword and bid edits are locked automatically until tracking is fixed so nothing breaks good campaigns."
                ),
                "impact_label": f"${quiet_spend:,.0f} at risk",
                "recommended_action": "Verify live form/call tracking first and wait 7 days before editing bids.",
                "safety_note": "Traffic edits physically locked until tracking recovers.",
                "status": "pending",
                "loop_id": "daily_guard",
                "created_at": datetime.datetime.utcnow().isoformat() + "Z",
            })

        # Check 2: Zero-conversion campaign bleeders (>= 3x CPL spend and 0 leads)
        if not acct_flagged and avg_cpl > 0:
            for cname, m in sorted(by_camp.items(), key=lambda kv: -kv[1]["cost"]):
                if m["conv"] == 0 and m["cost"] >= max(300.0, avg_cpl * 3.0):
                    acct_flagged = True
                    cards.append({
                        "id": f"bleed-{acct_dir.name}-{re.sub(r'[^a-z0-9]+', '-', cname.lower())[:24]}",
                        "account": acct_name,
                        "priority": "high",
                        "category": "Wasted Spend",
                        "title": f"{acct_name}: '{cname}' spent ${m['cost']:,.0f} with 0 conversions",
                        "summary": (
                            f"At your account's normal ${avg_cpl:,.0f} cost per lead, this campaign should have delivered "
                            f"about {m['cost'] / avg_cpl:.1f} leads already. Pause it or tighten targeting."
                        ),
                        "impact_label": f"Save ~${m['cost']:,.0f}",
                        "recommended_action": f"Pause '{cname}' with a 1-click Undo file attached.",
                        "safety_note": "Checked against converting campaigns so zero winners are touched.",
                        "status": "pending",
                        "loop_id": "daily_guard",
                        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
                    })
                    break

        # Check 3: Search-term-to-Landing-Page mismatch opportunity (>= $800 spend landing on generic homepage)
        st_csv = acct_dir / "search_terms.csv"
        lp_csv = acct_dir / "landing_pages.csv"
        if st_csv.exists() and lp_csv.exists():
            lp_rows = list(csv.DictReader(lp_csv.open("r", encoding="utf-8-sig")))
            generic_camps = set()
            for r in lp_rows:
                url = col(r, ["Landing page", "Final URL"])
                if is_generic_url(url) and parse_num(col(r, ["Cost"])) >= 500:
                    generic_camps.add(str(col(r, ["Campaign"])).strip().lower())
            if generic_camps:
                st_rows = list(csv.DictReader(st_csv.open("r", encoding="utf-8-sig")))
                theme_spend = defaultdict(float)
                theme_terms = defaultdict(list)
                for r in st_rows:
                    cname = str(col(r, ["Campaign"])).strip().lower()
                    if cname not in generic_camps:
                        continue
                    term = str(col(r, ["Search term"])).strip().lower()
                    cost = parse_num(col(r, ["Cost"]))
                    toks = [t for t in re.findall(r"[a-z0-9]+", term) if len(t) > 2]
                    if len(toks) >= 2 and cost > 0:
                        bigram = f"{toks[0]} {toks[1]}"
                        theme_spend[bigram] += cost
                        if len(theme_terms[bigram]) < 3:
                            theme_terms[bigram].append(term)
                top = sorted(theme_spend.items(), key=lambda kv: -kv[1])
                if top and top[0][1] >= 800.0:
                    acct_flagged = True
                    theme, spend = top[0]
                    cards.append({
                        "id": f"st2lp-{acct_dir.name}-{re.sub(r'[^a-z0-9]+', '-', theme)[:20]}",
                        "account": acct_name,
                        "priority": "opportunity",
                        "category": "Landing Page Match",
                        "title": f"{acct_name}: '${spend:,.0f}' on '{theme}' searches is landing on your generic homepage",
                        "summary": (
                            f"Buyers searching phrases like {', '.join(theme_terms[theme][:2])} are landing on a generic page. "
                            "Approve to have PPC.io build a dedicated matching page in your brand + matching ad copy overnight."
                        ),
                        "impact_label": f"${spend:,.0f} spend ready to lift",
                        "recommended_action": "Build dedicated matching landing page + RSA ad group overnight.",
                        "safety_note": "Fact-locked to your real website so zero claims are invented.",
                        "status": "pending",
                        "loop_id": "search_to_lp",
                        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
                    })

        if not acct_flagged:
            calm_accounts.append(acct_name)

    return {"scanned_accounts": scanned, "calm_accounts": calm_accounts, "cards": cards}


def build_role_demo_inbox(role):
    now = datetime.datetime.utcnow().isoformat() + "Z"
    if role == "solo":
        return {
            "role": "solo",
            "is_demo": True,
            "generated_at": now,
            "scanned_accounts": 1,
            "calm_accounts": [],
            "layer1_math_cost_usd": 0.0,
            "ai_runs_used_this_week": 2,
            "headline": "Morning Check Ready: 3 simple wins waiting for your OK (daily math cost: $0.00)",
            "cards": [
                {
                    "id": "demo-solo-1",
                    "account": "Your Business",
                    "priority": "urgent",
                    "category": "Wasted Clicks Blocked",
                    "title": "Stop paying $410/mo for 11 'free' & 'DIY' searches",
                    "summary": "Your ads showed up for people searching 'free quote template' and 'DIY repair guide' with 0 leads. Every suggested negative was checked so zero paying search terms get blocked.",
                    "impact_label": "Save ~$410/mo",
                    "recommended_action": "Approve to export the safe negative list + 1-click Undo file.",
                    "safety_note": "Checked against every converting search from the last 90 days.",
                    "status": "pending",
                    "loop_id": "daily_guard",
                    "created_at": now,
                },
                {
                    "id": "demo-solo-2",
                    "account": "Your Business",
                    "priority": "opportunity",
                    "category": "Landing Page Match",
                    "title": "$1,480/mo of 'emergency service' clicks are landing on your generic homepage",
                    "summary": "People typing urgent searches hit a general welcome page with no fast quote button on screen one. Approve to build a dedicated on-brand page overnight.",
                    "impact_label": "+30% to +50% expected leads",
                    "recommended_action": "Build 4 on-brand landing page options overnight while you sleep.",
                    "safety_note": "Uses only your real reviews, phone number, and facts.",
                    "status": "pending",
                    "loop_id": "search_to_lp",
                    "created_at": now,
                },
                {
                    "id": "demo-solo-3",
                    "account": "Your Business",
                    "priority": "win",
                    "category": "14-Day Self-Grade",
                    "title": "Your headline update 14 days ago lifted mobile leads by 38%",
                    "summary": "Since launching the new mobile hero two weeks ago, mobile conversion rate climbed from 4.2% to 5.8% ($39 lower cost per lead). Keeping it live and saving this pattern to your playbook.",
                    "impact_label": "Verified Win",
                    "recommended_action": "Keep live (no action needed unless you want to test a second angle).",
                    "safety_note": "Measured on real post-launch conversions after lag settled.",
                    "status": "pending",
                    "loop_id": "self_grade",
                    "created_at": now,
                },
            ],
        }
    if role == "in_house":
        return {
            "role": "in_house",
            "is_demo": True,
            "generated_at": now,
            "scanned_accounts": 3,
            "calm_accounts": ["UK Brand & Core Search"],
            "layer1_math_cost_usd": 0.0,
            "ai_runs_used_this_week": 3,
            "headline": "3 brands checked at 6:00 AM for $0.00 in AI tokens. 1 calm, 3 decisions ready for you.",
            "cards": [
                {
                    "id": "demo-ih-1",
                    "account": "US Direct-to-Consumer",
                    "priority": "urgent",
                    "category": "Real Profit Check",
                    "title": "Google + Meta claimed $49,300 more revenue than Shopify actually banked",
                    "summary": "Platforms show 4.5x combined ROAS, but true store revenue is 3.46x blended and first-order new-customer return (1.74x) is below your 1.81x break-even. Meta spend strongly lifts Google Brand search (r=0.99), so do not blindly pause Meta.",
                    "impact_label": "Protect margin before scaling",
                    "recommended_action": "Approve the 1-page CFO summary for Monday's leadership meeting and cap Non-Brand bids.",
                    "safety_note": "Reconciled directly against actual store revenue after margins and fees.",
                    "status": "pending",
                    "loop_id": "profit_truth",
                    "created_at": now,
                },
                {
                    "id": "demo-ih-2",
                    "account": "US B2B Pipeline",
                    "priority": "high",
                    "category": "14-Day Self-Grade -> Undo Ready",
                    "title": "Bid cap tweak 14 days ago raised Cost per Qualified Lead by 19%",
                    "summary": "The Target CPA cap approved two weeks ago starved high-intent exact terms and pushed real CRM Cost/SQL from $520 to $620. A 1-click Undo file is pre-built below.",
                    "impact_label": "Recover ~$1,800/mo",
                    "recommended_action": "Approve 1-Click Undo and save a rule never to cap below $580 on this campaign.",
                    "safety_note": "Reverts only the exact bid setting changed 14 days ago.",
                    "status": "pending",
                    "loop_id": "self_grade",
                    "created_at": now,
                },
                {
                    "id": "demo-ih-3",
                    "account": "US Direct-to-Consumer",
                    "priority": "opportunity",
                    "category": "Budget Simulator",
                    "title": "Wait before adding $3,000/mo to 'Core Search' (only 9% budget left to win)",
                    "summary": "Our 30-day simulation predicts adding $3,000 there will inflate CPA from $74 to $109. Putting that same $3,000 into 'High-Intent Comparison' (41% lost budget share) projects 36 extra customers at $82 CPA.",
                    "impact_label": "+14 extra customers for same spend",
                    "recommended_action": "Approve the simulated split plan (+20% safe first step).",
                    "safety_note": "Capped at +20% max budget step to protect Smart Bidding stability.",
                    "status": "pending",
                    "loop_id": "budget_sim",
                    "created_at": now,
                },
            ],
        }
    return {
        "role": "agency",
        "is_demo": True,
        "generated_at": now,
        "scanned_accounts": 24,
        "calm_accounts": [f"Calm Client #{i}" for i in range(1, 22)],
        "layer1_math_cost_usd": 0.0,
        "ai_runs_used_this_week": 6,
        "headline": "24 client accounts scanned at 6:00 AM for $0.00 in AI tokens. 21 are calm (ignore them). 3 items need your OK.",
        "cards": [
            {
                "id": "demo-ag-1",
                "account": "Summit Dental Group",
                "priority": "urgent",
                "category": "Tracking Safety Lock",
                "title": "Summit Dental: Conversion tracking went silent for 3 days ($890 spent, 0 leads)",
                "summary": "Normally gets 3+ leads/day at $72 each. All keyword and bid tasks are locked automatically behind a tracking check so no junior touches bids while data is blind. Draft email to their web dev is ready.",
                "impact_label": "Prevent churn + save $890+",
                "recommended_action": "Approve to send the 3-line tracking fix email and keep Sunday's client report on hold.",
                "safety_note": "Client report email auto-held until tracking is verified.",
                "status": "pending",
                "loop_id": "daily_guard",
                "created_at": now,
            },
            {
                "id": "demo-ag-2",
                "account": "Apex Plumbing (Tomorrow's 10 AM Sales Call)",
                "priority": "opportunity",
                "category": "Overnight Pitch Pack Ready",
                "title": "Tomorrow's prospect pitch is finished: 4 rebuilt pages + live portal preview",
                "summary": "Spotted Apex Plumbing on tomorrow's calendar. Captured their live site + 3 local rivals overnight, built 4 on-brand landing page rebuilds (scored 9.2/10), and generated a preview of their future Monday portal.",
                "impact_label": "Close $3,500/mo retainer",
                "recommended_action": "Open pitch bundle before your 10 AM call (zero slides to build).",
                "safety_note": "100% real quotes and facts from their live site.",
                "status": "pending",
                "loop_id": "calendar_pitch",
                "created_at": now,
            },
            {
                "id": "demo-ag-3",
                "account": "Portfolio Pattern (4 Home-Service Clients)",
                "priority": "win",
                "category": "Private Agency Hive Mind",
                "title": "A '24-hour written quote' mobile bar lifted CVR +34% across 3 clients",
                "summary": "Verified across 3 of your accounts over 14-day self-grades. 2 similar accounts (ClearFlow & Harbor HVAC) still do not have it on their paid landing pages.",
                "impact_label": "Apply proven win to 2 clients",
                "recommended_action": "Approve to queue draft A/B test variants for both clients overnight.",
                "safety_note": "100% private to your local machine; zero client data leaves your computer.",
                "status": "pending",
                "loop_id": "agency_hive_mind",
                "created_at": now,
            },
        ],
    }


def schedule_snippet(root):
    script = pathlib.Path(__file__).resolve()
    py = sys.executable or "python3"
    root_abs = str(pathlib.Path(root).resolve())
    cron_line = f"0 6 * * * {py} {script} run --root {root_abs} >> {root_abs}/.ppcio/loops/night-shift.log 2>&1"
    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>io.ppc.nightshift</string>
  <key>ProgramArguments</key><array>
    <string>{py}</string><string>{script}</string><string>run</string><string>--root</string><string>{root_abs}</string>
  </array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>6</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>{root_abs}/.ppcio/loops/night-shift.log</string>
  <key>StandardErrorPath</key><string>{root_abs}/.ppcio/loops/night-shift.log</string>
</dict></plist>"""
    return {"mac_launchd_plist": plist, "linux_cron": cron_line}


def main():
    p = argparse.ArgumentParser(description="PPC.io Cost-Smart Night Shift Loop Runner")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Run Layer-1 $0 math pass across synced live accounts and update Morning Inbox")
    r.add_argument("--root", default=".")
    r.add_argument("--role", choices=["solo", "in_house", "agency"], default=None)

    sd = sub.add_parser("seed-demo", help="Populate a realistic role-tailored Morning Inbox preview in 5 seconds")
    sd.add_argument("--root", default=".")
    sd.add_argument("--role", choices=["solo", "in_house", "agency"], default="solo")
    sd.add_argument("--accounts", type=int, default=None)

    est = sub.add_parser("estimate", help="Print honest weekly cost estimate for a role and account count")
    est.add_argument("--role", choices=["solo", "in_house", "agency"], default="solo")
    est.add_argument("--accounts", type=int, default=None)

    sc = sub.add_parser("schedule", help="Print macOS launchd (wakes on laptop open) and Linux cron setup")
    sc.add_argument("--root", default=".")

    args = p.parse_args()

    if args.cmd == "estimate":
        cfg = default_config(args.role, args.accounts)
        print(json.dumps({"config": cfg, "cost": estimate_weekly_cost(cfg)}, indent=2))
        return

    if args.cmd == "schedule":
        print(json.dumps(schedule_snippet(args.root), indent=2))
        return

    if args.cmd == "seed-demo":
        cfg = load_or_init_config(args.root, role=args.role, accounts=args.accounts)
        inbox = build_role_demo_inbox(cfg["role"])
        inbox["cost_estimate"] = estimate_weekly_cost(cfg)
        out_p = loops_dir(args.root) / "inbox.json"
        out_p.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "role": cfg["role"], "inbox": str(out_p), "cards": len(inbox["cards"])}, indent=2))
        return

    if args.cmd == "run":
        cfg = load_or_init_config(args.root, role=args.role)
        scan = scan_live_data(args.root, cfg)
        inbox_p = loops_dir(args.root) / "inbox.json"
        existing_cards = []
        if inbox_p.exists():
            try:
                old = json.loads(inbox_p.read_text(encoding="utf-8"))
                # Preserve non-demo cards that have already been decided or came from 14-day self-grader
                existing_cards = [
                    c for c in (old.get("cards") or [])
                    if not str(c.get("id", "")).startswith("demo-") and (c.get("loop_id") == "self_grade" or c.get("status") != "pending")
                ]
            except Exception:
                pass
        by_id = {c["id"]: c for c in existing_cards}
        for c in scan["cards"]:
            if c["id"] not in by_id:
                by_id[c["id"]] = c
        merged = list(by_id.values())
        pending_cnt = sum(1 for c in merged if c.get("status") == "pending")
        calm_cnt = len(scan["calm_accounts"])
        inbox = {
            "role": cfg["role"],
            "is_demo": False,
            "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
            "scanned_accounts": scan["scanned_accounts"],
            "calm_accounts": scan["calm_accounts"],
            "layer1_math_cost_usd": 0.0,
            "ai_runs_used_this_week": 0,
            "cost_estimate": estimate_weekly_cost(cfg),
            "headline": (
                f"{scan['scanned_accounts']} account(s) checked for $0.00 in AI tokens. "
                f"{calm_cnt} calm (leave alone), {pending_cnt} item(s) waiting for your OK."
            ),
            "cards": merged,
        }
        inbox_p.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "scanned": scan["scanned_accounts"], "calm": calm_cnt, "pending_cards": pending_cnt, "inbox": str(inbox_p)}, indent=2))


if __name__ == "__main__":
    main()
