"""One command per job: runs every PPC.io step in order and prints one brief.

AX bench, 7 Dec 2026: 18 of 22 cold agents wrote their own Python to stitch the kit's scripts together, and each
stitched them differently (one skipped the lag check, one ran the miner without the brand). This runs them in
the order the skills ask, from one set of account facts, in the work folder so every figure lands in the figure
ledger (core/facts.py), and saves each step's output under .ppcio/runs/<job>/ (never a buyer file).

  python3 run_job.py monday|waste|audit|drop|report --dir . --account "Name" --brand "word[,word]"
        [--target-cpa 120 | --target-roas 4 --margin 0.4 [--vat 0.2]] [--targets "Implants=250"]
        [--budget 40000] [--currency A$] [--month 2026-11]

Facts you leave out are looked up in the folder's saved account (account.py); a value nobody confirmed is
used and printed as an assumption. Then read the brief top to bottom: the steps' output, then the tools for the rest.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

CORE = pathlib.Path(__file__).resolve().parent
SK = CORE.parent / "skills"


def find(d, *pats, exclude=()):
    """The first file matching the first pattern that matches any file (pattern order is priority)."""
    files = sorted(pathlib.Path(d).glob("*.csv"))
    for x in pats:
        for p in files:
            n = p.name.lower()
            if re.search(x, n) and not any(re.search(e, n) for e in exclude):
                return p.name
    return None


def find_all(d, pat, exclude=()):
    return [p.name for p in sorted(pathlib.Path(d).glob("*.csv"))
            if re.search(pat, p.name.lower()) and not any(re.search(e, p.name.lower()) for e in exclude)]


def same_window(d, name, pat):
    """A file matching pat that covers the same days as name (both end _90d, say), else None."""
    m = re.search(r"(\d+d)", name or "")
    return find(d, pat + r".*" + m.group(1)) if m else None


def working_target(d, campaigns, brand):
    """No target given: the account's own non-brand cost per conversion over the campaigns file, as an assumption."""
    try:
        sys.path.insert(0, str(CORE))
        from check_figures import read_export  # skips Google's title rows
        _, rows = read_export(pathlib.Path(d) / campaigns)
    except Exception:  # noqa: BLE001
        return None, ""
    words = [w.strip().lower() for w in (brand or "").split(",") if w.strip()] + ["brand"]
    num = lambda v: float(re.sub(r"[^\d.\-]", "", str(v or "")) or 0)
    cost = conv = 0.0
    for r in rows:
        name = (r.get("Campaign") or r.get("Campaign name") or "").lower()
        if not name or name.startswith("total") or any(w in name for w in words):
            continue
        cost += num(r.get("Cost")); conv += num(r.get("Conversions") or r.get("Conv."))
    if not conv:
        return None, ""
    v = round(cost / conv, 2)
    return v, (f"working target cost per result = {v:,.2f} (assumed: the account's own non-brand cost {cost:,.2f}"
                f" / {conv:,.1f} conversions in {campaigns}; replace it with the owner's real target)")


