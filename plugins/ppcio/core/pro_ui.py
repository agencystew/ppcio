"""PPC.io Pro design system for every artefact a client sees: reports, dashboards, boards, decks.

Restyled 6 Dec 2026 to an editorial report on warm paper: Newsreader headings and figures,
IBM Plex Sans text, hairline-ruled sections instead of cards, no dark hero, no glow, no pills,
no icon discs. One flat ink close band. The accent is used sparingly (chart lines, step numbers,
a soft highlighter under the verdict). Parts and class names are unchanged from the 4 Dec system.

Brand-led: the owner's fonts, accent, ink, corners and logo come from brand_tokens(), which checks each one.
Use: from pro_ui import page, hero, tiles, ... and build the body from the parts below.
"""
import html, re

def esc(s):
    return html.escape("" if s is None else str(s))

DEFAULT_ACCENT = "#23466E"

CSS = r"""@import url("https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&family=IBM+Plex+Sans:wght@400;500;600&display=swap");
:root{--a:#23466E;--ink:#1B1915;--mut:#6A6257;--card:transparent;
--canvas:#F6F3EE;--edge:#DDD5C8;--rule:#1B1915;
--soft:color-mix(in srgb,var(--a) 7%,#F6F3EE);--a-ink:color-mix(in srgb,var(--a) 85%,#000);
--dark:#1B1915;--dark2:#1B1915;--on-dark:#BDB5A8;
--win:#2E6B4A;--win-bg:transparent;--warn:#8A5A12;--warn-bg:transparent;--bad:#A3352A;--bad-bg:transparent;
--mark:color-mix(in srgb,var(--a) 16%,transparent);
--sh:none;--r:4px;--r-sm:3px;
--f-head:"Newsreader",Georgia,serif;--f-body:"IBM Plex Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
*{box-sizing:border-box}
html,body{margin:0;background:var(--canvas);color:var(--ink);font:400 16px/1.6 var(--f-body);-webkit-font-smoothing:antialiased;overflow-x:hidden}
.wrap{max-width:1120px;margin:0 auto;padding:36px 48px 96px}
.num,td.n,.fig{font-variant-numeric:tabular-nums lining-nums}
h1,h2,h3{margin:0;color:inherit;font-family:var(--f-head);font-weight:500}
h2{font-size:32px;line-height:1.1;letter-spacing:-.015em}
h2 .dot,h1 .dot{display:none}
h3{font-size:20px;line-height:1.25;letter-spacing:-.005em}
p{margin:0}
b,strong{font-weight:600}
.sec{margin-top:72px;padding-top:18px;border-top:1px solid var(--rule)}.sec>h2{margin-bottom:24px}
.mut{color:var(--mut)}
/* top bar: a masthead, not a pill row */
.bar{display:flex;align-items:baseline;justify-content:space-between;gap:16px;padding-bottom:14px;border-bottom:1px solid var(--rule);margin-bottom:56px}
.brand{display:flex;align-items:center;gap:10px;font-family:var(--f-head);font-weight:500;font-size:20px;letter-spacing:-.01em}
.brand img{height:26px;width:auto}
.logo{display:none}
.period{font-size:13px;font-weight:500;color:var(--mut);letter-spacing:.02em;font-variant-numeric:tabular-nums}
/* hero: an editorial opening on paper. No dark block, no glow. */
.hero{position:relative;padding:0 0 8px;color:var(--ink)}
.hero.split2{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:64px;align-items:end}
.ring-wrap{display:flex;align-items:center;gap:24px}.ring-wrap svg{width:160px;height:160px;flex:0 0 auto}
.ring-leg{display:flex;flex-direction:column;gap:10px;font-size:14px;color:var(--mut)}.ring-leg i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:10px}.ring-leg b{font-family:var(--f-head);font-weight:500;font-size:22px;color:var(--ink);margin-right:6px;font-variant-numeric:tabular-nums}
.hero h1{font-size:76px;line-height:.98;font-weight:400;letter-spacing:-.03em;max-width:14ch;text-wrap:balance}
.hero .say{margin-top:28px;max-width:58ch;font-size:19px;line-height:1.6;color:#3A352D}
.hero .say b{color:var(--ink);font-weight:600;text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--a) 55%,transparent);text-decoration-thickness:1.5px;text-underline-offset:5px}
.hero-figs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin-top:40px;border-top:1px solid var(--edge)}
.hfig{min-width:0;padding:18px 24px 0 0;border:0;background:none}
.hfig+.hfig{padding-left:24px;border-left:1px solid var(--edge)}
.hfig .v{font-family:var(--f-head);font-size:48px;font-weight:400;letter-spacing:-.02em;line-height:1;font-variant-numeric:tabular-nums lining-nums}
.hfig .l{font-size:13px;color:var(--mut);margin-top:10px;letter-spacing:.01em}
.hero .hfig[style]{padding:0!important;border:0}
.hero .hfig[style] .l{margin:0 0 6px}
.pill{display:inline;padding:0;border-radius:0;background:none;color:inherit;box-shadow:none}
/* cards are gone: a section is ruled, not boxed */
.hero+*{margin-top:56px}
.card{background:none;border:0;border-radius:0;padding:0;box-shadow:none;min-width:0}
.grid{display:grid;gap:32px}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
/* stat tile: label, figure in the serif, one plain-text fact, a hairline spark */
.tiles{display:grid;gap:0;grid-template-columns:repeat(var(--n,4),minmax(0,1fr));border-top:1px solid var(--edge);margin-left:-24px;clip-path:inset(0 0 0 24px)}
.tiles.five{--n:6}.tiles.five .tile{grid-column:span 2}.tiles.five .tile:nth-last-child(-n+2){grid-column:span 3}
.tile{display:flex;flex-direction:column;gap:8px;background:none;border:0;border-bottom:1px solid var(--edge);border-radius:0;padding:20px 24px 20px 0;box-shadow:none;min-width:0}
.tiles .tile{border-left:1px solid var(--edge);padding-left:24px}
.tile-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.tile .lab{font-size:15px;font-weight:500;color:var(--ink);line-height:1.35;letter-spacing:0}
.disc{display:none}
.tile .fig{font-family:var(--f-head);font-size:46px;line-height:1;font-weight:400;letter-spacing:-.02em;margin-top:4px}
.chip{display:inline-flex;align-items:baseline;gap:6px;width:fit-content;padding:0;border-radius:0;font-size:13.5px;font-weight:500;background:none;color:var(--mut);line-height:1.4}
.chip.good{color:var(--win)}.chip.bad{color:var(--bad)}.chip.warn{color:var(--warn)}
.chip.good::before,.chip.bad::before,.chip.warn::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;flex:none;transform:translateY(-1px)}
.tile .spark{margin-top:auto;padding-top:6px;height:34px;width:100%;display:block}
.tile .spark polygon{display:none}
.tile.lead{background:none;border-color:var(--edge)}
.tile.lead .fig{color:var(--a-ink)}
.tile.lead .fig .pill{font-size:inherit}
/* pacing */
.pace{display:grid;grid-template-columns:auto 1fr auto;align-items:end;gap:40px;padding:20px 0 4px;border-top:1px solid var(--edge)}
.pace .fig{font-family:var(--f-head);font-size:46px;font-weight:400;letter-spacing:-.02em;line-height:1}
.pace .of{font-size:13px;color:var(--mut);margin-top:8px}
.track{position:relative;height:6px;border-radius:0;background:var(--edge)}
.track i{position:absolute;inset:0 auto 0 0;border-radius:0;background:var(--a)}
.track b{position:absolute;top:-8px;bottom:-8px;width:1.5px;background:var(--ink);border-radius:0}
.track-k{display:flex;justify-content:space-between;margin-top:12px;font-size:13px;color:var(--mut)}
.pace .proj{text-align:right}.pace .proj .v{font-family:var(--f-head);font-weight:500;font-size:24px}
/* breakdown */
.split{display:flex;gap:2px;height:8px;border-radius:0;overflow:hidden;margin:4px 0 12px}
.split span{display:block;height:100%}
.rows{display:flex;flex-direction:column}
.rowx{display:grid;grid-template-columns:14px minmax(0,1fr) auto auto;align-items:baseline;gap:14px;padding:14px 0;border-top:1px solid var(--edge)}
.rowx .d{width:8px;height:8px;border-radius:50%}
.rowx .m{font-family:var(--f-head);font-size:20px;font-weight:500;font-variant-numeric:tabular-nums lining-nums}.rowx .s{color:var(--mut);font-size:13px;min-width:48px;text-align:right;font-variant-numeric:tabular-nums}
/* key summary: two ruled columns on paper */
.keys{border-radius:0;padding:18px 0 0;color:var(--ink);background:none;border-top:1px solid var(--rule)}
.keys h2{margin-bottom:28px}
.plates{display:grid;grid-template-columns:1fr 1fr;gap:56px}
.plate{border-radius:0;padding:0;background:none;border:0}
.plate h3{font-family:var(--f-head);font-size:20px;font-weight:500;color:var(--ink);padding:0 0 12px;border-bottom:1px solid var(--edge);letter-spacing:0}
.kl{display:grid;grid-template-columns:32px 1fr;gap:12px;padding:16px 0;border-top:1px solid var(--edge);font-size:16px;line-height:1.55;color:#3A352D}
.plate h3+.kl{border-top:0}
.kl .n{font-family:var(--f-head);font-size:22px;line-height:1.1;font-weight:500;color:var(--a-ink);background:none;width:auto;height:auto;display:block;border-radius:0}
.kl .n.ok{color:var(--win);background:none}
.kl b{color:var(--ink)}
/* table */
.tbl{width:100%;border-collapse:collapse;font-size:15px}
.tbl.sortable th{cursor:pointer}.tbl th{font-size:13px;font-weight:600;color:var(--mut);text-align:left;padding:0 12px 10px 0;border-bottom:1px solid var(--rule);letter-spacing:.02em}
.tbl td{padding:13px 12px 13px 0;border-bottom:1px solid var(--edge);vertical-align:top}
.tbl tr:last-child td{border-bottom:1px solid var(--edge)}
.tbl td.n,.tbl th.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;padding-right:0;padding-left:16px}
.tbl td:first-child{font-weight:500}
.tbl-wrap{overflow-x:auto}
/* numbered list */
.steps{display:flex;flex-direction:column;gap:0}
.step{display:grid;grid-template-columns:44px 1fr;gap:16px;align-items:start;background:none;border:0;border-top:1px solid var(--edge);border-radius:0;padding:18px 0;box-shadow:none}
.step .n{font-family:var(--f-head);font-size:28px;line-height:1;font-weight:400;color:var(--a-ink);background:none;width:auto;height:auto;display:block;border-radius:0}
.step b{display:block;font-size:17px;font-weight:600;margin-bottom:4px}
.step p{color:var(--mut)}
/* note, chart */
.note{margin-top:18px;padding:2px 0 2px 16px;border-radius:0;background:none;border-left:2px solid var(--warn);color:#5A4520;font-size:15px}
.chart{width:100%;height:auto;display:block}
.lc{display:grid;grid-template-columns:auto 1fr;gap:10px;padding-top:10px;font-size:13px;color:var(--mut);font-variant-numeric:tabular-nums}
.lc-y{position:relative;width:max-content;min-width:24px;height:240px}.lc-y span{position:absolute;right:0;transform:translateY(-50%);white-space:nowrap}
.lc-plot{position:relative;height:240px;margin-bottom:26px}.lc-plot svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.lc-plot svg polygon{display:none}
.lc-x span{position:absolute;bottom:-24px;transform:translateX(-50%);white-space:nowrap}.lc-x span:first-child{transform:none}.lc-x span:last-child{transform:translateX(-100%)}
.legend{display:flex;gap:18px;font-size:13px;color:var(--mut);margin-bottom:8px}
.legend i{display:inline-block;width:16px;height:2px;border-radius:0;vertical-align:middle;margin-right:6px;background:var(--a)}
.legend i.prev{background:none;border-top:1.5px dashed var(--mut);height:0}
/* close: the one ink block, flat */
.close{margin-top:80px;border-radius:0;padding:48px 48px 40px;color:#F6F3EE;background:var(--dark)}
.close h2{font-size:44px;font-weight:400;letter-spacing:-.025em}
.close .say{margin-top:12px;color:var(--on-dark);font-size:17px}
.close .steps{margin-top:28px}
.close .step{background:none;border-top-color:rgba(246,243,238,.16);color:#F6F3EE}
.close .step .n{color:color-mix(in srgb,var(--a) 35%,#F6F3EE);background:none}
.close .step p{color:#CFC8BC}
.foot{margin-top:32px;padding-top:14px;border-top:1px solid var(--edge);font-size:13px;color:var(--mut);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
/* board parts kept by name, restyled (render_boards.py) */
.badge{display:inline-flex;align-items:baseline;gap:6px;padding:0;border-radius:0;font-size:13px;font-weight:500;background:none;color:var(--mut);width:fit-content}
.badge.good{color:var(--win)}.badge.bad{color:var(--bad)}.badge.warn{color:var(--warn)}.badge.info{color:var(--a-ink)}
.badge.good::before,.badge.bad::before,.badge.warn::before,.badge.info::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;flex:none;transform:translateY(-1px)}
.subcard{background:none;border:0;border-top:1px solid var(--edge);border-radius:0;padding:14px 0;min-width:0}
.kpi-lbl{font-size:13px;font-weight:500;color:var(--mut)}
.kpi-val{font-family:var(--f-head);font-size:40px;line-height:1.05;font-weight:400;letter-spacing:-.02em;margin:6px 0 6px;font-variant-numeric:tabular-nums lining-nums}
.kpi-sub{font-size:13px;color:var(--mut)}
.btn{display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border-radius:var(--r);border:1px solid var(--ink);background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:500;cursor:pointer;text-decoration:none}
.btn:hover{background:var(--ink);color:var(--canvas)}
.btn.primary{background:var(--ink);border-color:var(--ink);color:var(--canvas);box-shadow:none}
.pill-row{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.fpill{padding:6px 12px;border-radius:var(--r);font:inherit;font-size:13px;font-weight:500;border:1px solid var(--edge);background:transparent;color:var(--mut);cursor:pointer}
.fpill.active{background:var(--ink);border-color:var(--ink);color:var(--canvas)}
.bar-track{height:6px;background:var(--edge);border-radius:0;overflow:hidden;margin-top:6px}
.bar-fill{height:100%;border-radius:0}
.list{margin:8px 0 0;padding-left:20px;color:var(--mut)}.list li{margin-bottom:6px}
.top-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
.mono{font-variant-numeric:tabular-nums}
.toast{position:fixed;left:50%;bottom:24px;transform:translate(-50%,16px);background:var(--ink);color:var(--canvas);padding:12px 18px;border-radius:var(--r);font-weight:500;opacity:0;pointer-events:none;transition:.25s}
.toast.show{opacity:1;transform:translate(-50%,0)}
@media(max-width:980px){.g4,.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tiles.five .tile,.tiles.five .tile:nth-last-child(-n+2){grid-column:auto}.tiles.five .tile:last-child{grid-column:1/-1}.g3{grid-template-columns:1fr 1fr}.plates{grid-template-columns:1fr;gap:32px}}
@media(max-width:980px){.hero.split2{grid-template-columns:1fr;gap:32px}}
@media(max-width:700px){.brand-name.with-logo{display:none}.ring-wrap svg{width:120px;height:120px}.ring-wrap{gap:18px}.wrap{padding:20px 20px 64px}.bar{margin-bottom:36px}
.hero{padding-bottom:0}.hero+*{margin-top:40px}.tbl.stack tr:last-child td{border:0}.hero h1{font-size:46px}.hero .say{font-size:17px;margin-top:20px}.hero-figs{grid-template-columns:1fr 1fr;margin-top:28px}.hfig{padding:14px 12px 14px 0}.hfig+.hfig{padding-left:12px}.hfig:nth-child(3){grid-column:1/-1;border-left:0;padding-left:0;border-top:1px solid var(--edge)}.hfig .v{font-size:36px}
.close{padding:32px 22px 24px}.close h2{font-size:32px}
.g2,.g3,.g4{grid-template-columns:1fr}.tiles{grid-template-columns:1fr 1fr}.tiles .tile{padding:16px 12px 16px 24px}.tile .fig{font-size:34px}.tile .lab{font-size:14px}.tiles>.tile:last-child:nth-child(odd){grid-column:1/-1}.ring-leg{font-size:13px}.ring-leg b{font-size:18px}.pace{grid-template-columns:1fr;gap:14px}.pace .proj{text-align:left}
.lc-y,.lc-plot{height:180px}h2{font-size:26px}.sec{margin-top:52px}
.tbl.stack thead{display:none}.tbl.stack tr{display:block;padding:12px 0;border-bottom:1px solid var(--edge)}.tbl.stack td{display:flex;justify-content:space-between;gap:12px;border:0;padding:4px 0;text-align:right}.tbl.stack td::before{content:attr(data-l);color:var(--mut);font-weight:500;text-align:left;flex:0 0 40%;font-size:13px}.tbl.stack td,.tbl.stack td.n{white-space:normal;overflow-wrap:anywhere;min-width:0}.tbl.stack td:first-child{display:block;text-align:left;font-family:var(--f-head);font-size:19px}.tbl.stack td:first-child::before{content:none}}
@media print{html,body{background:#fff}.close{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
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
                     (("product", "sku", "feed", "item", "file", "export"), "box"),
                     (("leak", "waste"), "money"), (("tracking", "check"), "check")]:
        if any(k in l for k in keys):
            return ic
    return ""

def disc(label):
    """A label with no fitting icon gets none. The same placeholder on every tile read as filler."""
    ic = icon_for(label)
    return f'<span class="disc"><svg viewBox="0 0 24 24">{ICONS[ic]}</svg></span>' if ic else ""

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
    col = {"accent": "var(--a)", "warn": "#C08A2E", "bad": "#A3352A", "dim": "#DDD5C8"}
    dim = col["dim"]
    r, c = 52, 2 * 3.14159 * 52
    arcs, off = "", 0
    for _, pct, t in parts:
        ln = c * float(pct) / 100
        arcs += f'<circle cx="64" cy="64" r="{r}" fill="none" stroke="{col.get(t, dim)}" stroke-width="16" stroke-dasharray="{max(ln - 2, 0.1):.1f} {c:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 64 64)"/>'
        off += ln
    mid = (f'<text x="64" y="66" text-anchor="middle" font-size="30" font-weight="400" font-family="Newsreader,Georgia,serif" fill="#1B1915">{esc(centre)}</text>'
           f'<text x="64" y="86" text-anchor="middle" font-size="12" fill="#6A6257">{esc(centre_label)}</text>') if centre else ""
    leg = "".join(f'<div><i style="background:{col.get(t, dim)}"></i><b>{float(p):.0f}%</b>{esc(l)}</div>' for l, p, t in parts)
    return f'<div class="ring-wrap"><svg viewBox="0 0 128 128" role="img"><circle cx="64" cy="64" r="{r}" fill="none" stroke="#E8E2D7" stroke-width="16"/>{arcs}{mid}</svg><div class="ring-leg">{leg}</div></div>'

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
    raw_sp = max(0, float(spent_pct or 0))  # the label says the real share: 114% when over budget
    sp = min(100, raw_sp)                      # only the bar stops at 100
    dp = max(0, min(100, float(day_pct or 0)))
    return (f'<div class="card"><div class="pace"><div><div class="fig">{esc(spent)}</div><div class="of">of {esc(of)}</div></div>'
            f'<div><div class="track"><i style="width:{sp}%"></i><b style="left:calc({dp}% - 1px)"></b></div>'
            f'<div class="track-k"><span>{raw_sp:.0f}% spent</span><span>{dp:.0f}% of the month gone</span></div></div>'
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

def nice_ticks(top, most=5):
    """Round axis steps (1, 2, 2.5 or 5 times a power of ten) that end just above the data,
    so the axis reads 0, 10, 20, 30, 40, 50 and not 0, 11, 23, 34, 45."""
    import math
    top = max(float(top), 1e-9)
    raw = top / most
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    return [round(step * k, 10) for k in range(math.ceil(top / step - 1e-9) + 1)]

def line_chart(labels, series, prev=None, w=1080, h=280, fmt=None, keep=()):
    """One axis. series: list of numbers (accent line). prev: optional dotted comparison.
    The lines are SVG that stretches to the card; the axis labels are HTML, so they stay 13 px
    on a phone. (A scaled SVG drew them 5 px tall at 390 px wide.) Past 7 labels every other one is shown;
    a label named in keep (the day a change went live, say) always shows (AX run 12: the key date vanished)."""
    vals = [float(v) for v in series] + [float(v) for v in (prev or [])]
    if not vals or len(series) < 2:
        return ""
    ticks = nice_ticks(max(vals) * 1.05)
    hi = ticks[-1] or 1
    X = lambda i: i * 100 / (len(series) - 1)
    Y = lambda v: 100 - float(v) / hi * 100
    fmt_t = lambda v: fmt(v) if fmt else (f"{v:,.0f}" if float(v).is_integer() or v >= 10 else f"{v:,.1f}")
    grid = "".join(f'<line x1="0" x2="100" y1="{Y(t):.2f}" y2="{Y(t):.2f}" stroke="var(--edge)" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"/>' for t in ticks)
    ylab = "".join(f'<span style="top:{Y(t):.2f}%">{esc(fmt_t(t))}</span>' for t in ticks)
    # At most about 5 date labels, so two never touch on a phone (buyer run, 7 Dec: "16 Nov" ran into "23 Nov").
    n = len(labels)
    step = max(1, -(-n // 5))
    show = [i for i in range(n) if i % step == 0]
    if show and show[-1] != n - 1:
        if (n - 1 - show[-1]) * 2 <= step and len(show) > 1:
            show[-1] = n - 1  # too close to the last shown label: the last date wins
        else:
            show.append(n - 1)
    for i, l in enumerate(labels):
        if l in keep and i not in show:  # a kept date replaces its nearest neighbour rather than crowding it
            show = [j for j in show if abs(j - i) * 2 > step or j in (0, n - 1)] + [i]
    show = sorted(set(show))
    xlab = "".join(f'<span style="left:{X(i):.2f}%">{esc(labels[i])}</span>' for i in show)
    pts = " ".join(f"{X(i):.2f},{Y(v):.2f}" for i, v in enumerate(series))
    area = f"0,100 {pts} 100,100"
    pv = (f'<polyline points="{" ".join(f"{X(i):.2f},{Y(v):.2f}" for i, v in enumerate(prev))}" fill="none" stroke="color-mix(in srgb,var(--a) 35%,#bbb)" stroke-width="1.5" stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>' if prev else "")
    return (f'<div class="lc" role="img"><div class="lc-y">{ylab}</div><div class="lc-plot">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{grid}'
            f'<polygon points="{area}" fill="color-mix(in srgb,var(--a) 8%,transparent)"/>{pv}'
            f'<polyline points="{pts}" fill="none" stroke="var(--a)" stroke-width="2.25" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'
            f'<div class="lc-x">{xlab}</div></div></div>')

def accent_ok(hexv):
    """A brand accent too pale to carry white text or a line on white gets the default instead."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (hexv or "").strip())
    if not m:
        return DEFAULT_ACCENT
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    L = 0.2126 * lum(r) + 0.7152 * lum(g) + 0.0722 * lum(b)
    return "#" + m.group(1) if L < 0.55 else DEFAULT_ACCENT

