"""The figure ledger: every number an answer may use comes from a script, never from the agent's own sums.

Blind judges cap an answer at 6 for one wrong figure, and by round 11 of the cold-agent bench (7 Dec 2026)
every such cap came from arithmetic the agent did by hand: a conversion count miscopied (25.3 for 21.3), a
ROAS quoted from the wrong window. So the agent's job is judgement and wording; the numbers come from code.

How it works:
- Each PPC.io script records every figure it prints, with the line it printed, in the work folder's ledger
  (.ppcio/facts.json). Nothing to do: the scripts call capture() themselves.
- A figure no script printed comes from this tool, never from your head:
    python3 facts.py sum <csv> --col Cost [--where "Campaign=Brand"] [--where "Search term~toothache"]
                         [--from 2026-11-01 --to 2026-11-30] [--per Conversions] [--label "..."]
      A total (or a ratio of two totals with --per) over the rows you name. Prints it and records it.
    python3 facts.py calc "4305.12 + 48" --label "waste incl. careers"
      Arithmetic on figures that are already in the ledger (or are cells of the exports). Records the result.
- Before you hand anything over:
    python3 facts.py check <data folder> answer.md [every other file you hand over]
  It fails any figure that is not in the ledger, and any figure beside a date range that is not that range's
  figure. Fix it with sum or calc, or cut it. Exit 0 means every figure traces to a script.
"""
import atexit
import datetime as _dt
import io
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
LEDGER_NAME = "facts.json"


def ledger_path(root=None):
    env = os.environ.get("PPCIO_FACTS")
    if env:
        return pathlib.Path(env)
    return pathlib.Path(root or os.getcwd()) / ".ppcio" / LEDGER_NAME


def _disabled():
    return os.environ.get("PPCIO_NO_MEMORY") == "1" or os.environ.get("PPCIO_NO_FACTS") == "1"


def load(root=None):
    p = ledger_path(root)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"about": "Figures PPC.io scripts printed in this folder. facts.py check accepts only these.",
                "entries": []}


def _save(data, root=None):
    p = ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=0, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


FIG = re.compile(r"(?<![\w.])([$£€]|A\$|NZ\$|C\$|[A-Z]{3}\s?)?\s?(-?\d{1,3}(?:,\d{3})+|-?\d+)(\.\d+)?\s?(k|K|%|x|×)?(?![\w])")


def numbers_in(text):
    """(raw, value) for every number in a line, k expanded, commas dropped."""
    out = []
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", text)
    for m in FIG.finditer(text):
        whole, dec, unit = m.group(2), m.group(3) or "", m.group(4) or ""
        try:
            v = float((whole + dec).replace(",", ""))
        except ValueError:
            continue
        if unit in ("k", "K"):
            v *= 1000
        out.append((m.group(0).strip(), v))
    return out


def record(entries, source, root=None):
    """entries: [(value, raw, line)]. Appends to the ledger, one row per distinct (value, line)."""
    if _disabled() or not entries:
        return
    data = load(root)
    seen = {(round(e["v"], 6), e.get("line", "")) for e in data["entries"]}
    now = _dt.datetime.now().isoformat(timespec="seconds")
    for v, raw, line in entries:
        k = (round(v, 6), line[:300])
        if k in seen:
            continue
        seen.add(k)
        data["entries"].append({"v": v, "raw": raw, "line": line[:300], "source": source, "at": now})
    try:
        _save(data, root)
    except OSError:
        pass


class _Tee(io.TextIOBase):
    def __init__(self, inner):
        self.inner, self.buf = inner, []

    def write(self, s):
        self.buf.append(s)
        return self.inner.write(s)

    def flush(self):
        return self.inner.flush()

    def __getattr__(self, name):
        return getattr(self.inner, name)


def capture(script):
    """Call at the top of a script's main(): everything it prints is also recorded in the ledger at exit."""
    if _disabled() or isinstance(sys.stdout, _Tee):
        return
    tee = _Tee(sys.stdout)
    sys.stdout = tee
    name = pathlib.Path(script).name

    def _flush():
        text = "".join(tee.buf)
        ents = []
        for line in text.splitlines():
            for raw, v in numbers_in(line):
                ents.append((v, raw, line.strip()))
        record(ents, name)
    atexit.register(_flush)


