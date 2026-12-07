#!/usr/bin/env python3
"""Google Ads Editor & Merchant Center Pre-Import Compiler / Linter (Zero Dependencies).

Validates ANY Google Ads Editor CSV or Merchant Center supplemental feed BEFORE
import so silent Editor rejections, partial-schedule pause traps, unsafe waste
defaults, broken RSAs, and converter-blocking negatives never reach a live account.

Usage:
  python3 plugins/ppcio/core/editor_csv_lint.py --csv path/to/file.csv [--protect-terms search_terms.csv]
  python3 plugins/ppcio/core/editor_csv_lint.py --dir dev/fixtures/editor/
"""
import argparse
import csv
import json
import pathlib
import re
import sys

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

VALID_EDITOR_HEADERS = {
    "Campaign", "Campaign status", "Campaign type", "Budget", "Budget type",
    "Networks", "Targeting method", "Broad match keywords", "Bid strategy type",
    "Ad schedule", "Location", "Location ID", "Ad Group", "Ad group", "Status",
    "Ad type", "Keyword", "Placement", "Criterion Type", "Final URL",
    "Max CPC", "Bid adjustment", "Labels", "Currency code", "Target CPA", "Target ROAS",
    *{f"Headline {i}" for i in range(1, 16)},
    *{f"Description {i}" for i in range(1, 5)},
    *{f"Path {i}" for i in range(1, 3)},
}

# Columns of the changes file that plan_check.py reads and drops when it writes the import file.
REVIEW_COLUMNS = {"Action", "Reason", "List", "Check day", "Undo", "Why", "Order", "Where", "Change"}

VALID_CRITERION_TYPES = {
    "Exact", "Phrase", "Broad",
    "Negative Exact", "Negative Phrase", "Negative Broad",
    "Campaign Negative Location", "Location",
    "Campaign Negative Placement", "Account Negative Placement", "Placement",
}

SCHED_ENTRY_RX = re.compile(
    r"^\((Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
    r"(?:@(\d+)%)?\[(\d{2}):(\d{2})-(\d{2}):(\d{2})\]\)$"
)
PROMO_SPAM_RX = re.compile(r"\b(free shipping|best seller|hot deal|limited time|buy now)\b|!!", re.I)


def parse_num(val):
    if val is None:
        return 0.0
    s = str(val).strip()
    if not s or s in ("--", "-", "N/A"):
        return 0.0
    s = re.sub(r"[^\d,.\-]", "", s)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if len(s.split(",")[-1]) <= 2 else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def load_converting_terms(path):
    if not path:
        return []
    lines = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    hdr = 0
    for i, ln in enumerate(lines[:15]):
        low = ln.lower()
        if ("search term" in low or "query" in low) and ("conv" in low or "cost" in low):
            hdr = i
            break
    out = []
    for r in csv.DictReader(lines[hdr:]):
        first = next((str(v).strip() for v in r.values() if v is not None), "")
        if not first or first.lower().startswith("total"):
            continue
        lm = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        term = lm.get("search term") or lm.get("query") or ""
        camp = lm.get("campaign") or ""
        conv = parse_num(lm.get("conversions") or lm.get("conv.") or "0")
        cost = parse_num(lm.get("cost") or lm.get("spend") or "0")
        if term and conv > 0:
            out.append({"campaign": camp, "term": term.lower(), "conv": conv, "cpa": cost / conv if conv > 0 else 0.0})
    return out


def _schedule_minutes(sched_str):
    """{day: set of minutes the campaign runs}. Blank = all day, every day. None if unreadable."""
    val = (sched_str or "").strip()
    if not val:
        return {d: set(range(24 * 60)) for d in DAYS}
    out = {d: set() for d in DAYS}
    for part in [x.strip() for x in val.split(";") if x.strip()]:
        m = SCHED_ENTRY_RX.match(part)
        if not m:
            return None
        day, _mult, sh, sm, eh, em = m.groups()
        out[day].update(range(int(sh) * 60 + int(sm), int(eh) * 60 + int(em)))
    return out


