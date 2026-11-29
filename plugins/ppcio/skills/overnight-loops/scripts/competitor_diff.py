#!/usr/bin/env python3
"""PPC.io Smart Event-Triggered Competitor Offer & Page Diff.

Never runs wastefully every night! Runs monthly (>= 28 days since last check)
OR immediately when triggered by a CVR drop (>= 20%), an Auction Insights jump,
or `--force`. Extracts real headlines, prices, financing/guarantees, and CTA copy,
diffs against the prior saved baseline in .ppcio/competitors/<slug>/, and queues
a plain-English alert into .ppcio/loops/inbox.json ONLY when a real offer changed.
"""
import argparse
import datetime
import html
import json
import pathlib
import re
import urllib.request


OFFER_RX = re.compile(
    r"(\$\s?\d[\d,]*(?:\.\d{2})?|£\s?\d[\d,]*|€\s?\d[\d,]*|\d+%\s*(?:off|financing|apr)|"
    r"free\s+(?:quote|estimate|trial|inspection|audit|consultation|shipping)|"
    r"0%\s*(?:apr|interest|financing)|same[- ]day|24[- ]hour|money[- ]back|guarantee|warranty)",
    re.I,
)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")[:40] or "competitor"


def extract_page_signals(raw_html, url=""):
    clean = re.sub(r"<(script|style|noscript|svg)[^>]*>[\s\S]*?</\1>", " ", raw_html, flags=re.I)
    title_m = re.search(r"<title[^>]*>([\s\S]*?)</title>", clean, re.I)
    h1s = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m))).strip() for m in re.findall(r"<h1[^>]*>([\s\S]*?)</h1>", clean, re.I)]
    h2s = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m))).strip() for m in re.findall(r"<h2[^>]*>([\s\S]*?)</h2>", clean, re.I)]
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", clean))).strip()
    offers = sorted({m.group(0).strip() for m in OFFER_RX.finditer(text)})[:20]
    return {
        "url": url,
        "captured_at": datetime.datetime.utcnow().isoformat() + "Z",
        "title": re.sub(r"\s+", " ", html.unescape(title_m.group(1))).strip()[:140] if title_m else "",
        "h1": (h1s[0] if h1s else "")[:180],
        "h2s": [x[:120] for x in h2s[:6] if x],
        "offers": offers,
    }


def fetch_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def diff_signals(prev, curr):
    changes = []
    if prev.get("h1") and curr.get("h1") and prev["h1"] != curr["h1"]:
        changes.append(f"Hero headline changed: '{prev['h1']}' -> '{curr['h1']}'")
    prev_off = {x.lower() for x in (prev.get("offers") or [])}
    curr_off = {x.lower() for x in (curr.get("offers") or [])}
    added = sorted(curr_off - prev_off)
    removed = sorted(prev_off - curr_off)
    if added:
        changes.append("New pricing/offer claims added: " + ", ".join(added[:6]))
    if removed:
        changes.append("Previous offers removed: " + ", ".join(removed[:6]))
    return changes


def queue_inbox_alert(root, name, url, changes, trigger_reason):
    lp = pathlib.Path(root) / ".ppcio" / "loops"
    lp.mkdir(parents=True, exist_ok=True)
    ip = lp / "inbox.json"
    inbox = json.loads(ip.read_text(encoding="utf-8")) if ip.exists() else {"role": "in_house", "is_demo": False, "headline": "Competitor Offer Update", "cards": []}
    cid = f"comp-{slugify(name)}"
    card = {
        "id": cid,
        "account": f"Competitor: {name}",
        "priority": "high",
        "category": "Competitor Offer Change",
        "title": f"{name} changed their landing page offer ({len(changes)} change(s))",
        "summary": " | ".join(changes[:3]) + (f" (Triggered by: {trigger_reason})" if trigger_reason else ""),
        "impact_label": "Counter-ad ready to draft",
        "recommended_action": f"Review {url} and approve a matching counter-headline or offer test.",
        "safety_note": "Checked on smart cadence (never wastes nightly browser runs).",
        "status": "pending",
        "loop_id": "competitor_watch",
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
    }
    cards = [c for c in (inbox.get("cards") or []) if c.get("id") != cid]
    cards.insert(0, card)
    inbox["cards"] = cards
    ip.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")


def run_check(root, name, url="", html_file="", min_days=28, force=False, trigger_reason="monthly check"):
    cdir = pathlib.Path(root) / ".ppcio" / "competitors" / slugify(name)
    cdir.mkdir(parents=True, exist_ok=True)
    snap_p = cdir / "latest.json"
    prev = json.loads(snap_p.read_text(encoding="utf-8")) if snap_p.exists() else None

    if prev and not force:
        try:
            prev_dt = datetime.datetime.fromisoformat(prev["captured_at"].replace("Z", "+00:00"))
            age_days = (datetime.datetime.now(datetime.timezone.utc) - prev_dt).days
            if age_days < min_days:
                return {"ok": True, "skipped": True, "reason": f"Checked {age_days} day(s) ago (smart cadence skips until {min_days} days unless CVR/auction alert triggers)."}
        except Exception:
            pass

    raw = pathlib.Path(html_file).read_text(encoding="utf-8", errors="ignore") if html_file else fetch_html(url)
    curr = extract_page_signals(raw, url=url or html_file)
    changes = diff_signals(prev, curr) if prev else []
    if prev:
        (cdir / "previous.json").write_text(json.dumps(prev, indent=2) + "\n", encoding="utf-8")
    snap_p.write_text(json.dumps(curr, indent=2) + "\n", encoding="utf-8")

    if changes:
        queue_inbox_alert(root, name, url or html_file, changes, trigger_reason)

    return {"ok": True, "skipped": False, "baseline_created": prev is None, "changes": changes, "signals": curr}


def main():
    p = argparse.ArgumentParser(description="PPC.io Event-Triggered Competitor Offer & Page Diff")
    p.add_argument("--root", default=".")
    p.add_argument("--name", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--html-file", default="")
    p.add_argument("--min-days", type=int, default=28)
    p.add_argument("--force", action="store_true")
    p.add_argument("--trigger", default="monthly check")
    args = p.parse_args()
    if not args.url and not args.html_file:
        raise SystemExit("Provide --url or --html-file")
    print(json.dumps(run_check(args.root, args.name, args.url, args.html_file, args.min_days, args.force, args.trigger), indent=2))


if __name__ == "__main__":
    main()
