#!/usr/bin/env python3
"""Budget moves with the sums done by code.

A blind test on 5 Dec found an audit's budget table adding to $295 a day where it said $288.
Every budget plan goes through this script, so the daily total, the monthly total and the
gap to the monthly budget are exact, and every move comes with its undo.

Usage:
  python3 budget_plan.py --campaigns campaigns_7d.csv --monthly 9000 \
      --set "Emergency=75" --set "Drain=60" --set "Commercial=15" [--json]

--set takes part of a campaign name and the new daily budget. A campaign it does not name keeps
its budget. Paused or removed campaigns are left out. Google may spend up to 2x a daily budget on
one day, but not more than 30.4x it in a month, so the monthly figure is daily x 30.4.
"""
import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

DAYS = 30.4


def num(v):
    s = re.sub(r"[^\d.\-]", "", str(v or ""))
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def window_days(lines):
    """Days in the export's date line, e.g. "November 25, 2026 - December 1, 2026"."""
    for line in lines[:4]:
        m = re.findall(r"([A-Z][a-z]+ \d{1,2}, \d{4})", line)
        if len(m) == 2:
            try:
                a, b = (datetime.strptime(x, "%B %d, %Y") for x in m)
                return (b - a).days + 1
            except ValueError:
                return None
    return None


def load(path):
    lines = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    load.days = window_days(lines)
    for i, line in enumerate(lines[:15]):
        low = line.lower()
        if "campaign" in low and "budget" in low:
            rows = []
            for r in csv.DictReader(lines[i:]):
                name = (r.get("Campaign") or "").strip()
                if not name or name.lower().startswith("total"):
                    continue
                rows.append(r)
            return rows
    sys.exit("No Campaign and Budget columns found in the first 15 lines.")


def money_sign(given, path):
    """The account's sign: what the agent passed, else the saved account picture, else a sign in the Cost column.
    Before 7 Dec 2026 this printed "$" on a pound account (AX run, Harbourline)."""
    if given is not None:
        return given
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "core"))
        import account
        c = (account.remembered_facts() or {}).get("currency")
        if c:
            return c
    except Exception:
        pass
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")[:4000]
    for sign in ("£", "€", "A$", "C$", "NZ$", "$"):
        if sign in text:
            return sign
    return ""


