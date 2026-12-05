#!/usr/bin/env python3
"""PPC.io Hour-of-Day & Day-of-Week Money Map ($0 Local Math).

Reads real Google Ads UI exports (skipping title rows and Total rows, supporting
both US and European number formats), groups strictly by Campaign, skips Smart
Bidding campaigns (where ad schedule bid adjustments have no effect), enforces
the expected_leads >= 2 noise floor, respects Google Ads Editor's 6-interval/day
limit, and writes FULL 7-day 24-hour campaign schedules in official Google Ads
Editor CSV syntax so non-flagged hours are never paused.
"""
import argparse
import csv
import io
import json
import pathlib
import re
from collections import defaultdict

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SMART_BIDDING_RX = re.compile(
    r"(maximi[sz]e\s+conversions|maximi[sz]e\s+conversion\s+value|target\s+cpa|target\s+roas|maximi[sz]e\s+clicks|target\s+impression\s+share)",
    re.I,
)
HEADER_HINTS = {"campaign", "cost", "clicks", "impr.", "impressions", "conversions", "day of week", "hour of day", "ad schedule"}


def parse_num(v):
    s = str(v or "").strip()
    if not s or s in ("--", "-", "N/A"):
        return 0.0
    s = re.sub(r"[^0-9.,\-]", "", s)
    if not s or s in ("-", ".", ","):
        return 0.0
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", s) and "%" not in str(v):
        # "1.234" in a Google Ads export is a thousands separator: costs, rates and
        # conversions there carry 2 decimals (review, 1 Dec 2026).
        s = s.replace(".", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_adj_pct(v):
    """Parse existing bid adjustment like '-20%', '+15%', '0%', '--' -> int percent delta."""
    s = str(v or "").strip()
    if not s or s in ("--", "-", "N/A"):
        return 0
    return int(round(parse_num(s)))


def read_gads_csv(csv_path):
    raw = pathlib.Path(csv_path).read_bytes()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    delim = "\t" if any("\t" in ln for ln in lines[:6]) else ","
    header_idx = 0
    for i, ln in enumerate(lines[:10]):
        cols = [c.strip().lower() for c in next(csv.reader([ln], delimiter=delim))]
        if sum(1 for c in cols if c in HEADER_HINTS) >= 2:
            header_idx = i
            break
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_idx:])), delimiter=delim)
    rows = []
    for r in reader:
        vals = [str(v or "").strip() for v in r.values()]
        if not any(vals):
            continue
        first_non_empty = next((v for v in vals if v), "")
        if first_non_empty.lower().startswith("total"):
            continue
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        if camp.lower().startswith("total"):
            continue
        rows.append(r)
    return rows


def col(row, names):
    lm = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lm and str(lm[n.lower()] or "").strip():
            return lm[n.lower()]
    return ""


def norm_day(raw_day):
    s = str(raw_day or "").strip().lower()
    for d in DAYS:
        if s.startswith(d.lower()[:3]):
            return d
    return ""


def parse_hour_range(raw_hr, raw_sched=""):
    """Return list of integer hours [0..23] covered by the row."""
    src = str(raw_hr or raw_sched or "").strip()
    m_range = re.search(r"(\d{1,2})\s*(?::\d{2})?\s*(am|pm)?\s*[-–to]+\s*(\d{1,2})\s*(?::\d{2})?\s*(am|pm)?", src, re.I)
    if m_range:
        h1, ap1, h2, ap2 = int(m_range.group(1)), (m_range.group(2) or "").lower(), int(m_range.group(3)), (m_range.group(4) or "").lower()
        if ap1 == "pm" and h1 < 12:
            h1 += 12
        if ap1 == "am" and h1 == 12:
            h1 = 0
        if ap2 == "pm" and h2 < 12:
            h2 += 12
        if ap2 == "am" and h2 == 12:
            h2 = 0 if h1 == 0 else 24
        if h2 == 0 and h1 > 0:
            h2 = 24
        h1, h2 = max(0, min(23, h1)), max(1, min(24, h2))
        if h2 > h1:
            return list(range(h1, h2))
    m_single = re.search(r"(\d{1,2})\s*(am|pm)?", src, re.I)
    if m_single:
        h = int(m_single.group(1))
        ap = (m_single.group(2) or "").lower()
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        return [max(0, min(23, h))]
    return []


SCHED_TOKEN_RX = re.compile(r"\(\s*(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*(?:@\s*(\d+)%)?\s*\[(\d{2}):(\d{2})-(\d{2}):(\d{2})\]\s*\)", re.I)


def load_current_schedules(path):
    """Read the campaigns' CURRENT ad schedules from a Google Ads Editor export
    (Campaigns tab: columns Campaign and Ad schedule). An empty cell means the
    campaign runs all day, every day."""
    out = {}
    if not path:
        return out
    for r in read_gads_csv(path):
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        if camp:
            lm = {k.strip().lower(): (v or "") for k, v in r.items() if k}
            out[camp] = str(lm.get("ad schedule", "")).strip()
    return out


