"""PPC.io Pro design system for every artefact a client sees: reports, dashboards, boards, decks.

Built 4 Dec 2026 from two sources Stewart approved:
- The PPC.io app system (ppc-react-mockup.vercel.app/_dev/postclick-system): light canvas, white cards
  with a hairline edge, Figtree at weight 500, stat cards with a fact chip, one dark hero with one bloom,
  a heading that ends in an accent full stop, a dark close band. No eyebrows, no mono, no serif.
- The Evergreen Ads weekly report (nick-reports-site): a sparkline in every number tile, the budget
  pacing bar with a day marker, wins beside the things to fix, a 12-month trend chart.

Brand-neutral: the client's accent goes into one variable (--a). Every tint is color-mix() of it.
Use: from pro_ui import page, hero, tiles, ... and build the body from the parts below.
"""
import html, re

def esc(s):
    return html.escape("" if s is None else str(s))

DEFAULT_ACCENT = "#7F5AF0"

CSS = r"""@import url("https://fonts.googleapis.com/css2?family=Figtree:wght@500;600;700;800&display=swap");
:root{--a:#7F5AF0;--ink:#1A1625;--mut:#57506B;--card:#fff;
--canvas:color-mix(in srgb,var(--a) 7%,#F7F6FA);--edge:color-mix(in srgb,var(--a) 16%,#E2DFE8);
--soft:color-mix(in srgb,var(--a) 9%,#fff);--a-ink:color-mix(in srgb,var(--a) 78%,#000);
--dark:color-mix(in srgb,var(--a) 10%,#0C0A12);--dark2:color-mix(in srgb,var(--a) 6%,#07060B);
--on-dark:color-mix(in srgb,var(--a) 22%,#C9C4D6);
--win:#0B7A52;--win-bg:#E2F5EC;--warn:#8A5300;--warn-bg:#FBF0DA;--bad:#B42F2F;--bad-bg:#FBE7E7;
--sh:0 1px 2px rgba(20,16,40,.04),0 10px 28px -16px rgba(20,16,40,.16);
--r:16px;--r-sm:10px}
*{box-sizing:border-box}
html,body{margin:0;background:var(--canvas);color:var(--ink);font:500 16px/1.55 Figtree,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;overflow-x:hidden}
.wrap{max-width:1180px;margin:0 auto;padding:28px 32px 80px}
.num,td.n,.fig{font-variant-numeric:tabular-nums}
h1,h2,h3{margin:0;color:inherit}
h2{font-size:28px;line-height:1.1;font-weight:800;letter-spacing:-.02em}
h2 .dot,h1 .dot{color:var(--a)}
h3{font-size:19px;line-height:1.25;font-weight:700;letter-spacing:-.01em}
p{margin:0}
.sec{margin-top:48px}.sec>h2{margin-bottom:18px}
.mut{color:var(--mut)}
/* top bar */
.bar{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:20px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:18px;letter-spacing:-.02em}
.brand img{height:28px;width:auto}
.logo{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;background:var(--a);color:#fff;font-weight:800;font-size:15px}
.period{display:inline-flex;align-items:center;gap:8px;padding:8px 14px;border-radius:999px;background:var(--card);border:1px solid var(--edge);font-size:14px;font-weight:600;color:var(--ink)}
/* dark hero: one bloom, top right */
.hero{position:relative;overflow:hidden;border-radius:24px;padding:44px 44px 40px;color:#fff;
background:radial-gradient(520px 320px at 92% 0%,color-mix(in srgb,color-mix(in srgb,var(--a) 70%,#fff) 30%,transparent),transparent 70%),linear-gradient(180deg,var(--dark),var(--dark2));box-shadow:0 24px 48px -28px rgba(12,10,18,.55)}
.hero.split2{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:40px;align-items:center}
.ring-wrap{display:flex;align-items:center;gap:24px}.ring-wrap svg{width:168px;height:168px;flex:0 0 auto}
.ring-leg{display:flex;flex-direction:column;gap:12px;font-size:15px;color:rgba(255,255,255,.9)}.ring-leg i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:10px}.ring-leg b{font-size:20px;color:#fff;margin-right:6px;font-variant-numeric:tabular-nums}
.hero h1{font-size:54px;line-height:1.02;font-weight:800;letter-spacing:-.035em;max-width:18ch;text-wrap:balance}
.hero h1 .dot{color:color-mix(in srgb,var(--a) 55%,#fff)}
.hero .say{margin-top:16px;max-width:62ch;font-size:19px;line-height:1.5;color:rgba(255,255,255,.88)}
.hero .say b{color:#fff}
.hero-figs{display:flex;flex-wrap:wrap;gap:12px;margin-top:30px}
.hfig{min-width:180px;padding:16px 20px;border-radius:14px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1)}
.hfig .v{font-size:34px;font-weight:800;letter-spacing:-.02em;line-height:1.1;font-variant-numeric:tabular-nums}
.hfig .l{font-size:14px;color:var(--on-dark);margin-top:2px}
.pill{display:inline-block;padding:2px 12px 4px;border-radius:12px;background:var(--a);color:#fff;box-shadow:0 10px 26px -10px color-mix(in srgb,var(--a) 85%,transparent)}
/* cards */
.hero+*{margin-top:24px}
.card{background:var(--card);border:1px solid var(--edge);border-radius:var(--r);padding:22px;box-shadow:var(--sh);min-width:0}
.grid{display:grid;gap:16px}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
/* stat tile: label + disc, figure, one fact chip, sparkline. Nothing else. */
.tiles{display:grid;gap:16px;grid-template-columns:repeat(var(--n,4),minmax(0,1fr))}
.tiles.five{--n:6}.tiles.five .tile{grid-column:span 2}.tiles.five .tile:nth-last-child(-n+2){grid-column:span 3}
.tile{display:flex;flex-direction:column;gap:10px;background:var(--card);border:1px solid var(--edge);border-radius:var(--r);padding:20px 20px 16px;box-shadow:var(--sh);min-width:0}
.tile-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.tile .lab{font-size:15px;font-weight:700;color:var(--ink);line-height:1.3}
.disc{flex:0 0 auto;width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:var(--soft);color:var(--a-ink)}
.disc svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.tile .fig{font-size:36px;line-height:1.05;font-weight:800;letter-spacing:-.025em}
.chip{display:inline-flex;align-items:center;gap:6px;width:fit-content;padding:4px 10px;border-radius:8px;font-size:14px;font-weight:600;background:color-mix(in srgb,var(--a) 7%,#F2F1F5);color:var(--mut);line-height:1.35}
.chip.good{background:var(--win-bg);color:var(--win)}.chip.bad{background:var(--bad-bg);color:var(--bad)}.chip.warn{background:var(--warn-bg);color:var(--warn)}
.tile .spark{margin-top:auto;height:40px;width:100%;display:block}
.tile.lead{border-color:color-mix(in srgb,var(--a) 45%,#fff);background:radial-gradient(200px 120px at 0% 0%,var(--soft),transparent 70%),#fff}
.tile.lead .fig .pill{font-size:32px}
/* pacing: one row, figure, bar with today's marker, projection */
.pace{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:24px}
.pace .fig{font-size:30px;font-weight:800;letter-spacing:-.02em}
.pace .of{font-size:15px;color:var(--mut)}
.track{position:relative;height:14px;border-radius:999px;background:color-mix(in srgb,var(--a) 10%,#EEEDF2)}
.track i{position:absolute;inset:0 auto 0 0;border-radius:999px;background:linear-gradient(90deg,color-mix(in srgb,var(--a) 70%,#fff),var(--a))}
.track b{position:absolute;top:-6px;bottom:-6px;width:2px;background:var(--ink);border-radius:2px}
.track-k{display:flex;justify-content:space-between;margin-top:8px;font-size:14px;color:var(--mut)}
.pace .proj{text-align:right}.pace .proj .v{font-weight:800;font-size:18px}
/* breakdown: gapped bar + ruled rows */
.split{display:flex;gap:3px;height:12px;border-radius:999px;overflow:hidden;margin:4px 0 8px}
.split span{display:block;height:100%}
.rows{display:flex;flex-direction:column}
.rowx{display:grid;grid-template-columns:14px minmax(0,1fr) auto auto;align-items:center;gap:12px;padding:13px 0;border-top:1px solid var(--edge)}
.rowx:first-child{border-top:0}
.rowx .d{width:10px;height:10px;border-radius:50%}
.rowx .m{font-weight:800;font-variant-numeric:tabular-nums}.rowx .s{color:var(--mut);font-size:14px;min-width:56px;text-align:right;font-variant-numeric:tabular-nums}
/* key summary: dark block, two plates */
.keys{border-radius:24px;padding:32px;color:#fff;background:radial-gradient(380px 240px at 95% 0%,color-mix(in srgb,var(--a) 26%,transparent),transparent 70%),linear-gradient(180deg,var(--dark),var(--dark2))}
.keys h2{margin-bottom:20px}
.plates{display:grid;grid-template-columns:1.15fr 1fr;gap:14px}
.plate{border-radius:16px;padding:8px 22px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09)}
.plate h3{font-size:15px;font-weight:700;color:var(--on-dark);padding:12px 0 10px;border-bottom:1px solid rgba(255,255,255,.08)}
.kl{display:grid;grid-template-columns:28px 1fr;gap:12px;padding:14px 0;border-top:1px solid rgba(255,255,255,.07);font-size:16px;line-height:1.5;color:rgba(255,255,255,.92)}
.kl:first-of-type{border-top:0}
.kl .n{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:800;background:color-mix(in srgb,var(--a) 70%,#fff);color:var(--dark)}
.kl .n.ok{background:#5DCAA5;color:#06281C}
.kl b{color:#fff}
/* table: ruled rows, numbers right */
.tbl{width:100%;border-collapse:collapse;font-size:15px}
.tbl.sortable th{cursor:pointer}.tbl th{font-size:14px;font-weight:600;color:var(--mut);text-align:left;padding:0 12px 10px;border-bottom:1px solid var(--edge)}
.tbl td{padding:13px 12px;border-bottom:1px solid var(--edge);vertical-align:top}
.tbl tr:last-child td{border-bottom:0}
.tbl td.n,.tbl th.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.tbl td:first-child{font-weight:700}
.tbl-wrap{overflow-x:auto}
/* numbered list: steps, findings */
.steps{display:flex;flex-direction:column;gap:12px}
.step{display:grid;grid-template-columns:34px 1fr;gap:16px;align-items:start;background:var(--card);border:1px solid var(--edge);border-radius:var(--r);padding:18px 20px;box-shadow:var(--sh)}
.step .n{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:var(--ink);color:#fff;font-weight:800;font-size:14px}
.step b{display:block;font-size:17px;margin-bottom:2px}
.step p{color:var(--mut)}
/* note, chart */
.note{margin-top:14px;padding:12px 16px;border-radius:12px;background:var(--warn-bg);color:var(--warn);font-size:15px}
.chart{width:100%;height:auto;display:block}
.legend{display:flex;gap:18px;font-size:14px;color:var(--mut);margin-bottom:8px}
.legend i{display:inline-block;width:16px;height:3px;border-radius:2px;vertical-align:middle;margin-right:6px;background:var(--a)}
.legend i.prev{background:none;border-top:2px dotted color-mix(in srgb,var(--a) 40%,#bbb);height:0}
/* close band */
.close{margin-top:56px;border-radius:24px;padding:40px 44px;color:#fff;background:radial-gradient(420px 240px at 92% 0%,color-mix(in srgb,var(--a) 30%,transparent),transparent 70%),linear-gradient(180deg,var(--dark),var(--dark2))}
.close h2{font-size:40px;letter-spacing:-.03em}
.close h2 .dot{color:color-mix(in srgb,var(--a) 55%,#fff)}
.close .say{margin-top:10px;color:var(--on-dark);font-size:17px}
.close .steps{margin-top:24px}
.close .step{background:rgba(255,255,255,.05);border-color:rgba(255,255,255,.1);box-shadow:none;color:#fff}
.close .step .n{background:color-mix(in srgb,var(--a) 70%,#fff);color:var(--dark)}
.close .step p{color:rgba(255,255,255,.86)}
.foot{margin-top:28px;font-size:14px;color:var(--mut);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
/* board parts kept by name, restyled (render_boards.py) */
.badge{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:8px;font-size:14px;font-weight:600;background:color-mix(in srgb,var(--a) 7%,#F2F1F5);color:var(--mut);width:fit-content}
.badge.good{background:var(--win-bg);color:var(--win)}.badge.bad{background:var(--bad-bg);color:var(--bad)}.badge.warn{background:var(--warn-bg);color:var(--warn)}.badge.info{background:var(--soft);color:var(--a-ink)}
.subcard{background:color-mix(in srgb,var(--a) 4%,#FAFAFC);border:1px solid var(--edge);border-radius:12px;padding:14px;min-width:0}
.kpi-lbl{font-size:15px;font-weight:700;color:var(--ink)}
.kpi-val{font-size:34px;line-height:1.1;font-weight:800;letter-spacing:-.025em;margin:8px 0 6px;font-variant-numeric:tabular-nums}
.kpi-sub{font-size:14px;color:var(--mut)}
.btn{display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border-radius:10px;border:1px solid var(--edge);background:#fff;color:var(--ink);font:inherit;font-size:14px;font-weight:700;cursor:pointer;text-decoration:none}
.btn:hover{border-color:var(--a)}
.btn.primary{background:var(--a-ink);border-color:var(--a-ink);color:#fff;box-shadow:0 10px 24px -12px var(--a)}
.pill-row{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.fpill{padding:7px 14px;border-radius:999px;font:inherit;font-size:14px;font-weight:600;border:1px solid var(--edge);background:#fff;color:var(--mut);cursor:pointer}
.fpill.active{background:var(--ink);border-color:var(--ink);color:#fff}
.bar-track{height:10px;background:color-mix(in srgb,var(--a) 10%,#EEEDF2);border-radius:999px;overflow:hidden;margin-top:6px}
.bar-fill{height:100%;border-radius:999px}
.list{margin:8px 0 0;padding-left:20px;color:var(--mut)}.list li{margin-bottom:6px}
.top-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
.mono{font-variant-numeric:tabular-nums}
.toast{position:fixed;left:50%;bottom:24px;transform:translate(-50%,16px);background:var(--ink);color:#fff;padding:12px 18px;border-radius:12px;font-weight:600;opacity:0;pointer-events:none;transition:.25s}
.toast.show{opacity:1;transform:translate(-50%,0)}
@media(max-width:980px){.g4,.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tiles.five .tile,.tiles.five .tile:nth-last-child(-n+2){grid-column:auto}.tiles.five .tile:last-child{grid-column:1/-1}.g3{grid-template-columns:1fr 1fr}.plates{grid-template-columns:1fr}}
@media(max-width:980px){.hero.split2{grid-template-columns:1fr;gap:28px}}
@media(max-width:700px){.ring-wrap svg{width:128px;height:128px}.ring-wrap{gap:18px}.wrap{padding:16px 16px 56px}.hero,.close{padding:28px 22px;border-radius:20px}.hero h1{font-size:36px}.hero .say{font-size:17px}.hfig{min-width:0;flex:1 1 calc(50% - 6px)}.hfig .v{font-size:26px}
.g2,.g3,.g4{grid-template-columns:1fr}.tiles{grid-template-columns:1fr 1fr;gap:10px}.tile{padding:16px 14px 14px}.tile .fig{font-size:26px}.tile .lab{font-size:14px}.tile .disc{display:none}.tiles>.tile:last-child:nth-child(odd){grid-column:1/-1}.ring-leg{font-size:14px}.ring-leg b{font-size:17px}.pace{grid-template-columns:1fr;gap:12px}.pace .proj{text-align:left}
.keys{padding:24px 18px;border-radius:20px}.close h2{font-size:30px}h2{font-size:24px}.sec{margin-top:36px}.card{padding:18px}
.tbl.stack thead{display:none}.tbl.stack tr{display:block;padding:12px 0;border-bottom:1px solid var(--edge)}.tbl.stack td{display:flex;justify-content:space-between;gap:12px;border:0;padding:4px 0;text-align:right}.tbl.stack td::before{content:attr(data-l);color:var(--mut);font-weight:600;text-align:left}.tbl.stack td:first-child{display:block;text-align:left;font-size:16px}.tbl.stack td:first-child::before{content:none}}
@media print{html,body{background:#fff}.hero,.keys,.close{-webkit-print-color-adjust:exact;print-color-adjust:exact}.card,.tile,.step{box-shadow:none}}
"""

