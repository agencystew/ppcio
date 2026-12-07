#!/usr/bin/env python3
"""Render a self-contained, brand-adaptive white-label HTML Google Ads Audit Sales Deck.

Pure Python 3 stdlib (zero dependencies). Supports arrow keys, Space, click navigation,
progress bar, and clean Print-to-PDF slide pages across 4 selectable themes.

Usage:
    python3 render_deck.py deck-data.json --out decks/acme-audit.html
"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[3] / 'core'))
import pro_ui
import argparse
import html
import json
from pathlib import Path

THEMES = {
    "executive-clean": {
        "bg": "#f8fafc", "card": "#ffffff", "border": "#e2e8f0", "ink": "#0f172a",
        "muted": "#475569", "accent": "#2563eb", "good": "#059669", "bad": "#dc2626",
        "head_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
        "body_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
    },
    "editorial-warm": {
        "bg": "#f6f4ee", "card": "#ffffff", "border": "#e2ddd0", "ink": "#141915",
        "muted": "#5f665d", "accent": "#2f5d46", "good": "#1f6f4a", "bad": "#b91c1c",
        "head_font": "Georgia, 'Iowan Old Style', Cambria, serif",
        "body_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
    },
    "modern-dark": {
        "bg": "#0b1120", "card": "#111827", "border": "#1f2937", "ink": "#f8fafc",
        "muted": "#94a3b8", "accent": "#38bdf8", "good": "#34d399", "bad": "#f87171",
        "head_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
        "body_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
    },
    "bold-contrast": {
        "bg": "#ffffff", "card": "#f4f4f5", "border": "#18181b", "ink": "#09090b",
        "muted": "#52525b", "accent": "#18181b", "good": "#15803d", "bad": "#b91c1c",
        "head_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
        "body_font": "system-ui, -apple-system, 'Segoe UI', Inter, sans-serif",
    },
}


def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def render_deck(data):
    brand = data.get("brand") or {}
    theme_key = brand.get("theme") if brand.get("theme") in THEMES else "executive-clean"
    t = dict(THEMES[theme_key])
    # A flat brand ({"accent": ...}) or a harvested profile (inputs/brand.json, colors.accent).
    # Found 5 Dec 2026: a harvested profile's colour was ignored and the deck went theme blue.
    acc = brand.get("accent") or (brand.get("colors") or {}).get("accent")
    if acc:
        t["accent"] = str(acc).strip()
    elif not brand.get("theme"):
        t["accent"] = pro_ui.DEFAULT_ACCENT  # no brand: the Pro default, never the theme's stock blue

    agency = brand.get("agency_name") or brand.get("org") or "Paid Search Audit"
    logo_url = brand.get("logo_url") or ""
    prospect = data.get("prospect_name") or "Client Account"
    period = data.get("period") or ""
    audit_date = data.get("audit_date") or ""
    slides = data.get("slides") or []

    logo_html = (
        # On a white plate: most logos are dark ink and vanish on the dark cover.
        f'<span style="display:inline-flex;background:#fff;border-radius:10px;padding:8px 12px"><img src="{esc(logo_url)}" alt="{esc(agency)}" style="height:30px;max-width:180px;object-fit:contain;display:block"></span>'
        if logo_url else f'<span class="brand-word">{esc(agency)}</span>'
    )

    sections = []
    # Cover slide
    sections.append(f"""
    <section class="slide active cover" data-idx="0">
      <div class="slide-inner">
        <div class="top-brand">{logo_html}</div>
        <h1 class="hero-title">{pro_ui.dot_title(prospect)}</h1>
        <p class="hero-sub">{esc(data.get("executive_headline") or "Where budget is leaking today, what is working, and the 90-day fix plan.")}</p>
        <div class="meta-row">
          <span>{esc(period)}</span>
          <span>{esc(audit_date)}</span>
        </div>
      </div>
    </section>""")

    for i, sl in enumerate(slides, start=1):
        kind = sl.get("kind") or "finding"
        kicker = sl.get("kicker") or f"Slide {i}"
        title = sl.get("title") or ""
        lead = sl.get("lead") or ""
        metrics = sl.get("metrics") or []
        bullets = sl.get("bullets") or []
        callout = sl.get("callout") or ""

        m_html = ""
        if metrics:
            cards = []
            for m in metrics:
                tone = m.get("tone") or ""
                cls = "metric-good" if tone == "good" else ("metric-bad" if tone == "bad" else "")
                cards.append(
                    f'<div class="metric-card {cls}"><div class="m-val">{esc(m.get("value"))}</div>'
                    f'<div class="m-lbl">{esc(m.get("label"))}</div>'
                    f'{"<div class=m-sub>" + esc(m.get("note")) + "</div>" if m.get("note") else ""}</div>'
                )
            m_html = f'<div class="metric-grid">{"".join(cards)}</div>'

        b_html = ""
        if bullets:
            items = "".join(f"<li>{esc(b)}</li>" for b in bullets)
            b_html = f'<ul class="bullet-list">{items}</ul>'

        c_html = f'<div class="callout">{esc(callout)}</div>' if callout else ""

        sections.append(f"""
    <section class="slide slide-{esc(kind)}" data-idx="{i}">
      <div class="slide-inner">
        <div class="slide-head">
          <span class="mini-brand">{esc(agency)}</span>
        </div>
        <h2>{pro_ui.dot_title(title)}</h2>
        {"<p class='lead'>" + esc(lead) + "</p>" if lead else ""}
        {m_html}
        {b_html}
        {c_html}
      </div>
    </section>""")

    total_slides = len(sections)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(prospect)} - Google Ads Audit ({esc(agency)})</title>
<style>
  :root {{
    --bg: {t["bg"]}; --card: {t["card"]}; --border: {t["border"]};
    --ink: {t["ink"]}; --muted: {t["muted"]}; --accent: {t["accent"]};
    --good: {t["good"]}; --bad: {t["bad"]};
    --head-font: {t["head_font"]}; --body-font: {t["body_font"]};
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--body-font); height: 100%; }}
  .deck {{ position: relative; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 36px 24px 80px; }}
  .slide {{ display: none; width: 100%; max-width: 1040px; background: var(--card); border: 1px solid var(--border); border-radius: 18px; padding: 56px 64px; box-shadow: 0 20px 50px rgba(0,0,0,0.08); }}
  .slide.active {{ display: block; }}
  .slide-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }}
  .brand-word, .mini-brand {{ font-weight: 700; letter-spacing: 0.04em; color: var(--muted); font-size: 13px; text-transform: uppercase; }}
  .top-brand {{ margin-bottom: 28px; }}
  .kicker {{ font-size: 13px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); margin: 0; }}
  .hero-title {{ font-family: var(--head-font); font-size: clamp(36px, 5vw, 58px); line-height: 1.08; margin: 14px 0 18px; }}
  .hero-sub {{ font-size: 20px; line-height: 1.5; color: var(--muted); max-width: 720px; margin: 0 0 28px; }}
  .meta-row {{ display: flex; gap: 24px; font-size: 14px; color: var(--muted); border-top: 1px solid var(--border); padding-top: 18px; }}
  h2 {{ font-family: var(--head-font); font-size: clamp(26px, 3.2vw, 38px); line-height: 1.18; margin: 0 0 14px; }}
  .lead {{ font-size: 18px; line-height: 1.55; color: var(--muted); margin: 0 0 26px; max-width: 820px; }}
  .metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 16px; margin: 0 0 26px; }}
  .metric-card {{ background: var(--bg); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; }}
  .metric-good .m-val {{ color: var(--good); }}
  .metric-bad .m-val {{ color: var(--bad); }}
  .m-val {{ font-family: var(--head-font); font-size: 32px; font-weight: 700; line-height: 1.1; color: var(--accent); }}
  .m-lbl {{ font-size: 13px; font-weight: 600; color: var(--ink); margin-top: 6px; }}
  .m-sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .bullet-list {{ margin: 0 0 22px; padding-left: 22px; display: grid; gap: 12px; font-size: 17px; line-height: 1.55; }}
  .callout {{ border-left: 4px solid var(--accent); background: var(--bg); padding: 16px 20px; border-radius: 0 10px 10px 0; font-size: 16px; line-height: 1.5; font-weight: 500; }}
  .nav-bar {{ position: fixed; bottom: 0; left: 0; right: 0; background: var(--card); border-top: 1px solid var(--border); padding: 12px 24px; display: flex; align-items: center; justify-content: space-between; gap: 16px; }}
  .nav-btns {{ display: flex; gap: 10px; }}
  button {{ background: var(--bg); color: var(--ink); border: 1px solid var(--border); border-radius: 8px; padding: 8px 16px; font-size: 14px; font-weight: 600; cursor: pointer; }}
  button:hover {{ border-color: var(--accent); color: var(--accent); }}
  .progress {{ flex: 1; max-width: 360px; height: 6px; background: var(--border); border-radius: 99px; overflow: hidden; }}
  .progress > span {{ display: block; height: 100%; background: var(--accent); width: 0%; transition: width .2s ease; }}
  .counter {{ font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }}
  @media (max-width: 700px) {{ .slide {{ padding: 28px 22px; }} }}
  @media print {{
    .nav-bar {{ display: none; }}
    .deck {{ display: block; padding: 0; }}
    .slide {{ display: block !important; page-break-after: always; box-shadow: none; margin: 0 0 24px; }}
  }}
{pro_ui.alias_css(t['accent'], brand=brand)}
  .slide{{background:#fff;border:1px solid var(--edge);border-radius:24px;box-shadow:var(--sh);padding:56px 64px}}
  .slide.cover{{color:#fff;border:0;padding:72px 64px;background:radial-gradient(560px 340px at 92% 0%,color-mix(in srgb,color-mix(in srgb,var(--a) 70%,#fff) 30%,transparent),transparent 70%),linear-gradient(180deg,var(--dark),var(--dark2));box-shadow:0 30px 60px -30px rgba(12,10,18,.6)}}
  .cover .hero-title{{font-size:clamp(44px,6vw,72px);font-weight:800;letter-spacing:-.035em;line-height:1.02;color:#fff;margin:8px 0 20px}}
  .cover .hero-title .dot{{color:color-mix(in srgb,var(--a) 55%,#fff)}}
  .cover .hero-sub{{font-size:22px;color:rgba(255,255,255,.9);font-weight:600;max-width:30ch}}
  .cover .meta-row{{color:var(--on-dark);border-top-color:rgba(255,255,255,.12)}}
  .cover .brand-word{{color:#fff;font-size:16px;letter-spacing:-.01em}}
  .brand-word,.mini-brand{{font-size:14px;letter-spacing:0;color:var(--mut);font-weight:700}}
  h2{{font-size:clamp(30px,3.6vw,44px);font-weight:800;letter-spacing:-.03em;line-height:1.08;margin:0 0 16px}}
  h2 .dot{{color:var(--a)}}
  .lead{{font-size:19px;color:var(--ink);font-weight:500}}
  .metric-card{{background:#fff;border:1px solid var(--edge);border-radius:16px;padding:20px;box-shadow:var(--sh)}}
  .m-val{{font-size:40px;font-weight:800;letter-spacing:-.025em;color:var(--ink)}}
  .metric-good .m-val{{color:var(--win)}}.metric-bad .m-val{{color:var(--bad)}}
  .m-lbl{{font-size:15px;font-weight:700;margin-top:4px}}.m-sub{{font-size:14px;color:var(--mut)}}
  .bullet-list{{font-size:18px}}
  .bullet-list li::marker{{color:var(--a)}}
  .callout{{border:0;border-radius:16px;padding:20px 24px;background:linear-gradient(180deg,var(--dark),var(--dark2));color:#fff;font-size:18px;font-weight:600}}
  .nav-bar{{background:rgba(255,255,255,.9);backdrop-filter:blur(8px);border-top:1px solid var(--edge)}}
  button{{background:#fff;border:1px solid var(--edge);border-radius:10px;font-weight:700;font-family:inherit;color:var(--ink)}}
  .progress{{background:color-mix(in srgb,var(--a) 12%,#eee)}}.counter{{font-size:14px}}
  @media(max-width:700px){{.deck{{padding:16px 12px 96px;align-items:flex-start}}.slide,.slide.cover{{padding:28px 20px}}.cover .hero-sub{{font-size:18px}}.metric-grid{{grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:8px}}.metric-card{{padding:12px}}.m-val{{font-size:24px}}.nav-bar{{padding:10px 12px}}.nav-btns{{gap:6px}}.nav-btns button{{padding:8px 10px}}}}
</style>
</head>
<body>
<main class="deck">
{"".join(sections)}
</main>
<footer class="nav-bar">
  <div class="nav-btns">
    <button type="button" id="prev">Prev</button>
    <button type="button" id="next">Next</button>
    <button type="button" onclick="window.print()">Print / PDF</button>
  </div>
  <div class="progress"><span id="bar"></span></div>
  <div class="counter" id="cnt">1 / {total_slides}</div>
</footer>
<script>
(function() {{
  var slides = Array.prototype.slice.call(document.querySelectorAll('.slide'));
  var cur = 0;
  function show(i) {{
    cur = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach(function(s, idx) {{ s.classList.toggle('active', idx === cur); }});
    document.getElementById('cnt').textContent = (cur + 1) + ' / ' + slides.length;
    document.getElementById('bar').style.width = (((cur + 1) / slides.length) * 100) + '%';
  }}
  document.getElementById('prev').onclick = function() {{ show(cur - 1); }};
  document.getElementById('next').onclick = function() {{ show(cur + 1); }};
  document.addEventListener('keydown', function(e) {{
    if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{ e.preventDefault(); show(cur + 1); }}
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{ e.preventDefault(); show(cur - 1); }}
  }});
  show(0);
}})();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Render white-label HTML Google Ads Audit Sales Deck")
    ap.add_argument("input_json", help="Path to audit deck JSON")
    ap.add_argument("--out", required=True, help="Output .html file path")
    args = ap.parse_args()

    data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_deck(data), encoding="utf-8")
    print(f"Deck written: {out.resolve()}")


if __name__ == "__main__":
    main()
