#!/usr/bin/env python3
"""Full-Funnel CRM Lead-to-Revenue & Offline Conversion (OCT / GCLID) Truth Engine.

Joins Google Ads campaign spend against CRM/Call-Tracking lead stages (Lead -> MQL -> SQL ->
Closed-Won / Spam) to expose Cheap-Junk-Lead traps, identify starved high-close-rate winners,
calculate empirical Offline Conversion Import (OCT) value weights, and emit a valid Google Ads
Offline Conversion Import CSV when GCLIDs are present.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path


def parse_num(v):
    if v is None:
        return 0.0
    s = str(v).strip().replace(",", "").replace("%", "")
    s = re.sub(r"^[£$€¥]+", "", s)
    if not s or s in ("--", "-", "N/A", "nan"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def load_csv(path):
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start = 0
    for i, ln in enumerate(lines[:10]):
        low = ln.lower()
        if sum(1 for k in ("campaign", "cost", "stage", "status", "gclid", "deal", "revenue", "lead") if k in low) >= 2:
            start = i
            break
    out = []
    for r in csv.DictReader(lines[start:]):
        if not r:
            continue
        first = " ".join(str(v or "") for v in list(r.values())[:2]).lower()
        if first.startswith("total"):
            continue
        out.append(r)
    return out


def col(row, names):
    lmap = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        nl = n.lower()
        if nl in lmap and str(lmap[nl] or "").strip():
            return lmap[nl]
    for n in names:
        nl = n.lower()
        for k, v in lmap.items():
            if nl in k and str(v or "").strip():
                return v
    return ""


def norm_stage(raw):
    s = str(raw or "").strip().lower()
    # Junk first: "unqualified", "disqualified" and "not qualified" hold the word "qualified" (review, 28 Nov).
    if any(w in s for w in ("spam", "junk", "disqual", "unqual", "not qualified", "non-qualified", "invalid", "out of area", "wrong number")) or s == "dq":
        return "junk"
    if any(w in s for w in ("won", "closed-won", "closed won", "customer", "booked job", "signed", "sale")):
        return "won"
    if any(w in s for w in ("sql", "qualified", "opportunity", "demo booked", "quote sent", "proposal")):
        return "sql"
    if any(w in s for w in ("mql", "marketing qualified", "engaged", "contacted")):
        return "mql"
    if any(w in s for w in ("spam", "junk", "disqual", "dq", "invalid", "out of area", "wrong number", "unqualified")):
        return "junk"
    return "lead"


def analyze_lead_quality(ads_rows, crm_rows, currency="$", currency_code="USD"):
    ads_by_c = defaultdict(lambda: {"cost": 0.0, "clicks": 0.0, "ads_conv": 0.0})
    for r in ads_rows:
        c = col(r, ["Campaign", "Campaign name"]).strip()
        if not c:
            continue
        ads_by_c[c]["cost"] += parse_num(col(r, ["Cost", "Spend"]))
        ads_by_c[c]["clicks"] += parse_num(col(r, ["Clicks"]))
        ads_by_c[c]["ads_conv"] += parse_num(col(r, ["Conversions", "Conv."]))

    crm_by_c = defaultdict(lambda: {"total": 0, "junk": 0, "mql": 0, "sql": 0, "won": 0, "won_rev": 0.0})
    oct_records = []

    tot_leads = tot_mql = tot_sql = tot_won = 0
    tot_won_rev = 0.0

    for r in crm_rows:
        c = col(r, ["Campaign", "UTM Campaign", "Campaign name"]).strip()
        st = norm_stage(col(r, ["Stage", "Lead Status", "Status", "Disposition"]))
        val = parse_num(col(r, ["Deal Value", "Revenue", "Closed Value", "Value", "Amount"]))
        gclid = col(r, ["GCLID", "Google Click ID", "gclid"]).strip()
        ts = col(r, ["Conversion Time", "Updated At", "Timestamp", "Date", "Created At"]).strip()

        rec = crm_by_c[c or "Unattributed"]
        rec["total"] += 1
        tot_leads += 1
        if st == "junk":
            rec["junk"] += 1
        elif st == "mql":
            rec["mql"] += 1
            tot_mql += 1
        elif st == "sql":
            rec["mql"] += 1
            rec["sql"] += 1
            tot_mql += 1
            tot_sql += 1
        elif st == "won":
            rec["mql"] += 1
            rec["sql"] += 1
            rec["won"] += 1
            rec["won_rev"] += val
            tot_mql += 1
            tot_sql += 1
            tot_won += 1
            tot_won_rev += val

        # Google needs the real conversion time. A row with no date is never uploaded (review, 28 Nov: every row got one fixed date).
        if gclid and st in ("sql", "won") and ts:
            oct_records.append({"gclid": gclid, "stage": st, "time": ts, "actual_val": val})

    avg_deal = round(tot_won_rev / tot_won, 2) if tot_won > 0 else 0.0
    sql_close_rate = (tot_won / tot_sql) if tot_sql > 0 else 0.0
    mql_close_rate = (tot_won / tot_mql) if tot_mql > 0 else 0.0
    oct_weights = {
        "avg_closed_deal": avg_deal,
        "mql_to_won_rate_pct": round(mql_close_rate * 100.0, 1),
        "sql_to_won_rate_pct": round(sql_close_rate * 100.0, 1),
        "recommended_mql_value": round(avg_deal * mql_close_rate, 2) if avg_deal else None,
        "recommended_sql_value": round(avg_deal * sql_close_rate, 2) if avg_deal else None,
        "recommended_won_value": "Actual Deal Value",
    }

    campaigns = []
    all_names = sorted(set(ads_by_c.keys()) | {k for k in crm_by_c.keys() if k != "Unattributed"})
    for name in all_names:
        a = ads_by_c[name]
        m = crm_by_c[name]
        cost = round(a["cost"], 2)
        surface_leads = a["ads_conv"] if a["ads_conv"] > 0 else float(m["total"])
        cpl = round(cost / surface_leads, 2) if surface_leads > 0 else None
        cpql = round(cost / m["sql"], 2) if m["sql"] > 0 else None
        cps = round(cost / m["won"], 2) if m["won"] > 0 else None
        roas = round(m["won_rev"] / cost, 2) if cost > 0 else 0.0
        qual_rate = round((m["sql"] / m["total"]) * 100.0, 1) if m["total"] > 0 else 0.0
        junk_rate = round((m["junk"] / m["total"]) * 100.0, 1) if m["total"] > 0 else 0.0
        campaigns.append({
            "campaign": name,
            "cost": cost,
            "surface_leads": round(surface_leads, 1),
            "surface_cpl": cpl,
            "crm_leads": m["total"],
            "junk_leads": m["junk"],
            "junk_rate_pct": junk_rate,
            "sqls": m["sql"],
            "qualified_rate_pct": qual_rate,
            "cost_per_sql": cpql,
            "closed_won": m["won"],
            "cost_per_sale": cps,
            "closed_revenue": round(m["won_rev"], 2),
            "true_revenue_roas": roas,
        })

    flags = []
    with_cpql = [c for c in campaigns if c["cost_per_sql"] is not None and c["surface_cpl"] is not None and c["cost"] >= 200]
    if len(with_cpql) >= 2:
        cheapest_cpl = min(with_cpql, key=lambda x: x["surface_cpl"])
        best_cpql = min(with_cpql, key=lambda x: x["cost_per_sql"])
        if cheapest_cpl["campaign"] != best_cpql["campaign"] and cheapest_cpl["cost_per_sql"] > best_cpql["cost_per_sql"] * 1.4:
            flags.append(
                f"CHEAP_JUNK_LEAD_TRAP: '{cheapest_cpl['campaign']}' looks cheapest in Google Ads ({currency}{cheapest_cpl['surface_cpl']:.2f} CPL) "
                f"but costs {currency}{cheapest_cpl['cost_per_sql']:.2f}/SQL ({cheapest_cpl['qualified_rate_pct']}% qualified, {cheapest_cpl['junk_rate_pct']}% junk), "
                f"whereas '{best_cpql['campaign']}' looks pricier ({currency}{best_cpql['surface_cpl']:.2f} CPL) yet delivers {currency}{best_cpql['cost_per_sql']:.2f}/SQL "
                f"({best_cpql['qualified_rate_pct']}% qualified, {best_cpql['true_revenue_roas']:.2f}x true ROAS). Reallocate from junk to winner and feed SQL values back via OCT."
            )
    for c in campaigns:
        if c["cost"] >= 500 and c["crm_leads"] >= 5 and c["sqls"] == 0:
            flags.append(f"ZERO_SQL_BLEEDER: '{c['campaign']}' spent {currency}{c['cost']:,.0f} across {c['crm_leads']} CRM leads with 0 SQLs ({c['junk_rate_pct']}% junk).")

    # Fill empirical SQL value on GCLID OCT rows
    sql_val_default = oct_weights["recommended_sql_value"] or 0.0
    oct_rows_ready = []
    for rec in oct_records:
        oct_rows_ready.append({
            "Google Click ID": rec["gclid"],
            "Conversion Name": "CRM Closed Won" if rec["stage"] == "won" else "CRM Qualified SQL",
            "Conversion Time": rec["time"],
            "Conversion Value": rec["actual_val"] if (rec["stage"] == "won" and rec["actual_val"] > 0) else sql_val_default,
            "Conversion Currency": currency_code,
        })

    return {
        "currency": currency,
        "summary": {
            "total_cost": round(sum(c["cost"] for c in campaigns), 2),
            "total_crm_leads": tot_leads,
            "total_sqls": tot_sql,
            "total_closed_won": tot_won,
            "total_closed_revenue": round(tot_won_rev, 2),
            "blended_cost_per_sql": round(sum(c["cost"] for c in campaigns) / tot_sql, 2) if tot_sql > 0 else None,
            "blended_revenue_roas": round(tot_won_rev / sum(c["cost"] for c in campaigns), 2) if sum(c["cost"] for c in campaigns) > 0 else 0.0,
        },
        "oct_value_blueprint": oct_weights,
        "oct_ready_rows_count": len(oct_rows_ready),
        "campaigns": sorted(campaigns, key=lambda x: (x["cost_per_sql"] is None, x["cost_per_sql"] or 1e9)),
        "flags": flags,
        "_oct_rows": oct_rows_ready,
    }


def write_oct_csv(oct_rows, out_path):
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        f.write("Parameters:TimeZone=UTC\n")
        w = csv.DictWriter(f, fieldnames=["Google Click ID", "Conversion Name", "Conversion Time", "Conversion Value", "Conversion Currency"])
        w.writeheader()
        for r in oct_rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser(description="CRM Lead-to-Revenue & Offline Conversion (OCT) Truth Engine")
    ap.add_argument("--ads", required=True, help="Google Ads Campaign CSV")
    ap.add_argument("--crm", required=True, help="CRM / Call-Tracking Lead Stages CSV")
    ap.add_argument("--currency", default="$")
    ap.add_argument("--currency-code", default="USD")
    ap.add_argument("--oct-out", default="", help="Optional output path for Google Ads Offline Conversion Import CSV")
    ap.add_argument("--out", default="", help="Optional output JSON report path")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    res = analyze_lead_quality(load_csv(args.ads), load_csv(args.crm), args.currency, args.currency_code)
    oct_rows = res.pop("_oct_rows", [])
    if args.oct_out and oct_rows:
        write_oct_csv(oct_rows, args.oct_out)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(res, indent=2))
        return

    c = res["currency"]
    s = res["summary"]
    w = res["oct_value_blueprint"]
    print(f"Total Spend: {c}{s['total_cost']:,.0f} | CRM Leads: {s['total_crm_leads']} | SQLs: {s['total_sqls']} | Won: {s['total_closed_won']} ({c}{s['total_closed_revenue']:,.0f}, {s['blended_revenue_roas']:.2f}x true ROAS)")
    if w["recommended_sql_value"]:
        print(f"OCT Value Blueprint: Avg Deal {c}{w['avg_closed_deal']:,.0f} | SQL Close Rate {w['sql_to_won_rate_pct']}% -> Set SQL OCT Value = {c}{w['recommended_sql_value']:,.2f}")
    for f in res["flags"]:
        print(f"FLAG: {f}")
    if args.oct_out and oct_rows:
        print(f"OCT Import CSV written ({len(oct_rows)} GCLID rows): {Path(args.oct_out).resolve()}")


if __name__ == "__main__":
    main()
