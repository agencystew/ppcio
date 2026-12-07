"""One command per job: runs every PPC.io step in order and prints one brief.

AX bench, 7 Dec 2026: 18 of 22 cold agents wrote their own Python to stitch the kit's scripts together, and each
stitched them differently (one skipped the lag check, one ran the miner without the brand). This runs them in
the order the skills ask, from one set of account facts, in the work folder so every figure lands in the figure
ledger (core/facts.py), and saves each step's output under .ppcio/runs/<job>/ (never a buyer file).

  python3 run_job.py monday|waste|audit|drop|report --dir . --account "Name" --brand "word[,word]"
        [--target-cpa 120 | --target-roas 4 --margin 0.4 [--vat 0.2]] [--targets "Implants=250"]
        [--budget 40000] [--currency A$] [--month 2026-11]

Facts you leave out are looked up in the folder's saved account (account.py); a value nobody confirmed is
used and printed as an assumption. Then read the brief top to bottom: the steps' output, then YOUR PART.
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
WORDS = {"monday": 450, "waste": 700, "audit": 1200, "drop": 300}


def find(d, *pats, exclude=()):
    for p in sorted(pathlib.Path(d).glob("*.csv")):
        n = p.name.lower()
        if any(re.search(x, n) for x in pats) and not any(re.search(x, n) for x in exclude):
            return p.name
    return None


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
             "--brand-pattern", brand.replace(",", "|")]
        c += (["--campaigns", files["campaigns"]] if files["campaigns"] else []) + (["--channels", files["pmax_channels"]] if files["pmax_channels"] else [])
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
        print("Using saved facts: " + "; ".join(assumed))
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
    _your_part(job, files, runs, a, d)
    return 0


def _your_part(job, files, runs, a, d):
    acct = re.sub(r"[^a-z0-9]+", "-", (a.account or "account").lower()).strip("-")
    pc = SK / "ppc-playbooks/scripts/plan_check.py"
    sim = SK / "search-term-miner/scripts/simulate_negatives.py"
    fx = CORE / "facts.py"
    kw = find(d, r"keyword")
    print("\n##### YOUR PART")
    print("The steps above are saved in .ppcio/runs/" + job + "/ (working files, not for the owner).")
    print("1. Judge: decide what matters most and in what order, from the figures above. Quote them as printed.")
    if job in ("waste", "monday", "audit") and files["terms"]:
        print(f"2. Negatives: start from {runs / 'draft-negatives.txt'}; cut any that hold a service, a place they"
              " serve or the brand. Then check them until it prints Checks: PASS:\n"
              f"   python3 \"{sim}\" {files['terms']} <your negatives.txt>" + (f" --keywords {kw}" if kw else ""))
    if job in ("waste", "monday", "audit", "report"):
        print(f"3. Changes: write {acct}-changes.csv (one row per change, in order: Editor columns plus Action, Reason,"
              f" List, Check day, Undo), then:\n   python3 \"{pc}\" --changes {acct}-changes.csv"
              f" --write-editor {acct}-editor.csv --answer answer.md")
    print(f"4. A figure no step printed: python3 \"{fx}\" sum <export.csv> --col Cost [--where \"Campaign~X\"]"
          " [--from YYYY-MM-DD --to YYYY-MM-DD] [--per Conversions], or calc \"<a> - <b>\" --label \"...\". Never your own sums.")
    limit = WORDS.get(job)
    print(f"5. Write answer.md" + (f" (under about {limit} words; the detail goes in the files)" if limit else "")
          + ", then run until it prints FIGURES OK:\n"
          f"   python3 \"{fx}\" check . answer.md <every other file you hand over>")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