def schedule_to_hours(sched_str):
    """Return ({day: [mult or None]*24}, problem). None = the campaign does not run that hour."""
    if not sched_str:
        return {d: [100] * 24 for d in DAYS}, ""
    hours = {d: [None] * 24 for d in DAYS}
    for part in [x.strip() for x in sched_str.split(";") if x.strip()]:
        m = SCHED_TOKEN_RX.fullmatch(part)
        if not m:
            return None, f"Unreadable schedule entry '{part}'"
        day, mult, sh, sm, eh, em = m.groups()
        if sm != "00" or em != "00":
            return None, f"Schedule entry '{part}' does not start and end on the hour"
        day = day.capitalize()
        for h in range(int(sh), int(eh)):
            hours[day][h] = int(mult) if mult else 100
    return hours, ""


def hours_to_schedule(hours):
    tokens = []
    for day in DAYS:
        arr = hours[day]
        h = 0
        while h < 24:
            if arr[h] is None:
                h += 1
                continue
            start = h
            while h < 24 and arr[h] == arr[start]:
                h += 1
            mod = f"@{arr[start]}%" if arr[start] != 100 else ""
            tokens.append(f"({day}{mod}[{start:02d}:00-{h:02d}:00])")
    return ";".join(tokens)


def _blocks(arr):
    n, h = 0, 0
    while h < 24:
        if arr[h] is None:
            h += 1
            continue
        start = h
        while h < 24 and arr[h] == arr[start]:
            h += 1
        n += 1
    return n


def apply_changes(base, changes, max_entries=6):
    """Set the flagged hours inside the CURRENT schedule only. Hours the campaign does
    not run stay off. When a day needs more than 6 entries, the smallest changes go back."""
    new = {d: list(base[d]) for d in DAYS}
    applied, outside = [], []
    for (day, hr), mult in changes.items():
        if new[day][hr] is None:
            outside.append({"day": day, "hour": hr})
            continue
        new[day][hr] = mult
        applied.append((day, hr))
    for day in DAYS:
        while _blocks(new[day]) > max_entries:
            mine = [(abs(new[day][h] - base[day][h]), h) for h in range(24) if new[day][h] is not None and new[day][h] != base[day][h]]
            if not mine:
                break
            _, h = min(mine)
            new[day][h] = base[day][h]
            applied = [a for a in applied if a != (day, h)]
    return new, applied, outside


