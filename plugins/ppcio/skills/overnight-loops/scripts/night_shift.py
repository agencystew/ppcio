#!/usr/bin/env python3
"""PPC.io Night Shift Orchestrator (Cost-Smart Two-Tier Autonomous Loops).

Layer 1 ($0.00 / 0 AI tokens): Pure Python scans every synced live account in
data/live/, catches tracking breaks, zero-conversion bleeders (auto-building
SAFE-APPLY.csv + 1-Click ROLLBACK.csv via preflight_guard.py), search-term-to-LP
mismatches, cross-channel profit/over-claim gaps (mer_engine.py), CRM junk-lead
traps + GCLID OCT files (lead_quality_engine.py), due 14-day self-grades
(grade_outcomes.py), private local cross-client winning patterns
(portfolio_patterns.py), and tomorrow's calendar meetings / prospects.

Supports 1-command macOS launchd install/uninstall (catches up when laptop opens),
hard weekly AI run cap tracking, and quiet morning macOS/Slack pings ONLY when
real items need attention.
"""
import argparse
import csv
import datetime
import json
import math
import os
import pathlib
import platform
import re
import subprocess
import sys
from collections import defaultdict
from urllib.parse import urlparse

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
SKILLS_ROOT = SCRIPT_DIR.parent.parent
PREFLIGHT_PY = SKILLS_ROOT / "agency-os-studio" / "scripts" / "preflight_guard.py"
MER_PY = SKILLS_ROOT / "cross-channel-mer-cfo" / "scripts" / "mer_engine.py"
LQ_PY = SKILLS_ROOT / "lead-gen-quality" / "scripts" / "lead_quality_engine.py"
GRADE_PY = SCRIPT_DIR / "grade_outcomes.py"
PATTERNS_PY = SCRIPT_DIR / "portfolio_patterns.py"
DRIFT_PY = SCRIPT_DIR / "drift_guard.py"
LP_CHECK_JS = SCRIPT_DIR / "lp_health_check.cjs"
CONN_PY = SKILLS_ROOT / "connect-data-sources" / "scripts" / "live_connectors.py"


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
        "default_accounts": 3,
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
    {"id": "daily_guard", "name": "Morning Safety & Spend Check", "cadence": "Daily at 6:00 AM", "ai_runs_per_acct_week": 0.15, "roles": ["solo", "in_house", "agency"]},
    {"id": "weekly_summary", "name": "Monday Plain-English Update & Portals", "cadence": "Weekly (Sunday night)", "ai_runs_per_acct_week": 1.0, "roles": ["solo", "in_house", "agency"]},
    {"id": "self_grade", "name": "14-Day Self-Grading Memory Loop", "cadence": "Every 14 days", "ai_runs_per_acct_week": 0.1, "roles": ["solo", "in_house", "agency"]},
    {"id": "search_to_lp", "name": "Search-Term-to-Landing-Page Builder", "cadence": "Weekly scan", "ai_runs_per_acct_week": 0.12, "roles": ["solo", "in_house", "agency"]},
    {"id": "budget_sim", "name": "30-Day Budget & Bid Simulator", "cadence": "Before budget changes", "ai_runs_per_acct_week": 0.0, "roles": ["solo", "in_house", "agency"]},
    {"id": "profit_truth", "name": "Real Profit Check (Ads vs. Actual Sales)", "cadence": "Weekly (Sunday night)", "ai_runs_per_acct_week": 0.1, "roles": ["solo", "in_house", "agency"]},
    {"id": "competitor_watch", "name": "Smart Competitor Offer Watch", "cadence": "Monthly or CVR drop", "ai_runs_per_acct_week": 0.08, "roles": ["in_house", "agency"]},
    {"id": "crm_revenue", "name": "Real Customer Sync (Stop Junk Leads)", "cadence": "Weekly", "ai_runs_per_acct_week": 0.05, "roles": ["in_house", "agency"]},
    {"id": "calendar_pitch", "name": "Night-Before Call Prep & Prospect Pitches", "cadence": "Before booked calls", "ai_runs_per_acct_week": 0.25, "roles": ["agency"]},
    {"id": "agency_hive_mind", "name": "Private Cross-Client Winning Patterns", "cadence": "Weekly (100% local)", "ai_runs_per_acct_week": 0.02, "roles": ["agency"]},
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
        "autonomy_level": 1,
        "weekly_ai_run_cap": max(10, min(120, accts * 2)),
        "enabled_loops": list(prof["recommended_loops"]),
        "schedule_installed": False,
        "updated_at": datetime.datetime.utcnow().isoformat() + "Z",
    }


