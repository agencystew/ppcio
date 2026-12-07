#!/usr/bin/env python3
"""Deterministic Google Ads 90-day causal audit engine (zero dependencies).

Computes Brand vs. Non-Brand split, expected_leads < 2 noise floors, wasted spend,
PMax brand-padding red flags, fragmentation risk, and healthy campaigns to PROTECT.
"""
import argparse
import os
import csv
import json
import re
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "core"))
import campaign_rules as cr  # noqa: E402  the same rules as ops_engine.py


def parse_num(val):
    if val is None:
        return 0.0
    s = str(val).strip()
    if not s or s in ("--", "—", "N/A", "n/a", "-"):
        return 0.0
    if s.startswith("<"):
        m = re.search(r"[\d.]+", s)
        return float(m.group(0)) / 2.0 if m else 0.0
    if s.startswith(">"):
        m = re.search(r"[\d.]+", s)
        return float(m.group(0)) if m else 0.0
    s = re.sub(r"[^\d.\-]", "", s)
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def window_days(lines):
    """Days covered by a UI export, from its date line ("September 3, 2026 - December 1, 2026"). None if absent."""
    from datetime import datetime
    for line in lines:
        m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})\s*[-\u2013]\s*([A-Z][a-z]+ \d{1,2}, \d{4})", line)
        if m:
            try:
                a, b = (datetime.strptime(x, "%B %d, %Y") for x in m.groups())
            except ValueError:
                try:
                    a, b = (datetime.strptime(x, "%b %d, %Y") for x in m.groups())
                except ValueError:
                    return None
            return (b - a).days + 1
    return None


def load_gads_csv(path):
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    header_idx = 0
    for i, line in enumerate(lines[:15]):
        low = line.lower()
        if ("campaign" in low or "keyword" in low or "search term" in low) and (
            "cost" in low or "clicks" in low or "impr" in low
        ):
            header_idx = i
            break
    global WINDOW_DAYS
    WINDOW_DAYS = window_days(lines[:header_idx])
    reader = csv.DictReader(lines[header_idx:])
    rows = []
    for r in reader:
        if not r:
            continue
        first_val = next((str(v).strip() for v in r.values() if v is not None), "")
        if not first_val or first_val.lower().startswith("total"):
            continue
        rows.append({(k or "").strip(): (v or "").strip() for k, v in r.items()})
    return rows


WINDOW_DAYS = None


def col(row, candidates):
    low_map = {k.lower(): v for k, v in row.items()}
    for c in candidates:
        if c.lower() in low_map:
            return low_map[c.lower()]
    for k, v in low_map.items():
        for c in candidates:
            if c.lower() in k:
                return v
    return ""


# 28 Nov: figures print without a currency sign. The export does not say the currency, and a GBP account read "$".
def money(row, candidates):
    """A cost or budget. An API export names it cost_micros or amount_micros: 1,000,000 micros = 1 unit."""
    low_map = {k.lower(): v for k, v in row.items()}
    for c in candidates:
        for k, v in low_map.items():
            if c.lower() == k or c.lower() in k:
                n = parse_num(v)
                return n / 1_000_000 if "micros" in k else n
    return 0.0


is_brand = cr.is_brand
is_pmax = cr.is_pmax