def load_current_schedules(path):
    """The schedule live today, from the ad-schedule-CURRENT.csv sidecar."""
    out = {}
    p = pathlib.Path(path)
    if not p.exists():
        return None
    for r in csv.DictReader(p.read_text(encoding="utf-8-sig", errors="replace").splitlines()):
        camp = (r.get("Campaign") or "").strip()
        if camp:
            out[camp] = (r.get("Ad schedule") or "").strip()
    return out


def validate_ad_schedule(campaign, sched_str, row_num, errors, current=None):
    """current: the campaign's live schedule string (from the CURRENT sidecar), or None.
    With it, the new schedule must run in exactly the same hours (bids may change).
    Without it, the schedule must cover all 24 hours of all 7 days."""
    val = (sched_str or "").strip()
    if not val:
        return  # Blank cell clears existing schedule safely
    if current is not None:
        new_m, cur_m = _schedule_minutes(val), _schedule_minutes(current)
        if new_m is None:
            errors.append(f"Row {row_num} ({campaign}): INVALID_AD_SCHEDULE_SYNTAX in '{val[:60]}'.")
            return
        if cur_m is None:
            errors.append(f"Row {row_num} ({campaign}): CURRENT_SCHEDULE_UNREADABLE (fix ad-schedule-CURRENT.csv).")
            return
        for day in DAYS:
            added, dropped = new_m[day] - cur_m[day], cur_m[day] - new_m[day]
            if added:
                a = min(added)
                errors.append(f"Row {row_num} ({campaign}): AD_SCHEDULE_ADDS_HOURS on {day} (from {a // 60:02d}:{a % 60:02d}; the campaign does not run then today).")
            if dropped:
                d = min(dropped)
                errors.append(f"Row {row_num} ({campaign}): PARTIAL_AD_SCHEDULE_PAUSE_TRAP on {day} (stops ads from {d // 60:02d}:{d % 60:02d}; they run then today).")
        for day in DAYS:
            n = len([x for x in val.split(";") if f"({day}" in x])
            if n > 6:
                errors.append(f"Row {row_num} ({campaign}): AD_SCHEDULE_EXCEEDS_6_PER_DAY on {day} ({n} entries; Google Ads Editor limit is 6).")
        return
    parts = [p.strip() for p in val.split(";") if p.strip()]
    by_day = {d: [] for d in DAYS}
    for part in parts:
        m = SCHED_ENTRY_RX.match(part)
        if not m:
            errors.append(f"Row {row_num} ({campaign}): INVALID_AD_SCHEDULE_SYNTAX '{part}'. Expected (Day@Mult%[HH:MM-HH:MM]).")
            return
        day, _mult, sh, sm, eh, em = m.groups()
        start_m = int(sh) * 60 + int(sm)
        end_m = int(eh) * 60 + int(em)
        if start_m >= end_m or end_m > 24 * 60:
            errors.append(f"Row {row_num} ({campaign}): INVALID_AD_SCHEDULE_RANGE '{part}'.")
            return
        by_day[day].append((start_m, end_m))

    for day in DAYS:
        slots = sorted(by_day[day])
        if len(slots) > 6:
            errors.append(f"Row {row_num} ({campaign}): AD_SCHEDULE_EXCEEDS_6_PER_DAY on {day} ({len(slots)} entries; Google Ads Editor limit is 6).")
        if not slots:
            errors.append(f"Row {row_num} ({campaign}): PARTIAL_AD_SCHEDULE_PAUSE_TRAP on {day} (0 entries; unlisted days stop serving ads).")
            continue
        # Check full 00:00 -> 24:00 contiguous coverage
        cur = 0
        for s, e in slots:
            if s > cur:
                errors.append(
                    f"Row {row_num} ({campaign}): PARTIAL_AD_SCHEDULE_PAUSE_TRAP on {day} "
                    f"(gap from {cur // 60:02d}:{cur % 60:02d} to {s // 60:02d}:{s % 60:02d}; Editor would pause ads in unlisted hours)."
                )
                break
            cur = max(cur, e)
        else:
            if cur < 24 * 60:
                errors.append(
                    f"Row {row_num} ({campaign}): PARTIAL_AD_SCHEDULE_PAUSE_TRAP on {day} "
                    f"(ends at {cur // 60:02d}:{cur % 60:02d}, missing through 24:00)."
                )