# ---------------------------------------------------------------------------
# Brand. Every page can wear the full brand of whoever owns it: an agency, the
# agency's client, or an in-house team. The brand sets the fonts, the accent,
# the ink, the corner radius and the logo. The layout stays the Pro layout, and
# each brand value must pass a check. A value that fails falls back to the Pro
# default, and brand_tokens() says which one and why.
# ---------------------------------------------------------------------------
PRO_FONT = "IBM Plex Sans"   # default body and table font
PRO_DISPLAY = "Newsreader"  # default headings and big figures
FONT_HOSTS = re.compile(r"^https://(fonts\.googleapis\.com|use\.typekit\.net|fonts\.bunny\.net|api\.fontshare\.com|cdn\.fontshare\.com)/", re.I)
GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
                 "-apple-system", "blinkmacsystemfont", "segoe ui", "helvetica", "helvetica neue", "arial", "roboto",
                 "inherit", "initial", "times", "times new roman", "georgia"}
# Fonts that are fine in a logo or a headline but tire the eye in a table or a paragraph.
DISPLAY_ONLY = re.compile(r"script|hand|brush|marker|comic|pacifico|lobster|caveat|dancing|display|stencil|graffiti|chalk", re.I)
MONO = re.compile(r"mono|courier|code", re.I)