def main():
    try:  # record every printed figure in the folder's ledger (core/facts.py): answers quote only these
        import importlib.util as _ilu, os as _os
        _sp = _ilu.spec_from_file_location("ppcio_facts", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "..", "core", "facts.py"))
        _fx = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_fx); _fx.capture(__file__)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Budget moves, summed by code, each with its undo")
    ap.add_argument("--campaigns", required=True)
    ap.add_argument("--monthly", type=float, help="The monthly budget the account must stay inside")
    ap.add_argument("--set", action="append", default=[], help='"part of campaign name=new daily budget"')
    ap.add_argument("--currency", default=None, help="the account's money sign (default: the saved account picture, then"
                    " the sign in the Cost column, then none)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="Also write the plan and its undo lines to this file for the owner (no notes for the agent)")
    a = ap.parse_args()
    cur = money_sign(a.currency, a.campaigns)

    rows = load(a.campaigns)
    camps = []
    for r in rows:
        state = (r.get("Campaign state") or r.get("Campaign status") or "enabled").lower()
        if re.search(r"paused|removed", state):
            continue
        camps.append({"campaign": r["Campaign"].strip(), "now": num(r.get("Budget")), "cost": num(r.get("Cost"))})

    errors = []
    for s in a.set:
        if "=" not in s:
            errors.append(f"'{s}' needs the form name=budget")
            continue
        part, val = s.rsplit("=", 1)
        hits = [c for c in camps if re.search(rf"\b{re.escape(part.strip())}", c["campaign"], re.I)]
        exact = [c for c in hits if c["campaign"].lower() == part.strip().lower()]
        hits = exact or hits
        if len(hits) != 1:
            errors.append(f"'{part.strip()}' matches {len(hits)} campaigns: " + (", ".join(c["campaign"] for c in hits) or "none"))
            continue
        hits[0]["new"] = num(val)
    if errors:
        for e in errors:
            print("ERROR: " + e, file=sys.stderr)
        sys.exit(1)

    for c in camps:
        c.setdefault("new", c["now"])
        c["change"] = round(c["new"] - c["now"], 2)
    now = round(sum(c["now"] for c in camps), 2)
    new = round(sum(c["new"] for c in camps), 2)
    res = {
        "campaigns": camps,
        "daily_now": now,
        "daily_new": new,
        "monthly_now": round(now * DAYS, 2),
        "monthly_new": round(new * DAYS, 2),
        "monthly_budget": a.monthly,
        "gap_to_monthly": round(a.monthly - new * DAYS, 2) if a.monthly else None,
        "spent_a_day": round(sum(c["cost"] for c in camps) / load.days, 2) if getattr(load, "days", None) else None,
        # A raise is undone if it does not pay. A cut is not undone back to a losing setting: the audit rule, and an
        # AX run on 7 Dec 2026 where the plan's undo put a 0.18 ROAS campaign back to its old budget.
        "undo": [(f"Set {c['campaign']} back to {cur}{c['now']:,.2f} a day if its cost per result (or ROAS) is worse after 14 days"
                  if c["change"] > 0 else
                  f"Set {c['campaign']} back to {cur}{c['now']:,.2f} a day only if it was at or under target before the cut;"
                  " if it was losing money, the undo is a smaller step, never the old budget")
                 for c in camps if c["change"]],
    }
    if a.json:
        print(json.dumps(res, indent=2))
        return

    buyer = []

    def say(line="", agent=False):
        print(line)
        if not agent:
            buyer.append(line)

    w = max(len(c["campaign"]) for c in camps)
    say(f"{'Campaign':<{w}}  {'Now':>9}  {'New':>9}  {'Change':>9}")
    for c in camps:
        ch = f"{c['change']:+,.2f}" if c["change"] else ""
        say(f"{c['campaign']:<{w}}  {c['now']:>9,.2f}  {c['new']:>9,.2f}  {ch:>9}")
    say(f"{'Total a day':<{w}}  {now:>9,.2f}  {new:>9,.2f}  {new - now:>+9,.2f}")
    say(f"{'A month (x30.4)':<{w}}  {now * DAYS:>9,.2f}  {new * DAYS:>9,.2f}")
    if res["spent_a_day"]:
        say(f"Actually spent: {cur}{res['spent_a_day']:,.2f} a day over the export's {load.days} days "
              f"({cur}{res['spent_a_day'] * DAYS:,.2f} a month). Budgets are a ceiling, not spend.")
        if a.monthly and res["spent_a_day"] * DAYS < a.monthly * 0.85:
            say(f"UNDERSPEND (a note for you; it stays out of --out): at that rate the month spends {cur}{res['spent_a_day'] * DAYS:,.2f} of {cur}{a.monthly:,.2f}"
                  f" ({res['spent_a_day'] * DAYS / a.monthly:.0%}). Say so in the answer, and say which campaign could take"
                  " more at or above target, or that none can.", agent=True)
    if a.monthly:
        gap = a.monthly - new * DAYS
        verdict = "inside" if gap >= 0 else "OVER"
        say(f"\nMonthly budget {cur}{a.monthly:,.2f}: the new plan is {verdict} it by {cur}{abs(gap):,.2f}.")
        if gap < 0:
            say(f"To fit, take {cur}{abs(gap) / DAYS:,.2f} a day off somewhere.")
    if res["undo"]:
        say("\nUndo:")
        for u in res["undo"]:
            say("  - " + u)

    if a.out:
        # The file the owner gets holds the plan and its undo, never a note meant for the agent (AX run 3, 7 Dec
        # 2026: a saved budget plan still said "Say so in the answer").
        Path(a.out).write_text("\n".join(buyer).replace("\n\n", "\n\n") + "\n", encoding="utf-8")
        print(f"\nWrote {a.out} for the owner (the plan and its undo lines).")

if __name__ == "__main__":
    main()