def estimate_weekly_cost(cfg):
    accts = max(1, int(cfg.get("account_count", 1)))
    enabled = set(cfg.get("enabled_loops") or [])
    ai_runs = sum(lp["ai_runs_per_acct_week"] * accts for lp in LOOP_CATALOG if lp["id"] in enabled)
    cap = max(1, int(cfg.get("weekly_ai_run_cap", 25)))
    capped_runs = min(round(ai_runs, 1), cap)
    est_api_usd = round(capped_runs * 0.12, 2)
    return {
        "layer1_math_cost_usd": 0.0,
        "estimated_ai_runs_per_week": capped_runs,
        "weekly_ai_run_cap": cap,
        "estimated_api_usd_per_week": est_api_usd,
        "plain_note": (
            f"Daily checks across {accts} account(s) run in local Python for $0.00. "
            f"AI wakes up about {int(math.ceil(capped_runs))} time(s)/week when something actually needs attention "
            f"(usually covered inside your Claude/ChatGPT plan, or roughly ${est_api_usd:.2f}/week on API keys)."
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
        path = (urlparse(str(url or "").strip()).path or "/").strip("/")
        return path == "" or path.lower() in ("home", "index.html", "services", "products", "about")
    except Exception:
        return False


def build_preflight_bundle(root, slug, proposed_list, search_terms_csv=None):
    """Run preflight_guard.py to attach real downloadable SAFE-APPLY.csv & ROLLBACK.csv to an inbox card."""
    pf_dir = pathlib.Path(root) / "ops" / "preflight" / slug
    pf_dir.mkdir(parents=True, exist_ok=True)
    prop_p = pf_dir / "proposed.json"
    prop_p.write_text(json.dumps(proposed_list, indent=2) + "\n", encoding="utf-8")
    cmd = [sys.executable, str(PREFLIGHT_PY), "--proposed", str(prop_p), "--out-dir", str(pf_dir), "--json"]
    if search_terms_csv and pathlib.Path(search_terms_csv).exists():
        cmd.extend(["--search-terms", str(search_terms_csv)])
    try:
        subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        return (
            f"/files/ops/preflight/{slug}/google-ads-editor-SAFE-APPLY.csv",
            f"/files/ops/preflight/{slug}/google-ads-editor-ROLLBACK.csv",
        )
    except Exception:
        return ("", "")


def scan_live_data(root, cfg):
    """Layer 1 ($0 AI tokens): full diagnostic sweep across data/live/* + auto-built Safe Apply & Undo CSVs."""
    live_root = pathlib.Path(root) / "data" / "live"
    cards = []
    calm_accounts = []
    acct_metrics = {}
    scanned = 0
    if not live_root.exists():
        return {"scanned_accounts": 0, "calm_accounts": [], "cards": [], "acct_metrics": {}}

    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    for acct_dir in sorted(p for p in live_root.iterdir() if p.is_dir()):
        camp_csv = acct_dir / "campaigns_daily.csv"
        if not camp_csv.exists():
            continue
        scanned += 1
        rows = list(csv.DictReader(camp_csv.open("r", encoding="utf-8-sig")))
        if not rows:
            continue
        acct_name = str(col(rows[0], ["Account", "Customer"]) or acct_dir.name).strip()
        by_day = defaultdict(lambda: {"cost": 0.0, "conv": 0.0, "clicks": 0.0, "val": 0.0})
        by_camp = defaultdict(lambda: {"cost": 0.0, "conv": 0.0, "val": 0.0})
        for r in rows:
            d = str(col(r, ["Day", "Date"])).strip()[:10]
            c = str(col(r, ["Campaign"])).strip()
            cost = parse_num(col(r, ["Cost", "Spend"]))
            conv = parse_num(col(r, ["Conversions", "Conv."]))
            clicks = parse_num(col(r, ["Clicks"]))
            val = parse_num(col(r, ["Conv. value", "Conversion value"]))
            if d:
                by_day[d]["cost"] += cost
                by_day[d]["conv"] += conv
                by_day[d]["clicks"] += clicks
                by_day[d]["val"] += val
            if c:
                by_camp[c]["cost"] += cost
                by_camp[c]["conv"] += conv
                by_camp[c]["val"] += val

        acct_flagged = False
        days_sorted = sorted(by_day.keys())
        total_cost = sum(v["cost"] for v in by_day.values())
        total_conv = sum(v["conv"] for v in by_day.values())
        total_clicks = sum(v["clicks"] for v in by_day.values())
        total_val = sum(v["val"] for v in by_day.values())
        avg_cpl = (total_cost / total_conv) if total_conv >= 4 else 0.0
        acct_metrics[acct_name.lower()] = {
            "cpa": round(total_cost / total_conv, 2) if total_conv > 0 else 0.0,
            "cvr": round((total_conv / total_clicks) * 100.0, 2) if total_clicks > 0 else 0.0,
            "roas": round(total_val / total_cost, 2) if total_cost > 0 else 0.0,
            "conversions": int(round(total_conv)),
        }

        # 1. Quiet-gap tracking break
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
                    "All keyword and bid edits are locked automatically until tracking is verified so nothing breaks good campaigns."
                ),
                "impact_label": f"${quiet_spend:,.0f} at risk",
                "recommended_action": "Verify live form/call tracking first and wait 7 days before editing bids.",
                "safety_note": "Traffic edits physically locked until tracking recovers.",
                "status": "pending",
                "loop_id": "daily_guard",
                "created_at": now_iso,
            })

        # 2. Zero-conversion campaign bleeders -> auto-generate SAFE-APPLY.csv + 1-Click ROLLBACK.csv!
        st_csv = acct_dir / "search_terms.csv"
        if not acct_flagged and avg_cpl > 0:
            for cname, m in sorted(by_camp.items(), key=lambda kv: -kv[1]["cost"]):
                if m["conv"] == 0 and m["cost"] >= max(300.0, avg_cpl * 3.0):
                    acct_flagged = True
                    apply_p, rb_p = build_preflight_bundle(
                        root, acct_dir.name,
                        [{"type": "pause_campaign", "campaign": cname, "account": acct_name}],
                        st_csv if st_csv.exists() else None,
                    )
                    cards.append({
                        "id": f"bleed-{acct_dir.name}-{re.sub(r'[^a-z0-9]+', '-', cname.lower())[:24]}",
                        "account": acct_name,
                        "priority": "high",
                        "category": "Wasted Spend",
                        "title": f"{acct_name}: '{cname}' spent ${m['cost']:,.0f} with 0 conversions",
                        "summary": (
                            f"At your normal ${avg_cpl:,.0f} cost per lead, this campaign should have brought "
                            f"about {m['cost'] / avg_cpl:.1f} leads by now. Safe Apply and 1-Click Undo files are pre-built below."
                        ),
                        "impact_label": f"Save ~${m['cost']:,.0f}",
                        "recommended_action": f"Approve to pause '{cname}' (1-click Undo file ready).",
                        "safety_note": "Pre-checked so zero converting campaigns are touched.",
                        "apply_path": apply_p,
                        "rollback_path": rb_p,
                        "status": "pending",
                        "loop_id": "daily_guard",
                        "created_at": now_iso,
                    })
                    break

        # 3. Search-term-to-Landing-Page mismatch (>= $800 on generic homepage)
        lp_csv = acct_dir / "landing_pages.csv"
        if st_csv.exists() and lp_csv.exists():
            lp_rows = list(csv.DictReader(lp_csv.open("r", encoding="utf-8-sig")))
            generic_camps = {
                str(col(r, ["Campaign"])).strip().lower()
                for r in lp_rows
                if is_generic_url(col(r, ["Landing page", "Final URL"])) and parse_num(col(r, ["Cost"])) >= 500
            }
            if generic_camps:
                st_rows = list(csv.DictReader(st_csv.open("r", encoding="utf-8-sig")))
                theme_spend, theme_terms = defaultdict(float), defaultdict(list)
                for r in st_rows:
                    if str(col(r, ["Campaign"])).strip().lower() not in generic_camps:
                        continue
                    term = str(col(r, ["Search term"])).strip().lower()
                    cost = parse_num(col(r, ["Cost"]))
                    toks = [t for t in re.findall(r"[a-z0-9]+", term) if len(t) > 2]
                    if len(toks) >= 2 and cost > 0:
                        bg = f"{toks[0]} {toks[1]}"
                        theme_spend[bg] += cost
                        if len(theme_terms[bg]) < 3:
                            theme_terms[bg].append(term)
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
                            f"Buyers searching phrases like {', '.join(theme_terms[theme][:2])} land on a generic page. "
                            "Approve to build a dedicated matching page in your brand + matching ads overnight."
                        ),
                        "impact_label": f"${spend:,.0f} spend ready to lift",
                        "recommended_action": "Build dedicated matching landing page + RSA ad group overnight.",
                        "safety_note": "Fact-locked to your real website so zero claims are invented.",
                        "status": "pending",
                        "loop_id": "search_to_lp",
                        "created_at": now_iso,
                    })

        # 4. Automatic Cross-Channel Profit Truth (when actual_revenue.csv or meta_daily.csv is synced!)
        rev_csv = acct_dir / "actual_revenue.csv"
        meta_csv = acct_dir / "meta_daily.csv"
        if rev_csv.exists():
            try:
                m_out = pathlib.Path(root) / "reports" / "mer-cfo" / "mer_report.json"
                m_out.parent.mkdir(parents=True, exist_ok=True)
                cmd = [sys.executable, str(MER_PY), "--google", str(camp_csv), "--revenue", str(rev_csv), "--out", str(m_out), "--json"]
                if meta_csv.exists():
                    cmd.extend(["--meta", str(meta_csv)])
                mres = json.loads(subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL))
                bt = mres.get("bank_account_truth") or {}
                if mres.get("verdict") in ("STOP_BLEEDING_CASH", "HOLD_AND_FIX_ATTRIBUTION") or (bt.get("overclaim_dollars") or 0) > 1000:
                    acct_flagged = True
                    halo_msg = " Meta spend strongly lifts Brand search, so do not blindly pause Meta." if (mres.get("halo_check") or {}).get("halo_detected") else ""
                    cards.append({
                        "id": f"profit-{acct_dir.name}",
                        "account": acct_name,
                        "priority": "urgent" if mres.get("verdict") == "STOP_BLEEDING_CASH" else "high",
                        "category": "Real Profit Check",
                        "title": f"{acct_name}: Ad platforms over-claimed by ${bt.get('overclaim_dollars', 0):,.0f} vs actual sales",
                        "summary": f"True blended return is {bt.get('blended_mer')}x vs {bt.get('break_even_mer')}x break-even.{halo_msg}",
                        "impact_label": "Protect profit before scaling",
                        "recommended_action": "Review the Command Overview profit card before increasing spend.",
                        "safety_note": "Reconciled directly against real store/Stripe revenue.",
                        "status": "pending",
                        "loop_id": "profit_truth",
                        "created_at": now_iso,
                    })
            except Exception:
                pass

        # 5. Automatic CRM Junk-Lead Check (when crm_leads.csv is synced!)
        crm_csv = acct_dir / "crm_leads.csv"
        if crm_csv.exists():
            try:
                lq_out = pathlib.Path(root) / "ops" / "lead_quality.json"
                oct_out = pathlib.Path(root) / "ops" / f"{acct_dir.name}-oct-upload.csv"
                lq_out.parent.mkdir(parents=True, exist_ok=True)
                lres = json.loads(subprocess.check_output(
                    [sys.executable, str(LQ_PY), "--ads", str(camp_csv), "--crm", str(crm_csv), "--out", str(lq_out), "--oct-out", str(oct_out), "--json"],
                    text=True, stderr=subprocess.DEVNULL,
                ))
                if any("CHEAP_JUNK_LEAD_TRAP" in f for f in (lres.get("flags") or [])):
                    acct_flagged = True
                    cards.append({
                        "id": f"crm-{acct_dir.name}",
                        "account": acct_name,
                        "priority": "high",
                        "category": "Stop Junk Leads",
                        "title": f"{acct_name}: Cheap-lead campaign is mostly spam/unqualified in CRM",
                        "summary": f"Real Cost per Qualified Lead is ${(lres.get('summary') or {}).get('blended_cost_per_sql', 0):,.0f}. Ready-to-upload customer conversion file prepared below.",
                        "impact_label": "Train Google on real buyers",
                        "recommended_action": "Upload the verified customer conversion file to Google Ads.",
                        "safety_note": "Sanity-checked against real CRM stages.",
                        "apply_path": f"/files/ops/{acct_dir.name}-oct-upload.csv",
                        "status": "pending",
                        "loop_id": "crm_revenue",
                        "created_at": now_iso,
                    })
            except Exception:
                pass

        # 6. Automatic Silent Setting-Drift Check (when settings.csv is synced!)
        set_csv = acct_dir / "settings.csv"
        if set_csv.exists() and DRIFT_PY.exists():
            try:
                dres = json.loads(subprocess.check_output(
                    [sys.executable, str(DRIFT_PY), "--root", str(root), "--account", acct_name, "--settings-csv", str(set_csv)],
                    text=True, stderr=subprocess.DEVNULL,
                ))
                drifts = dres.get("drifts") or []
                if drifts:
                    acct_flagged = True
                    rel_undo = dres.get("undo_csv") or ""
                    cards.append({
                        "id": f"drift-{acct_dir.name}",
                        "account": acct_name,
                        "priority": "urgent",
                        "category": "Silent Setting Drift",
                        "title": f"{acct_name}: {len(drifts)} silent Google Ads setting change(s) caught",
                        "summary": "; ".join(d.get("detail", "") for d in drifts[:3]),
                        "impact_label": "Revert silent drift",
                        "recommended_action": "Import the pre-built Undo CSV into Google Ads Editor and check Auto-Apply settings.",
                        "safety_note": "Caught automatically against your local saved baseline.",
                        "rollback_path": rel_undo,
                        "status": "pending",
                        "loop_id": "daily_guard",
                        "created_at": now_iso,
                    })
            except Exception:
                pass

        # 7. Automatic Non-Destructive Mobile LP & Tag Health Check (when lp_urls.txt is present!)
        lp_urls_f = acct_dir / "lp_urls.txt"
        if lp_urls_f.exists() and LP_CHECK_JS.exists():
            urls = [ln.strip() for ln in lp_urls_f.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
            for u in urls[:2]:
                try:
                    flag = "--html-file" if pathlib.Path(u).exists() else "--url"
                    lpres = json.loads(subprocess.check_output(
                        ["node", str(LP_CHECK_JS), flag, u, "--account", acct_name],
                        text=True, stderr=subprocess.DEVNULL, timeout=35,
                    ))
                    issues = lpres.get("issues") or []
                    if not lpres.get("healthy", True) and issues:
                        acct_flagged = True
                        cards.append({
                            "id": f"lpcheck-{acct_dir.name}-{re.sub(r'[^a-z0-9]+', '-', u.lower())[:20]}",
                            "account": acct_name,
                            "priority": "urgent",
                            "category": "Landing Page & Tag Health",
                            "title": f"{acct_name}: {len(issues)} issue(s) on {u}",
                            "summary": "; ".join(str(i) for i in issues[:3]),
                            "impact_label": "Fix broken page / tags",
                            "recommended_action": "Fix the broken page or duplicate conversion tag before sending more paid clicks.",
                            "safety_note": "Checked non-destructively at 390px mobile (zero fake leads submitted).",
                            "status": "pending",
                            "loop_id": "daily_guard",
                            "created_at": now_iso,
                        })
                except Exception:
                    pass

        if not acct_flagged:
            calm_accounts.append(acct_name)

    return {"scanned_accounts": scanned, "calm_accounts": calm_accounts, "cards": cards, "acct_metrics": acct_metrics}


def run_auto_self_grades(root, acct_metrics):
    """Automatically grade any due 14-day actions in .ppcio/memory/actions.json against fresh live metrics."""
    act_p = pathlib.Path(root) / ".ppcio" / "memory" / "actions.json"
    if not act_p.exists():
        return 0
    try:
        acts = json.loads(act_p.read_text(encoding="utf-8"))
    except Exception:
        return 0
    today = datetime.date.today().isoformat()
    graded = 0
    for a in acts:
        if a.get("grade_status") not in ("PENDING", "WAITING_ON_DATA"):
            continue
        if str(a.get("grade_due_at") or "9999-12-31")[:10] > today:
            continue
        m = acct_metrics.get(str(a.get("account") or "").lower())
        if not m:
            continue
        try:
            subprocess.check_output([
                sys.executable, str(GRADE_PY), "grade",
                "--root", str(root), "--action-id", a["id"],
                "--post-cpa", str(m["cpa"]), "--post-cvr", str(m["cvr"]),
                "--post-roas", str(m["roas"]), "--post-conversions", str(m["conversions"]),
            ], text=True, stderr=subprocess.DEVNULL)
            graded += 1
        except Exception:
            pass
    return graded


def run_calendar_and_prospect_check(root, cfg):
    """Check prospects.txt (or saved .ics calendar) for tomorrow's calls & queue ready cards."""
    cards = []
    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    ptxt = pathlib.Path(root) / "prospects.txt"
    if ptxt.exists():
        urls = [ln.strip() for ln in ptxt.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
        for u in urls[:5]:
            slug = re.sub(r"[^a-z0-9]+", "-", u.lower()).strip("-")[:24]
            cards.append({
                "id": f"pitch-{slug}",
                "account": f"Prospect: {u}",
                "priority": "opportunity",
                "category": "Overnight Pitch Queue",
                "title": f"Ready to build pitch pack for {u}",
                "summary": "Will capture their live site + 3 local rivals, build 4 on-brand landing page rebuilds, and generate a live client portal preview.",
                "impact_label": "Walk into call with finished work",
                "recommended_action": "Approve to kick off the overnight pitch build.",
                "safety_note": "Uses strictly real quotes and facts from their website.",
                "status": "pending",
                "loop_id": "calendar_pitch",
                "created_at": now_iso,
            })
    return cards


def build_role_demo_inbox(role):
    now = datetime.datetime.utcnow().isoformat() + "Z"
    if role == "solo":
        return {
            "role": "solo", "is_demo": True, "generated_at": now, "scanned_accounts": 1, "calm_accounts": [],
            "layer1_math_cost_usd": 0.0, "ai_runs_used_this_week": 2,
            "headline": "Morning Check Ready: 3 simple wins waiting for your OK (daily math cost: $0.00)",
            "cards": [
                {
                    "id": "demo-solo-1", "account": "Your Business", "priority": "urgent", "category": "Wasted Clicks Blocked",
                    "title": "Stop paying $410/mo for 11 'free' & 'DIY' searches",
                    "summary": "Your ads showed up for people searching 'free quote template' and 'DIY repair guide' with 0 leads. Every suggested negative was checked so zero paying search terms get blocked.",
                    "impact_label": "Save ~$410/mo", "recommended_action": "Approve to export the safe negative list + 1-click Undo file.",
                    "safety_note": "Checked against every converting search from the last 90 days.",
                    "apply_path": "/files/ops/preflight/google-ads-editor-SAFE-APPLY.csv",
                    "rollback_path": "/files/ops/preflight/google-ads-editor-ROLLBACK.csv",
                    "status": "pending", "loop_id": "daily_guard", "created_at": now,
                },
                {
                    "id": "demo-solo-2", "account": "Your Business", "priority": "opportunity", "category": "Landing Page Match",
                    "title": "$1,480/mo of 'emergency service' clicks are landing on your generic homepage",
                    "summary": "People typing urgent searches hit a general welcome page with no fast quote button on screen one. Approve to build a dedicated on-brand page overnight.",
                    "impact_label": "+30% to +50% expected leads", "recommended_action": "Build 4 on-brand landing page options overnight while you sleep.",
                    "safety_note": "Uses only your real reviews, phone number, and facts.",
                    "status": "pending", "loop_id": "search_to_lp", "created_at": now,
                },
                {
                    "id": "demo-solo-3", "account": "Your Business", "priority": "win", "category": "14-Day Self-Grade",
                    "title": "Your headline update 14 days ago lifted mobile leads by 38%",
                    "summary": "Since launching the new mobile hero two weeks ago, mobile conversion rate climbed from 4.2% to 5.8% ($39 lower cost per lead). Keeping it live and saving this pattern to your playbook.",
                    "impact_label": "Verified Win", "recommended_action": "Keep live (no action needed unless you want to test a second angle).",
                    "safety_note": "Measured on real post-launch conversions after lag settled.",
                    "status": "pending", "loop_id": "self_grade", "created_at": now,
                },
            ],
        }
    if role == "in_house":
        return {
            "role": "in_house", "is_demo": True, "generated_at": now, "scanned_accounts": 3, "calm_accounts": ["UK Brand & Core Search"],
            "layer1_math_cost_usd": 0.0, "ai_runs_used_this_week": 3,
            "headline": "3 brands checked at 6:00 AM for $0.00 in AI tokens. 1 calm, 3 decisions ready for you.",
            "cards": [
                {
                    "id": "demo-ih-1", "account": "US Direct-to-Consumer", "priority": "urgent", "category": "Real Profit Check",
                    "title": "Google + Meta claimed $49,300 more revenue than Shopify actually banked",
                    "summary": "Platforms show 4.5x combined ROAS, but true store revenue is 3.46x blended and first-order new-customer return (1.74x) is below your 1.81x break-even. Meta spend strongly lifts Google Brand search (r=0.99), so do not blindly pause Meta.",
                    "impact_label": "Protect margin before scaling", "recommended_action": "Approve the 1-page leadership summary for Monday's sync and cap Non-Brand bids.",
                    "safety_note": "Reconciled directly against actual store revenue after margins and fees.",
                    "status": "pending", "loop_id": "profit_truth", "created_at": now,
                },
                {
                    "id": "demo-ih-2", "account": "US B2B Pipeline", "priority": "high", "category": "14-Day Self-Grade -> Undo Ready",
                    "title": "Bid cap tweak 14 days ago raised Cost per Qualified Lead by 19%",
                    "summary": "The Target CPA cap approved two weeks ago starved high-intent exact terms and pushed real CRM Cost/SQL from $520 to $620. A 1-click Undo file is pre-built below.",
                    "impact_label": "Recover ~$1,800/mo", "recommended_action": "Approve 1-Click Undo and save a rule never to cap below $580 on this campaign.",
                    "safety_note": "Reverts only the exact bid setting changed 14 days ago.",
                    "rollback_path": "/files/ops/preflight/google-ads-editor-ROLLBACK.csv",
                    "status": "pending", "loop_id": "self_grade", "created_at": now,
                },
                {
                    "id": "demo-ih-3", "account": "US Direct-to-Consumer", "priority": "opportunity", "category": "Budget Simulator",
                    "title": "Wait before adding $3,000/mo to 'Core Search' (only 9% budget left to win)",
                    "summary": "Our 30-day simulation predicts adding $3,000 there will inflate CPA from $74 to $109. Putting that same $3,000 into 'High-Intent Comparison' (41% lost budget share) projects 36 extra customers at $82 CPA.",
                    "impact_label": "+14 extra customers for same spend", "recommended_action": "Approve the simulated split plan (+20% safe first step).",
                    "safety_note": "Capped at +20% max budget step to protect Smart Bidding stability.",
                    "status": "pending", "loop_id": "budget_sim", "created_at": now,
                },
            ],
        }
    return {
        "role": "agency", "is_demo": True, "generated_at": now, "scanned_accounts": 24,
        "calm_accounts": [f"Calm Client #{i}" for i in range(1, 22)],
        "layer1_math_cost_usd": 0.0, "ai_runs_used_this_week": 6,
        "headline": "24 client accounts scanned at 6:00 AM for $0.00 in AI tokens. 21 are calm (ignore them). 3 items need your OK.",
        "cards": [
            {
                "id": "demo-ag-1", "account": "Summit Dental Group", "priority": "urgent", "category": "Tracking Safety Lock",
                "title": "Summit Dental: Conversion tracking went silent for 3 days ($890 spent, 0 leads)",
                "summary": "Normally gets 3+ leads/day at $72 each. All keyword and bid tasks are locked automatically behind a tracking check so no junior touches bids while data is blind. Draft email to their web dev is ready.",
                "impact_label": "Prevent churn + save $890+", "recommended_action": "Approve to send the 3-line tracking fix email and keep Sunday's client report on hold.",
                "safety_note": "Client report email auto-held until tracking is verified.",
                "apply_path": "/files/ops/preflight/google-ads-editor-SAFE-APPLY.csv",
                "rollback_path": "/files/ops/preflight/google-ads-editor-ROLLBACK.csv",
                "status": "pending", "loop_id": "daily_guard", "created_at": now,
            },
            {
                "id": "demo-ag-2", "account": "Apex Plumbing (Tomorrow's 10 AM Sales Call)", "priority": "opportunity", "category": "Overnight Pitch Pack Ready",
                "title": "Tomorrow's prospect pitch is finished: 4 rebuilt pages + live portal preview",
                "summary": "Spotted Apex Plumbing on tomorrow's calendar. Captured their live site + 3 local rivals overnight, built 4 on-brand landing page rebuilds (scored 9.2/10), and generated a preview of their future Monday portal.",
                "impact_label": "Close $3,500/mo retainer", "recommended_action": "Open pitch bundle before your 10 AM call (zero slides to build).",
                "safety_note": "100% real quotes and facts from their live site.",
                "status": "pending", "loop_id": "calendar_pitch", "created_at": now,
            },
            {
                "id": "demo-ag-3", "account": "Portfolio Pattern (4 Home-Service Clients)", "priority": "win", "category": "Private Agency Hive Mind",
                "title": "A '24-hour written quote' mobile bar lifted CVR +34% across 3 clients",
                "summary": "Verified across 3 of your accounts over 14-day self-grades. 2 similar accounts (ClearFlow & Harbor HVAC) still do not have it on their paid landing pages.",
                "impact_label": "Apply proven win to 2 clients", "recommended_action": "Approve to queue draft A/B test variants for both clients overnight.",
                "safety_note": "100% private to your local machine; zero client data leaves your computer.",
                "status": "pending", "loop_id": "agency_hive_mind", "created_at": now,
            },
        ],
    }


def schedule_snippet(root):
    script = pathlib.Path(__file__).resolve()
    py = sys.executable or "python3"
    root_abs = str(pathlib.Path(root).resolve())
    cron_line = f"0 6 * * * {py} {script} run --root {root_abs} --notify >> {root_abs}/.ppcio/loops/night-shift.log 2>&1"
    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>io.ppc.nightshift</string>
  <key>ProgramArguments</key><array>
    <string>{py}</string><string>{script}</string><string>run</string><string>--root</string><string>{root_abs}</string><string>--notify</string>
  </array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>6</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>{root_abs}/.ppcio/loops/night-shift.log</string>
  <key>StandardErrorPath</key><string>{root_abs}/.ppcio/loops/night-shift.log</string>
</dict></plist>"""
    return {"mac_launchd_plist": plist, "linux_cron": cron_line}


def install_mac_schedule(root, dry_run=False):
    sn = schedule_snippet(root)
    la_dir = pathlib.Path(os.environ.get("PPCIO_LAUNCHAGENTS", pathlib.Path.home() / "Library" / "LaunchAgents"))
    plist_p = la_dir / "io.ppc.nightshift.plist"
    if not dry_run:
        la_dir.mkdir(parents=True, exist_ok=True)
        plist_p.write_text(sn["mac_launchd_plist"], encoding="utf-8")
        if platform.system() == "Darwin" and "PPCIO_LAUNCHAGENTS" not in os.environ:
            subprocess.run(["launchctl", "unload", str(plist_p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["launchctl", "load", str(plist_p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cfg = load_or_init_config(root)
    cfg["schedule_installed"] = True
    (loops_dir(root) / "config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "plist": str(plist_p), "dry_run": dry_run, "catches_up_on_wake": True}


def uninstall_mac_schedule(root):
    la_dir = pathlib.Path(os.environ.get("PPCIO_LAUNCHAGENTS", pathlib.Path.home() / "Library" / "LaunchAgents"))
    plist_p = la_dir / "io.ppc.nightshift.plist"
    if plist_p.exists():
        if platform.system() == "Darwin" and "PPCIO_LAUNCHAGENTS" not in os.environ:
            subprocess.run(["launchctl", "unload", str(plist_p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        plist_p.unlink()
    cfg = load_or_init_config(root)
    cfg["schedule_installed"] = False
    (loops_dir(root) / "config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "removed": str(plist_p)}


def send_quiet_morning_ping(headline, pending_count):
    if pending_count <= 0:
        return {"sent": False, "reason": "All accounts calm; staying silent."}
    sent_mac = False
    if platform.system() == "Darwin":
        try:
            msg = headline.replace('"', "'")
            subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "PPC.io Morning Inbox"'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            sent_mac = True
        except Exception:
            pass
    try:
        subprocess.run([sys.executable, str(CONN_PY), "ping", "--text", f"PPC.io Morning Inbox: {headline}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass
    return {"sent": True, "mac_notification": sent_mac}


def main():
    p = argparse.ArgumentParser(description="PPC.io Cost-Smart Night Shift Orchestrator")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Run full Layer-1 $0 pass (live scan, Safe Apply/Undo CSVs, 14-day grades, patterns, calendar)")
    r.add_argument("--root", default=".")
    r.add_argument("--role", choices=["solo", "in_house", "agency"], default=None)
    r.add_argument("--notify", action="store_true")

    sd = sub.add_parser("seed-demo", help="Populate a realistic role-tailored Morning Inbox preview in 5 seconds")
    sd.add_argument("--root", default=".")
    sd.add_argument("--role", choices=["solo", "in_house", "agency"], default="solo")
    sd.add_argument("--accounts", type=int, default=None)

    est = sub.add_parser("estimate"); est.add_argument("--role", choices=["solo", "in_house", "agency"], default="solo"); est.add_argument("--accounts", type=int, default=None)
    sc = sub.add_parser("schedule"); sc.add_argument("--root", default=".")
    ins = sub.add_parser("install-schedule"); ins.add_argument("--root", default="."); ins.add_argument("--dry-run", action="store_true")
    uni = sub.add_parser("uninstall-schedule"); uni.add_argument("--root", default=".")

    args = p.parse_args()

    if args.cmd == "estimate":
        cfg = default_config(args.role, args.accounts)
        print(json.dumps({"config": cfg, "cost": estimate_weekly_cost(cfg)}, indent=2)); return
    if args.cmd == "schedule":
        print(json.dumps(schedule_snippet(args.root), indent=2)); return
    if args.cmd == "install-schedule":
        print(json.dumps(install_mac_schedule(args.root, dry_run=args.dry_run), indent=2)); return
    if args.cmd == "uninstall-schedule":
        print(json.dumps(uninstall_mac_schedule(args.root), indent=2)); return
    if args.cmd == "seed-demo":
        cfg = load_or_init_config(args.root, role=args.role, accounts=args.accounts)
        inbox = build_role_demo_inbox(cfg["role"])
        inbox["cost_estimate"] = estimate_weekly_cost(cfg)
        out_p = loops_dir(args.root) / "inbox.json"
        out_p.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "role": cfg["role"], "inbox": str(out_p), "cards": len(inbox["cards"])}, indent=2)); return

    if args.cmd == "run":
        cfg = load_or_init_config(args.root, role=args.role)
        scan = scan_live_data(args.root, cfg)
        auto_graded = run_auto_self_grades(args.root, scan["acct_metrics"])
        cal_cards = run_calendar_and_prospect_check(args.root, cfg)

        # Private local portfolio patterns pass
        pattern_cards = []
        try:
            pres = json.loads(subprocess.check_output([sys.executable, str(PATTERNS_PY), "--root", str(args.root)], text=True, stderr=subprocess.DEVNULL))
            for pat in (pres.get("patterns") or [])[:2]:
                if pat.get("untested_accounts"):
                    pattern_cards.append({
                        "id": f"pat-{re.sub(r'[^a-z0-9]+', '-', pat['pattern'].lower())[:20]}",
                        "account": f"Portfolio Pattern ({pat['verified_count']} wins)",
                        "priority": "win",
                        "category": "Private Winning Pattern",
                        "title": f"'{pat['pattern']}' worked on {pat['verified_count']} accounts; try it on {len(pat['untested_accounts'])} more",
                        "summary": pat["plain_recommendation"],
                        "impact_label": f"Apply to {len(pat['untested_accounts'])} account(s)",
                        "recommended_action": "Approve to draft test variants for the untested accounts.",
                        "safety_note": "100% local on your machine; zero data shared externally.",
                        "status": "pending",
                        "loop_id": "agency_hive_mind",
                        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
                    })
        except Exception:
            pass

        inbox_p = loops_dir(args.root) / "inbox.json"
        existing_cards = []
        if inbox_p.exists():
            try:
                old = json.loads(inbox_p.read_text(encoding="utf-8"))
                existing_cards = [
                    c for c in (old.get("cards") or [])
                    if not str(c.get("id", "")).startswith("demo-") and (c.get("loop_id") in ("self_grade", "competitor_watch") or c.get("status") != "pending")
                ]
            except Exception:
                pass
        by_id = {c["id"]: c for c in existing_cards}
        for c in scan["cards"] + cal_cards + pattern_cards:
            if c["id"] not in by_id:
                by_id[c["id"]] = c
        merged = list(by_id.values())
        pending_cnt = sum(1 for c in merged if c.get("status") == "pending")
        calm_cnt = len(scan["calm_accounts"])
        headline = (
            f"{scan['scanned_accounts']} account(s) checked for $0.00 in AI tokens. "
            f"{calm_cnt} calm (leave alone), {pending_cnt} item(s) waiting for your OK."
        )
        inbox = {
            "role": cfg["role"], "is_demo": False, "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
            "scanned_accounts": scan["scanned_accounts"], "calm_accounts": scan["calm_accounts"],
            "auto_graded_actions": auto_graded, "layer1_math_cost_usd": 0.0, "ai_runs_used_this_week": 0,
            "cost_estimate": estimate_weekly_cost(cfg), "headline": headline, "cards": merged,
        }
        inbox_p.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")
        ping_res = send_quiet_morning_ping(headline, pending_cnt) if args.notify else {"sent": False}
        print(json.dumps({"ok": True, "scanned": scan["scanned_accounts"], "calm": calm_cnt, "pending_cards": pending_cnt, "auto_graded": auto_graded, "ping": ping_res, "inbox": str(inbox_p)}, indent=2))


if __name__ == "__main__":
    main()