def analyze_schedule(csv_path, out_dir=None, current_csv=""):
    rows = read_gads_csv(csv_path)
    current = load_current_schedules(current_csv)
    by_camp = defaultdict(lambda: {
        "bid_strategy": "",
        "slots": defaultdict(lambda: {"cost": 0.0, "clicks": 0.0, "conv": 0.0}),
        "tot_cost": 0.0, "tot_clicks": 0.0, "tot_conv": 0.0,
    })
    no_hour_rows = 0
    for r in rows:
        camp = str(col(r, ["Campaign", "Campaign name"])).strip()
        if not camp:
            continue
        day = norm_day(col(r, ["Day of the week", "Day of week", "Day"]))
        if not day:
            continue
        hours = parse_hour_range(col(r, ["Hour of the day", "Hour of day", "Hour", "Start hour"]), col(r, ["Ad schedule"]))
        if not hours:
            no_hour_rows += 1
            continue
        c = parse_num(col(r, ["Cost", "Spend"]))
        cl = parse_num(col(r, ["Clicks"]))
        cv = parse_num(col(r, ["Conversions", "Conv."]))
        bs = str(col(r, ["Bid strategy type", "Bid strategy"])).strip()
        entry = by_camp[camp]
        if bs and not entry["bid_strategy"]:
            entry["bid_strategy"] = bs
        share = len(hours)
        for hr in hours:
            sl = entry["slots"][(day, hr)]
            sl["cost"] += c / share
            sl["clicks"] += cl / share
            sl["conv"] += cv / share
        entry["tot_cost"] += c
        entry["tot_clicks"] += cl
        entry["tot_conv"] += cv

    if rows and not by_camp and no_hour_rows:
        return {"error": "NO_HOUR_COLUMN: no row has an hour. Export the report with the segment 'Hour of the day' and 'Day of the week'.", "rows_without_hour": no_hour_rows}

    waste_slots, win_slots, smart_skipped = [], [], []
    needs_current, unreadable = [], []
    noise_skipped = 0
    apply_rows, rollback_rows, current_rows = [], [], []
    tot_cost = tot_conv = 0.0

    for camp, data in sorted(by_camp.items()):
        tot_cost += data["tot_cost"]
        tot_conv += data["tot_conv"]
        if data["bid_strategy"] and SMART_BIDDING_RX.search(data["bid_strategy"]):
            smart_skipped.append({"campaign": camp, "bid_strategy": data["bid_strategy"], "reason": "Ad schedule bid adjustments do not apply to Smart Bidding."})
            continue

        avg_cpa = (data["tot_cost"] / data["tot_conv"]) if data["tot_conv"] > 0 else 0.0
        avg_cvr = (data["tot_conv"] / data["tot_clicks"]) if data["tot_clicks"] > 0 else 0.0
        changes = {}
        for (day, hr), m in sorted(data["slots"].items(), key=lambda kv: -kv[1]["cost"]):
            exp_leads = m["clicks"] * avg_cvr if avg_cvr > 0 else 0.0
            if exp_leads < 2.0 and (avg_cpa == 0 or m["cost"] < avg_cpa * 2.0):
                noise_skipped += 1
                continue
            if m["conv"] == 0 and avg_cpa > 0 and m["cost"] >= avg_cpa * 2.0:
                waste_slots.append({"campaign": camp, "day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": 0, "recommended_bid_adj": "-50%"})
                changes[(day, hr)] = 50
            elif m["conv"] > 0 and avg_cpa > 0:
                cpa = m["cost"] / m["conv"]
                if cpa >= avg_cpa * 1.6:
                    waste_slots.append({"campaign": camp, "day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": round(m["conv"], 1), "cpa": round(cpa, 2), "recommended_bid_adj": "-30%"})
                    changes[(day, hr)] = 70
                elif cpa <= avg_cpa * 0.7 and m["conv"] >= 3:
                    win_slots.append({"campaign": camp, "day": day, "hour": hr, "cost": round(m["cost"], 2), "conversions": round(m["conv"], 1), "cpa": round(cpa, 2), "recommended_bid_adj": "+15%"})
                    changes[(day, hr)] = 115
        if not changes:
            continue
        # The apply file is written only from the campaign's real current schedule.
        # Without it, an import could switch a part-time schedule to 24/7 and the
        # rollback could not restore it (review, 1 Dec 2026).
        if camp not in current:
            needs_current.append(camp)
            continue
        base, problem = schedule_to_hours(current[camp])
        if base is None:
            unreadable.append({"campaign": camp, "reason": problem})
            continue
        new, applied, _outside = apply_changes(base, changes)
        if not applied:
            continue
        apply_rows.append([camp, hours_to_schedule(new)])
        rollback_rows.append([camp, current[camp] or hours_to_schedule(base)])
        current_rows.append([camp, current[camp]])

    apply_csv = undo_csv = ""
    if out_dir and apply_rows:
        od = pathlib.Path(out_dir)
        od.mkdir(parents=True, exist_ok=True)
        for name, data_rows in (("ad-schedule-SAFE-APPLY.csv", apply_rows), ("ad-schedule-ROLLBACK.csv", rollback_rows), ("ad-schedule-CURRENT.csv", current_rows)):
            with (od / name).open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Campaign", "Ad schedule"])
                w.writerows(data_rows)
        apply_csv, undo_csv = str(od / "ad-schedule-SAFE-APPLY.csv"), str(od / "ad-schedule-ROLLBACK.csv")

    warnings = []
    if needs_current:
        warnings.append("NEED_CURRENT_SCHEDULE: no apply file for " + ", ".join(needs_current) + ". Export the campaigns from Google Ads Editor (Campaigns tab, with the Ad schedule column) and pass it as --current-schedule. Without it an import could add hours the campaign does not run.")
    if no_hour_rows:
        warnings.append(f"ROWS_WITHOUT_HOUR: {no_hour_rows} row(s) had no hour and were skipped.")

    return {
        "baseline": {"total_cost": round(tot_cost, 2), "total_conversions": round(tot_conv, 1), "avg_cpa": round((tot_cost / tot_conv), 2) if tot_conv > 0 else 0.0},
        "smart_bidding_skipped": smart_skipped,
        "waste_slots": waste_slots,
        "peak_win_slots": win_slots,
        "noise_slots_protected": noise_skipped,
        "campaigns_needing_current_schedule": needs_current,
        "unreadable_current_schedules": unreadable,
        "warnings": warnings,
        "caution_note": "Always ask whether the client answers calls or books leads after hours before cutting evening/weekend slots.",
        "apply_csv": apply_csv,
        "rollback_csv": undo_csv,
    }


def main():
    p = argparse.ArgumentParser(description="PPC.io Hour-of-Day & Day-of-Week Money Map")
    p.add_argument("--csv", required=True)
    p.add_argument("--out-dir", default="")
    p.add_argument("--current-schedule", default="", help="Google Ads Editor campaign export with the Ad schedule column (the schedule live today)")
    args = p.parse_args()
    print(json.dumps(analyze_schedule(args.csv, args.out_dir or None, args.current_schedule), indent=2))


if __name__ == "__main__":
    main()
