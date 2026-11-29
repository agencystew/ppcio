#!/usr/bin/env python3
"""PPC.io Guardrailed Google Ads Push & 1-Click Live Undo Executor.

NEVER bypasses preflight_guard.py!
- Default mode (`editor-csv`): runs preflight_guard.py and emits both
  google-ads-editor-SAFE-APPLY.csv and google-ads-editor-ROLLBACK.csv.
- Opt-in mode (`live-api`): requires explicit `write_enabled: true` in
  ~/.ppcio/secrets/google-ads.json, runs preflight_guard.py, writes an immutable
  Live Undo Snapshot into .ppcio/rollbacks/<id>-undo.json BEFORE sending a single
  mutation, and supports `undo --snapshot <file>` to revert live changes in 1 step.
"""
import argparse
import datetime
import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PREFLIGHT_PY = SCRIPT_DIR.parent.parent / "agency-os-studio" / "scripts" / "preflight_guard.py"
sys.path.insert(0, str(SCRIPT_DIR))
import google_ads_sync as gsync  # noqa: E402


def build_mutate_operations(customer_id, approved_changes, campaign_id_map=None):
    cid = gsync.clean_cid(customer_id)
    cmap = {k.lower(): str(v) for k, v in (campaign_id_map or {}).items()}
    apply_ops = []
    undo_ops = []
    for ch in approved_changes:
        ctype = str(ch.get("type") or "").lower()
        camp = str(ch.get("campaign") or "")
        camp_id = str(ch.get("campaign_id") or cmap.get(camp.lower()) or "")
        if not camp_id:
            continue
        res_name = f"customers/{cid}/campaigns/{camp_id}"
        if ctype == "pause_campaign":
            apply_ops.append({
                "campaignOperation": {
                    "update": {"resourceName": res_name, "status": "PAUSED"},
                    "updateMask": "status",
                }
            })
            undo_ops.append({
                "campaignOperation": {
                    "update": {"resourceName": res_name, "status": "ENABLED"},
                    "updateMask": "status",
                }
            })
        elif ctype == "add_negative":
            kw = str(ch.get("keyword") or "").strip()
            mt = str(ch.get("match_type") or "PHRASE").upper()
            if mt not in ("EXACT", "PHRASE", "BROAD"):
                mt = "PHRASE"
            apply_ops.append({
                "campaignCriterionOperation": {
                    "create": {
                        "campaign": res_name,
                        "negative": True,
                        "keyword": {"text": kw, "matchType": mt},
                    }
                }
            })
            undo_ops.append({
                "note": f"Remove negative [{mt}] '{kw}' from campaign {camp} ({camp_id})",
                "remove_negative": {"campaign_id": camp_id, "keyword": kw, "match_type": mt},
            })
    return apply_ops, undo_ops