def lint_csv(csv_path, protected_terms=None):
    p = pathlib.Path(csv_path)
    protected_terms = protected_terms or []
    errors = []
    warnings = []
    if not p.exists():
        return {"file": str(p), "ok": False, "kind": "missing", "rows": 0, "errors": [f"File not found: {p}"], "warnings": []}

    raw = p.read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.DictReader(raw.splitlines()))
    if not rows:
        # Check if header-only CSV (valid empty export e.g. 0 exclusions needed)
        first_line = raw.splitlines()[0] if raw.splitlines() else ""
        headers = [h.strip() for h in first_line.split(",") if h.strip()]
        if not headers:
            return {"file": str(p), "ok": False, "kind": "empty", "rows": 0, "errors": ["CSV file is empty."], "warnings": []}
        return {"file": str(p), "ok": True, "kind": "empty_valid", "rows": 0, "errors": [], "warnings": ["Header-only CSV (0 data rows)."]}

    headers = [h.strip() for h in rows[0].keys() if h is not None]
    header_set = set(headers)

    # Detect Merchant Center supplemental feed CSV
    if "id" in header_set and ("title" in header_set or any(h.startswith("custom_label_") for h in headers)):
        for idx, r in enumerate(rows, start=2):
            sku = (r.get("id") or "").strip()
            title = (r.get("title") or "").strip()
            if not sku:
                errors.append(f"Row {idx}: MISSING_SKU_ID in Merchant Center supplemental feed.")
            if len(title) > 150:
                errors.append(f"Row {idx} ({sku}): TITLE_OVER_150_CHARS ({len(title)} chars).")
            if PROMO_SPAM_RX.search(title):
                errors.append(f"Row {idx} ({sku}): PROMO_SPAM_IN_TITLE ('{title[:60]}').")
        return {
            "file": str(p),
            "kind": "merchant_center_supplemental",
            "rows": len(rows),
            "ok": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }

    # Google Ads Editor CSV validation
    unknown_headers = [h for h in headers if h and h not in VALID_EDITOR_HEADERS]
    for uh in unknown_headers:
        errors.append(f"Header '{uh}': UNRECOGNIZED_EDITOR_COLUMN (Google Ads Editor ignores or rejects non-standard headers)."
                      + (" This is the changes file, not the import file: run plan_check.py --changes <this file>"
                         " --write-editor <import.csv> and lint the file it writes." if uh in REVIEW_COLUMNS else ""))
    if unknown_headers:
        errors.append("Allowed columns: " + ", ".join(sorted(h for h in VALID_EDITOR_HEADERS
                                                               if not h[-1].isdigit())) + ", Headline 1-15, Description 1-4, Path 1-2.")

    is_negative_file = any(k in p.name.lower() for k in ("negative", "excl", "cannibal"))
    # A schedule file is checked against the schedule live today when the
    # ad-schedule-CURRENT.csv sidecar sits next to it (ad_schedule_heatmap.py writes it).
    current_scheds = None
    if "Ad schedule" in header_set and p.name != "ad-schedule-CURRENT.csv":
        current_scheds = load_current_schedules(p.parent / "ad-schedule-CURRENT.csv")

    for idx, r in enumerate(rows, start=2):
        camp = (r.get("Campaign") or "").strip()
        ctype = (r.get("Criterion Type") or "").strip()
        kw = (r.get("Keyword") or "").strip()
        nets = (r.get("Networks") or "").strip()
        tmethod = (r.get("Targeting method") or "").strip()
        ad_type = (r.get("Ad type") or "").strip()
        sched = (r.get("Ad schedule") or "").strip()
        loc = (r.get("Location") or "").strip()
        pl = (r.get("Placement") or "").strip()

        if ctype and ctype not in VALID_CRITERION_TYPES:
            errors.append(f"Row {idx}: INVALID_CRITERION_TYPE '{ctype}'. Use one of: {', '.join(sorted(VALID_CRITERION_TYPES))}.")

        # Campaign requirement on campaign-scoped rows
        if camp.lower() == "account":
            errors.append(f"Row {idx}: FABRICATED_ACCOUNT_CAMPAIGN ('Account' is not a real campaign name).")
        if ctype in ("Campaign Negative Location", "Campaign Negative Placement", "Negative Exact", "Negative Phrase", "Negative Broad") and not camp:
            errors.append(f"Row {idx}: MISSING_CAMPAIGN on '{ctype}' row. Give the campaign. A shared negative list row"
                          " belongs in the changes file with a List column; plan_check.py --write-editor checks it and"
                          " prints it as the paste list (Tools > Shared library).")

        # Negative file accidentally using positive Phrase/Exact match type
        if is_negative_file and kw and ctype in ("Phrase", "Exact", "Broad"):
            errors.append(f"Row {idx} ({camp}): POSITIVE_MATCH_IN_NEGATIVE_FILE ('{ctype}' on '{kw}'; must be 'Negative {ctype}').")

        # Negative keyword length / word count / 'free' / converter collision
        if kw and ctype.startswith("Negative"):
            words = kw.split()
            if len(words) > 10:
                errors.append(f"Row {idx} ({camp}): NEGATIVE_OVER_10_WORDS ({len(words)} words: '{kw[:50]}'). Editor rejects >10 words.")
            if len(kw) > 80:
                errors.append(f"Row {idx} ({camp}): NEGATIVE_OVER_80_CHARS ({len(kw)} chars: '{kw[:50]}'). Editor rejects >80 chars.")
            if kw.strip().lower() == "free":
                warnings.append(f"Row {idx} ({camp}): DANGEROUS_FREE_NEGATIVE ('free' blocks high-intent 'free quote' / 'free estimate' searches).")
            kw_low = kw.lower()
            for entry in protected_terms:
                ct = entry["term"] if isinstance(entry, dict) else str(entry)
                c_camp = entry.get("campaign", "") if isinstance(entry, dict) else ""
                matched = (
                    (ctype == "Negative Exact" and ct == kw_low)
                    or (ctype == "Negative Phrase" and kw_low in ct)
                    or (ctype == "Negative Broad" and all(w in ct.split() for w in kw_low.split()))
                )
                if not matched:
                    continue
                # A campaign negative only touches its own campaign. A term that converted
                # in another campaign is not blocked by it (5 Dec, chat-app test: a brand
                # split in a generic campaign was rejected as blocking the brand campaign).
                shared = (not camp) or "shared" in camp.lower() or "library" in camp.lower()
                if not shared and c_camp and c_camp.lower() != camp.lower():
                    continue
                # Routing: the term converts here, but another campaign wins it with 2 or
                # more conversions. The negative sends the buyer there, so it is allowed.
                if not shared and camp and c_camp:
                    other_winners = [
                        e for e in protected_terms
                        if isinstance(e, dict) and e["term"] == ct and e["campaign"] and e["campaign"].lower() != camp.lower() and e["conv"] >= 2
                    ]
                    if other_winners and entry["conv"] <= max(w["conv"] for w in other_winners):
                        continue
                errors.append(f"Row {idx} ({camp}): NEGATIVE_BLOCKS_CONVERTER ('{kw}' [{ctype}] would block converting search term '{ct}').")
                break

        # Campaign safety defaults
        if nets:
            nlow = nets.lower()
            if "search partners" in nlow:
                errors.append(f"Row {idx} ({camp}): UNSAFE_NETWORK_SEARCH_PARTNERS ('{nets}').")
            if "display network" in nlow:
                errors.append(f"Row {idx} ({camp}): UNSAFE_NETWORK_DISPLAY ('{nets}').")
        if tmethod and re.search(r"area of interest|presence or interest", tmethod, re.I):
            errors.append(f"Row {idx} ({camp}): UNSAFE_GEO_TARGETING ('{tmethod}'; use 'Location of presence').")

        # Ad schedule full-coverage + 6/day check
        if "Ad schedule" in header_set:
            if current_scheds is not None and camp not in current_scheds:
                errors.append(f"Row {idx} ({camp}): NO_CURRENT_SCHEDULE (campaign missing from ad-schedule-CURRENT.csv).")
            else:
                cur = current_scheds.get(camp) if current_scheds is not None else None
                validate_ad_schedule(camp or "Campaign", sched, idx, errors, cur)

        # RSA completeness & char limits
        if ad_type.lower() == "responsive search ad":
            hls = [(r.get(f"Headline {i}") or "").strip() for i in range(1, 16)]
            hls = [h for h in hls if h]
            descs = [(r.get(f"Description {i}") or "").strip() for i in range(1, 5)]
            descs = [d for d in descs if d]
            if len(hls) < 3:
                errors.append(f"Row {idx} ({camp}): RSA_TOO_FEW_HEADLINES ({len(hls)} found; minimum 3 required).")
            if len(descs) < 2:
                errors.append(f"Row {idx} ({camp}): RSA_TOO_FEW_DESCRIPTIONS ({len(descs)} found; minimum 2 required).")
            for i, h in enumerate(hls, 1):
                if len(h) > 30:
                    errors.append(f"Row {idx} ({camp}): RSA_HEADLINE_OVER_30 ({len(h)} chars: '{h}').")
            for i, d in enumerate(descs, 1):
                if len(d) > 90:
                    errors.append(f"Row {idx} ({camp}): RSA_DESCRIPTION_OVER_90 ({len(d)} chars).")
            furl = (r.get("Final URL") or "").strip()
            if not furl.startswith(("https://", "http://")):
                errors.append(f"Row {idx} ({camp}): RSA_INVALID_FINAL_URL ('{furl}').")

        # Negative location / placement presence check
        if ctype == "Campaign Negative Location" and not loc:
            errors.append(f"Row {idx} ({camp}): MISSING_LOCATION on Campaign Negative Location row.")
        if ctype in ("Campaign Negative Placement", "Account Negative Placement") and not pl:
            errors.append(f"Row {idx} ({camp}): MISSING_PLACEMENT on {ctype} row.")

    return {
        "file": str(p),
        "kind": "google_ads_editor",
        "rows": len(rows),
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def main():
    ap = argparse.ArgumentParser(description="Pre-import compiler/linter for Google Ads Editor and Merchant Center CSVs")
    ap.add_argument("--csv", default="", help="Single CSV file to validate")
    ap.add_argument("--dir", default="", help="Directory of CSV files to validate")
    ap.add_argument("--protect-terms", default="", help="Optional search terms CSV; blocks negatives that hit converting terms")
    args = ap.parse_args()

    protected = load_converting_terms(args.protect_terms) if args.protect_terms else []
    targets = []
    if args.csv:
        targets.append(pathlib.Path(args.csv))
    if args.dir:
        # A changes file (<account>-changes.csv) is the plan the owner reads, not an import file: plan_check.py
        # checks it and writes the import file, which is the one linted here.
        targets.extend(sorted(x for x in pathlib.Path(args.dir).glob("*.csv") if x.name != "ad-schedule-CURRENT.csv"
                              and not x.name.endswith("-changes.csv")))
    if not targets:
        ap.error("Provide --csv or --dir")

    results = [lint_csv(t, protected) for t in targets]
    all_ok = all(r["ok"] for r in results)
    summary = {
        "ok": all_ok,
        "files_checked": len(results),
        "files_passed": sum(1 for r in results if r["ok"]),
        "total_errors": sum(len(r["errors"]) for r in results),
        "total_warnings": sum(len(r["warnings"]) for r in results),
        "results": results,
    }
    print(json.dumps(summary, indent=2))
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