def saved_facts(d, account):
    sys.path.insert(0, str(CORE))
    try:
        import account as acct
        return acct.remembered_facts(account=account) or {}
    except Exception:  # noqa: BLE001
        return {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("job", choices=["monday", "waste", "audit", "drop", "report"])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--account", default="")
    ap.add_argument("--brand", default="")
    ap.add_argument("--target-cpa", type=float)
    ap.add_argument("--target-roas", type=float)
    ap.add_argument("--margin", type=float)
    ap.add_argument("--vat", type=float)
    ap.add_argument("--targets", default="")
    ap.add_argument("--budget", type=float)
    ap.add_argument("--currency", default="")
    ap.add_argument("--month", default="")
    ap.add_argument("--label", default="", help="What a result is (enquiry, booking, sale)")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.dir).resolve()
    os.chdir(d)
    mem = saved_facts(d, a.account or None)
    assumed = []

    def fact(name, given, key):
        if given not in (None, ""):
            return given
        v = mem.get(key)
        if v not in (None, "", []):
            assumed.append(f"{name} = {v} (from the saved account" + ("" if mem.get(f"{key}_confirmed", True) else ", not confirmed") + ")")
            return v
        return None
    brand = fact("brand", a.brand, "brand_terms")
    if isinstance(brand, list):
        brand = ",".join(brand)
    tcpa = fact("target cost per result", a.target_cpa, "target_cpa")
    troas = fact("target ROAS", a.target_roas, "target_roas")
    margin = fact("margin", a.margin, "margin")
    budget = fact("monthly budget", a.budget, "budget")
    cur = fact("currency", a.currency, "currency") or ""

    files = {
        "daily": find(d, r"daily"),
        "campaigns": find(d, r"campaigns?_90", r"campaigns?_30", r"campaign"),
        "terms": find(d, r"search[_-]?terms", exclude=(r"pmax",)),
        "changes": find(d, r"change"),
        "pmax_terms": find(d, r"pmax.*search"),
        "pmax_channels": find(d, r"pmax.*channel"),
        "lag": find(d, r"days?_to_conv", r"lag"),
        "crm": find(d, r"crm|leads"),
    }
    shop = bool(troas or margin)
    if not (tcpa or troas) and files["campaigns"] and a.job in ("waste", "monday", "audit"):
        tcpa, why = working_target(d, files["campaigns"], brand)
        if tcpa:
            assumed.append(why)
            try:
                sys.path.insert(0, str(CORE))
                import facts as _fx
                _fx.record([(tcpa, f"{tcpa:,.2f}", why)], "run_job.py working target")
            except Exception:  # noqa: BLE001
                pass
    job = a.job
    runs = d / ".ppcio" / "runs" / job
    runs.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    steps = []
    acct_flag = ["--account", a.account] if a.account else []

    steps.append(("account", [py, str(CORE / "account.py"), "status"]))
    if job == "drop" and files["daily"]:
        c = [py, str(SK / "conversion-lag-check/scripts/lag_check.py"), "--daily", files["daily"]]
        c += (["--lag", files["lag"]] if files["lag"] else []) + (["--brand", brand] if brand else [])
        c += (["--target-cpa", str(tcpa)] if tcpa else []) + (["--currency", cur] if cur else [])
        steps.append(("lag check", c))
    if job in ("monday", "waste", "audit", "drop"):
        c = [py, str(SK / "weekly-pulse/scripts/weekly_triage.py"), "--dir", "."] + acct_flag
        c += (["--brand", brand] if brand else []) + (["--currency", cur] if cur else [])
        c += (["--target-roas", str(troas)] if troas else []) + (["--margin", str(margin)] if margin else [])
        c += (["--vat", str(a.vat)] if a.vat else []) + (["--target-cpa", str(tcpa)] if tcpa and not shop else [])
        c += (["--targets", a.targets] if a.targets else []) + (["--budget", str(budget)] if budget else [])
        steps.append(("Monday check", c))
    if job == "report" and files["daily"]:
        c = [py, str(SK / "reporting-studio/scripts/build_facts.py"), "--daily", files["daily"]]
        c += (["--search-terms", files["terms"]] if files["terms"] else []) + (["--changes", files["changes"]] if files["changes"] else [])
        c += ["--client", a.account or "Client"] + (["--brand", brand] if brand else [])
        c += (["--budget", str(budget)] if budget else []) + (["--currency", cur] if cur else [])
        c += (["--conversion-label", a.label] if a.label else []) + (["--month", a.month] if a.month else [])
        c += ["--out", str(runs / "facts.json")]
        steps.append(("report facts", c))
    if files["daily"]:
        c = [py, str(CORE / "change_impact.py"), "--dir", "."] + (["--brand", brand.split(",")[0]] if brand else [])
        c += (["--currency", cur] if cur else []) + (["--shop"] if shop else [])
        steps.append(("what each change did", c))
    if job == "audit" and files["campaigns"]:
        c = [py, str(SK / "ppc-strategic-audit/scripts/audit_engine.py"), "--campaigns", files["campaigns"]] + acct_flag
        c += (["--brand", brand.replace(",", "|")] if brand else []) + (["--target-roas", str(troas)] if troas else [])
        c += (["--target-cpa", str(tcpa)] if tcpa and not shop else []) + (["--crm", files["crm"]] if files["crm"] else [])
        steps.append(("audit engine", c))
    if job == "audit" and shop and margin:
        c = [py, str(SK / "ppc-strategic-audit/scripts/shop_profit.py"), "--dir", ".", "--margin", str(margin)]
        c += (["--vat", str(a.vat)] if a.vat else []) + (["--brand", brand] if brand else [])
        c += (["--currency", cur] if cur else []) + (["--target-roas", str(troas)] if troas else [])
        steps.append(("shop profit", c))
    if job == "audit" and files["pmax_terms"] and brand:
        c = [py, str(SK / "pmax-health-check/scripts/pmax_check.py"), "--search-terms", files["pmax_terms"],
             "--brand-pattern", brand.replace(",", "|")] + (["--currency", cur] if cur else [])
        pcamps = same_window(d, files["pmax_terms"], r"^campaign")  # same days as the terms, or none
        c += (["--campaigns", pcamps] if pcamps else []) + (["--channels", files["pmax_channels"]] if files["pmax_channels"] else [])
        c += (["--gross-margin", str(margin)] if margin else []) + (["--target-cpa", str(tcpa)] if tcpa and not shop else [])
        steps.append(("Performance Max", c))
    if job in ("waste", "monday", "audit") and files["terms"]:
        c = [py, str(SK / "search-term-miner/scripts/st_miner.py"), files["terms"],
             "--negatives-out", str(runs / "draft-negatives.txt")]
        c += (["--target-roas", str(troas)] if troas else []) + (["--target-cpa", str(tcpa)] if tcpa and not shop else [])
        c += (["--exclude-campaign", "brand"])
        if a.targets:
            for t in a.targets.split(","):
                c += ["--campaign-target", t.strip()]
        steps.append(("search terms", c))

    print(f"=== {job.upper()} BRIEF for {a.account or 'this account'}  (folder {d.name}) ===")
    if assumed:
        print("Assumed (label each one as an assumption in the answer): " + "; ".join(assumed))
    missing = [n for n, v in (("brand words", brand), ("target", tcpa or troas)) if not v]
    if missing:
        print("Not known: " + ", ".join(missing) + ". Work them out from the data, label them as assumptions in the"
              " answer, and pass them to this runner again.")
    for i, (name, cmd) in enumerate(steps, 1):
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=d)
        out = (r.stdout or "") + (("\n" + r.stderr.strip()) if r.returncode and r.stderr else "")
        (runs / f"{i:02d}-{re.sub(r'[^a-z]+', '-', name.lower()).strip('-')}.txt").write_text(out)
        print(f"\n##### STEP {i}: {name.upper()}" + ("" if r.returncode in (0, 1) else f"  (exit {r.returncode})"))
        print(out.rstrip())
    if job != "report" and files["daily"]:
        # The Pro brief page (core/pro_brief.py): proof charts and fixes the owner can open.
        c = [py, str(CORE / "pro_brief.py"), "--dir", ".", "--job", job, "--account", a.account or "", "--open"]
        for flag, v in (("--brand", brand), ("--target-cpa", tcpa), ("--target-roas", troas), ("--margin", margin),
                        ("--budget", budget), ("--currency", cur)):
            if v not in (None, ""):
                c += [flag, str(v)]
        r = subprocess.run(c, capture_output=True, text=True, cwd=d)
        print("\n##### " + ((r.stdout or "").strip() or "PRO BRIEF: not built (" + (r.stderr or "").strip()[-200:] + ")"))
    _your_part(job, files, runs, a, d)
    return 0