ICONS = {
    "money": '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10h18"/><circle cx="16" cy="14.5" r="1.2"/>',
    "up": '<path d="M4 17l6-6 4 4 6-7"/><path d="M15 8h5v5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
    "pct": '<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "click": '<path d="M9 9l11 4-5 2-2 5z"/><path d="M5 3v3M3 5h3M14 4l-1.5 1.5M4 14l1.5-1.5"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".5"/>',
    "box": '<path d="M3 7l9-4 9 4-9 4z"/><path d="M3 7v10l9 4 9-4V7"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "check": '<path d="M5 12l4 4 10-10"/>',
}

def icon_for(label):
    l = (label or "").lower()
    for keys, ic in [(("spend", "cost", "budget", "cpa", "cpc", "revenue", "profit", "value", "price", "£", "$"), "money"),
                     (("rate", "ctr", "share", "%", "roas", "mer"), "pct"),
                     (("enquir", "lead", "conversion", "purchase", "sale", "order", "booking"), "up"),
                     (("click",), "click"), (("impression", "view", "reach"), "eye"),
                     (("search", "term", "keyword", "query"), "search"), (("customer", "user", "visitor"), "user"),
                     (("product", "sku", "feed", "item"), "box")]:
        if any(k in l for k in keys):
            return ic
    return "target"

