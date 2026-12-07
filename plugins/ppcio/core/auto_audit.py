#!/usr/bin/env python3
"""1-Command Folder-Drop 360-Degree Forensic Audit Runner (Zero Dependencies).

Drop any mix of real Google Ads UI CSV exports (campaigns, search terms,
ad schedule, geographic, placements, ad performance, campaign settings, GSC)
into one folder and run ONE command:

  python3 plugins/ppcio/core/auto_audit.py --in-dir ./exports --out-dir ./audit-run --client "Apex Plumbing"

What it runs deterministically on your computer:
1. Auto-detects every real Google Ads UI export (skipping 2 title rows & Total rows).
2. Runs tracking health first (engages Tracking Safety Lock if tracking broke).
3. Runs every matching forensic engine (schedule, geo, clashes, placements, SEO overlap,
   creative fatigue, setting drift) and collects all Safe Apply & 1-Click Rollback CSVs.
4. Compiles every generated Editor CSV through editor_csv_lint.py (with converter protection).
5. Renders a self-contained executive HTML board (audit-360-board.html) + audit_360_summary.json.
"""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import pro_ui
import argparse
import csv
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys

CORE_DIR = pathlib.Path(__file__).resolve().parent
SKILLS_DIR = CORE_DIR.parent / "skills"
LINT_PY = CORE_DIR / "editor_csv_lint.py"


def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def _num(v):
    try:
        return float(str(v or "0").replace(",", "").replace("%", "").replace("£", "").replace("$", "").replace("€", "").strip() or 0)
    except ValueError:
        return 0.0


