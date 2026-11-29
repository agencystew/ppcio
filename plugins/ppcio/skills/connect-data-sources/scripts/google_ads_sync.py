#!/usr/bin/env python3
"""PPC.io Live Google Ads API Connector & 60-Second Script Bridge (Zero External Deps).

Pure Python 3 standard library client for the Google Ads REST API (v18) plus a
zero-wait Google Sheets / Script Bridge importer so users can pull live daily
account data immediately while Google approves their API Developer Token.

Credentials are ALWAYS stored outside project folders in ~/.ppcio/secrets/
with strict 0600 permissions and never written into git repositories or reports.
"""
import argparse
import csv
import datetime
import io
import json
import os
import pathlib
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request

API_VERSION = "v18"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = f"https://googleads.googleapis.com/{API_VERSION}"


def secrets_dir():
    base = pathlib.Path(os.environ.get("PPCIO_HOME", pathlib.Path.home() / ".ppcio"))
    d = base / "secrets"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def api_config_path():
    return secrets_dir() / "google-ads.json"


def bridge_config_path():
    return secrets_dir() / "google-ads-bridge.json"


def write_secret_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    tmp.replace(path)
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def clean_cid(cid):
    return "".join(ch for ch in str(cid or "") if ch.isdigit())


def check_status():
    api_p = api_config_path()
    br_p = bridge_config_path()
    out = {
        "mode": "NOT_CONNECTED",
        "api_configured": False,
        "bridge_configured": False,
        "customer_ids": [],
        "write_enabled": False,
        "plain_summary": "No live Google Ads connection set up yet. Connect the Google Ads API (about 5 minutes) or paste the 60-second bridge script so PPC.io can watch accounts automatically.",
    }
    if api_p.exists():
        try:
            cfg = json.loads(api_p.read_text(encoding="utf-8"))
            req = ("client_id", "client_secret", "refresh_token", "developer_token")
            if all(str(cfg.get(k) or "").strip() for k in req):
                out["api_configured"] = True
                out["mode"] = "CONNECTED_API"
                out["customer_ids"] = cfg.get("customer_ids") or []
                out["login_customer_id"] = cfg.get("login_customer_id") or ""
                out["write_enabled"] = bool(cfg.get("write_enabled", False))
                out["plain_summary"] = (
                    f"Connected directly to the Google Ads API ({len(out['customer_ids'])} account(s), "
                    f"{'read + guarded write' if out['write_enabled'] else 'read-only'})."
                )
        except Exception:
            pass
    if br_p.exists():
        try:
            bcfg = json.loads(br_p.read_text(encoding="utf-8"))
            if str(bcfg.get("sheet_csv_url") or bcfg.get("sync_folder") or "").strip():
                out["bridge_configured"] = True
                if out["mode"] == "NOT_CONNECTED":
                    out["mode"] = "CONNECTED_SCRIPT_BRIDGE"
                    out["plain_summary"] = (
                        "Connected via the 60-second Google Ads Script bridge (live daily sync active while you wait on API approval)."
                    )
        except Exception:
            pass
    return out