def disc(label):
    return f'<span class="disc"><svg viewBox="0 0 24 24">{ICONS[icon_for(label)]}</svg></span>'

def dot_title(t):
    """A heading ends in the accent full stop, the app's signature. Never add one to a question."""
    t = esc(t).rstrip(".")
    return t if t.endswith("?") else f'{t}<span class="dot">.</span>'

def spark(values, w=240, h=40):
    vals = [float(v) for v in (values or []) if v is not None]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = [(round(i * w / (len(vals) - 1), 1), round(h - 4 - (v - lo) / rng * (h - 10), 1)) for i, v in enumerate(vals)]
    line = " ".join(f"{x},{y}" for x, y in pts)
    area = f"0,{h} " + line + f" {w},{h}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polygon points="{area}" fill="color-mix(in srgb,var(--a) 10%,transparent)"/>'
            f'<polyline points="{line}" fill="none" stroke="var(--a)" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>')

def chip(text, tone="neutral"):
    tone = {"good": "good", "bad": "bad", "warn": "warn", "up": "good", "down": "bad"}.get(tone, "")
    return f'<span class="chip {tone}">{esc(text)}</span>' if text else ""

def tile(label, value, fact="", tone="neutral", sparkline=None, lead=False):
    fig = f'<span class="pill">{esc(value)}</span>' if lead else esc(value)
    return (f'<article class="tile{" lead" if lead else ""}"><div class="tile-top"><span class="lab">{esc(label)}</span>{disc(label)}</div>'
            f'<div class="fig">{fig}</div>{chip(fact, tone)}{spark(sparkline)}</article>')

