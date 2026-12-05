#!/usr/bin/env python3
"""PPC.io 90-Day Account Launch & Consolidated Structure Builder ($0 Local Math).

Enforces budget consolidation mathematically so small budgets never fragment,
locks Google Search only (Search Partners OFF, Display OFF) + Presence-only geo
targeting, checks RSA minimums (>=3 headlines <=30 chars, >=2 descriptions <=90
chars, never cutting mid-word), excludes 'free' from starter negatives so 'free
quote' searches are never blocked, and emits a real Google Ads Editor CSV with
official Editor column names and values.
"""
import argparse
import csv
import json
import pathlib

# Never include "free" here: it blocks high-intent "free quote" / "free estimate" searches.
STARTER_NEGATIVES = [
    "jobs", "hiring", "salary", "career", "diy", "youtube", "pdf",
    "reddit", "template", "course", "training", "internship", "wikipedia",
]

EDITOR_HEADERS = (
    [
        "Campaign", "Campaign status", "Campaign type", "Budget", "Networks",
        "Targeting method", "Location", "Ad Group", "Status", "Ad type",
        "Keyword", "Criterion Type",
    ]
    + [f"Headline {i}" for i in range(1, 16)]
    + [f"Description {i}" for i in range(1, 5)]
    + ["Final URL"]
)


def max_campaigns_for_budget(monthly_budget):
    b = float(monthly_budget)
    if b < 2500:
        return 2
    if b < 8000:
        return 4
    if b < 20000:
        return 6
    return 10


def trim_word_safe(text, limit):
    """Trim to <= limit chars without ever cutting a word in half."""
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s, False
    cut = s[:limit]
    if " " in cut and (len(s) > limit and s[limit] != " "):
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip(" -|,;:"), True


def empty_row():
    return {h: "" for h in EDITOR_HEADERS}


