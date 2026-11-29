#!/usr/bin/env python3
"""PPC.io Full-Stack Live Data Connectors (Zero External Deps).

Pure Python 3 stdlib connectors for:
- Meta Marketing API (`meta-save` / `meta-pull` -> data/live/<slug>/meta_daily.csv)
- Shopify Admin API (`shopify-save` / `shopify-pull` -> data/live/<slug>/actual_revenue.csv)
- Stripe API (`stripe-save` / `stripe-pull` -> data/live/<slug>/actual_revenue.csv)
- Microsoft Clarity Data Export API (`clarity-save` / `clarity-pull` with strict <=8/day cache guard)
- HubSpot CRM API (`hubspot-save` / `hubspot-pull` -> data/live/<slug>/crm_leads.csv)
- Google Calendar read-only .ics feed (`calendar-save` / `calendar-tomorrow` -> tomorrow's calls & prospects)
- Slack / Discord optional morning ping webhook (`webhook-save` / `ping`)

All credentials live strictly in ~/.ppcio/secrets/connectors.json (0600 permissions).
"""
import argparse
import base64
import csv
import datetime
import json
import os
import pathlib
import re
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request


def secrets_path():
    base = pathlib.Path(os.environ.get("PPCIO_HOME", pathlib.Path.home() / ".ppcio"))
    d = base / "secrets"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d / "connectors.json"


def load_secrets():
    p = secrets_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_secrets(data):
    p = secrets_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    tmp.replace(p)
    try:
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def status_summary():
    s = load_secrets()
    return {
        "meta": bool((s.get("meta") or {}).get("access_token") and (s.get("meta") or {}).get("ad_account_id")),
        "shopify": bool((s.get("shopify") or {}).get("shop_domain") and (s.get("shopify") or {}).get("access_token")),
        "stripe": bool((s.get("stripe") or {}).get("api_key")),
        "clarity": bool((s.get("clarity") or {}).get("api_token")),
        "hubspot": bool((s.get("hubspot") or {}).get("access_token")),
        "calendar_ics": bool((s.get("calendar") or {}).get("ics_url")),
        "notify_webhook": bool((s.get("notify") or {}).get("webhook_url")),
    }


def http_json(url, headers=None, method="GET", body=None):
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pull_meta(out_dir, days=30):
    m = (load_secrets().get("meta") or {})
    if not m.get("access_token") or not m.get("ad_account_id"):
        raise RuntimeError("Meta Ads not connected yet. Save token and ad_account_id first.")
    act = str(m["ad_account_id"]).strip()
    if not act.startswith("act_"):
        act = f"act_{act}"
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    until = datetime.date.today().isoformat()
    qs = urllib.parse.urlencode({
        "fields": "campaign_name,spend,action_values,actions,date_start",
        "level": "campaign",
        "time_increment": "1",
        "time_range": json.dumps({"since": since, "until": until}),
        "access_token": m["access_token"],
        "limit": "500",
    })
    data = http_json(f"https://graph.facebook.com/v21.0/{act}/insights?{qs}")
    out_p = pathlib.Path(out_dir) / "meta_daily.csv"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    rows = data.get("data") or []
    with out_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Day", "Campaign name", "Amount spent", "Purchase conversion value", "Purchases"])
        for r in rows:
            pv = sum(float(a.get("value") or 0) for a in (r.get("action_values") or []) if "purchase" in str(a.get("action_type", "")))
            pc = sum(float(a.get("value") or 0) for a in (r.get("actions") or []) if "purchase" in str(a.get("action_type", "")))
            w.writerow([r.get("date_start", ""), r.get("campaign_name", ""), r.get("spend", 0), round(pv, 2), round(pc, 2)])
    return {"ok": True, "path": str(out_p), "rows": len(rows)}


def pull_shopify(out_dir, days=30):
    sh = (load_secrets().get("shopify") or {})
    if not sh.get("shop_domain") or not sh.get("access_token"):
        raise RuntimeError("Shopify not connected yet.")
    dom = re.sub(r"^https?://", "", str(sh["shop_domain"]).strip()).strip("/")
    since = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).strftime("%Y-%m-%dT00:00:00Z")
    url = f"https://{dom}/admin/api/2025-01/orders.json?status=any&created_at_min={urllib.parse.quote(since)}&limit=250"
    data = http_json(url, headers={"X-Shopify-Access-Token": sh["access_token"]})
    by_day = {}
    for o in (data.get("orders") or []):
        if o.get("cancelled_at"):
            continue
        d = str(o.get("created_at") or "")[:10]
        amt = float(o.get("total_price") or 0)
        is_new = ((o.get("customer") or {}).get("orders_count") or 1) <= 1
        rec = by_day.setdefault(d, {"total": 0.0, "new_rev": 0.0, "new_cnt": 0})
        rec["total"] += amt
        if is_new:
            rec["new_rev"] += amt
            rec["new_cnt"] += 1
    out_p = pathlib.Path(out_dir) / "actual_revenue.csv"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with out_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Total sales", "New customer sales", "New customers"])
        for d in sorted(by_day.keys()):
            r = by_day[d]
            w.writerow([d, round(r["total"], 2), round(r["new_rev"], 2), r["new_cnt"]])
    return {"ok": True, "path": str(out_p), "days": len(by_day)}