def analyze(rows, brand_pattern="", target_cpa=None, target_roas=None, window_days=None):
    camps = []
    for r in rows:
        name = col(r, ["Campaign", "Campaign name"])
        if not name:
            continue
        status = col(r, ["Campaign state", "Status", "State"]) or "Enabled"
        ctype = col(r, ["Campaign type", "Channel type"])
        bid = col(r, ["Bid strategy type", "Bid strategy"])
        cost = money(r, ["Cost", "Spend"])
        clicks = parse_num(col(r, ["Clicks"]))
        impr = parse_num(col(r, ["Impr.", "Impressions"]))
        conv = parse_num(col(r, ["Conversions", "Conv."]))
        val = parse_num(col(r, ["Conv. value", "Conversion value", "Revenue"]))
        budget = money(r, ["Budget", "Daily budget", "amount_micros"])
        is_share = parse_num(col(r, ["Search impr. share", "Search IS"]))
        lost_bud = parse_num(col(r, ["Search lost IS (budget)", "Lost IS (budget)"]))
        lost_rank = parse_num(col(r, ["Search lost IS (rank)", "Lost IS (rank)"]))
        if cost == 0 and clicks == 0 and conv == 0:
            continue
        cpa = (cost / conv) if conv > 0 else None
        # With a ROAS target the export carries sales value, so no value on real spend is ROAS 0, not "unknown".
        roas = (val / cost) if (cost > 0 and (val > 0 or target_roas)) else None
        cvr = (conv / clicks) if clicks > 0 else 0.0
        ctr = (clicks / impr) if impr > 0 else 0.0
        cpc = (cost / clicks) if clicks > 0 else 0.0
        camps.append({
            "campaign": name,
            "status": status,
            "type": ctype,
            "bid_strategy": bid,
            "is_brand": is_brand(name, brand_pattern),
            "is_pmax": is_pmax(name, ctype),
            "cost": cost,
            "clicks": clicks,
            "impressions": impr,
            "conversions": conv,
            "conv_value": val,
            "budget": budget,
            "cpa": cpa,
            "roas": roas,
            "cvr": cvr,
            "ctr": ctr,
            "cpc": cpc,
            "search_is": is_share,
            "lost_is_budget": lost_bud,
            "lost_is_rank": lost_rank,
        })

    def summarize(items):
        cost = sum(x["cost"] for x in items)
        clicks = sum(x["clicks"] for x in items)
        conv = sum(x["conversions"] for x in items)
        val = sum(x["conv_value"] for x in items)
        return {
            "campaigns": len(items),
            "cost": round(cost, 2),
            "clicks": int(round(clicks)),
            "conversions": round(conv, 2),
            "conv_value": round(val, 2),
            "cpa": round(cost / conv, 2) if conv > 0 else None,
            "roas": round(val / cost, 2) if (cost > 0 and val > 0) else None,
            "cvr_pct": round((conv / clicks) * 100, 2) if clicks > 0 else 0.0,
            "cpc": round(cost / clicks, 2) if clicks > 0 else 0.0,
        }

    total = summarize(camps)
    # The brand pattern rules live in core/campaign_rules.py, shared with ops_engine.py.
    use_pattern, brand_note = cr.brand_note([c["campaign"] for c in camps], brand_pattern)
    for c in camps:
        c["is_brand"] = cr.is_brand(c["campaign"], use_pattern)
    brand_sum = summarize([c for c in camps if c["is_brand"]])
    nonbrand_items = [c for c in camps if not c["is_brand"]]
    nonbrand_sum = summarize(nonbrand_items)
    nb_cvr = (nonbrand_sum["conversions"] / nonbrand_sum["clicks"]) if nonbrand_sum["clicks"] > 0 else 0.0
    effective_target, _ = cr.target_for(target_cpa, nonbrand_sum["cpa"], total["cpa"])

    flags = [brand_note] if brand_note else []
    protect = []
    waste_candidates = []
    noise_campaigns = []

    # Account-level sanity checks
    if total["conversions"] < 10:
        flags.append(f"FEW_DATA: Only {total['conversions']} total conversions in export; treat CPA/ROAS splits as directional only.")
    if nonbrand_sum["cvr_pct"] > 25.0 and nonbrand_sum["clicks"] >= 50:
        flags.append(
            f"TRACKING_INFLATION_SUSPECT: Non-Brand CVR is {nonbrand_sum['cvr_pct']}% across {nonbrand_sum['clicks']} clicks. "
            "Check Primary conversions for page views, button clicks, or 5-second calls before touching bids."
        )
    if brand_sum["cost"] > 0 and nonbrand_sum["cpa"] and total["cpa"]:
        distortion = ((nonbrand_sum["cpa"] - total["cpa"]) / nonbrand_sum["cpa"]) * 100
        if distortion >= 15:
            flags.append(
                f"BRAND_MASKING_DISTORTION: Blended CPA is {total['cpa']} but true Non-Brand CPA is {nonbrand_sum['cpa']} "
                f"(Brand hides {distortion:.1f}% of acquisition cost)."
            )

    enabled_nb = [c for c in nonbrand_items if "paused" not in c["status"].lower() and c["cost"] > 0]
    # 5 Dec: a 7-day export was judged against a monthly floor and called fragmented. Scale to 30 days first.
    if len(enabled_nb) >= 5 and nonbrand_sum["conversions"] > 0:
        avg_conv_per_camp = nonbrand_sum["conversions"] / len(enabled_nb) * (30.0 / window_days if window_days else 1.0)
        per = "per 30 days" if window_days else "in this export (no date line found: check it covers about 30 days)"
        if avg_conv_per_camp < 15:
            flags.append(
                f"OVER_FRAGMENTATION: {len(enabled_nb)} active Non-Brand campaigns average only {avg_conv_per_camp:.1f} conversions each {per} "
                "(Smart Bidding learns poorly under about 15 a month per campaign)."
            )

    # A budget-limited campaign that beats target is where rescued money goes, once waste is cut (never move 1).
    for c in nonbrand_items:
        if c["lost_is_budget"] >= 20 and c["cpa"] is not None and c["cpa"] <= effective_target and c["conversions"] >= 3:
            flags.append(
                f"BUDGET_LIMITED_WINNER: '{c['campaign']}' loses {c['lost_is_budget']:.0f}% of its searches to budget at CPA {c['cpa']:.2f} "
                f"(target {effective_target:.2f}). Move money here from the waste below; do not raise the account budget first."
            )

    # Search-only figures, for judging Performance Max against.
    search_nb = [c for c in nonbrand_items if not c["is_pmax"]]
    s_cost = sum(c["cost"] for c in search_nb)
    s_conv = sum(c["conversions"] for c in search_nb)
    s_val = sum(c["conv_value"] for c in search_nb)
    search_cpa = s_cost / s_conv if s_conv else None
    search_roas = s_val / s_cost if (s_cost and s_val) else None

    for c in camps:
        expected_leads = c["clicks"] * (nb_cvr if not c["is_brand"] else (total["cvr_pct"] / 100.0))
        c["expected_leads"] = round(expected_leads, 2)

        if c["is_pmax"]:
            # 5 Dec, a test run: a lead-gen PMax at a third of the Search cost per lead (brand searches and button
            # taps) passed the old 15% CVR test and landed on the PROTECT list. PMax is never protected unchecked.
            cheap = (search_cpa and c["cpa"] and c["cpa"] < 0.6 * search_cpa) or \
                    (search_roas and c["roas"] and c["roas"] > 1.5 * search_roas) or \
                    (c["roas"] and c["roas"] >= 5.0) or (c["cvr"] >= 0.15 and c["clicks"] >= 40)
            vs = (f"CPA {c['cpa']:.2f} vs {search_cpa:.2f} on non-brand Search" if (c["cpa"] and search_cpa)
                  else f"ROAS {c['roas']}, CVR {c['cvr']*100:.1f}%")
            flags.append(
                f"PMAX_BRAND_AUDIT_NEEDED: '{c['campaign']}' ({vs}) "
                + ("looks too good to be true. " if cheap else "")
                + "Strip brand searches and check which conversion actions it counts before trusting or protecting it."
            )

        # The verdict comes from core/campaign_rules.py, the same function ops_engine.py calls.
        verdict, _ = cr.judge(c, effective_target, nb_cvr, target_roas, brand_cvr=total["cvr_pct"] / 100.0)
        cpa_txt = f"{c['cpa']:.2f}" if c["cpa"] is not None else "none"
        if verdict == "brand":
            protect.append({"campaign": c["campaign"], "reason": f"Brand capture ({c['cost']:.0f} spend, {c['conversions']:.1f} conv, CPA {cpa_txt})"})
        elif verdict == "noise":
            noise_campaigns.append({
                "campaign": c["campaign"],
                "cost": round(c["cost"], 2),
                "clicks": int(c["clicks"]),
                "expected_leads": round(expected_leads, 2),
            })
        elif verdict == "waste":
            w = {"campaign": c["campaign"], "cost": round(c["cost"], 2), "clicks": int(c["clicks"]),
                 "conversions": round(c["conversions"], 2), "cpa": round(c["cpa"], 2) if c["cpa"] else None}
            if c["conversions"] == 0:
                w["issue"] = f"Zero conversions on {c['cost']:.2f} ({c['clicks']:.0f} clicks, expected {expected_leads:.1f} leads)"
            elif target_roas and c["roas"] is not None and c["roas"] < target_roas * 0.75:
                w["roas"] = round(c["roas"], 2)
                w["issue"] = f"ROAS {c['roas']:.2f}x is >25% below target {target_roas:.2f}x on {c['cost']:.2f} spend"
            else:
                w["issue"] = f"CPA {c['cpa']:.2f} is {((c['cpa']/effective_target)-1)*100:.0f}% above target {effective_target:.2f}"
            waste_candidates.append(w)
        elif verdict in ("protect", "close"):
            headroom = f", {c['lost_is_budget']:.0f}% Lost IS (Budget)" if c["lost_is_budget"] >= 15 else ""
            word = "Healthy winner" if verdict == "protect" else "Close to target, leave it running"
            protect.append({
                "campaign": c["campaign"],
                "reason": f"{word} ({c['cost']:.0f} spend, {c['conversions']:.1f} conv, CPA {cpa_txt}{headroom})",
            })

    waste_candidates.sort(key=lambda x: x["cost"], reverse=True)
    return {
        "total": total,
        "brand": brand_sum,
        "non_brand": nonbrand_sum,
        "target_cpa_used": round(effective_target, 2),
        "flags": flags,
        "waste_candidates": waste_candidates,
        "protect_healthy": protect,
        "small_sample_noise": noise_campaigns,
    }