def tiles(items):
    """items: dicts with label, value, fact, tone, sparkline. 5 tiles sit 3 + 2, never 4 + 1."""
    n = len(items)
    cls = "tiles five" if n == 5 else "tiles"
    style = "" if n == 5 else f' style="--n:{min(max(n, 1), 4) if n != 6 else 3}"'
    return f'<section class="{cls}"{style}>' + "".join(tile(**i) for i in items) + "</section>"

def ring(parts, centre="", centre_label=""):
    """A donut for the one share that tells the month's story. parts: (label, pct, tone) with tone
    accent | warn | bad | dim. Sits on the dark hero."""
    col = {"accent": "color-mix(in srgb,var(--a) 55%,#fff)", "warn": "#E9A23B", "bad": "#E26A6A", "dim": "rgba(255,255,255,.22)"}
    dim = col["dim"]
    r, c = 52, 2 * 3.14159 * 52
    arcs, off = "", 0
    for _, pct, t in parts:
        ln = c * float(pct) / 100
        arcs += f'<circle cx="64" cy="64" r="{r}" fill="none" stroke="{col.get(t, dim)}" stroke-width="16" stroke-dasharray="{max(ln - 2, 0.1):.1f} {c:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 64 64)"/>'
        off += ln
    mid = (f'<text x="64" y="66" text-anchor="middle" font-size="28" font-weight="800" fill="#fff">{esc(centre)}</text>'
           f'<text x="64" y="86" text-anchor="middle" font-size="13" fill="rgba(255,255,255,.75)">{esc(centre_label)}</text>') if centre else ""
    leg = "".join(f'<div><i style="background:{col.get(t, dim)}"></i><b>{float(p):.0f}%</b>{esc(l)}</div>' for l, p, t in parts)
    return f'<div class="ring-wrap"><svg viewBox="0 0 128 128" role="img"><circle cx="64" cy="64" r="{r}" fill="none" stroke="rgba(255,255,255,.06)" stroke-width="16"/>{arcs}{mid}</svg><div class="ring-leg">{leg}</div></div>'

