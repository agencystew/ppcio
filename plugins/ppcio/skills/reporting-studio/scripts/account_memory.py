#!/usr/bin/env python3
"""Shared Cross-Studio Institutional Account Memory Hub (.ppcio/memory/<slug>.json).

Unifies verified facts from Reporting Studio (facts.json), Agency OS Studio (ops_state.json),
Cross-Channel CFO MER (mer_report.json), and CRM Lead Quality (lead_quality.json) into one
persistent account memory file, and optionally exports a concise `analytics-summary.md` directly
into Landing Page Studio (`landing-pages/<site>/data/analytics-summary.md`) so every Studio shares
the same live ground truth and team rejection memory with zero re-explaining.
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "account").lower()).strip("-") or "account"


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8")) if p and Path(p).exists() else None


def merge_memory(mem_path, account, facts=None, ops_state=None, mer=None, lq=None, reject_note=""):
    mem_path.parent.mkdir(parents=True, exist_ok=True)
    mem = json.loads(mem_path.read_text(encoding="utf-8")) if mem_path.exists() else {
        "account": account,
        "updated_at": "",
        "brand_isolated": False,
        "tracking_broken": False,
        "protected_winners": [],
        "converting_non_brand_terms": [],
        "lp_leaks": [],
        "rejected_advice": [],
        "snapshots": {},
    }
    mem["account"] = account or mem.get("account") or "Account"
    mem["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if facts:
        mem["brand_isolated"] = True
        mem["snapshots"]["reporting"] = {
            "week": facts.get("_week"),
            "period": facts.get("period"),
            "safety_hold": facts.get("safety_hold"),
            "non_brand_cpa": facts.get("non_brand", {}).get("current", {}).get("cpa"),
            "non_brand_conversions": facts.get("non_brand", {}).get("current", {}).get("conversions"),
            "pacing_status": facts.get("pacing", {}).get("status"),
            "pacing_pct": facts.get("pacing", {}).get("pacing_pct"),
        }
        terms = [t["term"] for t in facts.get("search_terms", {}).get("converting_non_brand", [])[:10]]
        if terms:
            mem["converting_non_brand_terms"] = terms

    if ops_state:
        matched = [a for a in ops_state.get("accounts", []) if a["account"].lower() == mem["account"].lower()]  # never another client's data (review, 28 Nov)
        if matched:
            a = matched[0]
            mem["tracking_broken"] = bool(a.get("tracking_broken"))
            mem["protected_winners"] = [p["campaign"] for p in a.get("protect_healthy", [])]
            mem["lp_leaks"] = a.get("lp_leak_campaigns", [])
            mem["snapshots"]["ops"] = {
                "state": a.get("state"),
                "break_reasons": a.get("break_reasons", []),
                "reclaimable_waste_est": a.get("opportunities", {}).get("reclaimable_waste_est"),
            }

    if mer:
        mem["snapshots"]["mer_cfo"] = {
            "verdict": mer.get("verdict"),
            "blended_mer": mer.get("bank_account_truth", {}).get("blended_mer"),
            "amer": mer.get("bank_account_truth", {}).get("acquisition_mer_amer"),
            "overclaim_dollars": mer.get("bank_account_truth", {}).get("overclaim_dollars"),
            "halo_detected": mer.get("halo_check", {}).get("halo_detected"),
        }

    if lq:
        mem["snapshots"]["lead_quality"] = {
            "blended_cost_per_sql": lq.get("summary", {}).get("blended_cost_per_sql"),
            "recommended_sql_oct_value": lq.get("oct_value_blueprint", {}).get("recommended_sql_value"),
            "flags": lq.get("flags", []),
        }

    if reject_note:
        mem["rejected_advice"].append({"at": mem["updated_at"][:10], "note": reject_note.strip()})

    mem_path.write_text(json.dumps(mem, indent=2) + "\n", encoding="utf-8")
    return mem


def write_lp_context(mem, out_md):
    lines = [f"# Connected Paid-Media & Forensic Memory: {mem['account']}", ""]
    if mem.get("tracking_broken"):
        lines.append("- **ALERT:** Conversion tracking is currently flagged BROKEN in Agency OS Studio. Verify Primary tags before launching LP experiments.")
    if mem.get("converting_non_brand_terms"):
        lines.append("- **Top converting Non-Brand search terms (match headline & screen one to these):** " + ", ".join(f"`{t}`" for t in mem["converting_non_brand_terms"][:6]))
    if mem.get("lp_leaks"):
        for lp in mem["lp_leaks"]:
            lines.append(f"- **Post-click LP leak flagged:** `{lp['campaign']}` ({lp['ctr_pct']}% CTR but only {lp['cvr_pct']}% CVR across {lp['clicks']} clicks).")
    rep = mem.get("snapshots", {}).get("reporting")
    if rep:
        lines.append(f"- **Latest verified reporting ({rep.get('period')}):** Non-Brand CPA {rep.get('non_brand_cpa')}, Pacing {rep.get('pacing_status')} ({rep.get('pacing_pct')}%).")
    mer = mem.get("snapshots", {}).get("mer_cfo")
    if mer:
        lines.append(f"- **Cross-Channel CFO MER:** Verdict `{mer.get('verdict')}`, Blended MER `{mer.get('blended_mer')}x`, aMER `{mer.get('amer')}x`, Meta Halo `{mer.get('halo_detected')}`.")
    lq = mem.get("snapshots", {}).get("lead_quality")
    if lq:
        lines.append(f"- **CRM Lead Quality:** Cost/SQL `{lq.get('blended_cost_per_sql')}`, Recommended SQL OCT Value `{lq.get('recommended_sql_oct_value')}`.")
    if mem.get("protected_winners"):
        lines.append("- **Protect First (winning campaigns):** " + ", ".join(mem["protected_winners"]))
    if mem.get("rejected_advice"):
        lines.append("- **Previously rejected advice (do not repeat):** " + "; ".join(x["note"] for x in mem["rejected_advice"][-5:]))
    p = Path(out_md)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Shared Cross-Studio Institutional Account Memory Hub")
    ap.add_argument("--account", required=True)
    ap.add_argument("--memory-dir", default=".ppcio/memory")
    ap.add_argument("--facts", default="")
    ap.add_argument("--state", default="")
    ap.add_argument("--mer", default="")
    ap.add_argument("--lead-quality", default="")
    ap.add_argument("--reject", default="")
    ap.add_argument("--export-lp-summary", default="", help="Optional path like landing-pages/<site>/data/analytics-summary.md")
    args = ap.parse_args()

    mem_path = Path(args.memory_dir) / f"{slugify(args.account)}.json"
    mem = merge_memory(
        mem_path,
        args.account,
        facts=read_json(args.facts),
        ops_state=read_json(args.state),
        mer=read_json(args.mer),
        lq=read_json(args.lead_quality),
        reject_note=args.reject,
    )
    if args.export_lp_summary:
        write_lp_context(mem, args.export_lp_summary)
    print(f"SHARED MEMORY UPDATED: {mem_path.resolve()}")


if __name__ == "__main__":
    main()