def apply_crm(res, ads_rows, crm_path, brand_pattern=""):
    """Judge campaigns by the leads the CRM kept, not by Google's count.

    The CRM check lives in the Pro skill lead-gen-quality. Without it, the audit says so
    and keeps Google's count, so the reader knows which number the verdicts rest on."""
    here = os.path.dirname(os.path.abspath(__file__))
    engine = os.path.join(here, "..", "..", "lead-gen-quality", "scripts")
    try:  # a plugin update puts the stub back: fetch the full skill with the saved key first
        import pro_fetch
        pro_fetch.ensure("lead-gen-quality")
    except ImportError:
        pass
    if not os.path.exists(os.path.join(engine, "lead_quality_engine.py")):
        res["crm"] = None
        res["flags"].insert(0, "CRM_NOT_READ: a CRM file was given, but the lead-gen-quality skill is not installed "
                               "beside this one. Every verdict below uses Google's conversion count.")
        return res
    sys.path.insert(0, engine)
    import lead_quality_engine as lq
    crm_rows = lq.load_csv(crm_path)
    lq_res = lq.analyze_lead_quality(ads_rows, crm_rows, brand_pattern=brand_pattern)
    lq_res.pop("_oct_rows", None)
    by_name = {c["campaign"]: c for c in lq_res["campaigns"]}
    res["crm"] = {"summary": lq_res["summary"], "campaigns": lq_res["campaigns"]}

    # Tracking comes first: a cut made on fake leads is a cut made blind.
    res["flags"] = lq_res["flags"] + res["flags"]

    keep = []
    for p in res["protect_healthy"]:
        c = by_name.get(p["campaign"])
        if c and c["crm_leads"] >= 5 and c["sqls"] == 0:
            res["waste_candidates"].append({
                "campaign": p["campaign"], "cost": c["cost"], "clicks": None,
                "conversions": c["surface_leads"], "cpa": None,
                "issue": (f"Google counts {c['surface_leads']:.0f} conversions, but the CRM holds {c['crm_leads']} leads "
                          f"and 0 qualified ({c['junk_rate_pct']}% junk). It only looks healthy."),
            })
        elif c and c["surface_leads"] >= 10 and c["surface_leads"] > 1.5 * c["crm_leads"]:
            p["reason"] += (f". Check first: Google counts {c['surface_leads']:.0f} conversions, "
                            f"the CRM {c['crm_leads']} leads")
            keep.append(p)
        else:
            keep.append(p)
    res["protect_healthy"] = keep
    res["waste_candidates"].sort(key=lambda x: x["cost"], reverse=True)
    return res


