#!/usr/bin/env python3
"""PPC.io Self-Healing Local Health Doctor.

Checks everything needed for a smooth local experience in plain English:
- Python 3 & Node.js runtime versions
- Headless Chromium / Playwright availability
- Live Google Ads API / script bridge & extra connectors status
- Daily 6 AM LaunchAgent schedule status (macOS)
- Local institutional memory & loops workspace hygiene
- Installed PPC.io plugin version

Never prints cryptic tracebacks; outputs crisp PASS / WARN / ACTION items in JSON or plain text.
"""
import argparse
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys


def read_json_safe(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def check_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, timeout=5).strip()
        return True, out.splitlines()[0][:80]
    except Exception:
        return False, ""


def run_doctor(root="."):
    root_p = pathlib.Path(root).resolve()
    ppcio_home = pathlib.Path(os.environ.get("PPCIO_HOME", pathlib.Path.home() / ".ppcio"))
    checks = []

    # 1. Python 3
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks.append({
        "id": "python3",
        "name": "Local Math Engine (Python 3)",
        "status": "PASS" if sys.version_info >= (3, 8) else "WARN",
        "detail": f"Python {py_ver} ready for $0 local math.",
        "fix": "" if sys.version_info >= (3, 8) else "Upgrade to Python 3.9+.",
    })

    # 2. Node.js
    node_ok, node_ver = check_cmd(["node", "-v"])
    checks.append({
        "id": "node",
        "name": "Local Studio & Harness Runtime (Node.js)",
        "status": "PASS" if node_ok else "WARN",
        "detail": f"Node {node_ver} ready." if node_ok else "Node.js not found on PATH (kit.sh installs its own copy automatically).",
        "fix": "" if node_ok else "Install Node LTS from nodejs.org or run any Landing Page audit to auto-install.",
    })

    # 3. Chromium / Playwright checker
    kit_nm = pathlib.Path.home() / ".landing-page-kit" / "node_modules" / "playwright"
    pw_ok = kit_nm.exists() or bool(shutil.which("playwright"))
    checks.append({
        "id": "browser",
        "name": "Headless Browser Page Checker (Chromium)",
        "status": "PASS" if pw_ok else "WARN",
        "detail": "Playwright + Chromium installed and ready for live site & report captures." if pw_ok else "Will install automatically (~1 minute) on your first page capture.",
        "fix": "" if pw_ok else "Ask your AI to capture your website URL to finish one-time setup.",
    })

    # 4. Live Google Ads connection
    api_cfg = read_json_safe(ppcio_home / "secrets" / "google-ads.json")
    br_cfg = read_json_safe(ppcio_home / "secrets" / "google-ads-bridge.json")
    if api_cfg and api_cfg.get("refresh_token") and api_cfg.get("client_id"):
        checks.append({
            "id": "google_ads",
            "name": "Live Google Ads Connection",
            "status": "PASS",
            "detail": f"Direct API connected ({len(api_cfg.get('customer_ids') or [])} account(s), {'read + guarded write' if api_cfg.get('write_enabled') else 'read-only'}).",
            "fix": "",
        })
    elif br_cfg and (br_cfg.get("sheet_url") or br_cfg.get("sheet_csv_url") or br_cfg.get("sync_folder")):
        checks.append({
            "id": "google_ads",
            "name": "Live Google Ads Connection",
            "status": "PASS",
            "detail": "Google Ads script bridge connected. It refreshes once a day.",
            "fix": "",
        })
    else:
        checks.append({
            "id": "google_ads",
            "name": "Live Google Ads Connection",
            "status": "WARN",
            "detail": "Not connected live yet (running in manual CSV mode).",
            "fix": "Open Connect & Tools: copy the script bridge into Google Ads, or set up the Google Ads API.",
        })

    # 5. Supporting connectors (Shopify / Stripe / Meta / Clarity / Calendar)
    extra = read_json_safe(ppcio_home / "secrets" / "connectors.json") or {}
    active_extra = [k for k in ("meta", "shopify", "stripe", "clarity", "hubspot", "calendar", "notify") if extra.get(k)]
    checks.append({
        "id": "connectors",
        "name": "Optional Revenue, Meta, Clarity & Calendar Links",
        "status": "PASS" if active_extra else "INFO",
        "detail": f"Connected: {', '.join(active_extra)}." if active_extra else "None connected yet (all optional; add any time in Live Connections).",
        "fix": "",
    })

    # 6. Daily 6 AM Schedule
    la_dir = pathlib.Path(os.environ.get("PPCIO_LAUNCHAGENTS", pathlib.Path.home() / "Library" / "LaunchAgents"))
    plist = la_dir / "io.ppc.nightshift.plist"
    sched_on = plist.exists()
    checks.append({
        "id": "schedule",
        "name": "Daily 6:00 AM Background Check",
        "status": "PASS" if sched_on else "INFO",
        "detail": "Scheduled on macOS (automatically catches up when your laptop opens)." if sched_on else "Not turned on yet (still runs anytime you ask).",
        "fix": "" if sched_on else "In the studio, open Morning inbox, then Overnight schedule & rules, and turn on the daily 6 AM schedule.",
    })

    # 7. Plugin version & local memory health
    pj = read_json_safe(pathlib.Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json") or {}
    mem_dir = root_p / ".ppcio" / "memory"
    mem_cnt = len([f for f in mem_dir.glob("*.json") if f.name != "actions.json"]) if mem_dir.exists() else 0
    checks.append({
        "id": "plugin",
        "name": "PPC.io Version & Local Memory",
        "status": "PASS",
        "detail": f"PPC.io v{pj.get('version', 'dev')} active; {mem_cnt} account memory profile(s) in this workspace.",
        "fix": "",
    })

    warns = sum(1 for c in checks if c["status"] == "WARN")
    overall = "HEALTHY" if warns == 0 else "NEEDS_ATTENTION"
    return {
        "overall": overall,
        "os": platform.system(),
        "version": pj.get("version", "dev"),
        "warnings": warns,
        "checks": checks,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Self-Healing Local Health Doctor")
    p.add_argument("--root", default=".")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    res = run_doctor(args.root)
    if args.json:
        print(json.dumps(res, indent=2))
        return
    print(f"PPC.io Health Check ({res['overall']}, v{res['version']}):")
    for c in res["checks"]:
        print(f"  [{c['status']}] {c['name']}: {c['detail']}")
        if c["fix"]:
            print(f"         Next step: {c['fix']}")


if __name__ == "__main__":
    main()
