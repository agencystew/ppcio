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

# Google Ads Editor import headers (Editor matches headers ignoring case and spaces).
# Campaign-level negatives use "Campaign Negative Phrase": a plain "Negative Phrase" is an
# ad group negative and needs an ad group. Location rows carry no Criterion Type; Editor
# reads the "Location" (or "Location ID") column.
EDITOR_HEADERS = (
    [
        "Campaign", "Campaign status", "Campaign type", "Budget", "Budget type",
        "Bid Strategy Type", "Networks", "Languages", "Targeting method", "Exclusion method",
        "Location", "Location ID", "Ad Group", "Ad group status", "Status", "Ad type",
        "Keyword", "Criterion Type",
    ]
    + [f"Headline {i}" for i in range(1, 16)]
    + [f"Description {i}" for i in range(1, 5)]
    + ["Final URL", "Max CPC"]
)


def max_campaigns_for_budget(monthly_budget):
    # Non-Brand campaigns only (a Brand campaign is extra). Each campaign needs enough
    # clicks to learn: under ~$4k a month, one campaign with one ad group per service wins.
    b = float(monthly_budget)
    if b < 4000:
        return 1
    if b < 8000:
        return 2
    if b < 20000:
        return 4
    return 8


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
    locs = [x for x in locs if (isinstance(x, dict) and (x.get("name") or x.get("id"))) or str(x).strip()]
    if not locs:
        raise SystemExit(json.dumps({"ok": False, "error": "NO_LOCATION: add target_locations to the spec. The build never targets a whole country by default."}))
    # A location is a name Editor can match ("Portland, Oregon, United States") or a
    # {"name": ..., "id": <Google geo target ID>}. Short forms like "Portland, OR" do not match.
    loc_items = []
    for x in locs:
        if isinstance(x, dict):
            loc_items.append({"name": str(x.get("name") or "").strip(), "id": str(x.get("id") or "").strip()})
        else:
            loc_items.append({"name": str(x).strip(), "id": ""})
    loc_items = [l for l in loc_items if l["name"] or l["id"]]
    locs = [l["name"] or l["id"] for l in loc_items]
    primary_loc = locs[0]
    url = str(spec.get("final_url") or "https://example.com").strip()
    services = spec.get("services") or [{"name": "Core Service", "keywords": ["core service near me", "hire core service"]}]

    cap = max_campaigns_for_budget(budget)
    warnings = []
    for l in loc_items:
        if not l["id"] and l["name"].count(",") < 2:
            warnings.append(
                f"LOCATION_CHECK: '{l['name']}' may not match in Editor. Use the full name Google lists "
                f"(e.g. 'Portland, Oregon, United States') or give its geo target ID."
            )
    bid_strategy = str(spec.get("bid_strategy") or "Maximize clicks").strip()
    language = str(spec.get("language") or "en").strip()
    extra_negs = [str(n).strip().lower() for n in (spec.get("negatives") or []) if str(n).strip()]
    negatives = list(dict.fromkeys(STARTER_NEGATIVES + [n for n in extra_negs if n != "free"]))
    brand_terms = [str(t).strip().lower() for t in (spec.get("brand_terms") or []) if str(t).strip()]
    brand_daily = 0.0
    if brand_terms:
        brand_daily = round(float(spec.get("brand_daily_budget") or max(3.0, daily_total * 0.08)), 2)
        daily_total_nb = round(daily_total - brand_daily, 2)
    else:
        daily_total_nb = daily_total
    if budget < 300:
        warnings.append(f"LOW_BUDGET: {budget:g} a month is about {daily_total:g} a day. Keep one campaign and the tightest keywords; data comes in slowly.")
    campaigns = []

    if len(services) <= cap:
        per_camp_daily = round(daily_total_nb / max(1, len(services)), 2)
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
        per_camp_daily = round(daily_total_nb / cap, 2)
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

    if brand_terms:
        campaigns.insert(0, {
            "name": "Search - Brand - Exact",
            "daily_budget": brand_daily,
            "services": [{"name": "Brand", "keywords": brand_terms, "exact_only": True,
                          "headlines": spec.get("brand_headlines") or [], "descriptions": spec.get("brand_descriptions") or []}],
            "is_brand": True,
        })

    rows = []
    for c in campaigns:
        # Campaign row (Google Search ONLY disables Search Partners & Display Network; Location of presence = Presence only)
        crow = empty_row()
        crow["Campaign"] = c["name"]
        crow["Campaign status"] = "Paused"
        crow["Campaign type"] = "Search"
        crow["Budget"] = f"{c['daily_budget']:.2f}"
        crow["Budget type"] = "Daily"
        crow["Bid Strategy Type"] = "Manual CPC" if c.get("is_brand") else bid_strategy
        crow["Networks"] = "Google Search"
        crow["Languages"] = language
        crow["Targeting method"] = "Location of presence"
        crow["Exclusion method"] = "Location of presence"
        rows.append(crow)

        # Target locations: one row each, no Criterion Type (that column means "Negative" on a location row)
        for l in loc_items:
            lrow = empty_row()
            lrow["Campaign"] = c["name"]
            lrow["Location"] = l["name"]
            lrow["Location ID"] = l["id"]
            rows.append(lrow)

        # Campaign-level starter negatives. Not on Brand: it only holds exact brand names.
        for neg in ([] if c.get("is_brand") else negatives):
            nrow = empty_row()
            nrow["Campaign"] = c["name"]
            nrow["Keyword"] = neg
            nrow["Criterion Type"] = "Campaign Negative Phrase"
            rows.append(nrow)

        for svc in c["services"]:
            sname = str(svc.get("name") or "Core Service").strip()
            label = biz if c.get("is_brand") else sname  # fallback ad text never says just "Brand"
            surl = str(svc.get("final_url") or url).strip()

            raw_hls = [str(h).strip() for h in (svc.get("headlines") or []) if str(h).strip()]
            raw_descs = [str(d).strip() for d in (svc.get("descriptions") or []) if str(d).strip()]
            if len(raw_hls) < 3:
                warnings.append(f"RSA_MIN_HEADLINES: '{sname}' had {len(raw_hls)} headline(s). Added name-only headlines to reach 3. Replace them with real copy before launch.")
                # Name-only fallbacks: never a promise the business has not made.
                defaults_h = [trim_word_safe(label, 30)[0], trim_word_safe(f"{label} {primary_loc.split(',')[0]}", 30)[0], trim_word_safe(f"{label} Official Site" if c.get("is_brand") else biz, 30)[0]]
                for dh in defaults_h:
                    if len(raw_hls) < 3 and dh not in raw_hls:
                        raw_hls.append(dh)
            if len(raw_descs) < 2:
                warnings.append(f"RSA_MIN_DESCRIPTIONS: '{sname}' had {len(raw_descs)} description(s). Added name-only descriptions to reach 2. Replace them with real copy before launch.")
                defaults_d = [
                    f"{label} in {primary_loc.split(',')[0]} from {biz}." if not c.get("is_brand") else f"{biz} in {primary_loc.split(',')[0]}.",
                    f"Contact {biz} about {label} in {primary_loc.split(',')[0]}." if not c.get("is_brand") else f"Contact {biz} today.",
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
            if 3 <= len(clean_hls) < 8:
                warnings.append(f"RSA_FEW_HEADLINES: '{sname}' has {len(clean_hls)} headlines. Write 8 to 15 before launch; with few, Google has little to test and Ad Strength stays low.")
            if trimmed_cnt:
                warnings.append(f"RSA_WORD_TRIMMED: Trimmed {trimmed_cnt} line(s) in '{sname}' at word boundaries to fit 30/90-char limits.")

            # Ad Group row
            agrow = empty_row()
            agrow["Campaign"] = c["name"]
            agrow["Ad Group"] = sname
            agrow["Ad group status"] = "Enabled"
            if c.get("is_brand"):
                agrow["Max CPC"] = f"{float(spec.get('brand_max_cpc') or 2.0):.2f}"
            rows.append(agrow)

            # Keyword rows (Exact + Phrase)
            for kw in (svc.get("keywords") or [sname.lower()]):
                k = str(kw).strip()
                if not k:
                    continue
                for mtype in (("Exact",) if svc.get("exact_only") else ("Exact", "Phrase")):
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
        "week_1": "Verify primary conversion tracking fires once per real lead or sale before unpausing campaigns. In Editor, declare EU political ads (none) on each new campaign before posting.",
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
        "bid_strategy": bid_strategy,
        "brand_campaign": bool(brand_terms),
        "starter_negatives_count": len(negatives),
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
