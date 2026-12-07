"""What every logged change did, for every campaign, so no agent works out a before-and-after by hand.

AX bench, 7 Dec 2026: 11 of 22 cold agents hand-coded before/after windows around change dates, and the 9/10
answers were the ones that quoted them (Hero Tents ROAS 5.73 before its budget cut, PMax spend £167 to £55 a day
after the 600% target, the cost per conversion before a tracking fault). Two answers were capped at 6 for a
window they got wrong. This prints them all, with dates, and records them in the figure ledger.

Run in the work folder:
  python3 change_impact.py --dir . [--brand "brandword"] [--currency £] [--shop]
        [--negatives negatives.txt --search-terms search_terms_90d.csv] [--window 28]

For each change date: the changed campaign (or every campaign, for an account-wide change) before vs after,
over up to --window days each side and over the whole file each side: cost a day, clicks a day, cost per
click, conversion rate, conversions a day and cost per conversion (or ROAS for a shop). Then every OTHER
campaign whose spend or cost per click moved 25% or more on the same day (a knock-on effect). A conversion
setting change also prints each campaign's clean baseline from before it. With --negatives, each campaign's
cost per conversion (or ROAS) with the blocked searches taken out.
"""
import argparse
import datetime as dt
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_figures import read_export  # noqa: E402

try:
    import facts as _facts
    _facts.capture(__file__)
except Exception:  # noqa: BLE001
    pass

MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def day_of(s):
    s = str(s or "").strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1).lower() in MON:
        return dt.date(int(m.group(3)), MON[m.group(1).lower()], int(m.group(2)))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})", s)
    if m and m.group(2).lower() in MON:
        return dt.date(int(m.group(3)), MON[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    return None


def num(s):
    s = re.sub(r"[^\d.\-]", "", str(s or "").replace(",", ""))
    try:
        return float(s) if s not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


def col(r, names):
    for n in names:
        for k in r:
            if k.strip().lower() == n.lower():
                return r[k]
    return ""


def short(d):
    return f"{d.day} {d.strftime('%b')}"


def find(dirp, pred):
    for p in sorted(pathlib.Path(dirp).glob("*.csv")):
        head, rows = read_export(p)
        if rows and pred([h.strip().lower() for h in head], rows):
            return p, head, rows
    return None, [], []


def load(dirp):
    _, _, drows = find(dirp, lambda h, rows: ("day" in h or "date" in h) and "campaign" in h and "cost" in h
                       and len({col(r, ["Day", "Date"])[:10] for r in rows}) >= 14)
    _, _, crows = find(dirp, lambda h, rows: any("change" in x for x in h) and any("date" in x for x in h))
    daily = {}
    for r in drows:
        d = day_of(col(r, ["Day", "Date"]))
        c = col(r, ["Campaign", "Campaign name"]).strip()
        if not d or not c:
            continue
        x = daily.setdefault(c, {}).setdefault(d, [0.0] * 5)
        for i, k in enumerate((["Cost", "Spend"], ["Clicks"], ["Conversions", "Conv."], ["Conv. value", "Revenue"],
                               ["Impr.", "Impressions"])):
            x[i] += num(col(r, k))
    changes = []
    for r in crows:
        d = day_of(col(r, ["Date & time", "Date", "Time"]))
        if d:
            changes.append((d, col(r, ["Campaign"]).strip(), col(r, ["Change", "Changes", "Description"]).strip(),
                            col(r, ["User", "Changed by"]).strip()))
    return daily, sorted(changes)


def tot(daily, camps, lo, hi):
    t = [0.0] * 5
    n = (hi - lo).days + 1
    for c in camps:
        for d, x in daily.get(c, {}).items():
            if lo <= d <= hi:
                for i in range(5):
                    t[i] += x[i]
    return t, max(n, 1)


def describe(t, n, cur, shop):
    cost, clicks, conv, val, _ = t
    bits = [f"{cur}{cost / n:,.2f} a day", f"{clicks / n:,.1f} clicks a day"]
    bits.append(f"{cur}{cost / clicks:,.2f} a click" if clicks else "no clicks")
    bits.append(f"conversion rate {conv / clicks * 100:.1f}%" if clicks else "")
    if shop:
        bits.append(f"ROAS {val / cost:.2f} ({cur}{val:,.2f} sales on {cur}{cost:,.2f})" if cost else "no spend")
    else:
        bits.append(f"{conv / n:,.2f} conversions a day, " + (f"{cur}{cost / conv:,.2f} each" if conv else "none")
                    + f" ({conv:,.1f} conversions on {cur}{cost:,.2f})")
    return ", ".join(b for b in bits if b)


def is_conv_setting(text):
    return bool(re.search(r"conversion action|primary|secondary|counting|count changed|call length", text, re.I))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Before and after every logged change, for every campaign.")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--brand", default="", help="Brand word or campaign pattern: brand campaigns are marked")
    ap.add_argument("--currency", default="")
    ap.add_argument("--shop", action="store_true", help="Judge on sales value (ROAS) instead of cost per conversion")
    ap.add_argument("--window", type=int, default=28)
    ap.add_argument("--negatives", help="Your negatives list (one per line; [exact], \"phrase\" or broad; 'Campaign: word' for one campaign)")
    ap.add_argument("--search-terms", help="The search terms export the negatives are judged on")
    a = ap.parse_args(argv)
    daily, changes = load(a.dir)
    if not daily:
        print("No daily campaign export (Day, Campaign, Cost...) in the folder: nothing to compare.")
        return 1
    days = sorted({d for c in daily.values() for d in c})
    start, end = days[0], days[-1]
    cur = a.currency
    if not cur:
        sample = " ".join(c[2] for c in changes)
        cur = "£" if "£" in sample else "€" if "€" in sample else "A$" if "A$" in sample else "$"
    shop = a.shop
    if not shop:
        c_, v_ = sum(x[0] for c in daily.values() for x in c.values()), sum(x[3] for c in daily.values() for x in c.values())
        shop = c_ > 0 and v_ / c_ >= 0.5
    brand = (lambda c: bool(a.brand) and (a.brand.lower() in c.lower() or "brand" in c.lower())) if a.brand else (lambda c: "brand" in c.lower())
    camps = sorted(daily)
    print(f"=== WHAT EACH CHANGE DID  (daily export {short(start)} to {short(end)} {end.year}; "
          + ("judged on ROAS" if shop else "judged on cost per conversion") + ") ===")
    print("Quote these figures with their dates. They are recorded in this folder's figure ledger.\n")
    if not changes:
        print("No change history in the folder. Add it (Change history, the same dates) to see what each change did.")
    by_day = {}
    for d, c, w, u in changes:
        by_day.setdefault(d, []).append((c, w, u))
    for d in sorted(by_day):
        if not (start < d <= end):
            continue
        lo_b, hi_b = max(start, d - dt.timedelta(days=a.window)), d - dt.timedelta(days=1)
        lo_a, hi_a = d, min(end, d + dt.timedelta(days=a.window - 1))
        print(f"--- {short(d)} {d.year}")
        touched = set()
        for c, w, u in by_day[d]:
            print(f"  Change: {c or '(account)'}: {w}" + (f" ({u})" if u else ""))
            if c in daily:
                touched.add(c)
            elif not c or c.startswith("("):
                touched |= {x for x in camps if not brand(x)} if is_conv_setting(w) else set()
        for c in sorted(touched):
            tb, nb = tot(daily, [c], lo_b, hi_b)
            ta, na = tot(daily, [c], lo_a, hi_a)
            if not (tb[0] or ta[0]):
                continue
            print(f"  {c}{' (brand)' if brand(c) else ''}")
            print(f"    before {short(lo_b)} to {short(hi_b)} ({nb} days): {describe(tb, nb, cur, shop)}")
            print(f"    after  {short(lo_a)} to {short(hi_a)} ({na} days): {describe(ta, na, cur, shop)}")
            if (lo_b, hi_a) != (start, end) and (lo_b > start or hi_a < end):
                fb, fnb = tot(daily, [c], start, hi_b)
                fa, fna = tot(daily, [c], lo_a, end)
                print(f"    whole file before {short(start)} to {short(hi_b)}: {describe(fb, fnb, cur, shop)}")
                print(f"    whole file after  {short(lo_a)} to {short(end)}: {describe(fa, fna, cur, shop)}")
        # Knock-on: campaigns the change did not name whose spend or click price moved on the day.
        moved = []
        for c in camps:
            if c in touched:
                continue
            tb, nb = tot(daily, [c], max(start, d - dt.timedelta(days=14)), hi_b)
            ta, na = tot(daily, [c], lo_a, min(end, d + dt.timedelta(days=13)))
            if tb[0] < 1 or ta[1] < 1 or tb[1] < 1:
                continue
            cs = (ta[0] / na) / (tb[0] / nb) - 1
            cp = (ta[0] / ta[1]) / (tb[0] / tb[1]) - 1
            if abs(cs) >= 0.25 or abs(cp) >= 0.25:
                moved.append((c, tb, nb, ta, na))
        if moved and len(moved) <= 6:
            print("  Also moved that day (not named in the change; a knock-on, or another cause):")
            for c, tb, nb, ta, na in moved:
                print(f"    {c}: 14 days before {describe(tb, nb, cur, shop)}; 14 days after {describe(ta, na, cur, shop)}")
        print()
    # Clean baseline before a conversion-setting change.
    conv_days = [d for d in by_day if any(is_conv_setting(w) for _, w, _ in by_day[d]) and start < d <= end]
    if conv_days:
        f = min(conv_days)
        hi = f - dt.timedelta(days=1)
        print(f"=== CLEAN BASELINE: before the conversion setting changed on {short(f)} ({short(start)} to {short(hi)}) ===")
        nb_c = [c for c in camps if not brand(c)]
        t, n = tot(daily, nb_c, start, hi)
        print(f"  All non-brand campaigns together: {describe(t, n, cur, shop)}")
        t2, n2 = tot(daily, nb_c, f, end)
        print(f"  Since ({short(f)} to {short(end)}), on Google's count: {describe(t2, n2, cur, shop)}")
        for c in nb_c:
            t, n = tot(daily, [c], start, hi)
            if t[0]:
                print(f"  {c}: {describe(t, n, cur, shop)}")
        print()
    if a.negatives and a.search_terms:
        _waste_removed(a, daily, camps, start, end, cur, shop)
    return 0


def _waste_removed(a, daily, camps, start, end, cur, shop):
    head, rows = read_export(a.search_terms)
    negs = []
    for line in pathlib.Path(a.negatives).read_text(errors="replace").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        camp = ""
        m = re.match(r"([^:\[\"]+):\s*(.+)$", line)
        if m and m.group(1).strip() in daily:
            camp, line = m.group(1).strip(), m.group(2).strip()
        if line.startswith("[") and line.endswith("]"):
            negs.append(("exact", line[1:-1].lower().strip(), camp))
        elif line.startswith('"') and line.endswith('"'):
            negs.append(("phrase", line[1:-1].lower().strip(), camp))
        else:
            negs.append(("broad", line.lower(), camp))
    blocked = {}
    for r in rows:
        term = col(r, ["Search term", "Search terms"]).lower().strip()
        c = col(r, ["Campaign"]).strip()
        words = term.split()
        for kind, n, nc in negs:
            if nc and nc != c:
                continue
            hit = (term == n) if kind == "exact" else (f" {n} " in f" {term} ") if kind == "phrase" else all(w in words for w in n.split())
            if hit:
                b = blocked.setdefault(c, [0.0, 0.0, 0.0])
                b[0] += num(col(r, ["Cost"])); b[1] += num(col(r, ["Conversions", "Conv."])); b[2] += num(col(r, ["Conv. value"]))
                break
    print(f"=== WITH THE BLOCKED SEARCHES TAKEN OUT ({short(start)} to {short(end)}, the search terms' cost per campaign) ===")
    for c in sorted(blocked):
        t, _ = tot(daily, [c], start, end)
        cost, conv, val = t[0] - blocked[c][0], t[2] - blocked[c][1], t[3] - blocked[c][2]
        if shop:
            print(f"  {c}: blocks {cur}{blocked[c][0]:,.2f}; ROAS {t[3] / t[0]:.2f} now, {val / cost:.2f} without them" if t[0] and cost else f"  {c}: blocks {cur}{blocked[c][0]:,.2f}")
        else:
            print(f"  {c}: blocks {cur}{blocked[c][0]:,.2f} ({blocked[c][1]:g} conversions); cost per conversion "
                  + (f"{cur}{t[0] / t[2]:,.2f} now, {cur}{cost / conv:,.2f} without them" if t[2] and conv else "n/a"))
    tb = [sum(b[i] for b in blocked.values()) for i in range(3)]
    print(f"  All together: {cur}{tb[0]:,.2f} blocked, {tb[1]:g} conversions lost.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
