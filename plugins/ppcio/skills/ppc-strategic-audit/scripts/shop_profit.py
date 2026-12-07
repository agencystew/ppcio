#!/usr/bin/env python3
"""Profit per campaign for an online shop, Performance Max with its brand searches taken out, and the
brand cover check to run before excluding the brand from Performance Max.

    python3 shop_profit.py --dir <exports folder> --margin 0.4 [--vat 0.2] [--brand "harbourline"] [--currency £]

Reads from the folder (found by their headers): the campaigns export (Cost, Conv. value), the Performance
Max search terms export, and the search terms export. Prints figures the audit answer can quote as they
are. Cold-start runs, 7 Dec 2026: 3 of 3 shop audits worked these out by hand (the core of the answer),
and none checked that brand searches still had a campaign once Performance Max stopped buying them.
"""
import argparse
import csv
import io
import re
import sys
from pathlib import Path


def num(x):
    s = str(x or "").replace(",", "").replace("%", "").strip()
    s = re.sub(r"^[^\d.-]+", "", s)
    try:
        return float(s)
    except ValueError:
        return 0.0


def m(cur, x):
    return f"-{cur}{-x:,.0f}" if x < 0 else f"{cur}{x:,.0f}"


def read(path):
    """Rows of a Google Ads CSV export, skipping the title lines above the header."""
    text = Path(path).read_text(encoding="utf-8-sig", errors="ignore")
    lines = text.splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith(("Campaign,", "Search term,", "Campaign\t", "Search term\t"))), None)
    if head is None:
        return [], ""
    dates = next((l.strip('" ') for l in lines[:head] if re.search(r"\d{4}", l)), "")
    rows = list(csv.DictReader(io.StringIO("\n".join(lines[head:]))))
    return [r for r in rows if not str(r.get("Campaign", "")).startswith("Total")], dates


def find(folder, need, prefer=None):
    best = None
    for p in sorted(Path(folder).glob("*.csv")):
        rows, dates = read(p)
        if rows and all(k in rows[0] for k in need):
            if prefer and prefer in p.name:
                return rows, dates, p.name
            best = best or (rows, dates, p.name)
    return best or ([], "", None)


