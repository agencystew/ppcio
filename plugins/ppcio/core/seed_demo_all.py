#!/usr/bin/env python3
"""PPC.io 1-Click Sample Business Seeder (seed_demo_all.py).

Lets a brand-new non-technical user click ONE button in an empty folder and
preview realistic, interactive examples of the Morning Inbox, Client Promises
Account Book, and all 6 Growth System Visual Boards (Systems 5 to 10) in ~2
seconds for $0 in AI tokens - without overwriting any real user folders.

Usage:
  python3 plugins/ppcio/core/seed_demo_all.py --root <dir> [--role solo|in_house|agency]
"""
import argparse
import datetime
import json
import pathlib
import subprocess
import sys

CORE_DIR = pathlib.Path(__file__).resolve().parent
SKILLS_DIR = CORE_DIR.parent / "skills"
RB_PY = str(CORE_DIR / "render_boards.py")


def seed_all(root_dir, role="solo"):
    root = pathlib.Path(root_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    created = []

    # 1. Morning Inbox tailored to role
    ns_py = SKILLS_DIR / "overnight-loops" / "scripts" / "night_shift.py"
    if ns_py.exists():
        subprocess.check_output([sys.executable, str(ns_py), "seed-demo", "--root", str(root), "--role", role], text=True)
        created.append("morning-inbox")

    # 2. Sample Client Promises (Account Book - exact book.cjs log.json schema!)
    today = datetime.date.today()
    overdue_date = (today - datetime.timedelta(days=2)).isoformat()
    upcoming_date = (today + datetime.timedelta(days=3)).isoformat()
    call_date = (today - datetime.timedelta(days=5)).isoformat()
    sample_accounts = [
        ("apex-plumbing", "Apex Plumbing & Heating", "Sam", [
            {"id": 1, "kind": "call", "text": "Monthly check-in: emergency boiler leads up, agreed to pause generic DIY searches.", "date": call_date},
            {"id": 2, "kind": "promise", "text": "Send the rebuilt emergency boiler landing page for sign-off", "date": call_date, "due": overdue_date, "owner": "Sam"},
            {"id": 3, "kind": "promise", "text": "Share 90-second Monday Loom video walking through the new quote form", "date": call_date, "due": upcoming_date, "owner": "Sam"},
            {"id": 4, "kind": "decision", "text": "Keep $2,400/mo budget flat until the new mobile quote page goes live", "date": call_date},
        ]),
        ("harbor-hvac", "Harbor HVAC Services", "Sam", [
            {"id": 1, "kind": "call", "text": "Kickoff call: launching clean Exact & Phrase AC repair campaigns.", "date": call_date},
            {"id": 2, "kind": "promise", "text": "Verify phone call tracking fires once before switching launch campaigns live", "date": call_date, "due": upcoming_date, "owner": "Sam"},
        ]),
    ]
    for slug, client, owner, entries in sample_accounts:
        ad = root / "accounts" / slug
        if not (ad / "log.json").exists():
            ad.mkdir(parents=True, exist_ok=True)
            (ad / "log.json").write_text(json.dumps({
                "client": client, "owner": owner, "every": "2w", "next_id": len(entries) + 1, "entries": entries, "is_demo": True
            }, indent=2) + "\n", encoding="utf-8")
            (ad / "book.md").write_text(
                f"# {client}\n\n## Goal\nConsistent booked jobs under $85 per qualified lead.\n\n## Never ask them\nBids, match types, or Google Ads menus. Ask what jobs are busiest this week.\n",
                encoding="utf-8",
            )
            created.append(f"account-book:{slug}")

    # 3. System 5: Sample Offer Ideas Board
    d5 = root / "offers" / "sample-business"
    if not (d5 / "offer-board.html").exists():
        d5.mkdir(parents=True, exist_ok=True)
        om = subprocess.check_output([
            sys.executable, str(SKILLS_DIR / "offer-engineering" / "scripts" / "offer_math.py"),
            "--deal-value", "2400", "--gross-margin", "62", "--close-rate", "28", "--discount-pct", "0", "--offer-cost", "140"
        ], text=True)
        (d5 / "offer-math.json").write_text(om, encoding="utf-8")
        (d5 / "market-matrix.md").write_text(
            "You: Upfront written quote, 2-hour arrival window, 10-year parts and labour warranty, $100 off if late.\n"
            "Competitor A: Free estimate only, 1-year warranty, 48-hour wait.\n"
            "Competitor B: $50 off coupon, no upfront written pricing.\n"
            "Competitor C: Charges $129 call-out fee before quoting.\n", encoding="utf-8"
        )
        (d5 / "offers.md").write_text(
            "## Core Offer: Fixed-Price Same-Day Service\n"
            "Upfront written quote before work starts, 2-hour arrival window, and a written 10-year parts and labour warranty.\n\n"
            "## Risk-Reversed Guarantee: On-Time or $100 Off\n"
            "If our technician arrives past your booked 2-hour window, we take $100 off your invoice automatically.\n\n"
            "## Easy First Step: $49 Full Safety Check\n"
            "Complete 18-point home inspection for $49, credited in full toward any repair or replacement.\n", encoding="utf-8"
        )
        subprocess.check_output([sys.executable, RB_PY, "offer", "--dir", str(d5)], text=True)
        (d5 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("offers/sample-business")

    # 4. System 6: Sample Ads & Video Pack Board
    d6 = root / "creative" / "sample-business"
    if not (d6 / "creative-board.html").exists():
        d6.mkdir(parents=True, exist_ok=True)
        fcsv = d6 / "ads_daily.csv"
        rows = ["Day,Ad Name,Impressions,Clicks,Cost,Conversions,Frequency"]
        for day in range(1, 8):
            rows.append(f"2026-10-{day:02d},Weekend Leak Video,2400,84,210,5,1.7")
            rows.append(f"2026-10-{day:02d},Written Quote Split-Screen,2200,76,180,5,1.5")
        for day in range(8, 15):
            rows.append(f"2026-10-{day:02d},Weekend Leak Video,2400,34,295,3,4.1")
            rows.append(f"2026-10-{day:02d},Written Quote Split-Screen,2200,74,175,5,1.8")
        for day in range(12, 15):
            rows.append(f"2026-10-{day:02d},New Winter Check Image,450,9,35,0,1.1")
        fcsv.write_text("\n".join(rows) + "\n", encoding="utf-8")
        fat = subprocess.check_output([
            sys.executable, str(SKILLS_DIR / "creative-direction" / "scripts" / "creative_fatigue.py"),
            "--csv", str(fcsv), "--target-cpa", "65"
        ], text=True)
        (d6 / "fatigue.json").write_text(fat, encoding="utf-8")
        (d6 / "voice-facts.md").write_text("4.9 stars across 640 local reviews. Customers mention hating endless voicemail trees and surprise bills.", encoding="utf-8")
        (d6 / "creative-pack.md").write_text(
            "## Google RSA Copy\n"
            "Same-Day Boiler Repair | Fixed Written Quotes | 10-Year Written Warranty | Licensed Local Plumbers\n\n"
            "## Static Image Concepts\n"
            "- Split screen: itemized written quote on the left vs handwritten surprise bill on the right. CTA: Get Fixed Quote.\n"
            "- Real arrival text message at 8:14 PM beside a 4.9-star customer review. CTA: Book 2-Hour Slot.\n"
            "- Clean photo of 18-point safety checklist with $49 credit callout. CTA: Book $49 Check.\n\n"
            "## Short Video Script 1 (Emergency Call)\n"
            "0-3s Hook: Phone camera on a dripping kitchen pipe: 'Called three plumbers at 7 PM and got three voicemails.'\n"
            "3-18s Proof: Shows live arrival text and upfront written quote before work begins.\n"
            "18-30s CTA: Tap below to pick a 2-hour arrival slot online in 60 seconds.\n", encoding="utf-8"
        )
        subprocess.check_output([sys.executable, RB_PY, "creative", "--dir", str(d6)], text=True)
        (d6 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("creative/sample-business")

    # 5. System 7: Sample Shopping Feed Fixes Board
    d7 = root / "ecommerce" / "sample-store"
    if not (d7 / "ecom-board.html").exists():
        d7.mkdir(parents=True, exist_ok=True)
        (d7 / "feed.csv").write_text(
            "id,title,brand,product_type,color,size,material,price\n"
            "SKU-101,FREE SHIPPING!! BEST SELLER JACKET,AlpineCo,Waterproof Rain Jacket,Navy,Large,3-Layer Gore-Tex,220\n"
            "SKU-102,HOT DEAL!! TRAIL BOOTS,AlpineCo,Hiking Boots,Olive,US 10,Full-Grain Leather,185\n"
            "SKU-103,BASIC SOCKS,AlpineCo,Crew Socks,Grey,Medium,Merino Wool,18\n"
            "SKU-104,OLD PACK,AlpineCo,25L Commuter Daypack,Black,25L,Ripstop Nylon,95\n", encoding="utf-8"
        )
        (d7 / "sku_perf.csv").write_text(
            "Item ID,Impressions,Clicks,Cost,Conversions,Conv. value\n"
            "SKU-101,12000,520,780,38,8360\nSKU-102,9400,410,640,26,4810\nSKU-103,2400,190,420,0,0\nSKU-104,6,0,0,0,0\n", encoding="utf-8"
        )
        frep = subprocess.check_output([
            sys.executable, str(SKILLS_DIR / "ecommerce-shopping-builder" / "scripts" / "feed_surgeon.py"),
            "--feed", str(d7 / "feed.csv"), "--perf", str(d7 / "sku_perf.csv"),
            "--out-csv", str(d7 / "merchant-center-supplemental-feed.csv")
        ], text=True)
        (d7 / "feed_report.json").write_text(frep, encoding="utf-8")
        (d7 / "ecom-plan.md").write_text("Scale HERO jackets & boots in dedicated Shopping, revive ZOMBIE daypacks at low bids, and pause BLEEDER socks.", encoding="utf-8")
        subprocess.check_output([sys.executable, RB_PY, "ecommerce", "--dir", str(d7)], text=True)
        (d7 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("ecommerce/sample-store")

    # 6. System 8: Sample Lead Quality & Tracking Board
    d8 = root / "signals" / "sample-business"
    if not (d8 / "signals-board.html").exists():
        d8.mkdir(parents=True, exist_ok=True)
        (d8 / "tag_xray.json").write_text(json.dumps({
            "healthy": False, "non_destructive": True,
            "issues": [
                "DOUBLE_TAG_WARNING: AW-992104412 configured 2 times (risk of double-counted leads)",
                "BROKEN_TEL_LINK: Header phone link uses tel:call-now instead of numeric digits"
            ]
        }, indent=2) + "\n", encoding="utf-8")
        (d8 / "lead_quality.json").write_text(json.dumps({
            "summary": {"blended_cpl": 58.40, "blended_cost_per_sql": 265.00, "recommended_sql_value": 480.00},
            "flags": ["CHEAP_JUNK_LEAD_TRAP: PMax - General Services ($34 CPL, 6% real buyer rate = $565/qualified lead)"],
            "campaigns": [
                {"campaign": "Search - Exact Emergency Repair", "spend": 4200, "raw_leads": 48, "surface_cpl": 87.50, "sqls": 24, "cost_per_sql": 175.00},
                {"campaign": "PMax - General Services", "spend": 2260, "raw_leads": 66, "surface_cpl": 34.24, "sqls": 4, "cost_per_sql": 565.00},
            ]
        }, indent=2) + "\n", encoding="utf-8")
        (d8 / "oct-upload.csv").write_text("Google Click ID,Conversion Name,Conversion Time,Conversion Value,Conversion Currency\nCjwKCAiA_sample_1,Qualified_Customer,2026-10-14 10:15:00,480.00,USD\n", encoding="utf-8")
        (d8 / "signals-plan.md").write_text("Fix the duplicate conversion tag and broken phone button first, wait 7 days, then upload verified CRM buyers valued at $480 each.", encoding="utf-8")
        subprocess.check_output([sys.executable, RB_PY, "signals", "--dir", str(d8)], text=True)
        (d8 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("signals/sample-business")

    # 7. System 9: Sample New Account Launch Board
    d9 = root / "launch" / "sample-business"
    if not (d9 / "launch-board.html").exists():
        d9.mkdir(parents=True, exist_ok=True)
        spec_in = d9 / "input_spec.json"
        spec_in.write_text(json.dumps({
            "business_name": "Harbor HVAC", "monthly_budget": 2400, "target_locations": ["Portland, OR"],
            "final_url": "https://harborhvac.example/ac-repair",
            "services": [
                {"name": "AC Repair", "keywords": ["ac repair portland", "emergency ac repair"], "headlines": ["Same-Day AC Repair", "Licensed Portland Techs", "Upfront Written Quotes"], "descriptions": ["Fast AC repair across Portland with transparent pricing and stocked vans.", "Book a 2-hour arrival slot online in 60 seconds."]},
                {"name": "Furnace Install", "keywords": ["furnace installation portland"], "headlines": ["New Furnace Install", "10-Year Parts Warranty", "Free In-Home Quote"], "descriptions": ["High-efficiency furnace installation backed by a 10-year warranty.", "Clear written estimates before work starts."]},
            ]
        }), encoding="utf-8")
        lspec = subprocess.check_output([
            sys.executable, str(SKILLS_DIR / "new-client-onboarding" / "scripts" / "structure_builder.py"),
            "--spec-json", str(spec_in), "--out-csv", str(d9 / "google-ads-editor-LAUNCH.csv")
        ], text=True)
        (d9 / "launch_spec.json").write_text(lspec, encoding="utf-8")
        (d9 / "launch-roadmap.md").write_text("Week 1: test tracking before unpausing. Day 30: review search terms and cost per lead. Day 90: scale winning campaigns in +20% steps.", encoding="utf-8")
        subprocess.check_output([sys.executable, RB_PY, "launch", "--dir", str(d9)], text=True)
        (d9 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("launch/sample-business")

    # 8. System 10: Sample Real Profit & Holdout Board
    d10 = root / "reports" / "mer-cfo"
    if not (d10 / "cfo-board.html").exists():
        d10.mkdir(parents=True, exist_ok=True)
        if not (d10 / "mer_report.json").exists():
            (d10 / "mer_report.json").write_text(json.dumps({
                "currency": "$", "verdict": "HOLD_AND_FIX_ATTRIBUTION",
                "platform_claimed": {"combined_claimed_revenue": 209700.0},
                "bank_account_truth": {"actual_total_revenue": 160400.0, "overclaim_dollars": 49300.0, "blended_mer": 3.46, "acquisition_mer_amer": 1.74, "break_even_mer": 1.81},
                "halo_check": {"halo_detected": True, "meta_to_google_brand_r": 0.99}
            }, indent=2) + "\n", encoding="utf-8")
        (d10 / "holdout_plan.json").write_text(json.dumps({
            "verdict": "READY_FOR_GEO_HOLDOUT", "historical_correlation_r": 0.96,
            "test_regions": ["Texas", "Ohio"], "control_regions": ["Florida", "Georgia"],
            "plain_advice": "Matched 2 Test vs 2 Control regions (r=0.96). Hold out ads in Control regions for 14 days to measure true extra sales."
        }, indent=2) + "\n", encoding="utf-8")
        (d10 / "cfo-brief.md").write_text("Google and Meta claimed $209,700 vs $160,400 actual store revenue (+$49,300 double-counted). Meta spend strongly lifts Google Brand search (r=0.99), so run the matched 14-day regional test before changing budgets.", encoding="utf-8")
        subprocess.check_output([sys.executable, RB_PY, "cfo", "--dir", str(d10)], text=True)
        (d10 / ".demo-data").write_text("sample\n", encoding="utf-8")
        created.append("reports/mer-cfo")

    return {"ok": True, "role": role, "created": created}


def main():
    p = argparse.ArgumentParser(description="Seed realistic sample data for all PPC.io visual boards in 2 seconds")
    p.add_argument("--root", default=".")
    p.add_argument("--role", choices=["solo", "in_house", "agency"], default="solo")
    args = p.parse_args()
    print(json.dumps(seed_all(args.root, args.role), indent=2))


if __name__ == "__main__":
    main()
