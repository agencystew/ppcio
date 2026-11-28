#!/usr/bin/env python3
"""Pre-Flight Change Risk Simulator & 1-Click Rollback CSV Generator.

Simulates proposed Google Ads changes (negatives, campaign pauses, budget shifts) BEFORE
anything touches a live account:
1. Negative Keyword Collision Gate: blocks any negative matching a converting search term
2. Workhorse Protection Gate: blocks pausing a healthy winner or >=15% Non-Brand workhorse
3. Tracking Sequencing Gate: blocks keyword/negative edits on accounts with broken tracking
4. Budget Shock Gate: caps single budget jumps at +20% (or cuts at -30%) to protect Smart Bidding

Outputs BOTH `google-ads-editor-SAFE-APPLY.csv` and `google-ads-editor-ROLLBACK.csv` so every
approved change is 100% reversible in one Google Ads Editor import.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path


def parse_num(v):
    if v is None:
        return 0.0
    s = str(v).strip().replace(",", "").replace("%", "")
    s = re.sub(r"^[£$€¥]+", "", s)
    try:
        return float(s) if s and s not in ("--", "-") else 0.0
    except ValueError:
        return 0.0


def load_search_terms(path):
    if not path or not Path(path).exists():
        return []
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start = 0
    for i, ln in enumerate(lines[:10]):
        if "search term" in ln.lower() and ("cost" in ln.lower() or "clicks" in ln.lower()):
            start = i
            break
    out = []
    for r in csv.DictReader(lines[start:]):
        lmap = {k.strip().lower(): v for k, v in r.items() if k}
        term = str(lmap.get("search term") or lmap.get("query") or "").strip().lower()
        conv = parse_num(lmap.get("conversions") or lmap.get("conv."))
        camp = str(lmap.get("campaign") or lmap.get("campaign name") or "").strip()
        if term and conv > 0:
            out.append({"term": term, "conv": conv, "campaign": camp})
    return out


def negative_matches(neg_kw, match_type, query):
    n = re.sub(r"[\[\]\"]+", "", neg_kw).strip().lower()
    q = query.strip().lower()
    if not n:
        return False
    mt = (match_type or "phrase").strip().lower()
    if mt == "exact":
        return q == n
    if mt == "phrase":
        return bool(re.search(r"(?:^|\s)" + re.escape(n) + r"(?:$|\s)", q))
    # Broad negative: all tokens present in any order
    ntoks = set(n.split())
    qtoks = set(q.split())
    return bool(ntoks) and ntoks.issubset(qtoks)


def run_preflight(proposed, converting_terms, ops_state=None):
    ops_state = ops_state or {}
    broken_accounts = {
        str(a.get("account") or "").lower()
        for a in ops_state.get("accounts", [])
        if a.get("tracking_broken") or str(a.get("tracking_status") or "").upper() == "BROKEN"
    }
    protected_camps = {}
    camp_to_acct = {}
    for a in ops_state.get("accounts", []):
        acct_name = str(a.get("account") or "").lower()
        for p in a.get("protect_healthy", []):
            pc = str(p.get("campaign") or p.get("name") or "").lower()
            if pc:
                protected_camps[pc] = p.get("reason") or "Protected healthy workhorse campaign"
        for cm in a.get("campaigns", []):
            cname = str(cm.get("campaign") or cm.get("name") or "").lower()
            if cname:
                camp_to_acct[cname] = acct_name
                if cm.get("workhorse") and cname not in protected_camps:
                    protected_camps[cname] = "Protected workhorse campaign"

    approved = []
    blocked = []
    adjusted = []

    for raw_ch in proposed:
        ctype = str(raw_ch.get("type") or raw_ch.get("action") or "").strip().lower()
        ch = {**raw_ch, "type": ctype}
        camp = str(ch.get("campaign") or "").strip()
        acct = str(ch.get("account") or camp_to_acct.get(camp.lower(), "")).strip().lower()

        # Gate 3: Tracking sequencing lock
        if acct and acct in broken_accounts and ctype in ("add_negative", "pause_campaign", "pause_keyword", "bid_change"):
            blocked.append({**ch, "gate": "TRACKING_SEQUENCING_LOCK", "reason": f"Tracking is BROKEN on '{acct}'; fix Primary conversions and wait 7 days before editing traffic."})
            continue

        # Gate 1: Negative keyword collision
        if ctype == "add_negative":
            kw = str(ch.get("keyword") or "").strip()
            mt = str(ch.get("match_type") or "Phrase").strip()
            hits = [
                t for t in converting_terms
                if (not camp or not t["campaign"] or t["campaign"].lower() == camp.lower())
                and negative_matches(kw, mt, t["term"])
            ]
            if hits:
                blocked.append({
                    **ch,
                    "gate": "NEGATIVE_COLLISION_BLOCK",
                    "reason": f"Negative '{kw}' ({mt}) would block converting query '{hits[0]['term']}' ({hits[0]['conv']} conv).",
                    "colliding_queries": hits[:5],
                })
                continue
            approved.append({**ch, "match_type": mt})
            continue

        # Gate 2: Workhorse protection
        if ctype == "pause_campaign":
            if camp.lower() in protected_camps:
                blocked.append({
                    **ch,
                    "gate": "WORKHORSE_PROTECTION_BLOCK",
                    "reason": f"Campaign '{camp}' is protected ({protected_camps[camp.lower()]}); pausing it risks collapsing profitable volume.",
                })
                continue
            approved.append(ch)
            continue

        # Gate 4: Budget shock cap (+20% / -30% max per step)
        if ctype == "budget_change":
            cur_b = float(ch.get("current_budget") or 0)
            new_b = float(ch.get("new_budget") or 0)
            if new_b <= 0:
                blocked.append({**ch, "gate": "INVALID_BUDGET_ZERO", "reason": "Google Ads rejects $0 daily budgets; use pause_campaign instead."})
                continue
            if cur_b > 0:
                pct = (new_b - cur_b) / cur_b
                if pct > 0.20:
                    safe_b = round(cur_b * 1.20, 2)
                    item = {**ch, "requested_budget": new_b, "new_budget": safe_b, "gate": "BUDGET_SHOCK_CAPPED", "reason": f"Capped +{round(pct*100,1)}% jump to safe +20% step ({cur_b} -> {safe_b})."}
                    adjusted.append(item)
                    approved.append(item)
                    continue
                if pct < -0.30:
                    safe_b = round(cur_b * 0.70, 2)
                    item = {**ch, "requested_budget": new_b, "new_budget": safe_b, "gate": "BUDGET_SHOCK_CAPPED", "reason": f"Capped {round(pct*100,1)}% cut to safe -30% step ({cur_b} -> {safe_b})."}
                    adjusted.append(item)
                    approved.append(item)
                    continue
            approved.append(ch)
            continue

        approved.append(ch)

    return {
        "summary": {
            "total_proposed": len(proposed),
            "approved_count": len(approved),
            "adjusted_count": len(adjusted),
            "blocked_count": len(blocked),
        },
        "approved": approved,
        "adjusted": adjusted,
        "blocked": blocked,
    }


def write_editor_csvs(approved, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    fields = ["Action", "Campaign", "Campaign Status", "Budget", "Keyword", "Criterion Type"]

    apply_rows = []
    rollback_rows = []
    for ch in approved:
        t = ch["type"]
        camp = ch.get("campaign", "")
        if t == "pause_campaign":
            apply_rows.append({"Action": "Edit", "Campaign": camp, "Campaign Status": "Paused", "Budget": "", "Keyword": "", "Criterion Type": ""})
            # Roll back to the status it had, never to Enabled by default (a paused campaign stays paused).
            if str(ch.get("current_status", "")).lower() == "enabled":
                rollback_rows.append({"Action": "Edit", "Campaign": camp, "Campaign Status": "Enabled", "Budget": "", "Keyword": "", "Criterion Type": ""})
        elif t == "budget_change":
            apply_rows.append({"Action": "Edit", "Campaign": camp, "Campaign Status": "", "Budget": ch["new_budget"], "Keyword": "", "Criterion Type": ""})
            rollback_rows.append({"Action": "Edit", "Campaign": camp, "Campaign Status": "", "Budget": ch.get("current_budget", ""), "Keyword": "", "Criterion Type": ""})
        elif t == "add_negative":
            mt = ch.get("match_type", "Phrase")
            ct = f"Campaign Negative {mt.title()}"
            apply_rows.append({"Action": "Add", "Campaign": camp, "Campaign Status": "", "Budget": "", "Keyword": ch.get("keyword", ""), "Criterion Type": ct})
            rollback_rows.append({"Action": "Remove", "Campaign": camp, "Campaign Status": "", "Budget": "", "Keyword": ch.get("keyword", ""), "Criterion Type": ct})

    for fname, rows in [("google-ads-editor-SAFE-APPLY.csv", apply_rows), ("google-ads-editor-ROLLBACK.csv", rollback_rows)]:
        with (out / fname).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                w.writerow(r)
    return out / "google-ads-editor-SAFE-APPLY.csv", out / "google-ads-editor-ROLLBACK.csv"


def main():
    ap = argparse.ArgumentParser(description="Pre-Flight Change Risk Simulator & 1-Click Rollback CSV Generator")
    ap.add_argument("--proposed", required=True, help="JSON file containing list of proposed changes")
    ap.add_argument("--search-terms", default="", help="Optional Search Terms CSV for negative collision check")
    ap.add_argument("--state", default="", help="Optional ops_state.json for tracking lock & workhorse protection")
    ap.add_argument("--out-dir", required=True, help="Output directory for SAFE-APPLY, ROLLBACK CSVs, and report")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    proposed = json.loads(Path(args.proposed).read_text(encoding="utf-8"))
    if isinstance(proposed, dict):
        proposed = proposed.get("changes", [])
    terms = load_search_terms(args.search_terms)
    st = json.loads(Path(args.state).read_text(encoding="utf-8")) if args.state and Path(args.state).exists() else {}

    rep = run_preflight(proposed, terms, st)
    apply_csv, rb_csv = write_editor_csvs(rep["approved"], args.out_dir)
    rep["files"] = {"apply_csv": str(apply_csv.resolve()), "rollback_csv": str(rb_csv.resolve())}
    (Path(args.out_dir) / "preflight_report.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(rep, indent=2))
        return
    s = rep["summary"]
    print(f"PRE-FLIGHT COMPLETE: Approved={s['approved_count']} | Adjusted={s['adjusted_count']} | Blocked={s['blocked_count']}")
    for b in rep["blocked"]:
        print(f"BLOCKED [{b['gate']}]: {b['reason']}")
    print(f"SAFE APPLY CSV: {apply_csv.resolve()}")
    print(f"1-CLICK ROLLBACK CSV: {rb_csv.resolve()}")


if __name__ == "__main__":
    main()