def main():
    try:  # record every printed figure in the folder's ledger (core/facts.py): answers quote only these
        import importlib.util as _ilu, os as _os
        _sp = _ilu.spec_from_file_location("ppcio_facts", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "..", "core", "facts.py"))
        _fx = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_fx); _fx.capture(__file__)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Shop profit per campaign, Performance Max without brand, brand cover check")
    ap.add_argument("--dir", default=".", help="Folder with the exports")
    ap.add_argument("--margin", type=float, required=True, help="Gross margin as a share of the sale, e.g. 0.4")
    ap.add_argument("--vat", type=float, default=0.0, help="VAT inside the conversion value, e.g. 0.2; 0 if none (default)")
    ap.add_argument("--brand", default="", help="Brand words, comma separated or a regex (default: campaigns named brand)")
    ap.add_argument("--currency", default="£")
    ap.add_argument("--target-roas", type=float, default=None)
    a = ap.parse_args()
    cur = a.currency
    words = [w.strip() for w in re.split(r"[,|]", a.brand) if w.strip()]
    brand_re = re.compile("|".join(re.escape(w) for w in words), re.I) if words else None
    is_brand_camp = lambda c: bool(re.search(r"\bbrand", c, re.I)) or bool(brand_re and brand_re.search(c))
    be = (1 + a.vat) / a.margin

    camps, dates, name = find(a.dir, ["Campaign", "Cost", "Conv. value"], prefer="90")
    if not camps:
        sys.exit("No campaigns export with Cost and Conv. value columns in this folder. Export Campaigns with"
                 " Conv. value over the audit dates, then run this again.")
    rows = []
    for r in camps:
        c, v = num(r.get("Cost")), num(r.get("Conv. value"))
        if c <= 0 and v <= 0:
            continue
        profit = v / (1 + a.vat) * a.margin - c
        rows.append((r["Campaign"], c, v, profit))
    print(f"=== PROFIT BY CAMPAIGN ({dates or name}) ===")
    print(f"Margin {a.margin:.0%}, VAT in the value {a.vat:.0%}: break-even ROAS {be:.2f}"
          + (f", target {a.target_roas:.2f}" if a.target_roas else "") + ".")
    print("Gross profit after ad cost = sales value / (1 + VAT) x margin - ad cost.")
    for c_, c, v, p in sorted(rows, key=lambda x: x[3]):
        print(f"  {c_:<34} cost {cur}{c:,.0f}  sales {cur}{v:,.0f}  ROAS {v / c if c else 0:.2f}  profit {m(cur, p)}"
              + ("  [brand]" if is_brand_camp(c_) else "") + ("  LOSES MONEY" if p < 0 else ""))
    tc, tv = sum(r[1] for r in rows), sum(r[2] for r in rows)
    print(f"  {'Account':<34} cost {cur}{tc:,.0f}  sales {cur}{tv:,.0f}  ROAS {tv / tc:.2f}  profit {m(cur, sum(r[3] for r in rows))}")
    losers = [r for r in rows if r[3] < 0]
    if losers:
        print(f"{len(losers)} of {len(rows)} campaigns lose money after margin: "
              + ", ".join(f"{r[0]} ({m(cur, r[3])})" for r in sorted(losers, key=lambda x: x[3])) + ". Quote this count as printed.")

    pst, pdates, _ = find(a.dir, ["Search term", "Campaign", "Conv. value"], prefer="pmax")
    pst = [r for r in pst if re.search(r"pmax|performance", r.get("Campaign", ""), re.I)] or (pst if _ and "pmax" in _ else [])
    bc = bv = 0.0
    if pst and brand_re:
        b_rows = [r for r in pst if brand_re.search(r["Search term"])]
        bc, bv = sum(num(r.get("Cost")) for r in b_rows), sum(num(r.get("Conv. value")) for r in b_rows)
        pm = [r for r in rows if re.search(r"pmax|performance", r[0], re.I)]
        if pm:
            pc, pv = sum(r[1] for r in pm), sum(r[2] for r in pm)
            nc, nv = pc - bc, pv - bv
            np_ = nv / (1 + a.vat) * a.margin - nc
            print(f"\n=== PERFORMANCE MAX WITHOUT ITS BRAND SEARCHES ({pdates or dates}) ===")
            print(f"Performance Max: cost {cur}{pc:,.0f}, sales {cur}{pv:,.0f}, ROAS {pv / pc:.2f}.")
            print(f"Brand searches inside it (its search terms report): cost {cur}{bc:,.0f}, sales {cur}{bv:,.0f}"
                  f" ({bv / pv:.0%} of its sales).")
            print(f"Without them: cost {cur}{nc:,.0f}, sales {cur}{nv:,.0f}, ROAS {nv / nc if nc else 0:.2f}"
                  f" against break-even {be:.2f}: profit {m(cur, np_)}" + ("  LOSES MONEY" if np_ < 0 else "") + ".")
            print("The search terms report does not list every search Performance Max paid for, so the brand part"
                  " is at least this; say so in one line.")
        nb_c = sum(r[1] for r in rows if not is_brand_camp(r[0])) - bc
        nb_v = sum(r[2] for r in rows if not is_brand_camp(r[0])) - bv
        if nb_c > 0:
            print(f"Non-brand account (Brand campaigns and Performance Max brand searches out): cost {cur}{nb_c:,.0f},"
                  f" sales {cur}{nb_v:,.0f}, ROAS {nb_v / nb_c:.2f} against break-even {be:.2f}.")

        # Brand cover: which brand searches would have no campaign once Performance Max excludes the brand.
        st, _, _ = find(a.dir, ["Search term", "Campaign", "Match type"])
        in_brand = {r["Search term"].lower() for r in st if is_brand_camp(r.get("Campaign", ""))}
        orphans = sorted({r["Search term"].lower() for r in b_rows} - in_brand,
                         key=lambda s: -sum(num(r.get("Conv. value")) for r in b_rows if r["Search term"].lower() == s))
        print("\n=== BRAND COVER CHECK (before excluding the brand from Performance Max) ===")
        if orphans:
            ov = sum(num(r.get("Conv. value")) for r in b_rows if r["Search term"].lower() in orphans)
            print(f"{len(orphans)} brand search(es) Performance Max won never showed the Brand campaign: "
                  + ", ".join(f"'{s}'" for s in orphans[:6]) + f" ({cur}{ov:,.0f} of sales).")
            print(f"First add \"{words[0]}\" as a PHRASE match keyword in the Brand campaign (an exact keyword does not"
                  " catch these), check it shows for them, then exclude the brand from Performance Max. In that order:"
                  " the other way round these sales have nowhere to show for a few days.")
        else:
            print("Every brand search Performance Max won also showed the Brand campaign; excluding the brand is safe.")
    elif pst and not brand_re:
        print("\nPerformance Max search terms are here, but no --brand words: pass them to split out its brand sales.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
