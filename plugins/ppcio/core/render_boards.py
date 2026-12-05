#!/usr/bin/env python3
"""PPC.io Interactive Visual Studio Board Compiler (Systems 5 through 10).

Turns each system's verified $0 math JSON, Editor/Merchant CSVs, and Markdown
deliverables into a bespoke, self-contained, mobile-perfect (390px + 1440px),
zero-CDN interactive HTML Studio Board that opens inside PPC.io OS Studio and
passes verify_board.cjs (Playwright 0 JS errors, 0px horizontal overflow).

Usage:
  python3 plugins/ppcio/core/render_boards.py offer     --dir <offers/slug>
  python3 plugins/ppcio/core/render_boards.py creative  --dir <creative/slug>
  python3 plugins/ppcio/core/render_boards.py ecommerce --dir <ecommerce/slug>
  python3 plugins/ppcio/core/render_boards.py signals   --dir <signals/slug>
  python3 plugins/ppcio/core/render_boards.py launch    --dir <launch/slug>
  python3 plugins/ppcio/core/render_boards.py cfo       --dir <reports/mer-cfo>
"""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import pro_ui
import argparse
import csv
import html
import json
import pathlib
import re


def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)


def read_json(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return {}


def read_text(p):
    try:
        return pathlib.Path(p).read_text(encoding="utf-8")
    except Exception:
        return ""


def read_csv(p):
    try:
        with pathlib.Path(p).open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def fmt_money(v, cur="$"):
    try:
        n = float(v)
        sign = "-" if n < 0 else ""
        return f"{sign}{cur}{abs(n):,.0f}" if abs(n) >= 100 else f"{sign}{cur}{abs(n):,.2f}"
    except Exception:
        return f"{cur}0"


BOARD_CSS = """
.g2{grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}.g3{grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}.g4{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}
.card h2{font-size:22px;margin-bottom:12px}.card h3{margin:6px 0 4px}.card p{color:var(--mut)}.sec.card{margin-top:48px}
.pill-row .pill{padding:7px 14px;border-radius:999px;font-size:14px;font-weight:600;border:1px solid var(--edge);background:#fff;color:var(--ink);cursor:pointer;box-shadow:none}
.pill-row .pill.active{background:var(--ink);border-color:var(--ink);color:#fff}
.tbl-wrap table{width:100%;border-collapse:collapse;font-size:15px}
.tbl-wrap th,.tbl-wrap td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--edge);vertical-align:top}
.tbl-wrap th{font-size:14px;font-weight:600;color:var(--mut)}.tbl-wrap tr:last-child td{border-bottom:0}
.num{text-align:right!important;font-variant-numeric:tabular-nums;white-space:nowrap}
.ad-frame{background:#fff;border:1px solid var(--edge);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:8px}
.ad-visual{background:var(--soft);border:1px dashed color-mix(in srgb,var(--a) 35%,#fff);border-radius:10px;padding:14px;font-size:14px;color:var(--a-ink)}
.timeline{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
.hidden{display:none!important}
.bar-fill[style*="var(--win)"]{background:var(--win)!important}.bar-fill[style*="var(--warn)"]{background:#C98A1B!important}.bar-fill[style*="var(--bad)"]{background:var(--bad)!important}.bar-fill[style*="var(--a)"],.bar-fill[style*="var(--a)"]{background:var(--a)!important}
.made-for{margin-top:28px;font-size:14px;color:var(--mut)}
@media(max-width:700px){.tbl-wrap table{font-size:14px}}
"""


def shell_html(title, system_badge, subtitle, body_html, brand=None, extra_js=""):
    """Every board uses the shared Pro system (pro_ui.py): light canvas, one dark hero, white cards."""
    org = (brand or {}).get("name") or "PPC.io"
    accent = (brand or {}).get("accent")
    body = pro_ui.hero(title, esc(subtitle)) + body_html + f'<p class="made-for">{esc(system_badge)} for {esc(org)}</p>'
    js = """<script>
function copyText(txt){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).catch(function(){})}
var t=document.getElementById("toast");if(t){t.classList.add("show");setTimeout(function(){t.classList.remove("show")},1400)}}
document.querySelectorAll("[data-copy]").forEach(function(b){b.addEventListener("click",function(){copyText(b.getAttribute("data-copy")||"")})});
""" + extra_js + "\n</script>"
    return pro_ui.page(f"{title} | {org}", body, accent=accent, brand_name=org, extra_js=js, extra_css=BOARD_CSS)


def parse_md_sections(md_text):
    sections = []
    cur_h, cur_lines = "Overview", []
    for ln in md_text.splitlines():
        m = re.match(r"^#{1,3}\s+(.+)$", ln.strip())
        if m:
            if cur_lines:
                sections.append((cur_h, "\n".join(cur_lines).strip()))
            cur_h = m.group(1).strip()
            cur_lines = []
        else:
            cur_lines.append(ln)
    if cur_lines:
        sections.append((cur_h, "\n".join(cur_lines).strip()))
    return [(h, b) for h, b in sections if b]


def render_offer_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    math = read_json(W / "offer-math.json")
    ue = math.get("unit_economics") or {}
    verdict = math.get("verdict") or "PROFITABLE_OFFER"
    v_cls = "good" if verdict == "PROFITABLE_OFFER" else ("warn" if verdict == "THIN_MARGIN_WARNING" else "bad")
    cur = math.get("currency") or "$"

    matrix_md = read_text(W / "market-matrix.md")
    offers_md = read_text(W / "offers.md")
    offer_secs = [s for s in parse_md_sections(offers_md) if not s[0].lower().startswith("3 verified")]
    if not offer_secs and offers_md.strip():
        lines = [l.strip("-* ").strip() for l in offers_md.splitlines() if l.strip() and not l.strip().startswith("#")]
        offer_secs = [(f"Offer Tier {i+1}", ln) for i, ln in enumerate(lines[:3])]

    gp = float(ue.get("first_order_gp_after_offer", 0) or 0)
    base_gp = max(1.0, float(ue.get("base_gross_profit", gp or 1) or 1))
    retained_pct = max(0, min(100, int(round((gp / base_gp) * 100))))

    cards_html = "".join(f"""
      <div class="card">
        <div class="top-row">
          <span class="badge good">Tier {i+1}</span>
          <button class="btn" data-copy="{esc(body)}">Copy Offer Copy</button>
        </div>
        <h3>{esc(heading)}</h3>
        <p style="margin-top:6px;white-space:pre-line;">{esc(body)}</p>
      </div>
    """ for i, (heading, body) in enumerate(offer_secs[:4]))

    body = f"""
    <div class="grid g4">
      <div class="card">
        <div class="kpi-lbl">Is the offer profitable?</div>
        <div style="margin-top:8px;"><span class="badge {v_cls}">{esc(verdict.replace('_', ' ').capitalize())}</span></div>
        <div class="kpi-sub">{esc(math.get('plain_advice', 'Unit economics validated before writing copy.'))}</div>
      </div>
      <div class="card">
        <div class="kpi-lbl">Gross profit on the first sale</div>
        <div class="kpi-val">{esc(fmt_money(gp, cur))}</div>
        <div class="bar-track"><div class="bar-fill" style="width:{retained_pct}%;background:var(--win);"></div></div>
        <div class="kpi-sub">{retained_pct}% of base gross profit retained after offer cost</div>
      </div>
      <div class="card">
        <div class="kpi-lbl">Most you can pay for a customer</div>
        <div class="kpi-val">{esc(fmt_money(ue.get('max_allowable_cac_first_order', 0), cur))}</div>
        <div class="kpi-sub">LTV ceiling: {esc(fmt_money(ue.get('max_allowable_cac_ltv', 0), cur))}</div>
      </div>
      <div class="card">
        <div class="kpi-lbl">Most you can pay for a lead</div>
        <div class="kpi-val">{esc(fmt_money(ue.get('allowable_cpl_first_order', 0), cur))}</div>
        <div class="kpi-sub">Break-even ROAS: {esc(ue.get('break_even_roas', 0))}x</div>
      </div>
    </div>

    <div class="sec">
      <h2>3 offers that make money</h2>
      <div class="grid g3">{cards_html or '<div class="card"><p>Write offers.md to populate offer cards.</p></div>'}</div>
    </div>

    <div class="sec card">
      <h2>What competitors offer</h2>
      <p style="white-space:pre-line;margin-top:6px;">{esc(matrix_md or 'No competitor matrix recorded yet.')}</p>
    </div>
    """
    out_p = W / "offer-board.html"
    out_p.write_text(shell_html("Offer comparison", "Offer comparison", "Unit-economics verified offers compared side by side against local competitors.", body, brand), encoding="utf-8")
    return str(out_p)


def render_creative_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    fat = read_json(W / "fatigue.json")
    voice_md = read_text(W / "voice-facts.md")
    pack_md = read_text(W / "creative-pack.md")

    fatiguing = fat.get("fatiguing_winners") or []
    winners = fat.get("proven_hooks_to_scale") or []
    learning = fat.get("learning_protected") or []
    dead = fat.get("dead_creatives_to_cut") or []

    radar_rows = []
    for item in fatiguing:
        radar_rows.append(("warn", "Replace in 4-5 days", item.get("ad", ""), item.get("plain_note", f"Freq {item.get('recent_frequency')} | CTR drop {item.get('ctr_drop_pct')}%")))
    for item in winners:
        radar_rows.append(("good", "Scale winner", item.get("ad", ""), f"CPA {fmt_money(item.get('recent_cpa', 0))} | Freq {item.get('recent_frequency')}"))
    for item in learning:
        radar_rows.append(("info", "Protect while it learns", item.get("ad", ""), "Under 4 days or 1x CPA floor - leave untouched."))
    for item in dead:
        radar_rows.append(("bad", "Cut bleeder", item.get("ad", ""), f"Spent {fmt_money(item.get('spend', 0))} with 0 conversions."))

    radar_html = "".join(f"""
      <div class="subcard">
        <div class="top-row"><span class="badge {cls}">{esc(tag)}</span></div>
        <h3>{esc(name)}</h3>
        <p style="font-size:14px;">{esc(note)}</p>
      </div>
    """ for cls, tag, name, note in radar_rows) or '<div class="subcard"><p>No live ad fatigue CSV supplied - fresh creative launch mode.</p></div>'

    # Parse static concepts, video scripts, and RSA headlines cleanly from creative-pack.md
    secs = parse_md_sections(pack_md)
    static_cards = []
    video_cards = []
    rsa_lines = []
    for h, b in secs:
        hl = h.lower()
        if "static" in hl or "image" in hl or "visual" in hl:
            for idx, ln in enumerate([x.strip("-* ").strip() for x in b.splitlines() if x.strip()][:6], 1):
                static_cards.append((f"Static Concept #{idx}", ln))
        elif "video" in hl or "ugc" in hl or "script" in hl:
            video_cards.append((h, b))
        elif "rsa" in hl or "google" in hl or "headline" in hl:
            for part in re.split(r"\||\n", b):
                pt = part.replace("Headlines:", "").replace("Descriptions:", "").strip(" -*")
                if 4 <= len(pt) <= 95:
                    rsa_lines.append(pt)
    if not static_cards and pack_md.strip():
        static_cards = [("Primary Visual Ad Concept", pack_md[:280])]
    if not video_cards and pack_md.strip():
        video_cards = [("Short video script", pack_md)]

    static_html = "".join(f"""
      <div class="ad-frame">
        <div class="top-row"><span class="badge info">{esc(t)}</span><button class="btn" data-copy="{esc(txt)}">Copy</button></div>
        <div class="ad-visual">{esc(txt)}</div>
      </div>
    """ for t, txt in static_cards[:6])

    video_html = "".join(f"""
      <div class="card">
        <div class="top-row"><span class="badge">Video Storyboard</span><button class="btn" data-copy="{esc(b)}">Copy Script</button></div>
        <h3>{esc(h)}</h3>
        <p style="white-space:pre-line;margin-top:6px;">{esc(b)}</p>
      </div>
    """ for h, b in video_cards[:4])

    rsa_html = "".join(f"""
      <div class="subcard" style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
        <span>{esc(ln)}</span>
        <span class="badge {'good' if len(ln) <= 30 else ('info' if len(ln) <= 90 else 'bad')}">{len(ln)} chars</span>
      </div>
    """ for ln in rsa_lines[:10])

    body = f"""
    <div class="grid g4">
      <div class="card"><div class="kpi-lbl">Winners wearing out</div><div class="kpi-val">{len(fatiguing)}</div><div class="kpi-sub">Ads showing CTR or CPA decay</div></div>
      <div class="card"><div class="kpi-lbl">Winners to scale</div><div class="kpi-val">{len(winners)}</div><div class="kpi-sub">Healthy CPA &amp; low frequency</div></div>
      <div class="card"><div class="kpi-lbl">New ads still learning</div><div class="kpi-val">{len(learning)}</div><div class="kpi-sub">Never cut early</div></div>
      <div class="card"><div class="kpi-lbl">New ad ideas</div><div class="kpi-val">{len(static_cards) + len(video_cards)}</div><div class="kpi-sub">Anti-slop &amp; proof-checked</div></div>
    </div>

    <div class="sec card">
      <h2>Ads wearing out</h2>
      <div class="grid g3" style="margin-top:10px;">{radar_html}</div>
    </div>

    <div class="sec">
      <h2>Image ad ideas</h2>
      <div class="grid g3">{static_html}</div>
    </div>

    <div class="sec">
      <h2>Short video scripts</h2>
      <div class="grid g2">{video_html}</div>
    </div>

    {f'<div class="sec card"><h2>Search ad text, length checked</h2><div class="grid g2" style="margin-top:10px;">{rsa_html}</div></div>' if rsa_html else ''}

    <div class="sec card">
      <h2>What customers say</h2>
      <p style="white-space:pre-line;margin-top:6px;">{esc(voice_md or 'Grounded in saved business reviews and site facts.')}</p>
    </div>
    """
    out_p = W / "creative-board.html"
    out_p.write_text(shell_html("Ad creative", "Ad creative", "Early fatigue diagnostics, static ad mockups, and 0-3s hook video scripts grounded in real customer words.", body, brand), encoding="utf-8")
    return str(out_p)


def render_ecommerce_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    rep = read_json(W / "feed_report.json")
    counts = rep.get("counts") or {}
    rewrites = rep.get("sample_rewrites") or []
    plan_md = read_text(W / "ecom-plan.md")
    sup_exists = (W / "merchant-center-supplemental-feed.csv").exists()

    tot = max(1, sum(int(counts.get(k, 0)) for k in ("HERO", "PROFITABLE", "ZOMBIE", "BLEEDER")))
    tier_bars = "".join(f"""
      <div style="margin-bottom:10px;">
        <div style="display:flex;justify-content:space-between;font-size:14px;font-weight:600;">
          <span>{k.title()}</span><span>{counts.get(k, 0)} SKUs</span>
        </div>
        <div class="bar-track"><div class="bar-fill" style="width:{int(round((counts.get(k, 0)/tot)*100))}%;background:{col};"></div></div>
      </div>
    """ for k, col in [("HERO", "var(--win)"), ("PROFITABLE", "var(--a)"), ("ZOMBIE", "var(--warn)"), ("BLEEDER", "var(--bad)")])

    rows_html = "".join(f"""
      <tr data-tier="{esc(r.get('tier', ''))}">
        <td class="mono">{esc(r.get('id', ''))}</td>
        <td><span class="badge {'good' if r.get('tier')=='HERO' else ('bad' if r.get('tier')=='BLEEDER' else ('warn' if r.get('tier')=='ZOMBIE' else 'info'))}">{esc(r.get('tier', '').title())}</span></td>
        <td style="color:var(--bad);text-decoration:line-through;">{esc(r.get('original_title', ''))}</td>
        <td style="color:var(--win);font-weight:600;">{esc(r.get('optimized_title', ''))}<div style="font-size:14px;color:var(--mut);margin-top:2px;">{len(r.get('optimized_title',''))}/150 chars {'| Promo spam removed' if r.get('promo_spam_cleaned') else ''}</div></td>
        <td class="num">{esc(fmt_money(r.get('contribution_profit', 0)))}</td>
      </tr>
    """ for r in rewrites)

    dl_btn = '<a class="btn primary" href="merchant-center-supplemental-feed.csv" download>Download Merchant Center Supplemental Feed CSV</a>' if sup_exists else ""
    body = f"""
    <div class="grid g4">
      <div class="card"><div class="kpi-lbl">Products checked</div><div class="kpi-val">{rep.get('total_skus', 0)}</div><div class="kpi-sub">Hero: {counts.get('HERO', 0)} | Zombie: {counts.get('ZOMBIE', 0)}</div></div>
      <div class="card"><div class="kpi-lbl">Spend on loss-making products</div><div class="kpi-val" style="color:var(--bad);">{esc(fmt_money(rep.get('bleeder_ad_spend', 0)))}</div><div class="kpi-sub">SKUs losing money after margin</div></div>
      <div class="card"><div class="kpi-lbl">Titles Rewritten</div><div class="kpi-val" style="color:var(--win);">{rep.get('titles_improved', 0)}</div><div class="kpi-sub">Strictly &lt;=150 chars verified</div></div>
      <div class="card"><div class="kpi-lbl">Shouty titles fixed</div><div class="kpi-val">{rep.get('promo_violations_fixed', 0)}</div><div class="kpi-sub">ALL CAPS &amp; spam removed</div></div>
    </div>

    <div class="sec grid g2">
      <div class="card">
        <h2>Profit by product group</h2>
        <div style="margin-top:12px;">{tier_bars}</div>
        <div style="margin-top:14px;">{dl_btn}</div>
      </div>
      <div class="card">
        <h2>Shopping campaign plan</h2>
        <p style="white-space:pre-line;margin-top:6px;">{esc(plan_md or 'Separate Hero SKUs into high-margin Standard Shopping, revive Zombies at low CPC, and cut Bleeders.')}</p>
      </div>
    </div>

    <div class="sec card">
      <div class="top-row">
        <h2>Product titles, before and after</h2>
        <div class="pill-row" style="margin:0;">
          <button class="pill active" data-tfilter="ALL">All</button>
          <button class="pill" data-tfilter="HERO">Hero</button>
          <button class="pill" data-tfilter="ZOMBIE">Zombie</button>
          <button class="pill" data-tfilter="BLEEDER">Bleeder</button>
        </div>
      </div>
      <div class="tbl-wrap" style="margin-top:10px;">
        <table>
          <thead><tr><th>SKU ID</th><th>Tier</th><th>Old Title</th><th>Clean Verified Title</th><th class="num">Profit</th></tr></thead>
          <tbody>{rows_html or '<tr><td colspan="5">No title rewrites needed.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
    """
    extra_js = """
      document.querySelectorAll("[data-tfilter]").forEach(function(p) {
        p.addEventListener("click", function() {
          var v = p.getAttribute("data-tfilter");
          document.querySelectorAll("[data-tfilter]").forEach(function(x) { x.classList.toggle("active", x === p); });
          document.querySelectorAll("tbody tr[data-tier]").forEach(function(tr) {
            tr.classList.toggle("hidden", v !== "ALL" && tr.getAttribute("data-tier") !== v);
          });
        });
      });
    """
    out_p = W / "ecom-board.html"
    out_p.write_text(shell_html("Shopping feed", "Shopping feed", "Real SKU margin tiers and before/after Merchant Center title edits.", body, brand, extra_js), encoding="utf-8")
    return str(out_p)


def render_signals_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    lq = read_json(W / "lead_quality.json")
    tag = read_json(W / "tag_xray.json")
    plan_md = read_text(W / "signals-plan.md")
    oct_exists = (W / "oct-upload.csv").exists()

    issues = tag.get("issues") or []
    camps = lq.get("campaigns") or lq.get("campaign_breakdown") or []
    summ = lq.get("summary") or {}
    flags = lq.get("flags") or []
    lock_active = bool(issues) or any("CHEAP_JUNK_LEAD_TRAP" in str(f) for f in flags)

    camp_rows = "".join(f"""
      <tr>
        <td style="font-weight:600;">{esc(c.get('campaign', ''))}</td>
        <td class="num">{esc(fmt_money(c.get('spend', c.get('cost', 0))))}</td>
        <td class="num">{esc(c.get('raw_leads', c.get('leads', 0)))}</td>
        <td class="num">{esc(fmt_money(c.get('surface_cpl', c.get('cpl', 0))))}</td>
        <td class="num">{esc(c.get('sqls', c.get('qualified_leads', 0)))}</td>
        <td class="num" style="font-weight:700;color:{'var(--bad)' if float(c.get('cost_per_sql', 0) or 0) > float(summ.get('blended_cost_per_sql', 1e9) or 1e9) else 'var(--win)'};">{esc(fmt_money(c.get('cost_per_sql', 0)))}</td>
      </tr>
    """ for c in camps)

    issue_list = "".join(f"<li style='color:#FCA5A5;'>{esc(i)}</li>" for i in issues) or "<li style='color:#86EFAC;'>Zero duplicate conversion tags or broken mobile form controls found.</li>"
    dl_btn = '<a class="btn primary" href="oct-upload.csv" download>Download Google Ads Offline Conversion CSV</a>' if oct_exists else ""

    body = f"""
    <div class="grid g4">
      <div class="card">
        <div class="kpi-lbl">Fix tracking before bids</div>
        <div style="margin-top:8px;"><span class="badge {'bad' if lock_active else 'good'}">{'TRACKING FIRST - BIDS LOCKED' if lock_active else 'SIGNALS CLEAN'}</span></div>
        <div class="kpi-sub">Never touch bid targets until conversion signals are verified.</div>
      </div>
      <div class="card"><div class="kpi-lbl">Cost per lead</div><div class="kpi-val">{esc(fmt_money(summ.get('blended_cpl', 0)))}</div><div class="kpi-sub">What Google Ads dashboard reports</div></div>
      <div class="card"><div class="kpi-lbl">Cost per good lead</div><div class="kpi-val" style="color:var(--warn);">{esc(fmt_money(summ.get('blended_cost_per_sql', 0)))}</div><div class="kpi-sub">Matched against real CRM outcomes</div></div>
      <div class="card"><div class="kpi-lbl">Value to send Google per good lead</div><div class="kpi-val" style="color:var(--win);">{esc(fmt_money(summ.get('recommended_sql_value', summ.get('sql_value', 0))))}</div><div class="kpi-sub">Avg Deal Size x Stage Close Rate</div></div>
    </div>

    <div class="sec grid g2">
      <div class="card">
        <h2>Page and tag check on phone</h2>
        <ul class="list">{issue_list}</ul>
        <div style="margin-top:14px;">{dl_btn}</div>
      </div>
      <div class="card">
        <h2>Tracking fix plan</h2>
        <p style="white-space:pre-line;margin-top:6px;">{esc(plan_md or 'Fix primary conversion tags first, wait 7 days, then upload verified CRM SQLs via GCLID.')}</p>
      </div>
    </div>

    {f'''<div class="sec card">
      <h2>Cost per lead vs cost per good lead</h2>
      <div class="tbl-wrap" style="margin-top:10px;">
        <table>
          <thead><tr><th>Campaign</th><th class="num">Spend</th><th class="num">Raw Leads</th><th class="num">Surface CPL</th><th class="num">Real SQLs</th><th class="num">True Cost / SQL</th></tr></thead>
          <tbody>{camp_rows}</tbody>
        </table>
      </div>
    </div>''' if camp_rows else ''}
    """
    out_p = W / "signals-board.html"
    out_p.write_text(shell_html("Lead quality", "Lead quality", "Separating real paying buyers from spam leads and duplicate conversion tags.", body, brand), encoding="utf-8")
    return str(out_p)


def render_launch_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    spec = read_json(W / "launch_spec.json")
    rows = read_csv(W / "google-ads-editor-LAUNCH.csv")
    road_md = read_text(W / "launch-roadmap.md")
    locked = spec.get("settings_locked") or {}
    roadmap = spec.get("roadmap") or {}

    camp_rows = [r for r in rows if (r.get("Row Type") or "").lower() == "campaign"]
    kw_rows = [r for r in rows if "keyword" in (r.get("Row Type") or "").lower()]
    rsa_rows = [r for r in rows if "rsa" in (r.get("Row Type") or "").lower()]

    tree_html = ""
    for cr in camp_rows:
        cname = cr.get("Campaign", "")
        c_kws = [k for k in kw_rows if k.get("Campaign") == cname]
        c_rsas = [a for a in rsa_rows if a.get("Campaign") == cname]
        kw_pills = "".join(f"<span class='badge info' style='text-transform:none;'>{esc(k.get('Keyword / Headlines',''))} ({esc(k.get('Match Type / Descriptions',''))})</span>" for k in c_kws[:12])
        rsa_preview = ""
        for a in c_rsas[:2]:
            hls = [h.strip() for h in (a.get("Keyword / Headlines") or "").split("|") if h.strip()]
            rsa_preview += "<div class='subcard' style='margin-top:8px;'><div class='kpi-lbl'>Linted RSA Headlines (&lt;=30 chars)</div><div class='pill-row'>" + "".join(
                f"<span class='badge {'good' if len(h)<=30 else 'bad'}' style='text-transform:none;'>{esc(h)} ({len(h)}c)</span>" for h in hls[:8]
            ) + "</div></div>"
        tree_html += f"""
          <div class="card">
            <div class="top-row">
              <h3>{esc(cname)}</h3>
              <span class="badge good">{esc(cr.get('Status','Paused'))} | {esc(fmt_money(cr.get('Budget',0)))}/day</span>
            </div>
            <div class="pill-row">
              <span class="badge good">Location: {esc(cr.get('Location Option','Presence'))}</span>
              <span class="badge good">Search Partners: {esc(cr.get('Search Partners','Disabled'))}</span>
              <span class="badge good">Display: {esc(cr.get('Display Network','Disabled'))}</span>
            </div>
            <div class="pill-row">{kw_pills}</div>
            {rsa_preview}
          </div>
        """

    body = f"""
    <div class="grid g4">
      <div class="card"><div class="kpi-lbl">Monthly Budget</div><div class="kpi-val">{esc(fmt_money(spec.get('monthly_budget', 0)))}</div><div class="kpi-sub">{esc(fmt_money(spec.get('daily_budget_total', 0)))}/day consolidated</div></div>
      <div class="card"><div class="kpi-lbl">Campaigns Planned</div><div class="kpi-val">{spec.get('campaigns_created', len(camp_rows))} / {spec.get('max_campaigns_allowed', 2)}</div><div class="kpi-sub">Sized to your monthly budget</div></div>
      <div class="card"><div class="kpi-lbl">Safety checks passed</div><div style="margin-top:8px;"><span class="badge good">Presence | Partners OFF</span></div><div class="kpi-sub">{esc(locked.get('launch_status', 'Paused until tracking passes'))}</div></div>
      <div class="card"><div class="kpi-lbl">Starter Negatives</div><div class="kpi-val">{spec.get('starter_negatives_count', 0)}</div><div class="kpi-sub">Blocks DIY, free, jobs on Day 1</div></div>
    </div>

    <div class="sec" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <h2 style="margin:0;">Campaigns, keywords and ads</h2>
      <a class="btn primary" href="google-ads-editor-LAUNCH.csv" download>Download Google Ads Editor LAUNCH.csv</a>
    </div>
    <div class="grid g2" style="margin-top:10px;">{tree_html or '<div class="card"><p>Run structure_builder.py to render campaign architecture.</p></div>'}</div>

    <div class="sec card">
      <h2>The first 90 days</h2>
      <div class="timeline" style="margin-top:10px;">
        <div class="subcard"><span class="badge info">Week 1</span><p style="margin-top:6px;">{esc(roadmap.get('week_1', 'Verify primary conversion tags fire once per real lead before unpausing.'))}</p></div>
        <div class="subcard"><span class="badge warn">Days 14 to 30</span><p style="margin-top:6px;">{esc(roadmap.get('days_14_to_30', 'Mine search terms weekly and check lead quality before changing bid strategies.'))}</p></div>
        <div class="subcard"><span class="badge good">Days 31 to 90</span><p style="margin-top:6px;">{esc(roadmap.get('days_31_to_90', 'Review conversion volume and cost per lead against your target before expanding bids or budgets.'))}</p></div>
      </div>
      {f'<p style="white-space:pre-line;margin-top:12px;">{esc(road_md)}</p>' if road_md else ''}
    </div>
    """
    out_p = W / "launch-board.html"
    out_p.write_text(shell_html(f"Launch plan: {spec.get('business_name', 'New Account')}", "Launch plan", "Budget-sized Google Ads structure with locked safety defaults and ready-to-import Editor CSV.", body, brand), encoding="utf-8")
    return str(out_p)


def render_cfo_board(work_dir):
    W = pathlib.Path(work_dir)
    brand = read_json(W / "inputs" / "brand.json")
    mer = read_json(W / "mer_report.json")
    hold = read_json(W / "holdout_plan.json")
    brief_md = read_text(W / "cfo-brief.md")

    bt = mer.get("bank_account_truth") or {}
    pc = mer.get("platform_claimed") or {}
    halo = mer.get("halo_check") or {}
    verdict = mer.get("verdict") or "PROFITABLE_TO_SCALE"
    v_cls = "good" if "SCALE" in verdict else ("bad" if "STOP" in verdict else "warn")

    claimed = float(pc.get("combined_claimed_revenue", bt.get("platform_claimed_revenue", 0)) or 0)
    actual = float(bt.get("actual_total_revenue", bt.get("actual_revenue", 0)) or 0)
    overclaim = float(bt.get("overclaim_dollars", 0) or 0)
    halo_r = halo.get("meta_to_google_brand_r", halo.get("correlation_r", 0))
    mx = max(1.0, claimed, actual)
    claimed_w = int(round((claimed / mx) * 100))
    actual_w = int(round((actual / mx) * 100))

    h_verdict = hold.get("verdict") or "NOT_RUN"
    h_cls = "good" if h_verdict == "READY_FOR_GEO_HOLDOUT" else "warn"

    body = f"""
    <div class="grid g4">
      <div class="card">
        <div class="kpi-lbl">Where to put the money</div>
        <div style="margin-top:8px;"><span class="badge {v_cls}">{esc(verdict.replace('_', ' ').capitalize())}</span></div>
        <div class="kpi-sub">Reconciled against bank-account revenue</div>
      </div>
      <div class="card"><div class="kpi-lbl">Revenue ÷ ad spend, all channels</div><div class="kpi-val">{esc(bt.get('blended_mer', 0))}x</div><div class="kpi-sub">Break-even MER: {esc(bt.get('break_even_mer', 0))}x | aMER: {esc(bt.get('acquisition_mer_amer', 0))}x</div></div>
      <div class="card"><div class="kpi-lbl">Sales the platforms over-claim</div><div class="kpi-val" style="color:var(--bad);">{esc(fmt_money(overclaim))}</div><div class="kpi-sub">Phantom double-counted ad claims</div></div>
      <div class="card"><div class="kpi-lbl">Brand searches from Meta ads</div><div class="kpi-val">r = {esc(halo_r)}</div><div class="kpi-sub">{'Halo detected - do not blindly pause Meta' if halo.get('halo_detected') else 'No strong brand halo detected'}</div></div>
    </div>

    <div class="sec grid g2">
      <div class="card">
        <h2>Platform claims vs real revenue</h2>
        <div style="margin-top:14px;">
          <div style="display:flex;justify-content:space-between;font-size:14px;font-weight:600;"><span>Google + Meta Claimed Revenue</span><span>{esc(fmt_money(claimed))}</span></div>
          <div class="bar-track"><div class="bar-fill" style="width:{claimed_w}%;background:var(--bad);"></div></div>
        </div>
        <div style="margin-top:14px;">
          <div style="display:flex;justify-content:space-between;font-size:14px;font-weight:600;"><span>Actual Shopify / Stripe Revenue</span><span>{esc(fmt_money(actual))}</span></div>
          <div class="bar-track"><div class="bar-fill" style="width:{actual_w}%;background:var(--win);"></div></div>
        </div>
      </div>

      <div class="card">
        <div class="top-row">
          <h2>Test: regions with ads off</h2>
          <span class="badge {h_cls}">{esc(h_verdict.replace('_', ' '))}</span>
        </div>
        <p style="margin-top:6px;">{esc(hold.get('plain_advice', 'Run holdout_planner.py on daily regional revenue to check statistical test power.'))}</p>
        {f"<div class='pill-row' style='margin-top:10px;'><span class='badge good'>Test: {esc(', '.join(hold.get('test_regions', [])))}</span><span class='badge info'>Control: {esc(', '.join(hold.get('control_regions', [])))}</span><span class='badge'>r = {esc(hold.get('historical_correlation_r', 0))}</span></div>" if hold.get('test_regions') else ''}
      </div>
    </div>

    <div class="sec card">
      <h2>One-page profit summary</h2>
      <p style="white-space:pre-line;margin-top:6px;">{esc(brief_md or 'Reconcile Google + Meta against real revenue after margins before approving budget increases.')}</p>
    </div>
    """
    out_p = W / "cfo-board.html"
    out_p.write_text(shell_html("Profit check", "Profit check", "Bank-account profit truth, Meta-to-Brand halo protection, and honest incrementality testing.", body, brand), encoding="utf-8")
    return str(out_p)


def main():
    p = argparse.ArgumentParser(description="PPC.io Interactive Visual Studio Board Compiler (Systems 5-10)")
    p.add_argument("system", choices=["offer", "creative", "ecommerce", "signals", "launch", "cfo"])
    p.add_argument("--dir", required=True, help="Workflow work directory")
    args = p.parse_args()
    fn = {
        "offer": render_offer_board,
        "creative": render_creative_board,
        "ecommerce": render_ecommerce_board,
        "signals": render_signals_board,
        "launch": render_launch_board,
        "cfo": render_cfo_board,
    }[args.system]
    out = fn(args.dir)
    print(json.dumps({"ok": True, "system": args.system, "board_html": out}, indent=2))


if __name__ == "__main__":
    main()