def main():
    try:  # record every printed figure in the folder's ledger (core/facts.py): answers quote only these
        import importlib.util as _ilu, os as _os
        _sp = _ilu.spec_from_file_location("ppcio_facts", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "..", "core", "facts.py"))
        _fx = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_fx); _fx.capture(__file__)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Deterministic Google Ads causal audit engine")
    ap.add_argument("--campaigns", required=True, help="Campaigns CSV export path")
    ap.add_argument("--brand", default="", help="Regex pattern matching brand campaign names")
    ap.add_argument("--target-cpa", type=float, default=None, help="Target CPA")
    ap.add_argument("--target-roas", type=float, default=None, help="Target ROAS (e.g. 3.5)")
    ap.add_argument("--account", default=None, help="Account name, for the memory file in chat apps")
    ap.add_argument("--crm", default="", help="CRM or call-tracking export with a Campaign and a Stage column. Needs the lead-gen-quality skill")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    rows = load_gads_csv(args.campaigns)
    if not rows:
        print("ERROR: No campaign rows parsed from CSV.", file=sys.stderr)
        sys.exit(1)

    res = analyze(rows, args.brand, args.target_cpa, args.target_roas, WINDOW_DAYS)
    if args.crm:
        res = apply_crm(res, rows, args.crm, args.brand)
    if args.json:
        print(json.dumps(res, indent=2))
        return

    t, b, nb = res["total"], res["brand"], res["non_brand"]
    print("=== ACCOUNT SUMMARY (BRAND VS NON-BRAND) ===")
    print(f"Total     : {t['campaigns']} camps | Cost {t['cost']:,.2f} | Clicks {t['clicks']:,} | Conv {t['conversions']} | CPA {t['cpa']} | ROAS {t['roas']} | CVR {t['cvr_pct']}%")
    print(f"Brand     : {b['campaigns']} camps | Cost {b['cost']:,.2f} | Clicks {b['clicks']:,} | Conv {b['conversions']} | CPA {b['cpa']} | ROAS {b['roas']} | CVR {b['cvr_pct']}%")
    print(f"Non-Brand : {nb['campaigns']} camps | Cost {nb['cost']:,.2f} | Clicks {nb['clicks']:,} | Conv {nb['conversions']} | CPA {nb['cpa']} | ROAS {nb['roas']} | CVR {nb['cvr_pct']}%")

    if WINDOW_DAYS:
        print(f"Window    : {WINDOW_DAYS} days (from the export's date line)")
    if res.get("crm"):
        cs = res["crm"]["summary"]
        print(f"CRM       : {cs['total_crm_leads']} leads | {cs['total_sqls']} qualified | {cs['total_closed_won']} won | cost per qualified lead {cs['blended_cost_per_sql']}")
    if res["flags"]:
        print("\n=== CRITICAL SYSTEM FLAGS ===")
        for f in res["flags"]:
            print(f"  - {f}")

    print("\n=== TOP WASTE / UNDERPERFORMING CAMPAIGNS (BY SPEND) ===")
    if not res["waste_candidates"]:
        print("  None above threshold.")
    for w in res["waste_candidates"]:
        print(f"  - {w['campaign']}: {w['cost']:,.2f} | {w['issue']}")

    print("\n=== HEALTHY CAMPAIGNS TO PROTECT (DO NOT BREAK) ===")
    if not res["protect_healthy"]:
        print("  None confirmed yet.")
    for p in res["protect_healthy"]:
        print(f"  - {p['campaign']}: {p['reason']}")

    if res["small_sample_noise"]:
        print("\n=== SMALL-SAMPLE NOISE (HOLD OFF - EXPECTED LEADS < 2 OR < 20 CLICKS) ===")
        for n in res["small_sample_noise"]:
            print(f"  - {n['campaign']}: {n['cost']:,.2f}, {n['clicks']} clicks, expected_leads={n['expected_leads']}")
    _remember(args, res)


def _remember(args, res):
    """In a chat app, save the facts and the top findings to ppcio-memory.md (core/account.py)."""
    core = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "core")
    sys.path.insert(0, core)
    try:
        import account as acct
    except ImportError:
        return
    found = list(res["flags"][:2]) + [f"{w['campaign']}: {w['issue']}" for w in res["waste_candidates"][:2]]
    acct.chat_autosave(account=args.account, job="Audit", findings=found,
                       facts={"brand_terms": acct.brand_terms(args.brand) if args.brand else None,
                              "target_cpa": args.target_cpa, "target_roas": args.target_roas})


if __name__ == "__main__":
    main()