def build_launch_plan(spec, out_csv=""):
    biz = str(spec.get("business_name") or "Client").strip()
    # The buyer's budget and area are never guessed (review, 1 Dec 2026): a missing
    # budget or location stops the build, and a small budget stays as given.
    if not spec.get("monthly_budget"):
        raise SystemExit(json.dumps({"ok": False, "error": "NO_BUDGET: add monthly_budget to the spec."}))
    budget = float(spec["monthly_budget"])
    daily_total = round(budget / 30.4, 2)
    locs = spec.get("target_locations") or ([spec["location"]] if spec.get("location") else [])
    if isinstance(locs, str):
        locs = [locs]
    locs = [str(x).strip() for x in locs if str(x).strip()]
    if not locs:
        raise SystemExit(json.dumps({"ok": False, "error": "NO_LOCATION: add target_locations to the spec. The build never targets a whole country by default."}))
    primary_loc = locs[0]
    url = str(spec.get("final_url") or "https://example.com").strip()
    services = spec.get("services") or [{"name": "Core Service", "keywords": ["core service near me", "hire core service"]}]

    cap = max_campaigns_for_budget(budget)
    warnings = []
    if budget < 300:
        warnings.append(f"LOW_BUDGET: {budget:g} a month is about {daily_total:g} a day. Keep one campaign and the tightest keywords; data comes in slowly.")
    campaigns = []

    if len(services) <= cap:
        per_camp_daily = round(daily_total / max(1, len(services)), 2)
        for svc in services:
            campaigns.append({
                "name": f"Search - {svc['name']} - Exact & Phrase",
                "daily_budget": per_camp_daily,
                "services": [svc],
            })
    else:
        warnings.append(
            f"CONSOLIDATION_ENFORCED: Monthly budget (${budget:,.0f}) supports at most {cap} campaign(s) so conversion data does not fragment. "
            f"Consolidated {len(services)} services into {cap} cleanly named campaign(s)."
        )
        per_camp_daily = round(daily_total / cap, 2)
        if cap == 1:
            campaigns.append({"name": f"Search - {biz} Core Services - Exact & Phrase", "daily_budget": per_camp_daily, "services": list(services)})
        else:
            # Top (cap - 1) services get dedicated campaigns; remaining services share a clearly named multi-service campaign
            for svc in services[: cap - 1]:
                campaigns.append({"name": f"Search - {svc['name']} - Exact & Phrase", "daily_budget": per_camp_daily, "services": [svc]})
            campaigns.append({
                "name": f"Search - {biz} Additional Services - Exact & Phrase",
                "daily_budget": per_camp_daily,
                "services": list(services[cap - 1 :]),
            })

    rows = []
    for c in campaigns:
        # Campaign row (Google Search ONLY disables Search Partners & Display Network; Location of presence = Presence only)
        crow = empty_row()
        crow["Campaign"] = c["name"]
        crow["Campaign status"] = "Paused"
        crow["Campaign type"] = "Search"
        crow["Budget"] = f"{c['daily_budget']:.2f}"
        crow["Networks"] = "Google Search"
        crow["Targeting method"] = "Location of presence"
        rows.append(crow)

        # Target locations
        for loc in locs:
            lrow = empty_row()
            lrow["Campaign"] = c["name"]
            lrow["Location"] = loc
            lrow["Criterion Type"] = "Location"
            rows.append(lrow)

        # Campaign starter negatives ("Negative Phrase", NEVER "Phrase"!)
        for neg in STARTER_NEGATIVES:
            nrow = empty_row()
            nrow["Campaign"] = c["name"]
            nrow["Keyword"] = neg
            nrow["Criterion Type"] = "Negative Phrase"
            rows.append(nrow)

        for svc in c["services"]:
            sname = str(svc.get("name") or "Core Service").strip()
            surl = str(svc.get("final_url") or url).strip()

            raw_hls = [str(h).strip() for h in (svc.get("headlines") or []) if str(h).strip()]
            raw_descs = [str(d).strip() for d in (svc.get("descriptions") or []) if str(d).strip()]
            if len(raw_hls) < 3:
                warnings.append(f"RSA_MIN_HEADLINES: '{sname}' had {len(raw_hls)} headline(s). Added name-only headlines to reach 3. Replace them with real copy before launch.")
                # Name-only fallbacks: never a promise the business has not made.
                defaults_h = [trim_word_safe(sname, 30)[0], trim_word_safe(f"{sname} {primary_loc.split(',')[0]}", 30)[0], trim_word_safe(biz, 30)[0]]
                for dh in defaults_h:
                    if len(raw_hls) < 3 and dh not in raw_hls:
                        raw_hls.append(dh)
            if len(raw_descs) < 2:
                warnings.append(f"RSA_MIN_DESCRIPTIONS: '{sname}' had {len(raw_descs)} description(s). Added name-only descriptions to reach 2. Replace them with real copy before launch.")
                defaults_d = [
                    f"{sname} in {primary_loc} from {biz}.",
                    f"Contact {biz} about {sname} in {primary_loc}.",
                ]
                for dd in defaults_d:
                    if len(raw_descs) < 2 and dd not in raw_descs:
                        raw_descs.append(dd)

            clean_hls, clean_descs = [], []
            trimmed_cnt = 0
            for h in raw_hls[:15]:
                t, was_trimmed = trim_word_safe(h, 30)
                if was_trimmed:
                    trimmed_cnt += 1
                if t:
                    clean_hls.append(t)
            for d in raw_descs[:4]:
                t, was_trimmed = trim_word_safe(d, 90)
                if was_trimmed:
                    trimmed_cnt += 1
                if t:
                    clean_descs.append(t)
            if trimmed_cnt:
                warnings.append(f"RSA_WORD_TRIMMED: Trimmed {trimmed_cnt} line(s) in '{sname}' at word boundaries to fit 30/90-char limits.")

            # Ad Group row
            agrow = empty_row()
            agrow["Campaign"] = c["name"]
            agrow["Ad Group"] = sname
            agrow["Status"] = "Enabled"
            rows.append(agrow)

            # Keyword rows (Exact + Phrase)
            for kw in (svc.get("keywords") or [sname.lower()]):
                k = str(kw).strip()
                if not k:
                    continue
                for mtype in ("Exact", "Phrase"):
                    krow = empty_row()
                    krow["Campaign"] = c["name"]
                    krow["Ad Group"] = sname
                    krow["Keyword"] = k
                    krow["Criterion Type"] = mtype
                    krow["Final URL"] = surl
                    krow["Status"] = "Enabled"
                    rows.append(krow)

            # Responsive search ad row with real Headline 1..15 and Description 1..4 columns
            arow = empty_row()
            arow["Campaign"] = c["name"]
            arow["Ad Group"] = sname
            arow["Ad type"] = "Responsive search ad"
            arow["Status"] = "Enabled"
            arow["Final URL"] = surl
            for i, h in enumerate(clean_hls, 1):
                arow[f"Headline {i}"] = h
            for i, d in enumerate(clean_descs, 1):
                arow[f"Description {i}"] = d
            rows.append(arow)

    if out_csv:
        op = pathlib.Path(out_csv)
        op.parent.mkdir(parents=True, exist_ok=True)
        with op.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=EDITOR_HEADERS)
            w.writeheader()
            w.writerows(rows)

    roadmap = {
        "week_1": "Verify primary conversion tracking fires once per real lead or sale before unpausing campaigns.",
        "days_14_to_30": "Review search terms weekly for wasted clicks; keep bid strategy steady until real conversion volume builds.",
        "days_31_to_90": "Review cost per conversion against your target margin and test measured budget increases only on profitable campaigns.",
    }
    return {
        "business_name": biz,
        "monthly_budget": budget,
        "daily_budget_total": daily_total,
        "campaigns_created": len(campaigns),
        "max_campaigns_allowed": cap,
        "campaign_names": [c["name"] for c in campaigns],
        "settings_locked": {
            "networks": "Google Search",
            "targeting_method": "Location of presence",
            "location_option": "Presence",
            "search_partners": "Disabled",
            "display_network": "Disabled",
            "launch_status": "Paused (enable after tracking check)",
        },
        "starter_negatives_count": len(STARTER_NEGATIVES),
        "warnings": warnings,
        "roadmap": roadmap,
        "launch_csv": out_csv,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io 90-Day Account Launch & Structure Builder")
    p.add_argument("--spec-json", required=True)
    p.add_argument("--out-csv", default="")
    args = p.parse_args()
    spec = json.loads(pathlib.Path(args.spec_json).read_text(encoding="utf-8"))
    print(json.dumps(build_launch_plan(spec, args.out_csv), indent=2))


if __name__ == "__main__":
    main()
