#!/usr/bin/env python3
"""PPC.io Live Google Ads API Connector, 1-Click Browser OAuth & 60-Second Bridge.

Pure Python 3 standard library client for the Google Ads REST API (v18):
- `auth`: opens Google sign-in in the user's browser on a local callback port,
  catches the code automatically, exchanges it for a refresh token, discovers
  accessible Google Ads accounts automatically, and saves secrets (0600).
- `status` / `test` / `pull`: pulls daily Campaigns, Search Terms, and Landing Pages
  into data/live/<cid>/ so all PPC.io math engines run automatically.
- `save-bridge` / `pull-bridge`: zero-wait 60-second Google Ads Script bridge
  while Google approves an API Developer Token.
"""
import argparse
import csv
import datetime
import http.server
import io
import json
import os
import pathlib
import secrets
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

API_VERSION = "v18"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = f"https://googleads.googleapis.com/{API_VERSION}"
SCOPE_ADS = "https://www.googleapis.com/auth/adwords"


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
        "plain_summary": "No live Google Ads connection set up yet. Connect Google Ads in one browser sign-in or paste the 60-second script bridge so PPC.io can watch your accounts automatically.",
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
                        "Connected via the 60-second Google Ads Script bridge (live daily sync active while Google reviews your API token)."
                    )
        except Exception:
            pass
    return out


def build_oauth_url(client_id, redirect_uri, state):
    params = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE_ADS,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })
    return f"{AUTH_URL}?{params}"


def exchange_code_for_tokens(client_id, client_secret, code, redirect_uri):
    body = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode("utf-8")
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:400]
        raise RuntimeError(f"Could not exchange Google sign-in code (HTTP {e.code}): {detail}")


def list_accessible_customers(access_token, developer_token):
    url = f"{API_BASE}/customers:listAccessibleCustomers"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("developer-token", developer_token)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [clean_cid(r.split("/")[-1]) for r in (data.get("resourceNames") or []) if clean_cid(r)]
    except Exception:
        return []