def lead_fig(value, label, fact="", tone="neutral"):
    """The hero's right side when no share ring fits: the one number that matters, big."""
    return (f'<div class="hfig" style="padding:24px 26px"><div class="l">{esc(label)}</div>'
            f'<div class="v" style="font-size:56px;margin:6px 0 10px">{esc(value)}</div>{chip(fact, tone)}</div>')

def hero(title, say="", figs=None, client=None, aside=""):
    """The one dark block at the top. title: the client or job. say: one or two sentences, the verdict.
    figs: up to 3 (value, label) pairs, the numbers that matter most."""
    t = esc(title)
    if client and client in title and title.strip() != client.strip():
        t = t.replace(esc(client), f'<span class="pill">{esc(client)}</span>', 1)
    out = f'<h1>{t}<span class="dot">.</span></h1>'
    if say:
        out += f'<p class="say">{say}</p>'
    if figs and not aside:
        out += '<div class="hero-figs">' + "".join(f'<div class="hfig"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div></div>' for v, l in figs[:3]) + "</div>"
    if aside:
        return f'<header class="hero split2"><div>{out}</div><div>{aside}</div></header>'
    return f'<header class="hero">{out}</header>'

def section(title, body):
    return f'<section class="sec"><h2>{dot_title(title)}</h2>{body}</section>'