def send_mutate(cfg, access_token, customer_id, operations):
    cid = gsync.clean_cid(customer_id)
    url = f"{gsync.API_BASE}/customers/{cid}/googleAds:mutate"
    payload = json.dumps({"mutateOperations": operations}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("developer-token", cfg["developer_token"])
    req.add_header("Content-Type", "application/json")
    login_cid = gsync.clean_cid(cfg.get("login_customer_id"))
    if login_cid:
        req.add_header("login-customer-id", login_cid)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Google Ads mutate failed (HTTP {e.code}): {detail}")


def main():
    p = argparse.ArgumentParser(description="PPC.io Guardrailed Google Ads Push & 1-Click Undo")
    sub = p.add_subparsers(dest="cmd", required=True)

    ap = sub.add_parser("apply", help="Simulate via preflight_guard.py and emit Editor CSVs or push via opt-in API")
    ap.add_argument("--proposed", required=True)
    ap.add_argument("--search-terms", default="")
    ap.add_argument("--state", default="")
    ap.add_argument("--out-dir", default="ops/preflight")
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=["editor-csv", "live-api"], default="editor-csv")
    ap.add_argument("--customer-id", default="")
    ap.add_argument("--campaign-map-json", default="")
    ap.add_argument("--dry-run", action="store_true")

    un = sub.add_parser("undo", help="Revert a live API push using its saved Undo Snapshot")
    un.add_argument("--snapshot", required=True)
    un.add_argument("--dry-run", action="store_true")

    args = p.parse_args()

    if args.cmd == "undo":
        snap = json.loads(pathlib.Path(args.snapshot).read_text(encoding="utf-8"))
        ops = [o for o in (snap.get("undo_operations") or []) if "campaignOperation" in o]
        if args.dry_run:
            print(json.dumps({"ok": True, "dry_run": True, "customer_id": snap["customer_id"], "undo_operations": ops}, indent=2))
            return
        cfg = json.loads(gsync.api_config_path().read_text(encoding="utf-8"))
        if not cfg.get("write_enabled"):
            sys.exit("Write API is disabled in ~/.ppcio/secrets/google-ads.json. Use the ROLLBACK.csv file in Google Ads Editor instead.")
        tok = gsync.refresh_access_token(cfg)
        resp = send_mutate(cfg, tok, snap["customer_id"], ops) if ops else {"note": "No campaign-level API mutations to revert."}
        print(json.dumps({"ok": True, "reverted": True, "api_response": resp}, indent=2))
        return

    # Always run preflight_guard.py first — zero exceptions!
    cmd = [sys.executable, str(PREFLIGHT_PY), "--proposed", args.proposed, "--out-dir", args.out_dir, "--json"]
    if args.search_terms:
        cmd.extend(["--search-terms", args.search_terms])
    if args.state:
        cmd.extend(["--state", args.state])
    pf = json.loads(subprocess.check_output(cmd, text=True))

    out = {
        "ok": True,
        "mode": args.mode,
        "preflight_summary": pf["summary"],
        "blocked": pf.get("blocked") or [],
        "apply_csv": str(pathlib.Path(args.out_dir) / "google-ads-editor-SAFE-APPLY.csv"),
        "rollback_csv": str(pathlib.Path(args.out_dir) / "google-ads-editor-ROLLBACK.csv"),
    }

    if args.mode == "live-api":
        if not gsync.api_config_path().exists():
            sys.exit("Google Ads API is not connected. Falling back to editor-csv is safer.")
        cfg = json.loads(gsync.api_config_path().read_text(encoding="utf-8"))
        if not cfg.get("write_enabled"):
            sys.exit("Live API write push is locked (write_enabled is false). Re-save with --write-enabled to opt in, or upload SAFE-APPLY.csv in Google Ads Editor.")
        cid = gsync.clean_cid(args.customer_id or (cfg.get("customer_ids") or [""])[0])
        if not cid:
            sys.exit("Provide --customer-id for live API push.")
        cmap = json.loads(pathlib.Path(args.campaign_map_json).read_text(encoding="utf-8")) if args.campaign_map_json else {}
        apply_ops, undo_ops = build_mutate_operations(cid, pf.get("approved") or [], cmap)
        rb_dir = pathlib.Path(args.root) / ".ppcio" / "rollbacks"
        rb_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        snap_path = rb_dir / f"{stamp}-{cid}-undo.json"
        snap_path.write_text(json.dumps({
            "created_at": datetime.datetime.utcnow().isoformat() + "Z",
            "customer_id": cid,
            "approved_changes": pf.get("approved") or [],
            "apply_operations": apply_ops,
            "undo_operations": undo_ops,
            "rollback_csv": out["rollback_csv"],
        }, indent=2) + "\n", encoding="utf-8")
        out["undo_snapshot"] = str(snap_path)
        if args.dry_run:
            out["dry_run"] = True
            out["prepared_operations"] = len(apply_ops)
        elif apply_ops:
            tok = gsync.refresh_access_token(cfg)
            out["api_response"] = send_mutate(cfg, tok, cid, apply_ops)
        else:
            out["note"] = "All changes were blocked or had no campaign IDs mapped; Editor CSVs remain ready."

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