def run_browser_oauth(client_id, client_secret, developer_token, login_customer_id="", customer_ids="", port=8765, open_browser=True, write_enabled=False):
    state = secrets.token_urlsafe(18)
    redirect_uri = f"http://127.0.0.1:{port}/callback"
    url = build_oauth_url(client_id, redirect_uri, state)
    result = {"code": "", "error": ""}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            got_state = (qs.get("state") or [""])[0]
            if got_state != state:
                result["error"] = "Security state check failed. Please restart sign-in."
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h2>Sign-in verification failed. Please retry from PPC.io.</h2>")
                return
            if "error" in qs:
                result["error"] = (qs.get("error") or ["denied"])[0]
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h2>Google sign-in was cancelled. You can close this tab.</h2>")
                return
            result["code"] = (qs.get("code") or [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<html><body style='font-family:-apple-system,sans-serif;padding:48px;background:#0c0c0e;color:#f5f5fa;'>"
                b"<h2 style='color:#86efac;'>Google Ads connected to PPC.io</h2>"
                b"<p>You can close this tab and go back to your AI chat or PPC.io Studio.</p></body></html>"
            )

    srv = http.server.HTTPServer(("127.0.0.1", port), Handler)
    srv.timeout = 180
    print(f"Open this link to sign into Google Ads (opening browser automatically):\n{url}", flush=True)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    srv.handle_request()
    srv.server_close()

    if result["error"]:
        raise RuntimeError(f"Google sign-in stopped: {result['error']}")
    if not result["code"]:
        raise RuntimeError("Timed out waiting for Google sign-in callback (180s). Run again when ready.")

    toks = exchange_code_for_tokens(client_id, client_secret, result["code"], redirect_uri)
    refresh_token = toks.get("refresh_token") or ""
    if not refresh_token:
        raise RuntimeError("Google did not return a refresh token. Ensure you approved offline access and retry.")
    access_token = toks.get("access_token") or ""

    cids = [clean_cid(x) for x in str(customer_ids or "").split(",") if clean_cid(x)]
    if not cids and access_token and developer_token:
        cids = list_accessible_customers(access_token, developer_token)

    payload = {
        "client_id": client_id.strip(),
        "client_secret": client_secret.strip(),
        "refresh_token": refresh_token.strip(),
        "developer_token": developer_token.strip(),
        "login_customer_id": clean_cid(login_customer_id),
        "customer_ids": cids,
        "write_enabled": bool(write_enabled),
        "saved_at": datetime.datetime.utcnow().isoformat() + "Z",
    }
    write_secret_json(api_config_path(), payload)
    return {"ok": True, "path": str(api_config_path()), "discovered_accounts": cids, "write_enabled": payload["write_enabled"]}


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

    q_camp = f"""
      SELECT
        segments.date,
        customer.descriptive_name,
        campaign.id,
        campaign.name,
        campaign.status,
        campaign.advertising_channel_type,
        campaign_budget.resource_name,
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
            "Account", "Day", "Campaign ID", "Campaign", "Status", "Channel", "Budget",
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
                acct_name, s.get("date", ""), c.get("id", ""), c.get("name", ""), c.get("status", ""),
                c.get("advertisingChannelType", ""), micros_to_currency(cb.get("amountMicros")),
                int(m.get("impressions") or 0), int(m.get("clicks") or 0),
                micros_to_currency(m.get("costMicros")), round(float(m.get("conversions") or 0), 2),
                round(float(m.get("conversionsValue") or 0), 2),
                round(float(m.get("searchBudgetLostImpressionShare") or 0) * 100.0, 1),
                round(float(m.get("searchRankLostImpressionShare") or 0) * 100.0, 1),
            ])

    q_st = f"""
      SELECT
        campaign.name, ad_group.name, search_term_view.search_term,
        metrics.impressions, metrics.clicks, metrics.cost_micros,
        metrics.conversions, metrics.conversions_value
      FROM search_term_view
      WHERE segments.date BETWEEN '{d_start}' AND '{d_end}' AND metrics.cost_micros > 0
      ORDER BY metrics.cost_micros DESC LIMIT 2500
    """
    st_rows = gaql_query(cfg, access_token, cid, q_st)
    with (acct_dir / "search_terms.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Account", "Campaign", "Ad group", "Search term", "Impressions", "Clicks", "Cost", "Conversions", "Conv. value"])
        for r in st_rows:
            c, ag, st_v, m = r.get("campaign") or {}, r.get("adGroup") or {}, r.get("searchTermView") or {}, r.get("metrics") or {}
            w.writerow([
                acct_name, c.get("name", ""), ag.get("name", ""), st_v.get("searchTerm", ""),
                int(m.get("impressions") or 0), int(m.get("clicks") or 0),
                micros_to_currency(m.get("costMicros")), round(float(m.get("conversions") or 0), 2),
                round(float(m.get("conversionsValue") or 0), 2),
            ])

    q_lp = f"""
      SELECT
        campaign.name, landing_page_view.unexpanded_final_url,
        metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.conversions_value
      FROM landing_page_view
      WHERE segments.date BETWEEN '{d_start}' AND '{d_end}' AND metrics.cost_micros > 0
      ORDER BY metrics.cost_micros DESC LIMIT 500
    """
    lp_rows = gaql_query(cfg, access_token, cid, q_lp)
    with (acct_dir / "landing_pages.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Account", "Campaign", "Landing page", "Clicks", "Cost", "Conversions", "Conv. value"])
        for r in lp_rows:
            c, lp_v, m = r.get("campaign") or {}, r.get("landingPageView") or {}, r.get("metrics") or {}
            w.writerow([
                acct_name, c.get("name", ""), lp_v.get("unexpandedFinalUrl", ""),
                int(m.get("clicks") or 0), micros_to_currency(m.get("costMicros")),
                round(float(m.get("conversions") or 0), 2), round(float(m.get("conversionsValue") or 0), 2),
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
    p = argparse.ArgumentParser(description="PPC.io Live Google Ads API, 1-Click Browser OAuth & 60s Bridge")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show current Google Ads connection status")

    au = sub.add_parser("auth", help="Sign into Google Ads in your browser (automatic callback, zero token copy-paste)")
    au.add_argument("--client-id", required=True)
    au.add_argument("--client-secret", required=True)
    au.add_argument("--developer-token", required=True)
    au.add_argument("--login-customer-id", default="")
    au.add_argument("--customer-ids", default="")
    au.add_argument("--port", type=int, default=8765)
    au.add_argument("--no-browser", action="store_true")
    au.add_argument("--write-enabled", action="store_true")

    bu = sub.add_parser("auth-url", help="Print the Google sign-in URL (for testing or headless servers)")
    bu.add_argument("--client-id", required=True)
    bu.add_argument("--port", type=int, default=8765)

    sc = sub.add_parser("save-config", help="Save Google Ads API OAuth credentials securely in ~/.ppcio/secrets/")
    sc.add_argument("--client-id", required=True)
    sc.add_argument("--client-secret", required=True)
    sc.add_argument("--refresh-token", required=True)
    sc.add_argument("--developer-token", required=True)
    sc.add_argument("--login-customer-id", default="")
    sc.add_argument("--customer-ids", required=True)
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
    if args.cmd == "auth-url":
        st = secrets.token_urlsafe(12)
        print(json.dumps({"url": build_oauth_url(args.client_id, f"http://127.0.0.1:{args.port}/callback", st), "state": st}, indent=2))
        return
    if args.cmd == "auth":
        res = run_browser_oauth(
            args.client_id, args.client_secret, args.developer_token,
            args.login_customer_id, args.customer_ids, args.port,
            open_browser=not args.no_browser, write_enabled=args.write_enabled,
        )
        print(json.dumps(res, indent=2))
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
        payload = {"sheet_csv_url": args.sheet_csv_url.strip(), "sync_folder": args.sync_folder.strip(), "saved_at": datetime.datetime.utcnow().isoformat() + "Z"}
        write_secret_json(bridge_config_path(), payload)
        print(json.dumps({"ok": True, "path": str(bridge_config_path())}, indent=2))
        return
    if args.cmd == "test":
        if not api_config_path().exists():
            sys.exit("Google Ads API is not configured yet. Run auth or save-config first.")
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
            sys.exit("Google Ads API is not configured yet.")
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
                csvs = sorted(pathlib.Path(bcfg["sync_folder"]).glob("*.csv"))
                if csvs:
                    raw = csvs[-1].read_text(encoding="utf-8")
        if not raw.strip():
            sys.exit("No bridge CSV found. Pass --csv-file or configure save-bridge first.")
        saved = normalize_bridge_csv(raw, args.out_dir)
        print(json.dumps({"ok": True, "synced_accounts": saved}, indent=2))


if __name__ == "__main__":
    main()
