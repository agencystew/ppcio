#!/usr/bin/env python3
"""Break-even maths for paid search, from the owner's own numbers.

Usage:
  python3 break_even.py --ticket 450 --margin 0.55 --close-rate 0.6 \
      [--cvr 0.06] [--cpc 18] [--budget 3000]

--ticket      average sale or job value, in money
--margin      gross margin as a fraction (0.55) or a percent (55)
--close-rate  share of leads that become paying customers (fraction or percent)
--cvr         share of clicks that become leads (optional)
--cpc         typical cost per click in the category (optional)
--budget      monthly ad budget (optional)

Prints what one customer is worth, the most a lead and a click can cost
before ads lose money, and what the budget buys. Every input is printed back
so the reader can see which numbers were given and which were guessed.
"""
import argparse


def frac(x):
    x = float(x)
    return x / 100 if x > 1 else x


def money(x):
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", type=float, required=True)
    ap.add_argument("--margin", required=True)
    ap.add_argument("--close-rate", required=True)
    ap.add_argument("--cvr")
    ap.add_argument("--cpc", type=float)
    ap.add_argument("--budget", type=float)
    ap.add_argument("--repeat", type=float, default=1.0,
                    help="jobs per customer over the period that counts (default 1)")
    a = ap.parse_args()
    margin, close = frac(a.margin), frac(a.close_rate)
    profit = a.ticket * margin * a.repeat
    max_cpl = profit * close
    print(f"Inputs: job value {money(a.ticket)}, margin {margin:.0%}, {a.repeat:g} job(s) per customer, "
          f"{close:.0%} of leads buy" + (f", {frac(a.cvr):.1%} of clicks become leads" if a.cvr else "")
          + (f", {money(a.cpc)} a click" if a.cpc else "") + (f", {money(a.budget)} a month" if a.budget else ""))
    print(f"Gross profit per customer: {money(profit)}")
    print(f"Break-even cost per lead: {money(max_cpl)} (above this, ads lose money on every lead)")
    if a.cvr:
        cvr = frac(a.cvr)
        max_cpc = max_cpl * cvr
        print(f"Break-even cost per click: {money(max_cpc)}")
        if a.cpc:
            verdict = "room to profit" if a.cpc < max_cpc * 0.8 else ("tight" if a.cpc <= max_cpc else "loses money at this click price")
            print(f"At {money(a.cpc)} a click: {verdict} ({a.cpc / max_cpc:.0%} of break-even)")
            cpl = a.cpc / cvr
            print(f"Expected cost per lead: {money(cpl)}; cost per customer: {money(cpl / close)}")
            if a.budget:
                clicks = a.budget / a.cpc
                leads = clicks * cvr
                cust = leads * close
                print(f"{money(a.budget)} a month buys about {clicks:,.0f} clicks, {leads:,.1f} leads, {cust:,.1f} customers, "
                      f"{money(cust * profit - a.budget)} gross profit after ad cost")
                if leads < 15:
                    print("Under 15 leads a month: Google's automatic bidding works best with more than this, "
                          "and a few lucky or unlucky weeks swing the numbers. Judge it over 60 to 90 days, not 14.")
    elif a.cpc:
        print(f"To break even at {money(a.cpc)} a click, at least {a.cpc / max_cpl:.1%} of clicks must become leads.")


if __name__ == "__main__":
    main()
