"""The Pro brief page: the engine's work, drawn as a page the owner can open beside the chat.

Stewy, 7 Dec 2026: Pro's chats "look like super basic chats that ANYONE with a standard google ads MCP would
get". Plain Claude given the same exports spots most of the same faults (bench, 6 Dec). What it cannot show is
the engine: every logged change lined up against 90 days of daily results, the conversion rate jumping on the
day tracking changed, each fix with a check day and an undo, every figure traced to a script. This makes that
visible on a page, so the chat itself can be written however the model writes best:

  <account>-pro-brief.html in the work folder: verdict, money at stake, today's fixes with check day and
     undo, the proof charts (each fault's daily line with the change day marked), what to leave alone, and
     the list of checks the engine ran over which rows. Drawn from the engine's own output, never by the model.

It is a tool the model can hand over, never a shape for the chat answer.

  python3 pro_brief.py --dir . --job monday --account "Name" [--brand w] [--target-cpa 120 | --target-roas 4
         --margin 0.4] [--currency A$] [--open]
  python3 pro_brief.py --dir . --job monday --account "Name" --answer answer.md [files]   (optional: checks the
         figures in a draft against the data and refreshes the page)
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

CORE = pathlib.Path(__file__).resolve().parent
SK = CORE.parent / "skills"
sys.path.insert(0, str(CORE))
import pro_ui  # noqa: E402
from check_figures import read_export, num  # noqa: E402

JOB_TITLE = {"monday": "Monday check", "waste": "Where the money goes", "audit": "Account audit",
             "drop": "Drop check"}
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
esc = pro_ui.esc


def version():
    try:
        return json.loads((CORE.parent / ".claude-plugin/plugin.json").read_text())["version"]
    except Exception:  # noqa: BLE001
        try:
            return json.loads((CORE / "kit.json").read_text())["version"]
        except Exception:  # noqa: BLE001
            return ""


def d_(s):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(s or ""))
    return dt.date(int(m[1]), int(m[2]), int(m[3])) if m else None


def day(d, year=False):
    return f"{d.day} {MON[d.month - 1]}" + (f" {d.year}" if year else "") if d else ""


def span(a, b):
    a, b = d_(a), d_(b)
    if not (a and b):
        return ""
    return f"{day(a, a.year != b.year)} to {day(b, True)}"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "account").lower()).strip("-") or "account"


def find(d, *pats, exclude=()):
    for p in sorted(pathlib.Path(d).glob("*.csv")):
        n = p.name.lower()
        if any(re.search(x, n) for x in pats) and not any(re.search(x, n) for x in exclude):
            return p
    return None


def first_sentences(text, n=1, cap=260):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9'\"(])", (text or "").strip())
    out = " ".join(parts[:n]).strip()
    return out if len(out) <= cap else out[:cap].rsplit(" ", 1)[0] + "…"


def check_undo(move):
    """Split a first move into the move, its check and its undo (the engine writes them as 'Check: ... Undo: ...')."""
    move = move or ""
    chk = re.search(r"Check:\s*(.+?)(?=\s*Undo:|$)", move)
    und = re.search(r"Undo:\s*(.+?)$", move)
    body = re.split(r"\s*Check:", move)[0].strip()
    return body, (chk.group(1).strip().rstrip(".") if chk else ""), (und.group(1).strip().rstrip(".") if und else "")


# ------------------------------------------------------------------ the engine's output

def triage(d, a):
    script = SK / "weekly-pulse/scripts/weekly_triage.py"
    cmd = [sys.executable, str(script), "--dir", str(d), "--json"]
    for flag, v in (("--brand", a.brand), ("--currency", a.currency), ("--target-roas", a.target_roas),
                    ("--margin", a.margin), ("--account", a.account), ("--budget", a.budget)):
        if v not in (None, ""):
            cmd += [flag, str(v)]
    if a.target_cpa and not (a.target_roas or a.margin):
        cmd += ["--target-cpa", str(a.target_cpa)]
    env = dict(os.environ, PPCIO_NO_MEMORY="1")  # the runner already saved the account; this run only reads
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=d, env=env)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {}


def daily_rows(path):
    if not path:
        return [], {}
    _, rows = read_export(path)
    by = {}
    for r in rows:
        dd = d_(r.get("Day") or r.get("Date"))
        c = r.get("Campaign", "")
        if not dd:
            continue
        x = by.setdefault(c, {}).setdefault(dd, [0.0, 0.0, 0.0, 0.0])
        x[0] += num(r.get("Cost")) or 0
        x[1] += num(r.get("Clicks")) or 0
        x[2] += num(r.get("Conversions")) or 0
        x[3] += num(r.get("Conv. value")) or 0
    return rows, by


def series(by, camps, metric):
    days = sorted({dd for c in camps for dd in by.get(c, {})})
    out = []
    for i, dd in enumerate(days):
        win = days[max(0, i - 6): i + 1]  # 7-day rolling, so one quiet day is not a cliff
        t = [0.0, 0.0, 0.0, 0.0]
        for w in win:
            for c in camps:
                v = by.get(c, {}).get(w)
                if v:
                    t = [t[k] + v[k] for k in range(4)]
        n = len(win)
        val = {"cvr": (t[2] / t[1] * 100) if t[1] else 0, "conv": t[2] / n, "cpc": (t[0] / t[1]) if t[1] else 0,
               "cost": t[0] / n, "cpa": (t[0] / t[2]) if t[2] else None, "roas": (t[3] / t[0]) if t[0] else 0}[metric]
        out.append((dd, val))
    return out[6:] if len(out) > 20 else out  # the first 6 days have no full week behind them


def proof_for(item, by):
    """Which daily line proves this fault, over which campaigns."""
    cause = (item.get("cause") or "").lower()
    chk = item.get("check", "")
    camps = [c for c in (item.get("jumped_campaigns") or item.get("campaigns") or [item.get("campaign")]) if c in by]
    if not camps or not d_(item.get("since")):
        return None
    if chk == "conversion_setup":
        return camps, "cvr", "Conversion rate, 7-day average", lambda v: f"{v:.0f}%"
    if "final url" in cause or item.get("conv", 1) == 0 or "no conversions" in (item.get("money") or ""):
        return camps, "conv", "Conversions a day, 7-day average", lambda v: f"{v:.2f}".rstrip("0").rstrip(".") if v else "0"
    if "bid strategy" in cause or "cpc" in (item.get("what") or "").lower():
        return camps, "cpc", "Cost per click, 7-day average", None
    if "budget" in cause:
        return camps, "cost", "Spend a day, 7-day average", None
    return camps, "conv", "Conversions a day, 7-day average", lambda v: f"{v:.1f}"


def change_chart(points, mark, fmt, cur):
    """A line over the file's days with the change day marked and the average before and after drawn flat."""
    pts = [(dd, v) for dd, v in points if v is not None]
    if len(pts) < 10:
        return ""
    vals = [v for _, v in pts]
    fmt = fmt or (lambda v: f"{cur}{v:,.2f}" if v < 100 else f"{cur}{v:,.0f}")
    ticks = pro_ui.nice_ticks(max(vals) * 1.1 or 1)
    hi = ticks[-1] or 1
    n = len(pts) - 1
    X = lambda i: i * 100 / n
    Y = lambda v: 100 - v / hi * 100
    mi = next((i for i, (dd, _) in enumerate(pts) if dd >= mark), None)
    if mi is None or mi < 3 or mi > n - 3:
        return ""
    before = [v for dd, v in pts[:mi]]
    after = [v for dd, v in pts[mi + 6:]] or [v for dd, v in pts[mi:]]  # after the 7-day window clears the change
    bm, am = sum(before) / len(before), sum(after) / len(after)
    grid = "".join(f'<line x1="0" x2="100" y1="{Y(t):.2f}" y2="{Y(t):.2f}" stroke="var(--edge)" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"/>' for t in ticks)
    line = " ".join(f"{X(i):.2f},{Y(v):.2f}" for i, (_, v) in enumerate(pts))
    avg = (f'<line x1="0" x2="{X(mi):.2f}" y1="{Y(bm):.2f}" y2="{Y(bm):.2f}" stroke="var(--mut)" stroke-width="1.25" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>'
           f'<line x1="{X(mi):.2f}" x2="100" y1="{Y(am):.2f}" y2="{Y(am):.2f}" stroke="var(--bad)" stroke-width="1.25" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>')
    ylab = "".join(f'<span style="top:{Y(t):.2f}%">{esc(fmt(t))}</span>' for t in ticks)
    xs = [0, n // 3, 2 * n // 3, n]
    xlab = "".join(f'<span style="left:{X(i):.2f}%">{esc(day(pts[i][0]))}</span>' for i in xs)
    side = "right" if mi < n * 0.6 else "left"
    flag = (f'<div class="pb-mark" style="left:{X(mi):.2f}%"><span class="pb-flag {side}">{esc(day(mark))}: the change</span></div>')
    tags = (f'<div class="pb-avg"><span><i class="b"></i>Before: {esc(fmt(bm))}</span>'
            f'<span><i class="a"></i>After: {esc(fmt(am))}</span></div>')
    return (f'{tags}<div class="lc" role="img" aria-label="Daily line with the change on {esc(day(mark))} marked">'
            f'<div class="lc-y">{ylab}</div><div class="lc-plot">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{grid}{avg}'
            f'<polyline points="{line}" fill="none" stroke="var(--a)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'
            f'{flag}<div class="lc-x">{xlab}</div></div></div>'), (bm, am)


# ------------------------------------------------------------------ what the engine read

CHECKS = [  # (what it checks, which export it needs, the check names in the engine's output)
    ("Conversion tracking set-up: Primary actions, call length, counting", "conversions", ("conversion_setup", "conversion_tidy")),
    ("Brand kept apart, so it cannot hide non-brand cost", "daily", ()),
    ("Every logged change lined up against each campaign's daily results", "changes", ("mover", "auto_applied", "sale_leftover")),
    ("Campaigns that stopped serving", "daily", ("stopped_serving",)),
    ("Late conversions: is a dip real or still to arrive", "daily", ("lag",)),
    ("Winners held back by budget", "campaigns", ("budget_limited",)),
    ("Search partners and Display against Google search", "networks", ("networks",)),
    ("Click-cost limits the bid strategy ignores", "bidding", ("click_limit", "click_limit_ignored")),
    ("This week against the 4-week baseline, chance filtered out", "daily", ()),
    ("Search terms: spend with no result, and every converting search kept safe", "search_terms", ()),
    ("Real leads from the CRM against Google's count", "crm", ("crm_gap", "crm_over_target")),
    ("Performance Max channels and brand searches", "pmax", ()),
    ("Products that spend with no sale", "products", ("dead_products", "feed", "feed_limited", "returns")),
]


def rows_in(path):
    try:
        return len(read_export(path)[1])
    except Exception:  # noqa: BLE001
        return 0


def engine_read(d, tri):
    used = dict(tri.get("files_used") or {})
    for k, pats in (("search_terms", (r"search[_-]?terms",)), ("crm", (r"crm|leads",)), ("pmax", (r"pmax",)),
                    ("products", (r"shopping|product",)), ("daily", (r"daily",))):
        if k not in used:
            p = find(d, *pats, exclude=(r"pmax",) if k == "search_terms" else ())
            if p:
                used[k] = p.name
    used = {k: pathlib.Path(v).name for k, v in used.items() if v}
    flagged = {}
    for lvl in ("broken", "drifting"):
        for it in (tri.get("checks") or {}).get(lvl, []):
            flagged.setdefault(it.get("check"), lvl)
    out, total_rows = [], 0
    counted = set()
    for label, need, names in CHECKS:
        f = used.get(need)
        if not f:
            continue
        if f not in counted:
            total_rows += rows_in(pathlib.Path(d) / f)
            counted.add(f)
        lvl = next((flagged[n] for n in names if n in flagged), "")
        if need == "search_terms" and not lvl:
            lvl = "see"
        out.append((label, f, lvl))
    return out, total_rows, used


def ledger_count(d):
    try:
        return len(json.loads((pathlib.Path(d) / ".ppcio" / "facts.json").read_text())["entries"])
    except Exception:  # noqa: BLE001
        return 0


def terms_facts(path):
    if not path:
        return None
    _, rows = read_export(path)
    conv = {}
    spend0 = 0.0
    for r in rows:
        t = (r.get("Search term") or "").strip().lower()
        if not t:
            continue
        c = num(r.get("Conversions")) or 0
        conv[t] = conv.get(t, 0) + c
    for r in rows:
        t = (r.get("Search term") or "").strip().lower()
        if t and conv.get(t, 0) == 0:
            spend0 += num(r.get("Cost")) or 0
    return {"searches": len(conv), "converting": sum(1 for v in conv.values() if v > 0), "spend0": spend0}


# ------------------------------------------------------------------ words

def lag_verdict(d, job):
    """The lag check's verdict on a drop, from the runner's saved step output."""
    runs = sorted((pathlib.Path(d) / ".ppcio" / "runs" / job).glob("*lag-check.txt"))
    if not runs:
        return None
    t = runs[-1].read_text(encoding="utf-8", errors="replace")
    rep = re.search(r"Conversions as reported: ([\d.,]+) vs ([\d.,]+) \(([-+]\d+%)\)", t)
    adj = re.search(r"Conversions lag-adjusted: ([\d.,]+) .*?vs ([\d.,]+) \(([-+]\d+%)\).*?-> ([A-Z ]+)", t)
    late = re.search(r"Still to arrive.*?: ([\d.,]+) conversions \((\d+%) of the final count\)", t)
    if not (rep and adj):
        return None
    v = adj.group(4).strip()
    said = (f"Google shows {rep.group(1)} conversions against {rep.group(2)} in a normal stretch ({rep.group(3)}). "
            f"Counting the ones still to arrive, it is about {adj.group(1)} against {adj.group(2)} ({adj.group(3)}).")
    if v.startswith("TOO EARLY"):
        h1 = ("Don't act on the drop yet. " + (f"{late.group(2)} of these conversions have not arrived."
                                              if late else "Most of these conversions have not arrived."))
    elif "REAL DROP" in v:
        h1 = f"The drop is real: {adj.group(3)} against a normal week, after late conversions."
    elif "REAL RISE" in v:
        h1 = f"Conversions are up {adj.group(3)} against a normal week, after late conversions."
    else:
        h1 = "No real drop. Counting late conversions, this is a normal week."
    return {"h1": h1, "say": said, "verdict": v}


def headline(it, shop=False):
    c, chk = it.get("campaign", ""), it.get("check", "")
    cause = (it.get("cause") or "").lower()
    since = day(d_(it.get("since")))
    if chk == "conversion_setup":
        if shop:
            return (f"Conversion tracking changed on {since}. Google's sales count since reads too high." if since
                    else "Conversion tracking counts things that are not sales.")
        return (f"Conversion tracking changed on {since}. Every cost per lead since reads too low." if since
                else "Conversion tracking counts things that are not leads.")
    if chk == "stopped_serving":
        return f"{c} stopped serving."
    if "final url" in cause:
        return f"{c} has had no conversions since its landing page changed on {since}."
    if "bid strategy" in cause:
        return f"{c}: click costs jumped after the bid strategy changed on {since}."
    if chk == "budget_limited":
        return f"{c} is a winner held back by its budget."
    if chk == "networks":
        return "Search partners cost far more per lead than Google search."
    if chk == "crm_gap":
        return f"{c}: Google counts leads the CRM never saw."
    m = it.get("money") or ""
    return f"{c}: {m}." if m else f"{c} needs a look."


def short_title(it):
    c, chk = it.get("campaign", ""), it.get("check", "")
    cause = (it.get("cause") or "").lower()
    if chk == "conversion_setup":
        return "Conversion tracking"
    if chk == "networks":
        return "Search partners, " + c
    if "final url" in cause:
        return f"{c}: landing page"
    if "bid strategy" in cause:
        return f"{c}: bid strategy"
    if chk == "budget_limited":
        return f"{c}: budget"
    return c


def money_str(v, cur):
    return f"{cur}{v:,.0f}"


def guess_currency(d, given):
    if given:
        return given
    p = find(d, r"change")
    if p:
        m = re.search(r"\b([A-Z]{1,2}\$|£|€|\$)\s?\d", p.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1)
    return "$"


# ------------------------------------------------------------------ the page

CSS = """
.pb-top{display:flex;align-items:baseline;gap:10px}
.pb-mark-name{font-family:var(--f-head);font-size:22px;font-weight:500;letter-spacing:-.01em}
.pb-mark-name em{font-style:italic;color:var(--a-ink)}
.pb-kick{font-size:14px;color:var(--mut);margin-bottom:18px;font-variant-numeric:tabular-nums}
.hero h1.pb-h{font-size:58px;max-width:20ch}
.pb-fix{display:grid;grid-template-columns:44px minmax(0,1fr) 180px;gap:18px;padding:22px 0;border-top:1px solid var(--edge)}
.pb-fix .n{font-family:var(--f-head);font-size:30px;line-height:1;color:var(--a-ink)}
.pb-fix h3{margin-bottom:6px}
.pb-fix p{color:#3A352D}
.pb-fix .mv{margin-top:10px;color:var(--ink)}
.pb-fix .mv b{font-weight:600}
.pb-cu{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin-top:12px;font-size:14px;color:var(--mut)}
.pb-cu dt{font-weight:600;color:var(--ink)}.pb-cu dd{margin:0}
.pb-money{text-align:right}
.pb-money .v{font-family:var(--f-head);font-size:30px;line-height:1;font-variant-numeric:tabular-nums lining-nums}
.pb-money .l{font-size:13px;color:var(--mut);margin-top:6px}
.pb-proof{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:48px}
.pb-proof h3{margin-bottom:4px}.pb-proof .cap{font-size:14px;color:var(--mut);margin-bottom:12px}
.pb-avg{display:flex;gap:18px;font-size:13px;color:var(--mut);margin:6px 0 0}
.pb-avg i{display:inline-block;width:16px;border-top:1.5px dashed var(--mut);vertical-align:middle;margin-right:6px}
.pb-avg i.a{border-color:var(--bad)}
.pb-mark{position:absolute;top:-6px;bottom:0;width:0;border-left:1.5px solid var(--ink)}
.pb-flag{position:absolute;top:-2px;white-space:nowrap;font-size:12.5px;font-weight:600;color:var(--ink);background:var(--canvas);padding:0 6px}
.pb-flag.right{left:4px}.pb-flag.left{right:4px}
.pb-checks{width:100%;border-collapse:collapse;font-size:15px}
.pb-checks td{padding:12px 12px 12px 0;border-bottom:1px solid var(--edge);vertical-align:top}
.pb-checks td.f{color:var(--mut);font-size:13px;white-space:nowrap}
.pb-checks td.r{text-align:right;white-space:nowrap;font-weight:500}
.pb-checks .broken{color:var(--bad)}.pb-checks .drifting{color:var(--warn)}.pb-checks .clear{color:var(--win)}
.pb-leave{columns:2;column-gap:48px;padding:0;margin:0;list-style:none}
.pb-leave li{break-inside:avoid;padding:10px 0;border-top:1px solid var(--edge)}
.pb-files li{padding:6px 0}
.pb-files code{font-size:14px}
@media(max-width:700px){.hero h1.pb-h{font-size:38px}.pb-fix{grid-template-columns:32px minmax(0,1fr)}.pb-money{grid-column:2;grid-row:1;text-align:left;margin-left:0}
.pb-fix>div:nth-child(2){grid-row:2;grid-column:2}.pb-fix .n{grid-row:1/3}
.pb-proof{grid-template-columns:1fr;gap:40px}.pb-leave{columns:1}.pb-checks td.f{display:none}}
"""


def build(a, d, tri, by, cur, answer_ok=None):
    ch = tri.get("checks") or {}
    broken, drifting = ch.get("broken", []), ch.get("drifting", [])
    dates = tri.get("dates") or {}
    tw = (dates.get("this_week") or "..").split("..")
    period = span(tw[0], tw[-1]) if len(tw) == 2 else ""
    job = JOB_TITLE.get(a.job, "Account check")
    acct = a.account or "This account"
    checks, nrows, used = engine_read(d, tri)
    ledger = ledger_count(d)
    days = sorted({dd for c in by.values() for dd in c})
    file_span = span(days[0].isoformat(), days[-1].isoformat()) if days else ""
    tf = terms_facts(pathlib.Path(d) / used["search_terms"]) if used.get("search_terms") else None

    def is_money(it):
        return "conversions are not leads" not in (it.get("money") or "")
    drifting = sorted(drifting, key=lambda it: -float(it.get("money_value") or 0))
    # a mover with no logged cause and no target miss is a watch item, not a move: keep the page to what acts
    drifting = [it for it in drifting if it.get("cause") or it.get("check") != "mover"][:5] or drifting[:3]
    at_stake = sum(float(it.get("money_value") or 0) for it in broken + drifting
                   if is_money(it) and it.get("check") != "budget_limited")
    top = broken[0] if broken else (drifting[0] if drifting else None)
    shop = bool(tri.get("value_mode"))
    h1 = headline(top, shop) if top else "Nothing is broken this week."
    say = first_sentences(top.get("what", ""), 1, 240) if top else "Every campaign ran inside its normal range, chance filtered out."

    lag = lag_verdict(d, a.job)
    if a.job == "drop" and lag:
        h1, say = lag["h1"], lag["say"]
    figs = [(str(len(broken)), "to fix today" if len(broken) != 1 else "fix today"),
            (money_str(at_stake, cur) if at_stake else "None", "spend at stake in what was found"),
            (str(len(checks)), f"checks over {len(days)} days of results")]
    hero = (f'<section class="hero"><p class="pb-kick">{esc(acct)}</p>'
            f'<h1 class="pb-h">{esc(h1)}</h1><p class="say">{esc(say)}</p>'
            f'<div class="hero-figs">' + "".join(f'<div class="hfig"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div></div>' for v, l in figs)
            + "</div></section>")

    def fix_rows(items, start):
        out = []
        for i, it in enumerate(items, start):
            body, chk_, undo = check_undo(it.get("first_move", ""))
            what = first_sentences(it.get("what", ""), 2, 320)
            since = d_(it.get("since"))
            cu = ""
            if since:
                cu += f"<dt>Since</dt><dd>{esc(day(since, True))}" + (f" · {esc(it['cause'].split(': ', 1)[-1])}" if it.get("cause") else "") + "</dd>"
            if chk_:
                cu += f"<dt>Check</dt><dd>{esc(chk_)}</dd>"
            if undo:
                cu += f"<dt>Undo</dt><dd>{esc(undo)}</dd>"
            mv = float(it.get("money_value") or 0)
            money = (f'<div class="pb-money"><div class="v">{esc(money_str(mv, cur))}</div><div class="l">{esc(it.get("money", ""))}</div></div>'
                     if mv and is_money(it) else f'<div class="pb-money"><div class="l">{esc(it.get("money", ""))}</div></div>')
            out.append(f'<div class="pb-fix"><div class="n">{i}</div><div><h3>{esc(short_title(it))}</h3><p>{esc(what)}</p>'
                       f'<p class="mv"><b>Do this:</b> {esc(first_sentences(body, 2, 360))}</p>'
                       + (f'<dl class="pb-cu">{cu}</dl>' if cu else "") + f"</div>{money}</div>")
        return "".join(out)

    proofs, first_proof = [], None
    for it in (broken + drifting):
        p = proof_for(it, by)
        if not p or len(proofs) >= 2:
            continue
        camps, metric, cap, fmt = p
        ch_html = change_chart(series(by, camps, metric), d_(it["since"]), fmt, cur)
        if not ch_html:
            continue
        chart, (bm, am) = ch_html
        f_ = fmt or (lambda v: f"{cur}{v:,.2f}")
        if first_proof is None and it is top:
            clk = series(by, camps, "cost"), series(by, camps, "cpc")
            sd = d_(it["since"])
            def avg(pts, before):
                v = [x for dd, x in pts if x and ((dd < sd) if before else (dd >= sd + dt.timedelta(days=7)))]
                return sum(v) / len(v) if v else 0
            cb, ca = avg(clk[0], True) / max(avg(clk[1], True), 1e-9), avg(clk[0], False) / max(avg(clk[1], False), 1e-9)
            steady = cb > 0 and abs(ca / cb - 1) < 0.1
            first_proof = (metric, f_(bm), f_(am), len(camps), day(sd), steady)
        who = camps[0] if len(camps) == 1 else f"{len(camps)} campaigns together"
        proofs.append(f'<div><h3>{esc(short_title(it))}</h3><p class="cap">{esc(cap)}, {esc(who)}, {esc(file_span)}</p>{chart}</div>')
    if first_proof and top.get("check") == "conversion_setup":
        m_, b_, a_, n_, dd_, steady = first_proof
        where = "the campaign it touched" if n_ == 1 else f"the {n_} campaigns it touched"
        say = (f"{top.get('money', '').rstrip('.')}. On {where}, the conversion rate went from "
               f"{b_} to {a_} after {dd_}" + (" while clicks a day held steady. That is the count changing, not the ads getting better."
                                              if steady else (". Judge them on sales value until it is fixed." if shop
                                                              else ". Judge them on real leads until it is fixed.")))
        hero = re.sub(r'<p class="say">.*?</p>', f'<p class="say">{esc(say)}</p>', hero, count=1, flags=re.S)

    body = hero
    if broken:
        body += pro_ui.section("Fix today", fix_rows(broken, 1))

    if proofs:
        body += pro_ui.section("The proof", f'<div class="pb-proof">{"".join(proofs)}</div>')

    if drifting and a.job != "drop":
        body += pro_ui.section("This week", fix_rows(drifting, len(broken) + 1))

    leave = [p["campaign"] for p in tri.get("protect_healthy") or []] + [n["campaign"] for n in tri.get("noise_filtered") or []]
    leave = [c for c in dict.fromkeys(leave) if c not in {it.get("campaign") for it in broken + drifting}]
    if leave and a.job != "drop":
        body += pro_ui.section("Leave alone", '<p class="mut" style="margin-bottom:12px">A normal week at their own rate. A few conversions more or less is chance, so no change.</p>'
                               '<ul class="pb-leave">' + "".join(f"<li>{esc(c)}</li>" for c in leave[:24]) + "</ul>")

    rows = []
    for label, f, lvl in checks:
        res = {"broken": ("Fault", "broken"), "drifting": ("Watch", "drifting"), "see": ("See below", "drifting")}.get(lvl, ("Clear", "clear"))
        if lvl == "see" and tf:
            res = (f"{tf['converting']} converting searches kept safe", "clear")
        rows.append(f'<tr><td>{esc(label)}</td><td class="f">{esc(f)}</td><td class="r {res[1]}">{esc(res[0])}</td></tr>')
    how = (f'<p class="mut" style="margin-bottom:16px">{len(checks)} checks over {nrows:,} rows of your exports ({esc(file_span)}). '
           f'{ledger:,} figures recorded in the figure ledger; the answer may only quote those.</p>'
           f'<table class="pb-checks">{"".join(rows)}</table>')
    body += pro_ui.section("How PPC.io Pro checked this", how)

    acc = slug(a.account)
    files = []
    for name, what in ((f"{acc}-changes.csv", "every change in order, with its check day and undo"),
                       (f"{acc}-editor.csv", "the import file for Google Ads Editor"),
                       ("answer.md", "the written answer")):
        if (pathlib.Path(d) / name).exists():
            files.append(f"<li><code>{esc(name)}</code>: {esc(what)}</li>")
    close_items = [("Nothing goes live until you say yes.", "Then apply the changes file in its order. Each change has a day to check it and a way to undo it.")]
    close = (f'<section class="close"><h2>Your move.</h2><p class="say">{esc(close_items[0][0])} {esc(close_items[0][1])}</p>'
             + (f'<ul class="pb-files" style="margin-top:18px;color:#CFC8BC">{"".join(files)}</ul>' if files else "") + "</section>")
    body += close
    stamp = (f"PPC.io Pro {version()} · {acct} · read {file_span}"
             + (f" · answer checked: {answer_ok} figures traced" if answer_ok else ""))
    mark = '<div class="pb-top"><span class="pb-mark-name">PPC.io <em>Pro</em></span></div>'
    page = pro_ui.page(f"{acct}: {job}", body, period=f"{job} · {period}", footer=stamp, extra_css=CSS)
    page = page.replace('<div class="bar"><div></div>', f'<div class="bar">{mark}', 1)
    meta = {"job": job, "account": acct, "period": period, "checks": len(checks), "rows": nrows, "days": len(days),
            "faults": len(broken), "watch": len(drifting), "ledger": ledger, "at_stake": at_stake, "cur": cur,
            "file_span": file_span, "proofs": len(proofs)}
    return page, meta


def present(path, d, opened):
    """Put the page where the owner sees it: their browser on a computer, the chat's file panel in a chat app."""
    shown = []
    for out in ("/mnt/user-data/outputs", "/mnt/data"):
        if os.path.isdir(out) and os.access(out, os.W_OK) and not str(path).startswith(out):
            try:
                shutil.copy(path, os.path.join(out, path.name))
                shown.append(os.path.join(out, path.name))
            except OSError:
                pass
    if opened and not shown and os.environ.get("PPCIO_NO_OPEN") != "1":
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                shown.append("opened in the browser")
            elif sys.platform.startswith("win"):
                os.startfile(str(path))  # noqa: S606
                shown.append("opened in the browser")
        except Exception:  # noqa: BLE001
            pass
    return shown


def answer_check(d, answer, job, others):
    missing = []
    cmd = [sys.executable, str(CORE / "facts.py"), "check", str(d), str(answer)] + [str(o) for o in others]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=d)
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"(\d+)\s+figures?", out)
    n = int(m.group(1)) if m else None
    return r.returncode == 0, missing, out.strip(), n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--job", default="monday", choices=sorted(JOB_TITLE))
    ap.add_argument("--account", default="")
    ap.add_argument("--brand", default="")
    ap.add_argument("--target-cpa", type=float)
    ap.add_argument("--target-roas", type=float)
    ap.add_argument("--margin", type=float)
    ap.add_argument("--budget", type=float)
    ap.add_argument("--currency", default="")
    ap.add_argument("--answer", help="answer.md: check a draft's figures against the data")
    ap.add_argument("--open", action="store_true", help="open the page in the browser (a computer, not a chat app)")
    ap.add_argument("files", nargs="*", help="with --answer: every other file you hand over")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.dir).resolve()
    os.chdir(d)
    try:
        import facts as _facts  # the page figures go in the ledger like every other printed figure
        _facts.capture(__file__)
    except Exception:  # noqa: BLE001
        pass
    saved = d / ".ppcio" / "runs" / "brief-facts.json"
    keys = ("account", "brand", "target_cpa", "target_roas", "margin", "budget", "currency")
    try:  # the --answer run reuses the facts the runner gave the first run, so the page does not change under it
        old = json.loads(saved.read_text())
        for k in keys:
            if getattr(a, k) in (None, "") and old.get(k) not in (None, ""):
                setattr(a, k, old[k])
    except (OSError, ValueError):
        pass
    if not a.answer:
        try:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(json.dumps({k: getattr(a, k) for k in keys}))
        except OSError:
            pass
    tri = triage(d, a)
    if not tri:
        print("PRO BRIEF: the Monday check found no daily export in this folder, so there is no brief page.")
        return 0
    _, by = daily_rows(find(d, r"daily"))
    cur = guess_currency(d, a.currency)
    ok_n = None
    if a.answer:
        ok, missing, out, n = answer_check(d, a.answer, a.job, a.files)
        if not ok or missing:
            print("FIGURES TO LOOK AT (a figure in the draft that no script printed):")
            print("  " + out.replace("\n", "\n  "))
            return 1
        ok_n = n or "all"
    page, meta = build(a, d, tri, by, cur, ok_n)
    path = d / f"{slug(a.account)}-pro-brief.html"
    path.write_text(page, encoding="utf-8")
    try:  # the page is the kit's own work: its figures go in the ledger, so handing it over passes the figure check
        import facts as _facts
        ents = []
        for line in _facts._visible_text(page).splitlines():
            for raw, v in _facts.numbers_in(line):
                ents.append((v, raw, line.strip()))
        _facts.record(ents, "pro_brief.py")
    except Exception:  # noqa: BLE001
        pass
    shown = present(path, d, a.open)
    where = f" ({'; '.join(shown)})" if shown else ""
    if a.answer:
        print(f"FIGURES OK ({ok_n} traced). Brief page refreshed: {path.name}{where}.")
        return 0
    print(f"=== PRO BRIEF ===\nWrote {path.name}{where}: the designed page the owner opens (verdict, money at stake, "
          f"fixes with check day and undo, {meta['proofs']} proof chart(s), the checks run). Hand it over if it helps.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
