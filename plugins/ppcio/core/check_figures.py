"""Check every figure in an answer against the exports before it goes out.

A figure that a reader cannot find in the data, or get from it in one step (a total, a share, cost per
conversion, ROAS, CPC), is listed with the sentence it sits in. Each one must be recomputed in python over
the export's own date range, labelled with what it is (a sum of a named group, an estimate), or cut.
Blind tests on 6 Dec capped otherwise top answers at 6 for one mislabelled figure.

Run: python3 check_figures.py <answer.md> <data folder>
"""
import csv
import io
import pathlib
import re
import sys


def read_export(path):
    """A Google Ads UI export or a plain CSV: skip the title lines above the header."""
    text = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    best = 0
    for i, r in enumerate(rows[:10]):
        if len(r) >= 3 and i + 1 < len(rows) and len(rows[i + 1]) == len(r):
            best = i
            break
    head = [h.strip() for h in rows[best]] if rows else []
    out = []
    for r in rows[best + 1:]:
        if len(r) != len(head) or not any(c.strip() for c in r):
            continue
        if r[0].strip().lower().startswith("total"):
            continue
        out.append(dict(zip(head, r)))
    return head, out


def num(s):
    s = str(s or "").strip().replace(",", "").replace("$", "").replace("£", "").replace("€", "")
    s = s.replace("%", "").replace("< ", "").replace("> ", "").strip()
    if s in ("", "--", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


ROLES = {
    "cost": re.compile(r"^(cost|spend|amount spent)", re.I),
    "conv": re.compile(r"^(conversions|conv\.?)$|^conversions$|^all conv", re.I),
    "value": re.compile(r"conv\.? value|conversion value|revenue", re.I),
    "clicks": re.compile(r"^clicks$", re.I),
    "impr": re.compile(r"^impr(essions|\.)?$", re.I),
}
# The ratios a PPC answer quotes: (top, bottom, times)
RATIOS = [("cost", "conv", 1), ("conv", "clicks", 100), ("clicks", "impr", 100), ("value", "cost", 1),
          ("value", "cost", 100), ("cost", "clicks", 1), ("cost", "value", 100)]


def known_values(data_dir, margin=None):
    """Every figure the data holds or that follows from it in one step: a cell, a total (overall or per
    value of a text column), a share of the overall total, or a standard PPC ratio of two totals."""
    vals = set()
    for p in sorted(pathlib.Path(data_dir).glob("*.csv")):
        head, rows = read_export(p)
        if not rows:
            continue
        numeric = [h for h in head if sum(num(r[h]) is not None for r in rows) >= max(1, len(rows) * 0.6)]
        text_cols = [h for h in head if h not in numeric]
        role = {}
        for h in numeric:
            for rname, rx in ROLES.items():
                if rname not in role and rx.search(h.strip()):
                    role[rname] = h
        for r in rows:
            for h in numeric:
                v = num(r[h])
                if v is not None:
                    vals.add(v)
            for top, bot, times in RATIOS:  # per row: a search's own cost per click or per conversion
                if top in role and bot in role and num(r[role[bot]]):
                    vals.add((num(r[role[top]]) or 0) / num(r[role[bot]]) * times)
        # Searches grouped by a word or phrase in them ("DIY", "jobs", "near me"): the totals an n-gram table prints.
        term_col = next((h for h in text_cols if re.search(r"search term|keyword|query", h, re.I)), None)
        if term_col and len(rows) <= 20000:
            grams = {}
            for r in rows:
                words = re.findall(r"[a-z0-9']+", r[term_col].lower())
                seen = set()
                for n in (1, 2, 3):
                    for i in range(len(words) - n + 1):
                        seen.add(" ".join(words[i:i + n]))
                for g in seen:
                    grams.setdefault(g, []).append(r)
            for g, rs in grams.items():
                if len(rs) >= 2:
                    for h in numeric:
                        vals.add(sum(num(r[h]) or 0 for r in rs))
        groupings = [{"": rows}]
        for t in text_cols:
            g = {}
            for r in rows:
                g.setdefault(r[t].strip(), []).append(r)
            if 1 < len(g) <= 400:
                groupings.append(g)
        for groups in groupings:
            totals = []
            for rs in groups.values():
                tot = {h: sum(num(r[h]) or 0 for r in rs) for h in numeric}
                totals.append(tot)
                vals.update(tot.values())
                for top, bot, times in RATIOS:
                    if top in role and bot in role and tot[role[bot]]:
                        vals.add(tot[role[top]] / tot[role[bot]] * times)
                if margin and "value" in role and "cost" in role:  # a shop's profit: sales x margin - cost
                    pr = tot[role["value"]] * margin - tot[role["cost"]]
                    vals.update((pr, abs(pr)))
            grand = {h: sum(t[h] for t in totals) for h in numeric}
            for t in totals:
                rest = {h: grand[h] - t[h] for h in numeric}  # everything but this campaign: "non-brand"
                vals.update(rest.values())
                for h in numeric:
                    if grand[h]:
                        vals.add(t[h] / grand[h] * 100)
                for top, bot, times in RATIOS:
                    if top in role and bot in role and rest[role[bot]]:
                        vals.add(rest[role[top]] / rest[role[bot]] * times)
    vals |= window_values(data_dir, margin)
    return vals


def window_values(data_dir, margin=None):
    """Totals, daily averages and ratios over the date windows an answer quotes: before and since each change
    in the change history, between two changes, and the last 7, 14, 28 and 30 days. Per campaign, for all,
    and for all but one campaign (the "without brand" figure)."""
    from datetime import date, timedelta
    vals = set()
    d = pathlib.Path(data_dir)
    cuts = set()
    for p in d.glob("*.csv"):
        head, rows = read_export(p)
        col = next((h for h in head if re.search(r"date|time", h, re.I)), None)
        if col and any(re.search(r"change", h, re.I) for h in head):
            for r in rows:
                m = re.search(r"\d{4}-\d{2}-\d{2}", r[col])
                if m:
                    cuts.add(m.group(0))
    for p in sorted(d.glob("*.csv")):
        head, rows = read_export(p)
        dcol = next((h for h in head if h.strip().lower() in ("day", "date")), None)
        if not dcol or not rows:
            continue
        ccol = next((h for h in head if h.strip().lower() in ("campaign", "campaign name")), None)
        numeric = [h for h in head if h not in (dcol, ccol) and sum(num(r[h]) is not None for r in rows) >= len(rows) * 0.6]
        role = {}
        for h in numeric:
            for rname, rx in ROLES.items():
                if rname not in role and rx.search(h.strip()):
                    role[rname] = h
        days = sorted({r[dcol][:10] for r in rows})
        if len(days) < 14:
            continue
        end = date.fromisoformat(days[-1])
        pts = sorted(set(c for c in cuts if days[0] < c <= days[-1]) |
                     {(end - timedelta(days=n - 1)).isoformat() for n in (7, 14, 28, 30)})
        edges = [days[0]] + pts
        windows = set()
        for i, a in enumerate(edges):
            for b in edges[i + 1:] + ["~"]:
                hi = days[-1] if b == "~" else (date.fromisoformat(b) - timedelta(days=1)).isoformat()
                if a <= hi:
                    windows.add((a, hi))
        groups = {}
        for r in rows:
            groups.setdefault(r[ccol].strip() if ccol else "", []).append(r)
        for lo, hi in windows:
            n_days = (date.fromisoformat(hi) - date.fromisoformat(lo)).days + 1
            tots = {}
            for g, rs in groups.items():
                tots[g] = {h: sum(num(r[h]) or 0 for r in rs if lo <= r[dcol][:10] <= hi) for h in numeric}
            grand = {h: sum(t[h] for t in tots.values()) for h in numeric}
            sets = list(tots.values()) + [grand] + [{h: grand[h] - t[h] for h in numeric} for t in tots.values()]
            for t in sets:
                for h in numeric:
                    vals.update((t[h], t[h] / n_days))
                for top, bot, times in RATIOS:
                    if top in role and bot in role and t[role[bot]]:
                        vals.add(t[role[top]] / t[role[bot]] * times)
                if margin and "value" in role and "cost" in role:
                    pr = t[role["value"]] * margin - t[role["cost"]]
                    vals.update((pr, abs(pr), pr / n_days))
    return vals


FIG = re.compile(r"(?<![\w.])([$£€])?\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(k|K|%|x|×)?(?![\w])")
DATE_NEAR = re.compile(r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?$", re.I)


def figures(text):
    """The figures a reader would check: money, percentages, ratios, and numbers of 100 or more.
    Dates, years and small counts are left out."""
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", text)
    out = []
    for m in FIG.finditer(text):
        cur, whole, dec, unit = m.group(1), m.group(2), m.group(3) or "", m.group(4) or ""
        v = float((whole + dec).replace(",", ""))
        if unit in ("k", "K"):
            v *= 1000
        before = text[max(0, m.start() - 12):m.start()].strip()
        if not cur and not unit and not dec and (v < 100 or (1990 <= v <= 2100) or DATE_NEAR.search(before)):
            continue
        out.append((m.group(0).strip(), v, unit, len(dec) - 1 if dec else 0))
    return out


def matches(v, known, decimals=0):
    """The figure as written equals a known value rounded the same way (2 decimals shown: within 0.005)."""
    tol = 0.5 * 10 ** (-decimals) + 1e-9
    import bisect
    i = bisect.bisect_left(known, v - tol)
    return i < len(known) and known[i] <= v + tol


def factcheck(answer_text, data_dir, extra=(), margin=None):
    known = sorted(known_values(data_dir, margin) | set(extra))
    bad = []
    figs = figures(answer_text)
    for raw, v, unit, dec in figs:
        if unit in ("k", "K"):
            dec = -3 if v % 1000 == 0 else -2  # "$9k" or "$9.4k": rounded to the thousand or hundred
            ok = matches(v, known, dec)
        elif unit in ("x", "\u00d7"):
            ok = matches(v, known, dec) or matches(v * 100, known, dec - 2)
        else:
            ok = matches(v, known, dec)
        if not ok:
            bad.append(raw)
    return {"figures": len(figs), "unmatched": bad}


MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
RANGE = re.compile(r"\b(\d{1,2})(?:\s+([A-Za-z]{3,9})\.?)?\s*(?:to|-|\u2013|until)\s*(\d{1,2})\s+([A-Za-z]{3,9})\b")


def _daily(data_dir):
    """The daily campaign export: (rows, day column, campaign column, numeric columns, the cells of every other
    export, which a figure may quote as it stands: a budget in the change history, a total in the returns report)."""
    found, cells = None, set()
    for p in sorted(pathlib.Path(data_dir).glob("*.csv")):
        head, rows = read_export(p)
        dcol = next((h for h in head if h.strip().lower() in ("day", "date")), None)
        if found is None and dcol and len({r[dcol][:10] for r in rows}) >= 14:
            ccol = next((h for h in head if h.strip().lower() in ("campaign", "campaign name")), None)
            numeric = [h for h in head if h not in (dcol, ccol)
                       and sum(num(r[h]) is not None for r in rows) >= len(rows) * 0.6]
            found = (rows, dcol, ccol, numeric)
            continue
        for r in rows:
            for v in r.values():
                for x in re.findall(r"\d[\d,]*(?:\.\d+)?", str(v)):
                    cells.add(float(x.replace(",", "")))
    return (found + (cells,)) if found else None


def label_check(answer_text, data_dir):
    """A figure with a date range beside it must be the figure for that range. Lists each money figure whose
    sentence names a range, that does not match that range's totals, daily averages or ratios, but sits within 8%
    of one: the sign of a sum taken over a day too many or too few (6 Dec audit: "spent 16,006.82 from 6 Nov to
    5 Dec" when those 30 days hold 15,796.29)."""
    from datetime import date
    got = _daily(data_dir)
    if not got:
        return []
    rows, dcol, ccol, numeric, cells = got
    days = sorted({r[dcol][:10] for r in rows})
    last = date.fromisoformat(days[-1])
    groups = {}
    for r in rows:
        groups.setdefault(r[ccol].strip() if ccol else "", []).append(r)
    role = {}
    for h in numeric:
        for rname, rx in ROLES.items():
            if rname not in role and rx.search(h.strip()):
                role[rname] = h
    out = []
    for sent in re.split(r"(?<=[.!?;])\s+(?=[A-Z(*\-])|\n+", answer_text):
        ranges = list(RANGE.finditer(sent))
        for m in ranges:
            d1, m1, d2, m2 = m.groups()
            mo2 = MONTHS.get(m2[:3].lower())
            mo1 = MONTHS.get((m1 or m2)[:3].lower())
            if not mo1 or not mo2:
                continue
            try:
                y2 = last.year if mo2 <= last.month else last.year - 1
                y1 = y2 if mo1 <= mo2 else y2 - 1
                lo, hi = date(y1, mo1, int(d1)).isoformat(), date(y2, mo2, int(d2)).isoformat()
            except ValueError:
                continue
            if lo > hi or lo < days[0] or hi > days[-1]:
                continue
            n = (date.fromisoformat(hi) - date.fromisoformat(lo)).days + 1
            tots = {g: {h: sum(num(r[h]) or 0 for r in rs if lo <= r[dcol][:10] <= hi) for h in numeric}
                    for g, rs in groups.items()}
            grand = {h: sum(t[h] for t in tots.values()) for h in numeric}
            vals = []
            # Money is compared with money columns only: a click count can sit within a few % of a cost by chance.
            money_cols = [role[k] for k in ("cost", "value") if k in role] or numeric
            named = {}
            sets = [(g or "all", t) for g, t in tots.items()] + [("all campaigns", grand)] + \
                   [(f"all but {g}", {h: grand[h] - t[h] for h in numeric}) for g, t in tots.items()]
            for g, t in sets:
                for h in money_cols:
                    named[t[h]] = f"{g}, {h}"
                    named[t[h] / n] = f"{g}, {h} a day"
                for top, bot, times in RATIOS:
                    if top in role and bot in role and t[role[bot]]:
                        named.setdefault(t[role[top]] / t[role[bot]] * times, f"{g}, {top} / {bot}")
            vals = sorted(named)
            for fm in FIG.finditer(sent):
                hit = [f for f in figures(fm.group(0))]
                if not hit:
                    continue
                raw, v, unit, dec = hit[0]
                if unit or not (raw[0] in "$£€" or dec > 0) or v < 10 or v in cells:
                    continue
                # Each figure belongs to the nearest date range in its sentence, and estimates are left alone.
                # "X a day from A to B": a range after the figure, with no "and" or comma between, is the figure's own.
                nxt = next((r for r in ranges if r.start() >= fm.end()), None)
                if nxt is not None and not re.search(r"\band\b|,|;|\bbut\b|\bwhile\b", sent[fm.end():nxt.start()]) \
                        and nxt.start() - fm.end() <= 40:
                    own = nxt
                else:
                    own = min(ranges, key=lambda r: min(abs(r.start() - fm.end()), abs(fm.start() - r.end())))
                if own is not m:
                    continue
                around = sent[max(0, fm.start() - 14):fm.end() + 40].lower()
                if re.search(r"about|around|roughly|nearly|almost|~|once late|expected|estimate", around):
                    continue
                if matches(v, vals, dec):
                    continue
                near = min(vals, key=lambda x: abs(x - v)) if vals else None
                if near and 0.003 < abs(near - v) / max(abs(near), 1e-9) <= 0.08:
                    out.append((raw, f"{m.group(0)}", near, sent.strip(), named[near]))
    return out


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Check every figure in an answer against the exports.")
    ap.add_argument("answer")
    ap.add_argument("data")
    ap.add_argument("--also", action="append", default=[],
                    help="A file of figures already checked, such as a PPC.io script's printed output")
    ap.add_argument("--margin", type=float, default=None, help="Gross margin (0.4) so profit lines can be checked")
    ap.add_argument("--vat", type=float, default=0.0, help="VAT in the conversion value (0.2): profit is then"
                    " value / (1 + VAT) x margin - cost, the basis the audit uses")
    a = ap.parse_args(argv[1:])
    if a.margin and a.vat:
        a.margin = a.margin / (1 + a.vat)
    text = pathlib.Path(a.answer).read_text(errors="replace")
    extra = set()
    for f in a.also:
        extra.update(v for _, v, _, _ in figures(pathlib.Path(f).read_text(errors="replace")))
    r = factcheck(text, a.data, extra, a.margin)
    off = label_check(text, a.data)
    if extra:  # a figure the agent computed and passed with --also stands (AX run: correct group sums stayed flagged)
        def _v(raw):
            try:
                return float(re.sub(r"[^\d.]", "", raw.replace(",", "")) or "nan")
            except ValueError:
                return float("nan")
        off = [x for x in off if not any(abs(v - _v(x[0])) <= max(0.005, abs(v) * 0.0005) for v in extra)]
    if off:
        print(f"WRONG FOR ITS DATES: {len(off)} figure(s) sit beside a date range but are not that range's figure.")
        for raw, rng, near, sent, what in off:
            print(f"  - {raw} ({rng}): the nearest figure for those dates is {near:,.2f} ({what}). Recompute it over"
                  f" exactly those days, or fix the dates."
                  f" ...{' '.join(sent.split())[:160]}...")
    if not r["unmatched"]:
        if off:
            return 1
        print(f"FIGURES OK: all {r['figures']} figures trace to the exports.")
        return 0
    print(f"CHECK THESE {len(r['unmatched'])} of {r['figures']} figures: none traces to the exports in one step.")
    print("For each: recompute it in python over the export's dates, say what it is (a sum of named rows,"
          " an estimate and how), or cut it.")
    seen = set()
    lines = text.splitlines()
    for raw in r["unmatched"]:
        if raw in seen:
            continue
        seen.add(raw)
        line = next((l for l in lines if raw in l), "")
        i = line.find(raw)
        print(f"  - {raw}: ...{' '.join(line[max(0, i - 90):i + 90].split())}...")
    print("(Exit code 1 means figures to look at, not a crash. A figure you computed yourself can stay if the answer"
          " says how it was made; pass the script output that holds it with --also and run again.)")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except BrokenPipeError:
        pass