def pacing(spent, of, spent_pct, day_pct, projected="", status="", tone="neutral"):
    sp = max(0, min(100, float(spent_pct or 0)))
    dp = max(0, min(100, float(day_pct or 0)))
    return (f'<div class="card"><div class="pace"><div><div class="fig">{esc(spent)}</div><div class="of">of {esc(of)}</div></div>'
            f'<div><div class="track"><i style="width:{sp}%"></i><b style="left:calc({dp}% - 1px)"></b></div>'
            f'<div class="track-k"><span>{sp:.0f}% spent</span><span>{dp:.0f}% of the month gone</span></div></div>'
            f'<div class="proj"><div class="v">{esc(projected)}</div>{chip(status, tone)}</div></div></div>')

def breakdown(rows, palette=None):
    """rows: (label, money, share_pct). A gapped bar, then ruled rows."""
    shades = palette or ["var(--a)", "color-mix(in srgb,var(--a) 55%,#fff)", "color-mix(in srgb,var(--a) 30%,#fff)", "color-mix(in srgb,var(--a) 15%,#ddd)"]
    bar = "".join(f'<span style="flex:{max(float(s or 0), 0.5)};background:{shades[i % len(shades)]}"></span>' for i, (_, _, s) in enumerate(rows))
    rws = "".join(f'<div class="rowx"><span class="d" style="background:{shades[i % len(shades)]}"></span><span>{esc(l)}</span><span class="m">{esc(m)}</span><span class="s">{float(s or 0):.0f}%</span></div>' for i, (l, m, s) in enumerate(rows))
    return f'<div class="card"><div class="split">{bar}</div><div class="rows">{rws}</div></div>'

def keys(title, left_title, left, right_title, right):
    """The dark key summary: things to fix (numbered) beside the wins (ticked)."""
    def lines(items, ok):
        return "".join(f'<div class="kl"><span class="n{" ok" if ok else ""}">{"✓" if ok else i + 1}</span><span>{bold_lead(x)}</span></div>' for i, x in enumerate(items))
    return (f'<section class="sec keys"><h2>{dot_title(title)}</h2><div class="plates">'
            f'<div class="plate"><h3>{esc(left_title)}</h3>{lines(left, False)}</div>'
            f'<div class="plate"><h3>{esc(right_title)}</h3>{lines(right, True)}</div></div></section>')

def bold_lead(s):
    """Bold the first clause of a sentence, the way the app writes a finding line."""
    s = esc(s)
    m = re.match(r"^(.{8,70}?[.:])\s+(.*)$", s)
    return f"<b>{m.group(1)}</b> {m.group(2)}" if m else s