def _hex(v):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})", (v or "").strip())
    if not m:
        return ""
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h.lower()


def _lum(hexv):
    r, g, b = (int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _darken(hexv, k):
    r, g, b = (int(hexv[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(c * (1 - k)) for c in (r, g, b))


def _first_family(stack):
    """'"Brand Sans", Inter, sans-serif' -> 'Brand Sans'. Returns '' for a generic or unsafe name."""
    for part in str(stack or "").split(","):
        name = part.strip().strip("'\"").strip()
        if not name or name.lower() in GENERIC_FONTS or name.startswith("var("):
            continue
        return name if re.fullmatch(r"[A-Za-z0-9 _\-]{1,60}", name) else ""
    return ""


def _gf_urls(family):
    """Google Fonts answers 400 for the whole request if one family or weight is missing, so ask
    once per family, from all weights down to the plain font. The ones that fail cost nothing."""
    f = family.replace(" ", "+")
    return [f"https://fonts.googleapis.com/css2?family={f}{w}&display=swap"
            for w in (":wght@400;500;600;700;800", ":wght@400;700", "")]


def brand_tokens(brand=None, accent=None):
    """Turn a brand (inputs/brand.json from brand_harvest.cjs, or a simple dict) into checked tokens.
    Accepts either the harvest shape (org, colors.accent, typography.display, font_stylesheets,
    radius.sample_px, logo_url) or a flat one (name, accent, display_font, body_font, radius, logo_url)."""
    b = dict(brand or {})
    colors = b.get("colors") or {}
    typo = b.get("typography") or {}
    notes = []
    t = {"name": b.get("org") or b.get("name") or b.get("agency_name") or "",
         "logo_url": b.get("logo_url") or b.get("logo") or "",
         "accent": DEFAULT_ACCENT, "ink": "#1B1915", "radius": 4,
         "display": PRO_DISPLAY, "body": PRO_FONT, "links": [], "notes": notes}

    # Accent: it carries white text in pills and buttons, so it needs 3:1 against white.
    # A pale brand colour is darkened in its own hue rather than swapped for purple.
    a = _hex(accent or colors.get("accent") or b.get("accent"))
    if a:
        k, start = 0.0, a
        while contrast(a, "#ffffff") < 3.0 and k < 0.9:
            k += 0.05
            a = _darken(start, k)
        if a != start:
            notes.append(f"accent {start} was too pale for white text, so it is darkened to {a}")
        t["accent"] = a

    # Ink: body text. Must read as near-black on white (7:1).
    ink = _hex(colors.get("ink") or b.get("ink"))
    if ink and (b.get("polarity") or "light") == "light":
        if contrast(ink, "#ffffff") >= 7:
            t["ink"] = ink
        else:
            notes.append(f"text colour {ink} is too light on white, so the Pro ink is used")

    # Radius: the brand's corner style, kept between square and soft.
    try:
        r = float((b.get("radius") or {}).get("sample_px") if isinstance(b.get("radius"), dict) else b.get("radius"))
        t["radius"] = max(0, min(24, round(r * 1.6))) if r == r else 4
    except (TypeError, ValueError):
        pass

    # Fonts. Load the brand's own stylesheets from known font hosts, and also ask Google Fonts
    # by name. A font that fails to load falls through to Figtree in the stack, so the page
    # never drops to a system font.
    disp = _first_family(b.get("display_font") or typo.get("display"))
    body = _first_family(b.get("body_font") or typo.get("body")) or disp
    if body and (DISPLAY_ONLY.search(body) or MONO.search(body)):
        notes.append(f"body font {body} is hard to read in tables and paragraphs, so the body uses {disp if disp and disp != body and not DISPLAY_ONLY.search(disp) else PRO_FONT}")
        body = disp if disp and disp != body and not DISPLAY_ONLY.search(disp) and not MONO.search(disp) else ""
    if disp and MONO.search(disp):
        notes.append(f"heading font {disp} is a code font, so headings use {body or PRO_FONT}")
        disp = body
    t["display"] = disp or PRO_DISPLAY
    t["body"] = body or PRO_FONT
    t["links"] = [u for u in (b.get("font_stylesheets") or []) if isinstance(u, str) and FONT_HOSTS.match(u)][:3]
    fams = [f for f in dict.fromkeys([t["display"], t["body"]]) if f not in (PRO_FONT, PRO_DISPLAY)]
    for f in fams:
        t["links"].extend(_gf_urls(f))
    return t


def brand_css(t):
    """The CSS that puts the checked tokens on the page. Goes after CSS."""
    body_stack = lambda f: (f'"{f}",' if f != PRO_FONT else "") + '"IBM Plex Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif'
    head_stack = lambda f: (f'"{f}",' if f not in (PRO_FONT, PRO_DISPLAY) else "") + ('"Newsreader",Georgia,serif' if f in (PRO_FONT, PRO_DISPLAY) else '"IBM Plex Sans",ui-sans-serif,system-ui,sans-serif')
    r = t["radius"]
    return (f':root{{--a:{t["accent"]};--ink:{t["ink"]};--r:{r}px;--r-sm:{max(0, round(r * .62))}px;'
            f'--f-body:{body_stack(t["body"])};--f-head:{head_stack(t["display"])}}}'
            "html,body{font-family:var(--f-body)}"
            "h1,h2,h3,.hero h1,.brand,.hfig .v,.tile .v,.stat .v{font-family:var(--f-head)}"
            "button,input,select,textarea{font-family:inherit}")


def brand_links(t):
    return "".join(f'<link rel="stylesheet" href="{esc(u)}">' for u in t["links"])


def load_brand(workspace=None, path=None):
    """Read a brand profile: an explicit file, else <workspace>/inputs/brand.json, else none."""
    import json, pathlib
    for cand in [path, (pathlib.Path(workspace) / "inputs" / "brand.json") if workspace else None]:
        if cand and pathlib.Path(cand).is_file():
            try:
                return json.loads(pathlib.Path(cand).read_text(encoding="utf-8"))
            except ValueError:
                return {}
    return {}


def page(title, body, accent=None, brand_name="", logo_url="", period="", footer="", extra_js="", extra_css="", brand=None):
    """brand: a brand profile (see brand_tokens). accent, brand_name and logo_url still work on their own
    and win over the profile when given."""
    t = brand_tokens(brand, accent=accent)
    brand_name = brand_name or t["name"]
    logo_url = logo_url or t["logo_url"]
    mark = (f'<img src="{esc(logo_url)}" alt="{esc(brand_name)}">' if logo_url
            else f'<span class="logo">{esc((brand_name or "P")[:1].upper())}</span>')
    # No name and no logo: no brand mark at all, rather than a lone letter "P".
    # A logo usually holds the name already: show the name beside it only on wide screens.
    name_html = f'<span class="brand-name{" with-logo" if logo_url else ""}">{esc(brand_name)}</span>' if brand_name else ""
    mark_html = f'<div class="brand">{mark}{name_html}</div>' if (brand_name or logo_url) else "<div></div>"
    top = (f'<div class="bar">{mark_html}{f"<span class=period>{esc(period)}</span>" if period else ""}</div>'
           if (brand_name or logo_url or period) else "")
    foot = f'<footer class="foot"><span>{esc(footer)}</span></footer>' if footer else ""
    note = f"<!-- brand checks: {esc('; '.join(t['notes']))} -->" if t["notes"] else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>{note}
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;display=swap" rel="stylesheet">{brand_links(t)}
<style>{CSS}{brand_css(t)}{extra_css}</style></head>
<body><div class="wrap">{top}{body}{foot}</div><div id="toast" class="toast">Copied</div>{extra_js}</body></html>"""


def demo(brand=None):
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
    b += keys("What happened", "What to fix", ["Budget is the limit. 40% of searches got no ad after 3 pm.", "Boiler repair costs £87 an enquiry. More than twice the rest."],
              "What is working", ["Drain unblocking: 12 enquiries at £31 each, the cheapest.", "The new landing page converts 14% of clicks."])
    b += section("Where the money went", breakdown([("Emergency plumber", "£940", 49), ("Boiler repair", "£610", 32), ("Drain unblocking", "£370", 19)]))
    b += section("By campaign", table(["Campaign", "Spend", "Enquiries", "Cost per enquiry"], [["Emergency plumber", "£940", "22", "£42.73"], ["Boiler repair", "£610", "7", "£87.14"], ["Drain unblocking", "£370", "12", "£30.83"]], numeric=[1, 2, 3]))
    b += close("Next month", items=["Raise the budget: £64 to £90 a day for 4 weeks. We need your go-ahead.", "Cut boiler repair bids: 20% lower until cost per enquiry is under £60."])
    # No PPC.io line in the footer: the page goes to the agency's client under the agency's name.
    return page("Pro design system", b, brand=brand, brand_name="" if brand else "Your agency", period="1 to 30 Nov 2026")


def alias_css(accent=None, brand=None):
    """For an older generator that keeps its own layout: maps its colour and font names onto the system.
    Put it LAST in that page's <style>, so the system colours, the brand fonts and the no-uppercase rule win."""
    t = brand_tokens(brand, accent=accent)
    root = re.search(r":root\{[^}]*\}", CSS).group(0)
    # An @import only works at the top of a stylesheet, so close the style tag, load the fonts, reopen it.
    font = ('</style><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;display=swap">'
            + brand_links(t) + '<style>')
    return (font + root + brand_css(t) + """
:root{--bg:var(--canvas);--surface:#fff;--surface2:var(--soft);--panel:#fff;--text:var(--ink);--muted:var(--mut);--line:var(--edge);--border:var(--edge);
--accent:var(--a);--good:var(--win);--good-bg:var(--win-bg);--good_bg:var(--win-bg);--hf:var(--f-head);--bf:var(--f-body);--head-font:var(--f-head);--body-font:var(--f-body);--df:var(--f-head)}
html,body{background:var(--canvas)!important;color:var(--ink)!important;font-family:var(--f-body)!important;font-weight:400}
h1,h2,h3,h4{font-family:var(--f-head)!important;font-weight:500;letter-spacing:-.015em;font-style:normal!important}
*{text-transform:none!important}em,i{font-style:normal}code,pre,kbd{font-family:inherit!important}
""")


if __name__ == "__main__":
    import sys
    if "-h" in sys.argv or "--help" in sys.argv:
        print("pro_ui.py --demo [out.html] [--brand brand.json]  writes the demo page of every part\n"
              "pro_ui.py --css                                   prints the CSS\n"
              "In python: from pro_ui import page, hero, tiles, line_chart, section ...; read PRO-UI.md for each part.")
    elif "--css" in sys.argv:
        print(CSS)
    elif "--alias" in sys.argv:
        # core/pro-ui-alias.css is read by the .cjs pages (book, studio). Rebuild it after any CSS change.
        open(__file__.replace("pro_ui.py", "pro-ui-alias.css"), "w").write(alias_css())
        print("Wrote pro-ui-alias.css")
    else:
        i = sys.argv.index("--demo") if "--demo" in sys.argv else -1
        out = sys.argv[i + 1] if 0 <= i < len(sys.argv) - 1 and not sys.argv[i + 1].startswith("--") else "pro-ui-demo.html"
        j = sys.argv.index("--brand") if "--brand" in sys.argv else -1
        profile = load_brand(path=sys.argv[j + 1]) if 0 <= j < len(sys.argv) - 1 else None
        open(out, "w").write(demo(profile))
        print("Wrote", out)