# ---------------------------------------------------------------- sum and calc

def _read_csv(path):
    sys.path.insert(0, str(HERE))
    from check_figures import read_export
    return read_export(path)


def _num(s):
    s = re.sub(r"[^\d.\-]", "", str(s or "").replace(",", ""))
    try:
        return float(s) if s not in ("", "-", ".") else None
    except ValueError:
        return None


def cmd_sum(a):
    head, rows = _read_csv(a.csv)
    def colname(want):
        m = [h for h in head if h.strip().lower() == want.strip().lower()]
        if not m:
            m = [h for h in head if h.strip().lower().startswith(want.strip().lower())]
        if not m:
            sys.exit(f"No column '{want}' in {a.csv}. Columns: {', '.join(head)}")
        return m[0]
    picked = rows
    desc = []
    for w in a.where or []:
        m = re.match(r"(.+?)(!?[=~])(.*)$", w)
        if not m:
            sys.exit(f"--where takes Column=value (exact) or Column~text (contains, case ignored): {w}")
        c, op, val = colname(m.group(1)), m.group(2), m.group(3).strip()
        if op == "=":
            picked = [r for r in picked if r[c].strip().lower() == val.lower()]
        elif op == "~":
            picked = [r for r in picked if val.lower() in r[c].lower()]
        elif op == "!=":
            picked = [r for r in picked if r[c].strip().lower() != val.lower()]
        else:  # !~
            picked = [r for r in picked if val.lower() not in r[c].lower()]
        desc.append(f"{c} {op} {val}")
    if a.date_from or a.date_to:
        dcol = next((h for h in head if h.strip().lower() in ("day", "date")), None)
        if not dcol:
            sys.exit(f"{a.csv} has no Day or Date column, so --from/--to cannot apply.")
        lo, hi = a.date_from or "0000", a.date_to or "9999"
        picked = [r for r in picked if lo <= r[dcol][:10] <= hi]
        desc.append(f"{a.date_from or 'start'} to {a.date_to or 'end'}")
    if not picked:
        sys.exit("No rows match. Check the --where values against the file (exact '=' needs the whole cell).")
    col = colname(a.col)
    tot = sum(_num(r[col]) or 0 for r in picked)
    if a.per:
        per = colname(a.per)
        bot = sum(_num(r[per]) or 0 for r in picked)
        if not bot:
            line = f"{a.label or 'total ' + col}: {tot:,.2f} with 0 {per}, so there is no ratio (say 'no {per.lower()} for {tot:,.2f}')"
            print(line)
            record([(tot, f"{tot:,.2f}", line), (round(tot, 2), f"{tot:,.2f}", line)], "facts.py sum")
            return 0
        val = tot / bot * (100 if a.pct else 1)
        what = f"{col} / {per}" + (" x 100" if a.pct else "")
    else:
        val, what = tot, f"total {col}"
    days = ""
    if a.per_day:
        dcol = next((h for h in head if h.strip().lower() in ("day", "date")), None)
        n = len({r[dcol][:10] for r in picked}) if dcol else 0
        if n:
            val, what = val / n, what + f" a day over {n} days"
    label = a.label or f"{what}; {len(picked)} rows of {pathlib.Path(a.csv).name}" + (f" where {'; '.join(desc)}" if desc else "")
    line = f"{label}: {val:,.2f}"
    print(line)
    print(f"  ({len(picked)} rows; quote it rounded as you like, for example {val:,.0f} or {val:,.2f})")
    record([(val, f"{val:,.2f}", line), (round(val, 2), f"{val:,.2f}", line)], "facts.py sum")
    return 0


ID = re.compile(r"\b(?:[A-Za-z]{1,6}[-_/]?\d[\w-]*|\d+[-_][A-Za-z][\w-]*)\b")
DATED = re.compile(r"\d{4}-\d{2}-\d{2}|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", re.I)
SAFE = re.compile(r"^[\d\s.,+\-*/()%]+$")