def table(headers, rows, numeric=None, cls=""):
    numeric = set(numeric or [])
    th = "".join(f'<th class="{"n" if i in numeric else ""}">{esc(h)}</th>' for i, h in enumerate(headers))
    trs = "".join("<tr>" + "".join(f'<td class="{"n" if i in numeric else ""}" data-l="{esc(headers[i])}">{esc(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="card"><div class="tbl-wrap"><table class="tbl stack {cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div></div>'

def steps(items):
    out = '<div class="steps">'
    for i, it in enumerate(items):
        if isinstance(it, (list, tuple)):
            t, d = it
        else:
            m = re.match(r"^([^:.]{6,60})[:.]\s+(.*)$", str(it))
            t, d = (m.group(1), m.group(2)) if m else (it, "")
            d = d[:1].upper() + d[1:]
        out += f'<div class="step"><span class="n">{i + 1}</span><div><b>{esc(t)}</b>{f"<p>{esc(d)}</p>" if d else ""}</div></div>'
    return out + "</div>"

def close(title, say="", items=None):
    return (f'<section class="close"><h2>{dot_title(title)}</h2>{f"<p class=say>{esc(say)}</p>" if say else ""}'
            f'{steps(items) if items else ""}</section>')

def line_chart(labels, series, prev=None, w=1080, h=280, fmt=None):
    """One axis. series: list of numbers (accent line). prev: optional dotted comparison."""
    vals = [float(v) for v in series] + [float(v) for v in (prev or [])]
    if not vals or len(series) < 2:
        return ""
    hi = max(vals) * 1.1 or 1
    L, R, T, B = 56, 12, 12, 30
    pw, ph = w - L - R, h - T - B
    X = lambda i: L + i * pw / (len(series) - 1)
    Y = lambda v: T + ph - float(v) / hi * ph
    grid = "".join(f'<line x1="{L}" x2="{w - R}" y1="{Y(hi * k / 4):.1f}" y2="{Y(hi * k / 4):.1f}" stroke="var(--edge)" stroke-dasharray="3 4"/>'
                   f'<text x="{L - 10}" y="{Y(hi * k / 4) + 4:.1f}" text-anchor="end" font-size="13" fill="var(--mut)">{esc(fmt(hi * k / 4) if fmt else round(hi * k / 4))}</text>' for k in range(5))
    xs = "".join(f'<text x="{X(i):.1f}" y="{h - 8}" text-anchor="middle" font-size="13" fill="var(--mut)">{esc(l)}</text>' for i, l in enumerate(labels) if len(labels) <= 13 or i % 2 == 0)
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(series))
    area = f"{L},{T + ph} {pts} {X(len(series) - 1):.1f},{T + ph}"
    pv = (f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(prev))}" fill="none" stroke="color-mix(in srgb,var(--a) 35%,#bbb)" stroke-width="1.5" stroke-dasharray="2 4"/>' if prev else "")
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img">{grid}{xs}'
            f'<polygon points="{area}" fill="color-mix(in srgb,var(--a) 8%,transparent)"/>{pv}'
            f'<polyline points="{pts}" fill="none" stroke="var(--a)" stroke-width="2.25" stroke-linejoin="round"/></svg>')

def accent_ok(hexv):
    """A brand accent too pale to carry white text or a line on white gets the default instead."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (hexv or "").strip())
    if not m:
        return DEFAULT_ACCENT
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    L = 0.2126 * lum(r) + 0.7152 * lum(g) + 0.0722 * lum(b)
    return "#" + m.group(1) if L < 0.55 else DEFAULT_ACCENT

def page(title, body, accent=None, brand_name="", logo_url="", period="", footer="", extra_js="", extra_css=""):
    a = accent_ok(accent)
    mark = (f'<img src="{esc(logo_url)}" alt="{esc(brand_name)}">' if logo_url
            else f'<span class="logo">{esc((brand_name or "P")[:1].upper())}</span>')
    top = (f'<div class="bar"><div class="brand">{mark}<span>{esc(brand_name)}</span></div>'
           f'{f"<span class=period>{esc(period)}</span>" if period else ""}</div>')
    foot = f'<footer class="foot"><span>{esc(footer)}</span></footer>' if footer else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Figtree:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}:root{{--a:{a}}}{extra_css}</style></head>
<body><div class="wrap">{top}{body}{foot}</div><div id="toast" class="toast">Copied</div>{extra_js}</body></html>"""


