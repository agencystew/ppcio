#!/usr/bin/env python3
"""Read a prospect's raw page HTML and list the tracking and contact facts.

Usage: python3 tag_scan.py https://example.com [more urls]
       python3 tag_scan.py saved-page.html

A page reader that turns HTML into text drops the script tags, so it cannot
see which ad and analytics tags a site runs. This reads the raw HTML.
It only reads; it never submits a form.

What it cannot see: tags added later by Google Tag Manager, and review
widgets drawn by JavaScript. A GTM container with no Google Ads tag in the
HTML means "check inside GTM", not "no Google Ads tag". A missing review
count in the HTML means "check the Google Business Profile", not "no reviews".
"""
import re
import sys
import urllib.request

TAGS = [
    ("Google Tag Manager", r"\b(GTM-[A-Z0-9]{4,10})\b"),
    ("Google Analytics 4", r"\b(G-[A-Z0-9]{6,12})\b"),
    ("Google Ads tag", r"\b(AW-\d{6,12})\b"),
    ("Old Universal Analytics (stopped in 2023)", r"\b(UA-\d{4,10}-\d{1,4})\b"),
    ("Meta Pixel", r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d+)|connect\.facebook\.net/[^\"']*fbevents\.js"),
    ("Microsoft Ads (UET)", r"(bat\.bing\.com/bat\.js)"),
    ("Microsoft Clarity", r"(clarity\.ms/tag)"),
    ("Hotjar", r"(static\.hotjar\.com|hjid\s*:\s*\d+)"),
    ("CallRail call tracking", r"(cdn\.callrail\.com|calltrk)"),
    ("WhatConverts / CallTrackingMetrics", r"(whatconverts\.com|tctm\.co|calltrackingmetrics)"),
    ("LinkedIn Insight", r"(snap\.licdn\.com|_linkedin_partner_id)"),
    ("TikTok Pixel", r"(analytics\.tiktok\.com)"),
    ("Consent banner", r"(cookiebot|onetrust|cookieyes|iubenda|termly)"),
]
REVIEW_WIDGETS = r"(elfsight|trustindex|birdeye|podium|reviews\.io|trustpilot|grade\.us|embedsocial|widget.*review)"
PHONE = re.compile(r"(?:\+?1[\s.-]?)?\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b|\b0\d{2,4}\s?\d{3}\s?\d{3,4}\b")


def fetch(src):
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    return open(src, encoding="utf-8", errors="replace").read()


def scan(src):
    try:
        html = fetch(src)
    except Exception as e:  # say it plainly and move on to the next page
        print(f"== {src}\nCould not read this page ({e.__class__.__name__}). Paste its HTML into a file and run again.\n")
        return
    print(f"== {src}")
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    print(f"Title: {title.group(1).strip()[:100] if title else 'none'}")
    found = []
    for name, pat in TAGS:
        ids = sorted({(m.group(1) if m.re.groups else None) or m.group(0) for m in re.finditer(pat, html, re.I)})
        if ids:
            found.append(name)
            print(f"  yes  {name}: {', '.join(i[:40] for i in ids[:3])}")
    for name, _ in TAGS:
        if name not in found and name not in ("Old Universal Analytics (stopped in 2023)",):
            print(f"  no   {name}")
    if "Google Tag Manager" in found and "Google Ads tag" not in found:
        print("  note: no Google Ads tag in the HTML, but GTM may load it. Say 'could not confirm', not 'missing'.")
    if "Google Tag Manager" not in found and "Google Ads tag" not in found and "Google Analytics 4" not in found:
        print("  note: no Google tags at all in the HTML. If they run Google Ads, conversions are likely not tracked.")
    tels = re.findall(r"href=[\"']tel:([^\"']+)", html, re.I)
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    phones = sorted({re.sub(r"\D", "", p)[-10:] for p in PHONE.findall(text)})
    tel_digits = {re.sub(r"\D", "", t)[-10:] for t in tels}
    print(f"Click-to-call links: {len(tels)} ({', '.join(sorted(set(tels))[:3]) or 'none'})")
    plain = [p for p in phones if p not in tel_digits]
    if plain:
        print(f"Phone numbers shown as plain text, not tappable: {', '.join(plain[:3])}")
    if len(phones) > 1:
        print(f"Different phone numbers on one page: {len(phones)}. Either call tracking swaps them, or the page is inconsistent.")
    forms = len(re.findall(r"<form\b", html, re.I))
    print(f"Forms in the HTML: {forms}" + (" (a form may still load by JavaScript)" if not forms else ""))
    if re.search(REVIEW_WIDGETS, html, re.I):
        print("Review widget drawn by JavaScript: the count is not in the HTML. Read it from the Google Business Profile.")
    rating = re.search(r"\"ratingValue\"\s*:\s*\"?([\d.]+)\"?.{0,80}?\"(?:reviewCount|ratingCount)\"\s*:\s*\"?(\d+)", html, re.S)
    if rating:
        print(f"Rating in page data: {rating.group(1)} from {rating.group(2)} reviews")
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    for s in sys.argv[1:]:
        scan(s)