def _read_rows(csv_path):
    """Rows as dicts with lower-case keys, skipping Google Ads UI title lines above the header."""
    lines = pathlib.Path(csv_path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    for i, ln in enumerate(lines[:12]):
        if ln.count(",") >= 2:
            return [{(k or "").strip().lower(): v for k, v in row.items()} for row in csv.DictReader(lines[i:])]
    return []


FORM_CATS = {"SUBMIT_LEAD_FORM", "REQUEST_QUOTE", "SIGNUP", "BOOK_APPOINTMENT", "IMPORTED_LEAD", "QUALIFIED_LEAD", "CONVERTED_LEAD"}
LEAD_CATS = {"SUBMIT_LEAD_FORM", "CONTACT", "PHONE_CALL_LEAD", "IMPORTED_LEAD", "QUALIFIED_LEAD", "CONVERTED_LEAD",
             "BOOK_APPOINTMENT", "REQUEST_QUOTE", "SIGNUP", "GET_DIRECTIONS"}
SOFT_CATS = {"PAGE_VIEW", "ENGAGEMENT", "OUTBOUND_CLICK", "STORE_VISIT"}
SOFT_NAME = re.compile(r"page ?view|scroll|button|click|engag|session|time on|visit|video|download", re.I)
CALL_TYPES = re.compile(r"CALL", re.I)


def check_conversion_setup(rows):
    """Judge the conversion setup from its real settings. Returns findings in plain words.
    inflating=True means the results count things that are not leads or sales, so every
    cost-per-result number is too good and bid changes should wait."""
    norm = lambda v: str(v or "").strip()
    acts = []
    for r in rows:
        name = norm(r.get("conversion action"))
        if not name:
            continue
        cat = norm(r.get("category") or r.get("conversion category")).upper().replace(" ", "_")
        prim = norm(r.get("primary") or r.get("action optimization") or r.get("optimization")).lower()
        counted = norm(r.get("counted") or r.get("include in conversions")).lower()
        acts.append({
            "name": name, "type": norm(r.get("type") or r.get("source")).upper(), "cat": cat,
            # What feeds the Conversions column (and bidding). Falls back to Primary when the
            # export has no Counted column.
            "primary": (counted in ("yes", "true")) if counted else prim in ("yes", "true", "primary"),
            "counting": norm(r.get("counting") or r.get("count")).upper().replace(" ", "_"),
            "call_s": _num(r.get("call length (s)") or r.get("call length")),
            "conv": _num(r.get("conversions")),
        })
    primary = [a for a in acts if a["primary"]]
    findings, inflating = [], False
    if acts and not primary:
        findings.append({"area": "No conversion counts as a result", "items": "All actions are secondary", "count": 1,
                         "note": "Google is bidding with no goal. Make the real lead or sale action primary."})
    soft = [a for a in primary if a["cat"] in SOFT_CATS or (a["cat"] not in LEAD_CATS and SOFT_NAME.search(a["name"]))]
    if soft:
        inflating = True
        findings.append({"area": "Results include things that are not leads", "items": "; ".join(a["name"] for a in soft), "count": len(soft),
                         "note": "These count as results but are page views or clicks. Take them out of the Conversions column (make them secondary), then wait 7 days before changing bids."})
    short = [a for a in primary if CALL_TYPES.search(a["type"] + " " + a["cat"]) and 0 < a["call_s"] < 30]
    if short:
        inflating = True
        findings.append({"area": "Short calls count as results", "items": "; ".join(f"{a['name']} ({a['call_s']:.0f}s)" for a in short), "count": len(short),
                         "note": "Calls this short are mostly wrong numbers. Set the call length to 30 seconds or more."})
    many = [a for a in primary if a["cat"] in FORM_CATS and "MANY" in a["counting"]]
    if many:
        findings.append({"area": "Repeat form fills counted twice", "items": "; ".join(a["name"] for a in many), "count": len(many),
                         "note": "One person filling the form twice counts as two results. Set counting to One."})
    recorded = sum(a["conv"] for a in acts)
    dead = [a for a in primary if a["conv"] == 0] if recorded > 0 else []
    dead = [a for a in dead if not any(a is m for m in many)]
    if dead and len(dead) < len(primary):
        findings.append({"area": "Primary actions with no results", "items": "; ".join(a["name"] for a in dead), "count": len(dead),
                         "note": "Nothing recorded in this period while other actions did. The tag may be broken, or the action is no longer used."})
    return {"actions": len(acts), "primary": len(primary), "inflating": inflating, "findings": findings}


def detect_csv_kind(csv_path):
    """Inspect real header row (skipping up to 10 Google Ads UI title lines)."""
    lines = pathlib.Path(csv_path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    for ln in lines[:12]:
        if "," not in ln:
            continue
        try:
            cols = [c.strip().lower() for c in next(csv.reader([ln]))]
        except Exception:
            continue
        cset = set(cols)
        if len(cset) < 2:
            continue
        if ("day of week" in cset or "day of the week" in cset) and ("hour of day" in cset or "hour of the day" in cset or "hour" in cset):
            return "ad_schedule"
        if "ad schedule" in cset and not ({"cost", "spend", "clicks"} & cset) and not ({"networks", "targeting method"} & cset):
            return "current_schedule"
        if "placement url" in cset or ("placement" in cset and ("cost" in cset or "clicks" in cset)):
            return "placements"
        if "matched location" in cset or "most specific location" in cset or ("location" in cset and "cost" in cset):
            return "geo"
        if ("search term" in cset) and ("cost" in cset or "clicks" in cset):
            return "search_terms"
        if ({"landing page", "final url", "expanded landing page"} & cset) and ("clicks" in cset or "cost" in cset):
            return "landing_pages"
        if "conversion action" in cset and ({"primary", "action optimization", "optimization"} & cset):
            return "conversion_setup"
        if ("top queries" in cset or "query" in cset) and "position" in cset:
            return "gsc"
        if ("ad id" in cset or "ad name" in cset) and ("impr." in cset or "impressions" in cset) and ("day" in cset or "date" in cset):
            return "creative"
        if "networks" in cset or "targeting method" in cset or "search partners" in cset or "campaign.network_settings.target_search_network" in cset:
            return "settings"
        if "campaign" in cset and ("cost" in cset or "spend" in cset):
            return "campaigns"
    return "unknown"


def _has_column(csv_path, name):
    for ln in pathlib.Path(csv_path).read_text(encoding="utf-8-sig", errors="replace").splitlines()[:12]:
        try:
            if name in {c.strip().lower() for c in next(csv.reader([ln]))}:
                return True
        except Exception:
            continue
    return False


def run_json_script(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:300]}
    try:
        return json.loads(proc.stdout)
    except Exception:
        return {"ok": False, "error": f"Non-JSON output: {proc.stdout[:200]}"}


def render_audit_board(summary, out_html, brand_profile=None):
    client = summary["client"]
    cur = summary["currency"]
    lock = summary["tracking_lock_active"]
    leaks = summary["leaks"]
    lint = summary["editor_lint"]
    engines = summary["engines_run"]
    missed = summary.get("missed_budget") or []

    lock_banner = (
        '<div class="banner bad"><strong>Tracking Safety Lock Active</strong>'
        '<p>Broken conversion tracking was detected. Fix tracking first and hold all bid, keyword, and schedule changes until tracking recovers.</p></div>'
        if lock else
        '<div class="banner good"><strong>Tracking Check Clear</strong>'
        '<p>No broken tracking gap was found in the supplied exports.</p></div>'
    )

    leak_rows = "".join(
        f"<tr><td><strong>{esc(item['area'])}</strong></td>"
        f"<td>{esc(item['items_flagged'])}</td>"
        f"<td class='num'>{esc(cur)}{item['spend_in_export_window']:,.2f}</td>"
        f"<td>{esc(item['note'])}</td></tr>"
        for item in leaks
    ) or "<tr><td colspan='4'>No high-waste leaks exceeded the statistical noise floor in these exports.</td></tr>"

    file_rows = "".join(
        f"<tr><td><code>{esc(pathlib.Path(r['file']).name)}</code></td>"
        f"<td>{r['rows']}</td>"
        f"<td><span class='badge {'good' if r['ok'] else 'bad'}'>{'PASS' if r['ok'] else 'BLOCKED'}</span></td>"
        f"<td>{len(r['errors'])} errors, {len(r['warnings'])} warnings</td></tr>"
        for r in lint.get("results", [])
    ) or "<tr><td colspan='4'>No Editor CSV files were needed for these exports.</td></tr>"

    sp = summary.get("tracking_setup_problems") or 0
    tracking_txt = (f"The conversion setup has {sp} problem{'s' if sp != 1 else ''} to fix, listed below." if sp
                    else "Tracking looks right.")
    waste = float(summary.get("total_waste_in_export_window") or 0)
    waste_txt = f"{cur}{waste:,.0f}"
    if lock:
        say = ("<b>Tracking is broken.</b> Fix it first, and hold every bid, keyword and schedule change until it recovers."
               if summary.get("tracking_broken") else
               "<b>Tracking needs fixing first.</b> The results Google counts include things that are not leads or sales, "
               "so hold every bid, keyword and schedule change until it is fixed.")
        if waste:
            say += f" Meanwhile {esc(waste_txt)} went to campaigns that brought nothing back."
    elif waste:
        say = f"<b>{esc(waste_txt)} went to things that brought nothing back.</b> The fixes are below" + (
            ", with Editor files to make them." if lint.get("files_checked") else ".")
        if missed:
            top = max(missed, key=lambda m: m["lost_pct"])
            say += f" The budget is also a limit: {esc(top['campaign'])} lost {top['lost_pct']:.0f}% of the times its ads could have shown when it ran out."
    elif missed:
        top = max(missed, key=lambda m: m["lost_pct"])
        say = (f"<b>The budget is the limit.</b> {esc(top['campaign'])} lost {top['lost_pct']:.0f}% of the times its ads could have shown because the budget ran out, "
               f"and it gets results at {esc(cur)}{top['cpa']:,.2f} each. " + tracking_txt + " Nothing crossed the waste threshold.")
    else:
        files = lint.get("files_checked", 0)
        say = tracking_txt + " Nothing in these exports crossed the waste threshold." + (
            " <b>Every change file below passed the import check.</b>" if files and lint.get("files_passed", 0) == files else "")
    extra = round(sum(m["extra_spend_est"] for m in missed), 2)
    aside = (pro_ui.lead_fig(waste_txt, "Spend with no result", "Tracking locked" if lock else (f"{summary['total_flagged_items']} item flagged" if summary['total_flagged_items'] == 1 else f"{summary['total_flagged_items']} items flagged"), "bad")
             if waste else pro_ui.lead_fig(f"{max(m['lost_pct'] for m in missed):.0f}%", "Times ads could have shown, lost to budget",
                                           f"About {cur}{extra:,.0f} more spend would cover them", "warn")
             if missed else pro_ui.lead_fig(str(len(leaks)), "Problems found",
                                           "Tracking locked" if lock else "Tracking clear", "bad" if lock else "good"))
    body = pro_ui.hero(f"{client} audit", say, aside=aside)
    body += pro_ui.section("The audit", pro_ui.tiles([
        dict(label="Exports read", value=str(summary["csv_files_detected"]), fact="Matched by their headers"),
        dict(label="Problems found", value=str(len(leaks)), fact="Above the noise floor", tone="warn" if leaks else "good"),
        (dict(label="Editor files ready", value=f"{lint.get('files_passed', 0)} of {lint.get('files_checked', 0)}", fact="Checked before import")
         if lint.get("files_checked") else dict(label="Editor files", value="None", fact="Nothing to change in bulk")),
        dict(label="Tracking", value="Locked" if lock else "Clear", fact="Fix tracking first" if lock else "Safe to review", tone="bad" if lock else "good")]))
    body += pro_ui.section("Problems found", pro_ui.table(["Problem", "Where", "Spend", "What to do"],
        [[i["area"], i["items_flagged"], (f"{cur}{i['spend_in_export_window']:,.0f}" if i.get("spend_in_export_window") else "-"), i["note"]] for i in leaks] or [["None", "0", "-", "No waste above the noise floor in these exports."]], numeric=[2]))
    if missed:
        body += pro_ui.section("Held back by budget", pro_ui.table(["Campaign", "Lost to budget", "Cost per result", "What it means"],
            [[m["campaign"], f"{m['lost_pct']:.0f}%", (f"{cur}{m['cpa']:,.2f}" if m.get("cpa") else "-"),
              m["note"] + f" Covering them would take about {cur}{m['extra_spend_est']:,.0f} more over the same period."] for m in missed], numeric=[1, 2]))
    if lint.get("results"):
        body += pro_ui.section("Google Ads Editor files", pro_ui.table(["File", "Rows", "Check", "Result"],
            [[pathlib.Path(r["file"]).name, r["rows"], "Passed" if r["ok"] else "Blocked", f"{len(r['errors'])} errors, {len(r['warnings'])} warnings"] for r in lint.get("results", [])],
            numeric=[1]))
    doc = pro_ui.page(f"Account audit | {client}", body, brand=brand_profile, footer="Every figure comes from the exported account data. Checks run: " + ", ".join(engines))
    pathlib.Path(out_html).write_text(doc, encoding="utf-8")


def run_auto_audit(in_dir, out_dir, client="Client Account", brand="", allowed_geo="", currency="$", brand_profile=None):
    src = pathlib.Path(in_dir).resolve()
    dst = pathlib.Path(out_dir).resolve()
    pack_dir = dst / "editor-pack"
    dst.mkdir(parents=True, exist_ok=True)
    pack_dir.mkdir(parents=True, exist_ok=True)

    detected = {}
    for p in sorted(src.glob("*.csv")):
        kind = detect_csv_kind(p)
        if kind != "unknown" and kind not in detected:
            detected[kind] = p

    engines_run = []
    leaks = []
    missed = []
    setup_problems = 0
    tracking_broken = False
    raw_results = {}
    tracking_lock = False

    # 1. Campaigns -> ops_engine.py (checks broken tracking first!)
    if "campaigns" in detected:
        ops_out = dst / "ops_state.json"
        ops_exports = dst / "_ops_tmp"
        cmd = [
            sys.executable, str(SKILLS_DIR / "agency-os-studio/scripts/ops_engine.py"),
            "--csv", str(detected["campaigns"]), "--out", str(ops_out), "--currency", currency,
            "--export-dir", str(ops_exports),
        ]
        if brand:
            cmd.extend(["--brand", brand])
        res = run_json_script(cmd)
        if ops_out.exists():
            ops_data = json.loads(ops_out.read_text(encoding="utf-8"))
            raw_results["ops_engine"] = ops_data
            engines_run.append("Campaign Health & Tracking")
            # ops_engine.py writes "portfolio_counts". Reading "counts" here made every
            # tracking break invisible: the audit said "tracking clear" while the ops page
            # on the same file said BROKEN (found 5 Dec 2026).
            counts = ops_data.get("portfolio_counts") or ops_data.get("counts") or {}
            broken = [a for a in (ops_data.get("accounts") or []) if a.get("state") == "BROKEN"]
            broken_cnt = counts.get("BROKEN", len(broken))
            if broken_cnt > 0:
                tracking_lock = True
                tracking_broken = True
                names = ", ".join(a.get("account", "") for a in broken if a.get("account"))
                leaks.append({
                    "area": "Conversion tracking looks broken",
                    "items_flagged": names or f"{broken_cnt} account(s)",
                    "count": broken_cnt,
                    "spend_in_export_window": 0.0,
                    "note": "Several days of spend with no conversions where there used to be some. Fix tracking before changing bids or keywords.",
                })
            # Campaigns that spent past the noise floor and brought nothing (or far over target).
            # The ops engine already finds them; the audit used to drop them.
            waste = []
            for a in ops_data.get("accounts") or []:
                for m in a.get("top_moves") or []:
                    if (m.get("kind") == "waste" or m.get("title", "").startswith("Cut off-intent waste")) and m.get("spend") is not None:
                        waste.append((a.get("account", ""), m))
            if waste:
                zero = [w for w in waste if not w[1].get("conversions")]
                total = round(sum(float(m["spend"]) for _, m in waste), 2)
                multi = len({acct for acct, _ in waste}) > 1
                label = "; ".join((f"{acct}: " if multi else "") + m.get("campaign", "") for acct, m in waste)
                held = any(m.get("blocked_by_tracking") for _, m in waste)
                leaks.append({
                    "area": "Campaigns with spend and no result" if len(zero) == len(waste) else "Campaigns far over target",
                    "items_flagged": label,
                    "count": len(waste),
                    "spend_in_export_window": total,
                    "note": ("Check the search terms, add negatives and pause what has no buyer intent. "
                             + ("Wait for the tracking fix on the account marked broken first." if held else
                                "A pause file for the zero-conversion campaigns is in the Editor pack.")),
                })
            # Campaigns that convert at or under target but stop showing because the budget runs out.
            # Not waste, but often the biggest thing in a small account (found live, 5 Dec 2026).
            for a in ops_data.get("accounts") or []:
                for bl in a.get("budget_limited") or []:
                    days_txt = (f" On {bl['days_budget_limited']} of {bl['days']} days it missed at least 20%."
                                if bl.get("days", 0) > 1 else "")
                    cpa_txt = f"{currency}{bl['cpa']:,.2f}" if bl.get("cpa") else "-"
                    missed.append({
                        "account": a.get("account", ""),
                        "campaign": bl["campaign"],
                        "lost_pct": bl["lost_b_pct"],
                        "cpa": bl.get("cpa"),
                        "extra_spend_est": round(bl["cost"] * bl["lost_b_pct"] / max(10.0, 100.0 - bl["lost_b_pct"]), 2),
                        "note": (f"The ads missed {bl['lost_b_pct']:.0f}% of the times they could have shown because the budget ran out, "
                                 f"while each result cost {cpa_txt}.{days_txt}"),
                    })
            for pause_csv in ops_data.get("editor_pause_csvs") or [ops_data.get("editor_pause_csv")]:
                if pause_csv and pathlib.Path(pause_csv).exists():
                    shutil.copy2(pause_csv, pack_dir / pathlib.Path(pause_csv).name)

    # Landing pages: pages that got clicks and no result. The connector pulls this file;
    # the audit used to skip it.
    if "landing_pages" in detected:
        engines_run.append("Landing Pages")
        lp_rows = _read_rows(detected["landing_pages"])
        dead = []
        for r in lp_rows:
            url = r.get("landing page") or r.get("final url") or r.get("expanded landing page") or ""
            clicks, cost, conv = _num(r.get("clicks")), _num(r.get("cost")), _num(r.get("conversions"))
            if url and clicks >= 30 and conv == 0:
                dead.append((url, clicks, cost))
        if dead:
            leaks.append({
                "area": "Landing pages with clicks and no result",
                "items_flagged": "; ".join(u for u, _, _ in dead[:5]) + (f" and {len(dead) - 5} more" if len(dead) > 5 else ""),
                "count": len(dead),
                "spend_in_export_window": round(sum(c for _, _, c in dead), 2),
                "note": "At least 30 clicks each and nothing came back. Check the page loads, the form works and it matches the ad.",
            })

    # Conversion setup: what Google counts as a result. Read from the account's real settings
    # (the connector's conversion_actions.csv, or the Conversions page exported from Google Ads).
    if "conversion_setup" in detected:
        engines_run.append("Conversion Setup")
        setup = check_conversion_setup(_read_rows(detected["conversion_setup"]))
        if setup["inflating"]:
            tracking_lock = True
        setup_problems = len(setup["findings"])
        for f in setup["findings"]:
            leaks.append({"area": f["area"], "items_flagged": f["items"], "count": f["count"],
                          "spend_in_export_window": 0.0, "note": f["note"]})

    # 2. Ad schedule -> ad_schedule_heatmap.py
    if "ad_schedule" in detected:
        sched_dir = dst / "_sched_tmp"
        sched_dir.mkdir(exist_ok=True)
        cmd = [
            sys.executable, str(SKILLS_DIR / "ppc-strategic-audit/scripts/ad_schedule_heatmap.py"),
            "--csv", str(detected["ad_schedule"]), "--out-dir", str(sched_dir),
        ]
        # The apply file is built only from the schedule live today (an Editor
        # campaigns export with the Ad schedule column), so it never adds hours.
        for kind in ("current_schedule", "settings"):
            if kind in detected and _has_column(detected[kind], "ad schedule"):
                cmd += ["--current-schedule", str(detected[kind])]
                break
        res = run_json_script(cmd)
        raw_results["ad_schedule"] = res
        engines_run.append("Ad Schedule")
        wslots = res.get("waste_slots") or []
        if wslots:
            leaks.append({
                "area": "Ad Schedule Waste Hours",
                "items_flagged": f"{len(wslots)} hour slot(s)",
                "spend_in_export_window": round(sum(float(x.get("cost", 0)) for x in wslots), 2),
                "note": ("Editor schedule built inside the live hours, with a rollback that restores them (Smart Bidding campaigns skipped)."
                         if res.get("apply_csv") else
                         "No apply file: export the campaigns from Google Ads Editor with the Ad schedule column so the change keeps the live hours."),
            })
        for fn in ("ad-schedule-SAFE-APPLY.csv", "ad-schedule-ROLLBACK.csv", "ad-schedule-CURRENT.csv"):
            fp = sched_dir / fn
            if fp.exists():
                shutil.copy2(fp, pack_dir / fn)

    # 3. Geographic -> geo_sniper.py
    if "geo" in detected:
        geo_out = pack_dir / "geo-exclusions.csv"
        cmd = [
            sys.executable, str(SKILLS_DIR / "ppc-strategic-audit/scripts/geo_sniper.py"),
            "--csv", str(detected["geo"]), "--out-csv", str(geo_out),
        ]
        if allowed_geo:
            cmd.extend(["--allowed", allowed_geo])
        res = run_json_script(cmd)
        raw_results["geo"] = res
        engines_run.append("Geographic Leaks")
        ooa = res.get("out_of_area_leaks") or []
        bleed = res.get("high_waste_locations") or []
        total_geo = len(ooa) + len(bleed)
        if total_geo:
            leaks.append({
                "area": "Geographic Leaks",
                "items_flagged": f"{total_geo} location(s)",
                "spend_in_export_window": round(float(res.get("total_out_of_area_spend", 0)) + float(res.get("total_bleeder_geo_spend", 0)), 2),
                "note": f"Protected {res.get('converting_locations_protected', 0)} converting location(s).",
            })
        if geo_out.exists() and len(geo_out.read_text(encoding="utf-8").splitlines()) <= 1:
            geo_out.unlink()

    # 4. Search terms -> cannibalization_finder.py (+ seo_ppc_overlap.py if GSC present)
    if "search_terms" in detected:
        can_out = pack_dir / "cannibalization-negatives.csv"
        res = run_json_script([
            sys.executable, str(SKILLS_DIR / "ppc-strategic-audit/scripts/cannibalization_finder.py"),
            "--csv", str(detected["search_terms"]), "--out-csv", str(can_out),
        ])
        raw_results["cannibalization"] = res
        engines_run.append("Campaign Clashes")
        clashes = res.get("clashes") or []
        if clashes:
            clash_spend = sum(
                sum(float(lc.get("cost", 0)) for lc in (x.get("losers") or x.get("loser_campaigns") or []))
                for x in clashes
            )
            leaks.append({
                "area": "Campaign Clash Negatives",
                "items_flagged": f"{len(clashes)} clashing term(s)",
                "spend_in_export_window": round(clash_spend, 2),
                "note": "Negatives written only where the winning campaign proved >= 2 conversions.",
            })
        if can_out.exists() and len(can_out.read_text(encoding="utf-8").splitlines()) <= 1:
            can_out.unlink()

        if "gsc" in detected:
            seo_res = run_json_script([
                sys.executable, str(SKILLS_DIR / "ppc-strategic-audit/scripts/seo_ppc_overlap.py"),
                "--ads", str(detected["search_terms"]), "--gsc", str(detected["gsc"]),
            ])
            raw_results["seo_overlap"] = seo_res
            engines_run.append("SEO vs Paid Overlap")
            cands = seo_res.get("safe_trim_candidates") or []
            if cands:
                leaks.append({
                    "area": "Organic #1 Paid Overlap",
                    "items_flagged": f"{len(cands)} query overlap(s)",
                    "spend_in_export_window": round(float(seo_res.get("potential_trim_spend_in_export_window", 0)), 2),
                    "note": "Test lowering bids only where competitors are not bidding on your brand.",
                })

    # 5. Placements -> placement_shield.py
    if "placements" in detected:
        pl_out = pack_dir / "placement-exclusions.csv"
        res = run_json_script([
            sys.executable, str(SKILLS_DIR / "ppc-strategic-audit/scripts/placement_shield.py"),
            "--csv", str(detected["placements"]), "--out-csv", str(pl_out),
        ])
        raw_results["placements"] = res
        engines_run.append("Junk Placements")
        flagged = res.get("flagged") or []
        if flagged:
            leaks.append({
                "area": "Junk Display & App Placements",
                "items_flagged": f"{len(flagged)} placement(s)",
                "spend_in_export_window": round(float(res.get("total_junk_spend", 0)), 2),
                "note": f"Protected {res.get('converting_placements_protected', 0)} converting placement(s).",
            })
        if pl_out.exists() and len(pl_out.read_text(encoding="utf-8").splitlines()) <= 1:
            pl_out.unlink()

    # 6. Creative fatigue -> creative_fatigue.py
    if "creative" in detected:
        res = run_json_script([
            sys.executable, str(SKILLS_DIR / "creative-direction/scripts/creative_fatigue.py"),
            "--csv", str(detected["creative"]),
        ])
        raw_results["creative_fatigue"] = res
        engines_run.append("Ad Creative Fatigue")
        fat = res.get("fatiguing_winners") or []
        if fat:
            leaks.append({
                "area": "Fatiguing Ad Winners",
                "items_flagged": f"{len(fat)} ad(s)",
                "spend_in_export_window": round(sum(float(x.get("spend", 0)) for x in fat), 2),
                "note": "CTR decay detected above the 1,000-impression floor.",
            })

    # 7. Settings drift -> drift_guard.py
    if "settings" in detected:
        res = run_json_script([
            sys.executable, str(SKILLS_DIR / "overnight-loops/scripts/drift_guard.py"),
            "--root", str(dst), "--account", client, "--settings-csv", str(detected["settings"]),
        ])
        raw_results["drift_guard"] = res
        engines_run.append("Setting Drift Check")
        drifts = res.get("drifts") or []
        if drifts:
            leaks.append({
                "area": "Silent Setting Drift",
                "items_flagged": f"{len(drifts)} setting change(s)",
                "spend_in_export_window": 0.0,
                "note": "Account baseline updated and Editor Undo CSV created.",
            })
            if res.get("undo_csv"):
                u_rel = str(res["undo_csv"]).replace("/files/", "")
                up = dst / u_rel
                if up.exists():
                    shutil.copy2(up, pack_dir / "drift-undo.csv")

    # 8. Certify EVERY generated Editor CSV through editor_csv_lint.py!
    # ad-schedule-CURRENT.csv is a record of the live schedule, not an import file.
    pack_csvs = sorted(x for x in pack_dir.glob("*.csv") if x.name != "ad-schedule-CURRENT.csv")
    if pack_csvs:
        lcmd = [sys.executable, str(LINT_PY), "--dir", str(pack_dir)]
        if "search_terms" in detected:
            lcmd.extend(["--protect-terms", str(detected["search_terms"])])
        lp = subprocess.run(lcmd, capture_output=True, text=True)
        try:
            lint_res = json.loads(lp.stdout)
        except Exception:
            lint_res = {"ok": False, "files_checked": len(pack_csvs), "files_passed": 0, "total_errors": 1, "total_warnings": 0, "results": []}
    else:
        lint_res = {"ok": True, "files_checked": 0, "files_passed": 0, "total_errors": 0, "total_warnings": 0, "results": []}

    def _count(x):
        if isinstance(x.get("count"), int):
            return x["count"]
        m = re.search(r"\d+", str(x.get("items_flagged", "")))
        return int(m.group(0)) if m else 1
    total_flagged = sum(_count(x) for x in leaks)
    total_waste = round(sum(float(x.get("spend_in_export_window") or 0) for x in leaks), 2)
    summary = {
        "ok": lint_res.get("ok", True),
        "client": client,
        "currency": currency,
        "csv_files_detected": len(detected),
        "detected_map": {k: str(v.name) for k, v in detected.items()},
        "engines_run": engines_run,
        "tracking_lock_active": tracking_lock,
        "tracking_broken": tracking_broken,
        "tracking_setup_problems": setup_problems,
        "total_flagged_items": total_flagged,
        "total_waste_in_export_window": total_waste,
        "leaks": leaks,
        "missed_budget": missed,
        "editor_pack_dir": str(pack_dir),
        "editor_lint": lint_res,
        "board_html": str(dst / "audit-360-board.html"),
    }
    (dst / "audit_360_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    render_audit_board(summary, dst / "audit-360-board.html", brand_profile)
    return summary


def main():
    ap = argparse.ArgumentParser(description="1-Command Folder-Drop 360 Account Audit + Pre-Import Linted Editor Pack")
    ap.add_argument("--in-dir", required=True, help="Folder containing real Google Ads UI CSV exports")
    ap.add_argument("--out-dir", required=True, help="Output folder for audit board, summary JSON, and linted Editor pack")
    ap.add_argument("--client", default="Client Account", help="Client or account name")
    ap.add_argument("--brand", default="", help="Optional brand regex/terms")
    ap.add_argument("--allowed-geo", default="", help="Optional comma-separated allowed locations (e.g. 'Austin, TX')")
    ap.add_argument("--currency", default="$", help="Currency symbol")
    ap.add_argument("--brand-json", default="", help="Brand profile for the page (inputs/brand.json from brand_harvest.cjs). Default: <in-dir>/../inputs/brand.json if present")
    args = ap.parse_args()
    profile = pro_ui.load_brand(path=args.brand_json) if args.brand_json else pro_ui.load_brand(workspace=pathlib.Path(args.in_dir).resolve().parent)
    summary = run_auto_audit(args.in_dir, args.out_dir, args.client, args.brand, args.allowed_geo, args.currency, profile)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["ok"] else 1)


if __name__ == "__main__":
    main()
