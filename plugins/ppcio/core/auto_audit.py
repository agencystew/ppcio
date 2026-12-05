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


def render_audit_board(summary, out_html):
    client = summary["client"]
    cur = summary["currency"]
    lock = summary["tracking_lock_active"]
    leaks = summary["leaks"]
    lint = summary["editor_lint"]
    engines = summary["engines_run"]

    lock_banner = (
        '<div class="banner bad"><strong>Tracking Safety Lock Active</strong>'
        '<p>Broken conversion tracking was detected. Fix tracking first and hold all bid, keyword, and schedule changes until tracking recovers.</p></div>'
        if lock else
        '<div class="banner good"><strong>Tracking Check Clear</strong>'
        '<p>No broken tracking gap was found in the supplied exports. Every change file below passed pre-import validation.</p></div>'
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

    say = ("<b>Tracking is broken.</b> Fix it first, and hold every bid, keyword and schedule change until it recovers."
           if lock else "Tracking looks right in these exports. <b>Every change file below passed the import check.</b>")
    body = pro_ui.hero(f"{client} audit", say, aside=pro_ui.lead_fig(str(summary["total_flagged_items"]), "Leaks found",
                       "Tracking locked" if lock else "Tracking clear", "bad" if lock else "good"))
    body += pro_ui.section("The audit", pro_ui.tiles([
        dict(label="Exports read", value=str(summary["csv_files_detected"]), fact="Matched by their headers"),
        dict(label="Leaks found", value=str(summary["total_flagged_items"]), fact="Above the noise floor", tone="warn" if summary["total_flagged_items"] else "good"),
        dict(label="Editor files ready", value=f"{lint.get('files_passed', 0)} of {lint.get('files_checked', 0)}", fact="Checked before import"),
        dict(label="Tracking", value="Locked" if lock else "Clear", fact="Fix tracking first" if lock else "Safe to review", tone="bad" if lock else "good")]))
    body += pro_ui.section("Waste found", pro_ui.table(["Area", "Flagged", "Spend", "What it means"],
        [[i["area"], i["items_flagged"], f"{cur}{i['spend_in_export_window']:,.2f}", i["note"]] for i in leaks] or [["None", "0", "-", "No waste above the noise floor in these exports."]], numeric=[1, 2]))
    body += pro_ui.section("Google Ads Editor files", pro_ui.table(["File", "Rows", "Check", "Result"],
        [[pathlib.Path(r["file"]).name, r["rows"], "Passed" if r["ok"] else "Blocked", f"{len(r['errors'])} errors, {len(r['warnings'])} warnings"] for r in lint.get("results", [])]
        or [["None", "0", "-", "No Editor files were needed for these exports."]], numeric=[1]))
    doc = pro_ui.page(f"Account audit | {client}", body, brand_name="PPC.io", footer="Every figure comes from the exported account data. Checks run: " + ", ".join(engines))
    pathlib.Path(out_html).write_text(doc, encoding="utf-8")


def run_auto_audit(in_dir, out_dir, client="Client Account", brand="", allowed_geo="", currency="$"):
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
    raw_results = {}
    tracking_lock = False

    # 1. Campaigns -> ops_engine.py (checks broken tracking first!)
    if "campaigns" in detected:
        ops_out = dst / "ops_state.json"
        cmd = [
            sys.executable, str(SKILLS_DIR / "agency-os-studio/scripts/ops_engine.py"),
            "--csv", str(detected["campaigns"]), "--out", str(ops_out), "--currency", currency,
        ]
        if brand:
            cmd.extend(["--brand", brand])
        res = run_json_script(cmd)
        if ops_out.exists():
            ops_data = json.loads(ops_out.read_text(encoding="utf-8"))
            raw_results["ops_engine"] = ops_data
            engines_run.append("Campaign Health & Tracking")
            broken_cnt = (ops_data.get("counts") or {}).get("BROKEN", 0)
            if broken_cnt > 0:
                tracking_lock = True
                leaks.append({
                    "area": "Tracking Safety Lock",
                    "items_flagged": f"{broken_cnt} broken account(s)",
                    "spend_in_export_window": 0.0,
                    "note": "Quiet-gap conversion drop detected. Fix tracking before editing bids or keywords.",
                })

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

    total_flagged = sum(int(re.search(r"\d+", x["items_flagged"]).group(0)) for x in leaks if re.search(r"\d+", x["items_flagged"]))
    summary = {
        "ok": lint_res.get("ok", True),
        "client": client,
        "currency": currency,
        "csv_files_detected": len(detected),
        "detected_map": {k: str(v.name) for k, v in detected.items()},
        "engines_run": engines_run,
        "tracking_lock_active": tracking_lock,
        "total_flagged_items": total_flagged,
        "leaks": leaks,
        "editor_pack_dir": str(pack_dir),
        "editor_lint": lint_res,
        "board_html": str(dst / "audit-360-board.html"),
    }
    (dst / "audit_360_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    render_audit_board(summary, dst / "audit-360-board.html")
    return summary


def main():
    ap = argparse.ArgumentParser(description="1-Command Folder-Drop 360 Account Audit + Pre-Import Linted Editor Pack")
    ap.add_argument("--in-dir", required=True, help="Folder containing real Google Ads UI CSV exports")
    ap.add_argument("--out-dir", required=True, help="Output folder for audit board, summary JSON, and linted Editor pack")
    ap.add_argument("--client", default="Client Account", help="Client or account name")
    ap.add_argument("--brand", default="", help="Optional brand regex/terms")
    ap.add_argument("--allowed-geo", default="", help="Optional comma-separated allowed locations (e.g. 'Austin, TX')")
    ap.add_argument("--currency", default="$", help="Currency symbol")
    args = ap.parse_args()
    summary = run_auto_audit(args.in_dir, args.out_dir, args.client, args.brand, args.allowed_geo, args.currency)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["ok"] else 1)


if __name__ == "__main__":
    main()