def _your_part(job, files, runs, a, d):
    acct = re.sub(r"[^a-z0-9]+", "-", (a.account or "account").lower()).strip("-")
    pc = SK / "ppc-playbooks/scripts/plan_check.py"
    sim = SK / "search-term-miner/scripts/simulate_negatives.py"
    guards = SK / "ppc-playbooks/scripts/negative_guards.py"
    fx = CORE / "facts.py"
    rs = SK / "reporting-studio"
    # Every keyword export: a quality-score file can miss whole campaigns, and then plan_check cannot see that a
    # broken negative blocks them (AX run 12 held the most urgent fix that way).
    kws = ",".join(sorted(find_all(d, r"keyword", exclude=(r"negative",)), key=lambda n: "search_keyword" not in n))
    negs = find(d, r"negative")
    steps = []
    if job in ("waste", "monday", "audit") and files["terms"]:
        steps.append(f"Negatives: a draft is in {runs / 'draft-negatives.txt'}. The simulator shows what each one would"
                     " block, and the guards flag brand, service and place words:\n"
                     f"   python3 \"{sim}\" {files['terms']} <negatives.txt>" + (f" --keywords {kws.split(',')[0]}" if kws else "")
                     + f"\n   python3 \"{guards}\" --negatives <negatives.txt>" + (f" --names \"{a.brand}\"" if a.brand else ""))
    if job == "report":
        slug = acct
        steps.append(f"Report page: the fields render_dashboard reads are in {rs / 'steps/build-lean.md'};"
                     f" month_plan.py lands a plan on budget. Render with python3 \"{SK / 'client-report-dashboard/scripts/render_dashboard.py'}\""
                     f" reports/{slug}/report-data.json --out reports/{slug}/final/page.html, shoot it with"
                     f" node \"{rs / 'scripts/studio_board.cjs'}\" shot <page.html> <dir>, and verify_report.py checks its money figures.")
    hist = f" --history {files['changes']}" if files["changes"] else ""
    terms = f" --terms {files['terms']}" if files["terms"] else ""
    camps = f" --campaigns {files['campaigns']}" if files["campaigns"] else ""
    kwf = f" --keywords {kws}" if kws else ""
    negf = f" --negatives {negs}" if negs else ""
    pc_cmd = (f"python3 \"{pc}\" --changes {acct}-changes.csv{hist}{terms}{kwf}{camps}{negf}"
              f" --write-editor {acct}-editor.csv --answer answer.md")
    steps.append(f"Changes: if you propose changes, a CSV with Editor columns (plus Action, Reason, Check day, Undo)"
                 " can be checked against the account's recent history and searches, and turned into an Editor import:\n   " + pc_cmd)
    steps.append(f"Figures: every figure the steps printed is in .ppcio/facts.json. For one they did not print:"
                 f" python3 \"{fx}\" sum <export.csv> --col Cost [--where \"Campaign~X\"] [--from --to] [--per Conversions]."
                 f" Before handing over, python3 \"{fx}\" check . <your answer> <every file you hand over> lists any figure no script"
                 " printed; it prints FIGURES OK when every figure traces to the data.")
    if job != "report" and files["daily"]:
        steps.append(f"Brief page: the page built above can take the files you hand over and refresh its figures:"
                     f" python3 \"{CORE / 'pro_brief.py'}\" --dir . --job {job} --account \"{a.account or '<name>'}\" --answer answer.md <files>")
    print("\n##### TOOLS FOR THE REST")
    print("The steps above are saved in .ppcio/runs/" + job + "/ (working files). What matters, what to do and how"
          " to say it is your call; these tools are here if they help.")
    for t in steps:
        print("- " + t)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