def refresh_access_token(cfg):
    body = urllib.parse.urlencode({
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "refresh_token": cfg["refresh_token"],
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["access_token"]
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:400]
        raise RuntimeError(f"Google login token refresh failed (HTTP {e.code}): {detail}")


def gaql_query(cfg, access_token, customer_id, query):
    cid = clean_cid(customer_id)
    url = f"{API_BASE}/customers/{cid}/googleAds:searchStream"
    payload = json.dumps({"query": query}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("developer-token", cfg["developer_token"])
    req.add_header("Content-Type", "application/json")
    login_cid = clean_cid(cfg.get("login_customer_id"))
    if login_cid:
        req.add_header("login-customer-id", login_cid)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            chunks = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Google Ads API error on account {cid} (HTTP {e.code}): {detail}")
    rows = []
    if isinstance(chunks, list):
        for c in chunks:
            rows.extend(c.get("results") or [])
    elif isinstance(chunks, dict):
        rows.extend(chunks.get("results") or [])
    return rows


def micros_to_currency(val):
    try:
        return round(float(val or 0) / 1_000_000.0, 2)
    except (TypeError, ValueError):
        return 0.0


def pull_account_data(cfg, access_token, customer_id, out_root, days=90):
    cid = clean_cid(customer_id)
    today = datetime.date.today()
    start = today - datetime.timedelta(days=days)
    d_start, d_end = start.isoformat(), today.isoformat()
    acct_dir = pathlib.Path(out_root) / cid
    acct_dir.mkdir(parents=True, exist_ok=True)

    # 1. Campaigns daily (for ops_engine, reporting build_facts, mer_engine, pmax_check, budget_pacer)
    q_camp = f"""
      SELECT
        segments.date,
        customer.descriptive_name,
        campaign.name,
        campaign.status,
        campaign.advertising_channel_type,
        campaign_budget.amount_micros,
        metrics.impressions,
        metrics.clicks,
        metrics.cost_micros,
        metrics.conversions,
        metrics.conversions_value,
        metrics.search_budget_lost_impression_share,
        metrics.search_rank_lost_impression_share
      FROM campaign
      WHERE segments.date BETWEEN '{d_start}' AND '{d_end}'
        AND campaign.status != 'REMOVED'
    """
    camp_rows = gaql_query(cfg, access_token, cid, q_camp)
    acct_name = cid
    camp_csv = acct_dir / "campaigns_daily.csv"
    with camp_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "Account", "Day", "Campaign", "Status", "Channel", "Budget",
            "Impressions", "Clicks", "Cost", "Conversions", "Conv. value",
            "Search lost IS (budget)", "Search lost IS (rank)",
        ])
        for r in camp_rows:
            cust = r.get("customer") or {}
            if cust.get("descriptiveName"):
                acct_name = cust["descriptiveName"]
            c = r.get("campaign") or {}
            cb = r.get("campaignBudget") or {}
            m = r.get("metrics") or {}
            s = r.get("segments") or {}
            w.writerow([
                acct_name,
                s.get("date", ""),
                c.get("name", ""),
                c.get("status", ""),
                c.get("advertisingChannelType", ""),
                micros_to_currency(cb.get("amountMicros")),
                int(m.get("impressions") or 0),
                int(m.get("clicks") or 0),
                micros_to_currency(m.get("costMicros")),
                round(float(m.get("conversions") or 0), 2),
                round(float(m.get("conversionsValue") or 0), 2),
                round(float(m.get("searchBudgetLostImpressionShare") or 0) * 100.0, 1),
                round(float(m.get("searchRankLostImpressionShare") or 0) * 100.0, 1),
            ])

    # 2. Search terms (for st_mine, preflight_guard, search-term-to-LP spawner)
    q_st = f"""
      SELECT
        campaign.name,
        ad_group.name,
        search_term_view.search_term,
        metrics.impressions,
        metrics.clicks,
        metrics.cost_micros,
        metrics.conversions,
        metrics.conversions_value
      FROM search_term_view
      WHERE segments.date BETWEEN '{d_start}' AND '{d_end}'
        AND metrics.cost_micros > 0
      ORDER BY metrics.cost_micros DESC
      LIMIT 2500
    """
    st_rows = gaql_query(cfg, access_token, cid, q_st)
    st_csv = acct_dir / "search_terms.csv"
    with st_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Account", "Campaign", "Ad group", "Search term", "Impressions", "Clicks", "Cost", "Conversions", "Conv. value"])
        for r in st_rows:
            c = r.get("campaign") or {}
            ag = r.get("adGroup") or {}
            st = r.get("searchTermView") or {}
            m = r.get("metrics") or {}
            w.writerow([
                acct_name,
                c.get("name", ""),
                ag.get("name", ""),
                st.get("searchTerm", ""),
                int(m.get("impressions") or 0),
                int(m.get("clicks") or 0),
                micros_to_currency(m.get("costMicros")),
                round(float(m.get("conversions") or 0), 2),
                round(float(m.get("conversionsValue") or 0), 2),
            ])

    # 3. Landing pages (for search-term-to-LP mismatch & mobile CVR drops)
    q_lp = f"""
      SELECT
        campaign.name,
        landing_page_view.unexpanded_final_url,
        metrics.clicks,
        metrics.cost_micros,
        metrics.conversions,
        metrics.conversions_value
      FROM landing_page_view
      WHERE segments.date BETWEEN '{d_start}' AND '{d_end}'
        AND metrics.cost_micros > 0
      ORDER BY metrics.cost_micros DESC
      LIMIT 500
    """
    lp_rows = gaql_query(cfg, access_token, cid, q_lp)
    lp_csv = acct_dir / "landing_pages.csv"
    with lp_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Account", "Campaign", "Landing page", "Clicks", "Cost", "Conversions", "Conv. value"])
        for r in lp_rows:
            c = r.get("campaign") or {}
            lp = r.get("landingPageView") or {}
            m = r.get("metrics") or {}
            w.writerow([
                acct_name,
                c.get("name", ""),
                lp.get("unexpandedFinalUrl", ""),
                int(m.get("clicks") or 0),
                micros_to_currency(m.get("costMicros")),
                round(float(m.get("conversions") or 0), 2),
                round(float(m.get("conversionsValue") or 0), 2),
            ])

    meta = {
        "customer_id": cid,
        "account_name": acct_name,
        "synced_at": datetime.datetime.utcnow().isoformat() + "Z",
        "window_days": days,
        "rows": {"campaigns_daily": len(camp_rows), "search_terms": len(st_rows), "landing_pages": len(lp_rows)},
    }
    (acct_dir / "sync_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def normalize_bridge_csv(raw_csv_text, out_root, default_account="Live Account"):
    """Normalize a 60-second Script Bridge CSV export into data/live/<slug>/campaigns_daily.csv."""
    reader = list(csv.DictReader(io.StringIO(raw_csv_text)))
    by_acct = {}
    for row in reader:
        acct = str(row.get("Account") or row.get("Customer") or default_account).strip() or default_account
        by_acct.setdefault(acct, []).append(row)
    saved = []
    out_root = pathlib.Path(out_root)
    for acct, rows in by_acct.items():
        slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in acct).strip("-") or "account"
        ad = out_root / slug
        ad.mkdir(parents=True, exist_ok=True)
        fp = ad / "campaigns_daily.csv"
        fieldnames = list(rows[0].keys()) if rows else ["Account", "Day", "Campaign", "Cost", "Conversions"]
        with fp.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)
        meta = {
            "customer_id": slug,
            "account_name": acct,
            "source": "script_bridge",
            "synced_at": datetime.datetime.utcnow().isoformat() + "Z",
            "rows": {"campaigns_daily": len(rows)},
        }
        (ad / "sync_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        saved.append(meta)
    return saved


def main():
    p = argparse.ArgumentParser(description="PPC.io Live Google Ads API & 60-Second Bridge Sync")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show current Google Ads connection status")

    sc = sub.add_parser("save-config", help="Save Google Ads API OAuth credentials securely in ~/.ppcio/secrets/")
    sc.add_argument("--client-id", required=True)
    sc.add_argument("--client-secret", required=True)
    sc.add_argument("--refresh-token", required=True)
    sc.add_argument("--developer-token", required=True)
    sc.add_argument("--login-customer-id", default="")
    sc.add_argument("--customer-ids", required=True, help="Comma-separated Google Ads account IDs")
    sc.add_argument("--write-enabled", action="store_true")

    sb = sub.add_parser("save-bridge", help="Save 60-second Google Ads Script bridge CSV URL or local folder")
    sb.add_argument("--sheet-csv-url", default="")
    sb.add_argument("--sync-folder", default="")

    sub.add_parser("test", help="Verify Google Ads API credentials live")

    pl = sub.add_parser("pull", help="Pull live daily Campaigns, Search Terms, and Landing Pages into data/live/")
    pl.add_argument("--out-dir", default="data/live")
    pl.add_argument("--days", type=int, default=90)

    ps = sub.add_parser("pull-bridge", help="Ingest a CSV from the 60-second Google Ads Script bridge into data/live/")
    ps.add_argument("--csv-file", default="")
    ps.add_argument("--out-dir", default="data/live")

    args = p.parse_args()

    if args.cmd == "status":
        print(json.dumps(check_status(), indent=2))
        return

    if args.cmd == "save-config":
        cids = [clean_cid(x) for x in args.customer_ids.split(",") if clean_cid(x)]
        if not cids:
            sys.exit("Provide at least one numeric Google Ads customer ID (e.g. 123-456-7890).")
        payload = {
            "client_id": args.client_id.strip(),
            "client_secret": args.client_secret.strip(),
            "refresh_token": args.refresh_token.strip(),
            "developer_token": args.developer_token.strip(),
            "login_customer_id": clean_cid(args.login_customer_id),
            "customer_ids": cids,
            "write_enabled": bool(args.write_enabled),
            "saved_at": datetime.datetime.utcnow().isoformat() + "Z",
        }
        write_secret_json(api_config_path(), payload)
        print(json.dumps({"ok": True, "path": str(api_config_path()), "accounts": len(cids), "write_enabled": payload["write_enabled"]}, indent=2))
        return

    if args.cmd == "save-bridge":
        if not args.sheet_csv_url and not args.sync_folder:
            sys.exit("Provide --sheet-csv-url or --sync-folder.")
        payload = {
            "sheet_csv_url": args.sheet_csv_url.strip(),
            "sync_folder": args.sync_folder.strip(),
            "saved_at": datetime.datetime.utcnow().isoformat() + "Z",
        }
        write_secret_json(bridge_config_path(), payload)
        print(json.dumps({"ok": True, "path": str(bridge_config_path())}, indent=2))
        return

    if args.cmd == "test":
        if not api_config_path().exists():
            sys.exit("Google Ads API is not configured yet. Run save-config first.")
        cfg = json.loads(api_config_path().read_text(encoding="utf-8"))
        tok = refresh_access_token(cfg)
        verified = []
        for cid in cfg.get("customer_ids", []):
            rows = gaql_query(cfg, tok, cid, "SELECT customer.id, customer.descriptive_name, customer.currency_code FROM customer LIMIT 1")
            c = (rows[0].get("customer") if rows else {}) or {}
            verified.append({"id": cid, "name": c.get("descriptiveName", cid), "currency": c.get("currencyCode", "")})
        print(json.dumps({"ok": True, "verified_accounts": verified}, indent=2))
        return

    if args.cmd == "pull":
        if not api_config_path().exists():
            sys.exit("Google Ads API is not configured yet. Use save-config or pull-bridge.")
        cfg = json.loads(api_config_path().read_text(encoding="utf-8"))
        tok = refresh_access_token(cfg)
        pulled = [pull_account_data(cfg, tok, cid, args.out_dir, days=args.days) for cid in cfg.get("customer_ids", [])]
        print(json.dumps({"ok": True, "synced_accounts": pulled}, indent=2))
        return

    if args.cmd == "pull-bridge":
        raw = ""
        if args.csv_file:
            raw = pathlib.Path(args.csv_file).read_text(encoding="utf-8")
        elif bridge_config_path().exists():
            bcfg = json.loads(bridge_config_path().read_text(encoding="utf-8"))
            if bcfg.get("sheet_csv_url"):
                with urllib.request.urlopen(bcfg["sheet_csv_url"], timeout=25) as r:
                    raw = r.read().decode("utf-8", errors="ignore")
            elif bcfg.get("sync_folder"):
                folder = pathlib.Path(bcfg["sync_folder"])
                csvs = sorted(folder.glob("*.csv"))
                if csvs:
                    raw = csvs[-1].read_text(encoding="utf-8")
        if not raw.strip():
            sys.exit("No bridge CSV found. Pass --csv-file or configure save-bridge first.")
        saved = normalize_bridge_csv(raw, args.out_dir)
        print(json.dumps({"ok": True, "synced_accounts": saved}, indent=2))


if __name__ == "__main__":
    main()