def demo():
    """Every part on one page, with made-up numbers. The reference a builder looks at before writing."""
    b = hero("Acme Plumbing in November", "Google Ads brought in 41 enquiries for £1,920. <b>Budget ran out on 18 of 30 days.</b>",
             client="Acme Plumbing", aside=ring([("shown to searchers", 52, "accent"), ("missed: budget ran out", 40, "warn"), ("lost to competitors", 8, "dim")], "52%", "shown"))
    b += section("The month", tiles([
        dict(label="Enquiries", value="41", fact="+9 on October", tone="good", sparkline=[22, 28, 25, 31, 32, 41]),
        dict(label="Cost per enquiry", value="£46.83", fact="−£6.10 on October", tone="good", sparkline=[61, 58, 55, 52, 53, 47], lead=True),
        dict(label="Ad spend", value="£1,920", fact="£64 a day", sparkline=[1500, 1600, 1550, 1700, 1690, 1920]),
        dict(label="Searches we showed for", value="52%", fact="40% missed on budget", tone="warn")]))
    b += section("Enquiries by month", '<div class="card"><div class="legend"><span><i></i>This year</span><span><i class="prev"></i>Last year</span></div>'
                 + line_chart(["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"], [22, 28, 25, 31, 32, 41], prev=[18, 20, 24, 22, 27, 30]) + "</div>")
    b += section("Budget", pacing("£1,920", "£1,950", 98, 100, "£1,920", "Budget-limited", "warn"))
    b += keys("What happened", "To fix", ["Budget is the limit. 40% of searches got no ad after 3 pm.", "Boiler repair costs £88 an enquiry. Twice the rest."],
              "Working", ["Emergency plumber: 22 enquiries at £31 each.", "The new landing page converts 14% of clicks."])
    b += section("Where the money went", breakdown([("Emergency plumber", "£940", 49), ("Boiler repair", "£610", 32), ("Drain unblocking", "£370", 19)]))
    b += section("By campaign", table(["Campaign", "Spend", "Enquiries", "Cost per enquiry"], [["Emergency plumber", "£940", "22", "£42.73"], ["Boiler repair", "£610", "7", "£87.14"]], numeric=[1, 2, 3]))
    b += close("Next month", items=["Raise the budget: £64 to £90 a day for 4 weeks. We need your go-ahead.", "Cut boiler repair bids: 20% lower until cost per enquiry is under £60."])
    return page("Pro design system", b, brand_name="Your agency", period="1 to 30 Nov 2026", footer="Made with the PPC.io Pro design system")


if __name__ == "__main__":
    import sys
    if "--css" in sys.argv:
        print(CSS)
    elif "--alias" in sys.argv:
        # core/pro-ui-alias.css is read by the .cjs pages (book, studio). Rebuild it after any CSS change.
        open(__file__.replace("pro_ui.py", "pro-ui-alias.css"), "w").write(alias_css())
        print("Wrote pro-ui-alias.css")
    else:
        out = sys.argv[sys.argv.index("--demo") + 1] if "--demo" in sys.argv else "pro-ui-demo.html"
        open(out, "w").write(demo())
        print("Wrote", out)


def alias_css(accent=None):
    """For an older generator that keeps its own layout: maps its colour and font names onto the system.
    Put it LAST in that page's <style>, so the system colours, Figtree and the no-uppercase rule win."""
    root = re.search(r":root\{[^}]*\}", CSS).group(0)
    # An @import only works at the top of a stylesheet, so close the style tag, load Figtree, reopen it.
    font = '</style><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@500;600;700;800&display=swap"><style>'
    return (font + root + f":root{{--a:{accent_ok(accent)}}}" + """
:root{--bg:var(--canvas);--surface:#fff;--surface2:var(--soft);--panel:#fff;--text:var(--ink);--muted:var(--mut);--line:var(--edge);--border:var(--edge);
--accent:var(--a);--good:var(--win);--good-bg:var(--win-bg);--good_bg:var(--win-bg);--hf:Figtree,ui-sans-serif,system-ui,sans-serif;--bf:var(--hf);--head-font:var(--hf);--body-font:var(--hf);--df:var(--hf)}
html,body{background:var(--canvas)!important;color:var(--ink)!important;font-family:Figtree,ui-sans-serif,system-ui,sans-serif!important;font-weight:500}
h1,h2,h3,h4{font-family:Figtree,ui-sans-serif,system-ui,sans-serif!important;font-weight:800;letter-spacing:-.02em;font-style:normal!important}
*{text-transform:none!important}em,i{font-style:normal}code,pre,kbd{font-family:inherit!important}
""")