def _json_numbers(root=None):
    """Every number in the facts.json files the kit's own scripts wrote (.ppcio/runs/*/facts.json)."""
    out = []
    def walk(o):
        if isinstance(o, bool):
            return
        if isinstance(o, (int, float)):
            out.append(float(o))
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    base = pathlib.Path(root or os.getcwd()) / ".ppcio" / "runs"
    for p in base.glob("*/facts.json"):
        try:
            walk(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def _known(data_dir=None):
    vals = [e["v"] for e in load()["entries"]] + _json_numbers()
    if data_dir:
        sys.path.insert(0, str(HERE))
        from check_figures import read_export
        for p in pathlib.Path(data_dir).glob("*.csv"):
            _, rows = read_export(p)
            for r in rows:
                for cell in r.values():
                    v = _num(cell)
                    if v is not None and re.fullmatch(r"\s*[$£€]?\s*-?[\d,]+(\.\d+)?\s*%?\s*", str(cell)):
                        vals.append(v)
    return sorted(set(vals))


def _in(v, known, decimals):
    import bisect
    tol = 0.5 * 10 ** (-decimals) + 1e-9
    i = bisect.bisect_left(known, v - tol)
    return i < len(known) and known[i] <= v + tol


def cmd_calc(a):
    expr = a.expr.replace("×", "*").replace("÷", "/")
    if not SAFE.match(expr):
        sys.exit("calc takes numbers and + - * / ( ) only. Name what the numbers are in --label.")
    known = _known(a.data)
    for tok in re.findall(r"\d[\d,]*(?:\.\d+)?", expr):
        v = float(tok.replace(",", ""))
        dec = len(tok.split(".")[1]) if "." in tok else 0
        if v in (100, 1000, 7, 30, 31, 28, 12, 52, 2, 3, 4) and not a.strict:
            continue  # unit changes and counts of days or weeks
        if not _in(v, known, dec):
            sys.exit(f"{tok} is not a figure any script printed in this folder. Get it with facts.py sum first"
                     " (or run the script that prints it), then calc again.")
    clean = re.sub(r"(\d),(\d{3})", r"\1\2", expr).replace("%", "/100")
    try:
        val = eval(clean, {"__builtins__": {}}, {})
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Could not work that out: {e}")
    line = f"{a.label}: {val:,.4f} (= {a.expr})"
    print(line)
    record([(val, f"{val:,.2f}", line), (round(val, 2), f"{val:,.2f}", line)], "facts.py calc")
    return 0


# ---------------------------------------------------------------- check

def cmd_check(a):
    sys.path.insert(0, str(HERE))
    import check_figures as cf
    known = sorted({e["v"] for e in load()["entries"]} | {abs(e["v"]) for e in load()["entries"]})
    if known and a.data:
        # A cell copied exactly from the owner's own export is traceable too (AX run 12: "46.8%" lost to budget,
        # straight from campaigns_90d.csv, failed). label_check below still catches one quoted for the wrong dates.
        known = sorted(set(known) | set(_known(a.data)))
    if not known:
        print("NO LEDGER: no PPC.io script has run in this folder, so no figure can be traced. Run the job's scripts"
              " here (the work folder), then check again.")
        return 1
    bad_all, n_all, off_all = [], 0, []
    skipped = []
    for f in a.files:
        if pathlib.Path(f).name.lower() == "ppcio-memory.md":
            skipped.append(f)  # written by the kit's own account.py, not by the agent
            continue
        text = pathlib.Path(f).read_text(errors="replace")
        if f.lower().endswith((".html", ".htm")):
            text = _visible_text(text)
        text = ID.sub(" ", text)  # product IDs, SKUs and codes (HT-210, 4471-B) are names, not figures
        figs = cf.figures(text)
        n_all += len(figs)
        for raw, v, unit, dec in figs:
            if unit in ("k", "K"):
                ok = cf.matches(v, known, -3 if v % 1000 == 0 else -2)
            elif unit in ("x", "×"):
                ok = cf.matches(v, known, dec) or cf.matches(v * 100, known, dec - 2)
            elif unit == "%":
                ok = cf.matches(v, known, dec) or cf.matches(v / 100, known, dec + 2)
            else:
                ok = cf.matches(v, known, dec)
            if not ok:
                line = next((l for l in text.splitlines() if raw in l), "")
                i = line.find(raw)
                bad_all.append((f, raw, " ".join(line[max(0, i - 80):i + 80].split())))
        if a.data:
            dated = load()["entries"]
            for raw, rng, near, sent, what in cf.label_check(text, a.data):
                # A script printed this figure: the script is the source (it may use another export than the daily one).
                fv = next((v for r_, v, *_ in cf.figures(raw)), None)
                if fv is not None and any(abs(e["v"] - fv) <= 0.006 for e in dated):
                    continue
                off_all.append((f, raw, rng, near, what, " ".join(sent.split())[:160]))
    if off_all:
        print(f"WRONG FOR ITS DATES: {len(off_all)} figure(s) sit beside a date range but are not that range's figure.")
        for f, raw, rng, near, what, sent in off_all:
            print(f"  - {pathlib.Path(f).name}: {raw} ({rng}); that range gives {near:,.2f} ({what}). Get the figure"
                  f" for exactly those days with facts.py sum --from --to, or fix the dates. ...{sent}...")
    if bad_all:
        print(f"NOT FROM A SCRIPT: {len(bad_all)} of {n_all} figures are in no script's output in this folder.")
        for f, raw, ctx in bad_all:
            print(f"  - {pathlib.Path(f).name}: {raw}  ...{ctx}...")
        print("Each one: take it from a script's output, or get it with facts.py sum (rows of an export) or"
              " facts.py calc (arithmetic on figures already printed), then check again. Never type a figure you"
              " worked out yourself.")
    if skipped:
        print("Not checked (the kit wrote it): " + ", ".join(pathlib.Path(f).name for f in skipped))
    if bad_all or off_all:
        return 1
    print(f"FIGURES OK: all {n_all} figures in {len(a.files)} file(s) come from script output.")
    return 0


def _visible_text(html):
    html = re.sub(r"(?is)<(script|style|svg|head)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r'(?is)<div class="lc-y"[^>]*>.*?</div>', " ", html)  # chart scale ticks: a scale, not a claim
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    import html as _h
    return _h.unescape(html)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sum", help="A total or ratio over rows of an export, recorded in the ledger")
    s.add_argument("csv")
    s.add_argument("--col", required=True, help="Column to total (Cost, Conversions, Clicks, Conv. value)")
    s.add_argument("--where", action="append", help="Column=value (exact), Column~text (contains), != and !~ to exclude; repeat to narrow")
    s.add_argument("--from", dest="date_from", help="First day, YYYY-MM-DD (needs a Day or Date column)")
    s.add_argument("--to", dest="date_to", help="Last day, YYYY-MM-DD")
    s.add_argument("--per", help="Divide by the total of this column (Cost --per Conversions = cost per conversion)")
    s.add_argument("--pct", action="store_true", help="With --per: times 100 (a rate or share)")
    s.add_argument("--per-day", action="store_true", help="Divide by the number of days in the rows")
    s.add_argument("--label", help="What the figure is, in words")
    c = sub.add_parser("calc", help="Arithmetic on figures already in the ledger, recorded")
    c.add_argument("expr")
    c.add_argument("--label", required=True)
    c.add_argument("--data", help="Data folder: export cells count as known figures too")
    c.add_argument("--strict", action="store_true", help=argparse.SUPPRESS)
    k = sub.add_parser("check", help="Fail any figure in the files that no script printed")
    k.add_argument("data", help="The folder with the exports")
    k.add_argument("files", nargs="+", help="The answer and every file you hand over")
    a = ap.parse_args(argv)
    return {"sum": cmd_sum, "calc": cmd_calc, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
