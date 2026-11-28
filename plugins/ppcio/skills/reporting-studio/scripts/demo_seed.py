#!/usr/bin/env python3
"""90-Second Instant Demo Seeder for PPC.io Reporting Studio & Agency OS Studio.

Generates realistic, messy Google Ads CSVs (with Brand typos, overspend pacing, quiet-gap
tracking breaks, post-click LP leaks, and winning campaigns to protect) so any first-time buyer
can drop ONLY their own agency or company website URL and immediately see a live 4-version
Reporting Portal or Agency Ops OS built natively inside their real brand — before exporting
a single client CSV. Marks the folder with `.demo-data` so sample data is never confused with
live client figures.

Usage:
    python3 demo_seed.py --mode reporting --out-dir reports/demo-clearflow
    python3 demo_seed.py --mode ops --out-dir ops
"""
import argparse
from datetime import date, timedelta
from pathlib import Path


def seed_reporting(out_dir: Path):
    data_dir = out_dir / "sample-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    end_d = date.today() - timedelta(days=1)
    start_d = end_d - timedelta(days=89)

    rows = ["Day,Campaign,Cost,Clicks,Impressions,Conversions,Conv. value"]
    cur = start_d
    idx = 0
    while cur <= end_d:
        ds = cur.isoformat()
        recent = idx >= 76
        rows.append(f"{ds},Search - Brand Exact,38,24,140,4.2,0")
        rows.append(f"{ds},Search - Emergency Plumbing Exact,155,34,420,3.2,0")
        rows.append(f"{ds},Search - Broad Drain & Heating,{115 if recent else 85},{29 if recent else 22},610,{0.5 if recent else 1.3},0")
        rows.append(f"{ds},Search - Commercial Boilers,36,7,180,0,0")
        cur += timedelta(days=1)
        idx += 1
    (data_dir / "demo-daily-90d.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    (data_dir / "demo-search-terms.csv").write_text(
        "Search terms report\nSearch term,Campaign,Cost,Clicks,Impressions,Conversions\n"
        "clearflw plumbing phone,Search - Brand Exact,42,16,90,6\n"
        "clearflow emergency plumber,Search - Brand Exact,38,14,80,5\n"
        "24 hour burst pipe plumber near me,Search - Emergency Plumbing Exact,188,28,210,7\n"
        "emergency water heater replacement,Search - Emergency Plumbing Exact,164,22,190,5\n"
        "free diy drain snake tutorial,Search - Broad Drain & Heating,148,46,640,0\n"
        "plumbing apprentice jobs salary,Search - Broad Drain & Heating,112,34,510,0\n"
        "commercial boiler manual pdf,Search - Commercial Boilers,134,26,390,0\n",
        encoding="utf-8",
    )
    (data_dir / "demo-changes.csv").write_text(
        "Date & time,Campaign,Change\n"
        f"{(end_d - timedelta(days=3)).isoformat()},Search - Broad Drain & Heating,Added 18 negative keywords blocking DIY and job searches\n"
        f"{(end_d - timedelta(days=5)).isoformat()},Search - Emergency Plumbing Exact,Raised daily budget 15% on winning emergency exact terms\n"
        f"{(end_d - timedelta(days=6)).isoformat()},Search - Emergency Plumbing Exact,Updated ad headlines to highlight 60-minute local dispatch\n",
        encoding="utf-8",
    )
    (out_dir / ".demo-data").write_text("Sample dataset for ClearFlow Plumbing (monthly budget $8,500, brand terms: clearflow,clearflw).\n", encoding="utf-8")
    print(f"DEMO REPORTING CSVs READY: {data_dir.resolve()}")
    print("Suggested build_facts.py flags: --client \"ClearFlow Plumbing (Demo)\" --type lead_gen --brand \"clearflow,clearflw\" --budget 8500 --currency \"$\" --conversion-label enquiries")


def seed_ops(out_dir: Path):
    data_dir = out_dir / "sample-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    end_d = date.today() - timedelta(days=1)
    start_d = end_d - timedelta(days=29)

    rows = ["Account,Day,Campaign,Bid strategy type,Cost,Clicks,Impressions,Conversions,Search lost IS (budget),Search lost IS (rank)"]
    for i in range(30):
        ds = (start_d + timedelta(days=i)).isoformat()
        broken_tail = i >= 26  # 4 consecutive 0-conversion days -> quiet-gap tracking break!
        rows.append(f"Redwood Roofing,{ds},Search - Roof Replacement,Target CPA,220,26,310,{0 if broken_tail else 4},0%,12%")
        rows.append(f"Redwood Roofing,{ds},Search - Broad Roof Ideas,Maximize conversions,110,18,440,0,0%,25%")
        rows.append(f"Oakridge HVAC,{ds},Search - AC Repair,Target CPA,190,32,420,0.35,0%,18%")
        rows.append(f"Beacon Legal,{ds},Search - Injury Broad,Maximize conversions,140,22,490,0,0%,20%")
        rows.append(f"Beacon Legal,{ds},Search - Car Accident Exact,Target CPA,180,20,260,3.4,18%,10%")
        rows.append(f"Harbor Dental,{ds},Search - Implants Exact,Target CPA,160,18,220,3.4,15%,8%")
    (data_dir / "demo-mcc-30d.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (out_dir / ".demo-data").write_text("Sample 4-account MCC dataset (Redwood Roofing BROKEN tracking, Oakridge HVAC LP leak, Beacon Legal waste, Harbor Dental winner).\n", encoding="utf-8")
    print(f"DEMO OPS MCC CSV READY: {(data_dir / 'demo-mcc-30d.csv').resolve()}")
    print("Suggested ops_engine.py flags: --target-cpa 65 --currency \"$\" --export-dir ops/editor-exports --out ops/ops_state.json")


def main():
    ap = argparse.ArgumentParser(description="Seed realistic sample CSVs for 90-second real-brand Studio demos")
    ap.add_argument("--mode", choices=["reporting", "ops"], required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    if args.mode == "reporting":
        seed_reporting(out_dir)
    else:
        seed_ops(out_dir)


if __name__ == "__main__":
    main()
