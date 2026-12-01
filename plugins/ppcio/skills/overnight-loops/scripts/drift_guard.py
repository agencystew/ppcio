#!/usr/bin/env python3
"""PPC.io Silent Google Setting-Drift & Auto-Apply Watchdog ($0 Local Math).

Compares current Google Ads campaign settings against the last approved snapshot
in .ppcio/drift/<slug>.json to catch silent platform drift within 24 hours:
  - Search Partners quietly turned ON
  - Display Network expansion quietly turned ON on Search campaigns
  - Location targeting drifted from Presence -> Presence or Interest
  - Auto-applied Broad Match or unauthorized daily budget jump (>25%)

Emits a ready-to-upload Google Ads Editor Drift-Undo CSV and queues an urgent
Morning Inbox card ONLY when real drift is detected.
"""
import argparse
import csv
import datetime
import json
import pathlib
import re


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")[:40] or "account"


def norm_bool(v):
    return str(v or "").strip().lower() in ("true", "yes", "on", "enabled", "included", "1")


def load_settings_csv(path):
    out = {}
    with open(path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            c = str(r.get("Campaign") or r.get("Campaign name") or "").strip()
            if not c:
                continue
            def num(v):
                s = re.sub(r"[^0-9.\-]", "", str(v or ""))
                return float(s) if s and s not in ("-", ".") else 0.0
            out[c] = {
                "campaign": c,
                "status": str(r.get("Status") or "Enabled").strip(),
                "channel": str(r.get("Channel") or r.get("Campaign type") or "Search").strip(),
                "budget": num(r.get("Budget") or r.get("Daily budget")),
                "search_partners": norm_bool(r.get("Search partners") or r.get("Include search partners")),
                "display_network": norm_bool(r.get("Display network") or r.get("Include display network")),
                "location_mode": str(r.get("Location targeting") or r.get("Location option") or "Presence").strip(),
                "broad_match_setting": norm_bool(r.get("Broad match keywords") or r.get("Campaign-level broad match")),
                "auto_apply": norm_bool(r.get("Auto-apply recommendations") or r.get("AAR")),
            }
    return out


def detect_drift(prev, curr):
    drifts = []
    undo_rows = []
    for cname, cur in curr.items():
        old = prev.get(cname)
        if not old:
            continue
        is_search = "search" in cur["channel"].lower()
        if is_search and not old["search_partners"] and cur["search_partners"]:
            drifts.append({"campaign": cname, "code": "SEARCH_PARTNERS_TURNED_ON", "detail": f"'{cname}' quietly turned Search Partners ON.", "undo": {"Search partners": "Disabled"}})
            undo_rows.append([cname, "Disabled", "", "", ""])
        if is_search and not old["display_network"] and cur["display_network"]:
            drifts.append({"campaign": cname, "code": "DISPLAY_EXPANSION_TURNED_ON", "detail": f"'{cname}' quietly turned Display Network expansion ON.", "undo": {"Display network": "Disabled"}})
            undo_rows.append([cname, "", "Disabled", "", ""])
        if "presence" in old["location_mode"].lower() and "interest" not in old["location_mode"].lower() and "interest" in cur["location_mode"].lower():
            drifts.append({"campaign": cname, "code": "GEO_DRIFT_TO_INTEREST", "detail": f"'{cname}' location targeting drifted to '{cur['location_mode']}'.", "undo": {"Location option": "Presence"}})
            undo_rows.append([cname, "", "", "Presence", ""])
        if not old["broad_match_setting"] and cur["broad_match_setting"]:
            drifts.append({"campaign": cname, "code": "AUTO_BROAD_MATCH_ON", "detail": f"'{cname}' switched campaign-level Broad Match ON.", "undo": {"Broad match keywords": "Off"}})
            undo_rows.append([cname, "", "", "", "Off"])
        if old["budget"] > 0 and cur["budget"] > old["budget"] * 1.25:
            pct = round(((cur["budget"] / old["budget"]) - 1.0) * 100.0, 1)
            drifts.append({"campaign": cname, "code": "UNAUTHORIZED_BUDGET_SPIKE", "detail": f"'{cname}' daily budget jumped +{pct}% (${old['budget']:.0f} -> ${cur['budget']:.0f}).", "undo": {"Budget": old["budget"]}})
            undo_rows.append([cname, "", "", "", f"{old['budget']:.2f}"])
    return drifts, undo_rows


def main():
    p = argparse.ArgumentParser(description="PPC.io Silent Google Setting-Drift Watchdog")
    p.add_argument("--root", default=".")
    p.add_argument("--account", required=True)
    p.add_argument("--settings-csv", required=True)
    p.add_argument("--queue-inbox", action="store_true")
    args = p.parse_args()

    root = pathlib.Path(args.root)
    slug = slugify(args.account)
    ddir = root / ".ppcio" / "drift"
    ddir.mkdir(parents=True, exist_ok=True)
    snap_p = ddir / f"{slug}.json"
    curr = load_settings_csv(args.settings_csv)
    prev = json.loads(snap_p.read_text(encoding="utf-8")) if snap_p.exists() else None

    if prev is None:
        snap_p.write_text(json.dumps(curr, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "baseline_saved": True, "campaigns": len(curr), "drifts": []}, indent=2))
        return

    drifts, undo_rows = detect_drift(prev, curr)
    undo_csv_rel = ""
    if drifts:
        exp_dir = root / "ops" / "drift"
        exp_dir.mkdir(parents=True, exist_ok=True)
        undo_p = exp_dir / f"{slug}-drift-undo.csv"
        with undo_p.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Campaign", "Search partners", "Display network", "Location option", "Budget / Broad revert"])
            w.writerows(undo_rows)
        undo_csv_rel = f"/files/ops/drift/{slug}-drift-undo.csv"
        if args.queue_inbox:
            lp_dir = root / ".ppcio" / "loops"
            lp_dir.mkdir(parents=True, exist_ok=True)
            ip = lp_dir / "inbox.json"
            inbox = json.loads(ip.read_text(encoding="utf-8")) if ip.exists() else {"role": "solo", "is_demo": False, "headline": "Setting Drift Alert", "cards": []}
            cid = f"drift-{slug}"
            card = {
                "id": cid, "account": args.account, "priority": "urgent",
                "category": "Silent Google Setting Drift",
                "title": f"{args.account}: {len(drifts)} sneaky setting change(s) caught",
                "summary": " | ".join(d["detail"] for d in drifts[:3]),
                "impact_label": "Revert drift in 1 click",
                "recommended_action": "Upload the Drift Undo CSV in Google Ads Editor to restore your locked settings.",
                "safety_note": "Caught automatically by $0 daily diff.",
                "rollback_path": undo_csv_rel,
                "status": "pending", "loop_id": "daily_guard",
                "created_at": datetime.datetime.utcnow().isoformat() + "Z",
            }
            inbox["cards"] = [card] + [c for c in (inbox.get("cards") or []) if c.get("id") != cid]
            ip.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"ok": True, "baseline_saved": False, "drifts": drifts, "undo_csv": undo_csv_rel}, indent=2))


if __name__ == "__main__":
    main()