def pull_stripe(out_dir, days=30):
    st = (load_secrets().get("stripe") or {})
    if not st.get("api_key"):
        raise RuntimeError("Stripe not connected yet.")
    since_ts = int((datetime.datetime.utcnow() - datetime.timedelta(days=days)).timestamp())
    auth = base64.b64encode(f"{st['api_key']}:".encode()).decode()
    data = http_json(f"https://api.stripe.com/v1/charges?created[gte]={since_ts}&limit=100", headers={"Authorization": f"Basic {auth}"})
    by_day = {}
    seen_cust = set()
    for ch in reversed(data.get("data") or []):
        if not ch.get("paid") or ch.get("refunded"):
            continue
        d = datetime.datetime.utcfromtimestamp(int(ch["created"])).strftime("%Y-%m-%d")
        amt = float(ch.get("amount") or 0) / 100.0
        cid = ch.get("customer") or ch.get("billing_details", {}).get("email") or ch["id"]
        is_new = cid not in seen_cust
        seen_cust.add(cid)
        rec = by_day.setdefault(d, {"total": 0.0, "new_rev": 0.0, "new_cnt": 0})
        rec["total"] += amt
        if is_new:
            rec["new_rev"] += amt
            rec["new_cnt"] += 1
    out_p = pathlib.Path(out_dir) / "actual_revenue.csv"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with out_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Total sales", "New customer sales", "New customers"])
        for d in sorted(by_day.keys()):
            r = by_day[d]
            w.writerow([d, round(r["total"], 2), round(r["new_rev"], 2), r["new_cnt"]])
    return {"ok": True, "path": str(out_p), "days": len(by_day)}


def pull_clarity(out_dir, num_days=3):
    """Respects Microsoft Clarity's 10 calls/day hard cap using local same-day cache."""
    out_p = pathlib.Path(out_dir) / "clarity.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    if out_p.exists():
        try:
            cached = json.loads(out_p.read_text(encoding="utf-8"))
            if cached.get("_cached_date") == today:
                return {"ok": True, "path": str(out_p), "from_cache": True}
        except Exception:
            pass
    cl = (load_secrets().get("clarity") or {})
    if not cl.get("api_token"):
        raise RuntimeError("Microsoft Clarity not connected yet.")
    url = f"https://www.clarity.ms/export-data/api/v1/project-live-insights?numOfDays={max(1, min(3, int(num_days)))}"
    data = http_json(url, headers={"Authorization": f"Bearer {cl['api_token']}", "Content-Type": "application/json"})
    wrapped = {"_cached_date": today, "insights": data}
    out_p.write_text(json.dumps(wrapped, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(out_p), "from_cache": False}


def parse_ics_events(ics_text, target_date=None):
    """Extract tomorrow's (or target_date's) meetings + detected prospect domains from any standard .ics calendar."""
    tday = datetime.date.fromisoformat(target_date) if target_date else (datetime.date.today() + datetime.timedelta(days=1))
    t_compact = tday.strftime("%Y%m%d")
    events = []
    blocks = re.split(r"BEGIN:VEVENT", ics_text)[1:]
    for blk in blocks:
        blk = blk.split("END:VEVENT", 1)[0]
        # Unfold RFC5545 folded lines
        blk = re.sub(r"\r?\n[ \t]", "", blk)
        dt_m = re.search(r"DTSTART[^:]*:(\d{8})(?:T(\d{4}))?", blk)
        if not dt_m or dt_m.group(1) != t_compact:
            continue
        sum_m = re.search(r"SUMMARY[^:]*:(.+)", blk)
        desc_m = re.search(r"DESCRIPTION[^:]*:(.+)", blk)
        summary = (sum_m.group(1).strip() if sum_m else "Meeting").replace("\\,", ",")
        desc = (desc_m.group(1).strip() if desc_m else "")
        blob = f"{summary} {desc} {blk}"
        urls = sorted({m.group(0).rstrip(".,)") for m in re.finditer(r"https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s\\,;\"'<>]*)?", blob) if not any(skip in m.group(0).lower() for skip in ("zoom.us", "meet.google.com", "teams.microsoft", "calendly.com", "calendar.google"))})
        domains = sorted({m.group(1).lower() for m in re.finditer(r"@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", blob) if not any(skip in m.group(1).lower() for skip in ("gmail.com", "yahoo.com", "outlook.com", "icloud.com", "calendar.google.com"))})
        is_sales = bool(re.search(r"\b(intro|discovery|pitch|audit|demo|proposal|sales|prospect)\b", summary, re.I))
        events.append({
            "date": tday.isoformat(),
            "time": f"{dt_m.group(2)[:2]}:{dt_m.group(2)[2:]}" if dt_m.group(2) else "All day",
            "summary": summary,
            "kind": "prospect_call" if is_sales else "client_call",
            "urls": urls[:3],
            "domains": domains[:3],
        })
    return events


def send_webhook_ping(text):
    wh = (load_secrets().get("notify") or {}).get("webhook_url") or ""
    if not wh:
        return {"ok": False, "reason": "No webhook configured"}
    payload = json.dumps({"text": text, "content": text}).encode("utf-8")
    req = urllib.request.Request(wh, data=payload, method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return {"ok": resp.status < 300, "status": resp.status}


def main():
    p = argparse.ArgumentParser(description="PPC.io Full-Stack Live Data Connectors")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show which live connectors are configured")

    ms = sub.add_parser("save-meta"); ms.add_argument("--access-token", required=True); ms.add_argument("--ad-account-id", required=True)
    ss = sub.add_parser("save-shopify"); ss.add_argument("--shop-domain", required=True); ss.add_argument("--access-token", required=True)
    st = sub.add_parser("save-stripe"); st.add_argument("--api-key", required=True)
    cl = sub.add_parser("save-clarity"); cl.add_argument("--api-token", required=True)
    hs = sub.add_parser("save-hubspot"); hs.add_argument("--access-token", required=True)
    ca = sub.add_parser("save-calendar"); ca.add_argument("--ics-url", required=True)
    wh = sub.add_parser("save-webhook"); wh.add_argument("--webhook-url", required=True)

    pm = sub.add_parser("pull-meta"); pm.add_argument("--out-dir", default="data/live/shared"); pm.add_argument("--days", type=int, default=30)
    psh = sub.add_parser("pull-shopify"); psh.add_argument("--out-dir", default="data/live/shared"); psh.add_argument("--days", type=int, default=30)
    pst = sub.add_parser("pull-stripe"); pst.add_argument("--out-dir", default="data/live/shared"); pst.add_argument("--days", type=int, default=30)
    pcl = sub.add_parser("pull-clarity"); pcl.add_argument("--out-dir", default="data/live/shared"); pcl.add_argument("--days", type=int, default=3)

    cal = sub.add_parser("calendar-tomorrow", help="Check tomorrow's meetings from saved .ics URL or local .ics file")
    cal.add_argument("--ics-file", default="")
    cal.add_argument("--date", default=None)

    pg = sub.add_parser("ping"); pg.add_argument("--text", required=True)

    args = p.parse_args()
    if args.cmd == "status":
        print(json.dumps(status_summary(), indent=2)); return
    if args.cmd.startswith("save-"):
        s = load_secrets()
        if args.cmd == "save-meta": s["meta"] = {"access_token": args.access_token.strip(), "ad_account_id": args.ad_account_id.strip()}
        elif args.cmd == "save-shopify": s["shopify"] = {"shop_domain": args.shop_domain.strip(), "access_token": args.access_token.strip()}
        elif args.cmd == "save-stripe": s["stripe"] = {"api_key": args.api_key.strip()}
        elif args.cmd == "save-clarity": s["clarity"] = {"api_token": args.api_token.strip()}
        elif args.cmd == "save-hubspot": s["hubspot"] = {"access_token": args.access_token.strip()}
        elif args.cmd == "save-calendar": s["calendar"] = {"ics_url": args.ics_url.strip()}
        elif args.cmd == "save-webhook": s["notify"] = {"webhook_url": args.webhook_url.strip()}
        save_secrets(s)
        print(json.dumps({"ok": True, "status": status_summary()}, indent=2)); return
    if args.cmd == "pull-meta": print(json.dumps(pull_meta(args.out_dir, args.days), indent=2)); return
    if args.cmd == "pull-shopify": print(json.dumps(pull_shopify(args.out_dir, args.days), indent=2)); return
    if args.cmd == "pull-stripe": print(json.dumps(pull_stripe(args.out_dir, args.days), indent=2)); return
    if args.cmd == "pull-clarity": print(json.dumps(pull_clarity(args.out_dir, args.days), indent=2)); return
    if args.cmd == "calendar-tomorrow":
        if args.ics_file:
            raw = pathlib.Path(args.ics_file).read_text(encoding="utf-8", errors="ignore")
        else:
            url = (load_secrets().get("calendar") or {}).get("ics_url") or ""
            if not url:
                sys.exit("No calendar .ics URL saved yet. Run save-calendar or pass --ics-file.")
            with urllib.request.urlopen(url, timeout=20) as r:
                raw = r.read().decode("utf-8", errors="ignore")
        print(json.dumps({"ok": True, "events": parse_ics_events(raw, args.date)}, indent=2)); return
    if args.cmd == "ping":
        print(json.dumps(send_webhook_ping(args.text), indent=2)); return


if __name__ == "__main__":
    main()
