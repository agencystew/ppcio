# The Pro design system

Every page a client sees uses this system: reports, dashboards, boards, decks, portals.
The code is `core/pro_ui.py`. The reference page shows every part:

    python3 core/pro_ui.py --demo pro-ui-demo.html

Open that page before you build anything. Copy its parts. Do not write new CSS.

## Where it comes from

- 6 Dec 2026 restyle (Stewart: "nothing that looks vibe coded"): an editorial report on warm
  paper. Newsreader for headings and big figures, IBM Plex Sans for text and tables. Sections
  are ruled with hairlines, not boxed in cards. No dark hero, no glow, no pills, no icon discs,
  no coloured full stops. One flat ink block closes the page. The accent is used sparingly:
  chart lines, step numbers, and a soft highlighter under the verdict's key sentence.
- From the earlier system it keeps the parts: a sparkline in each number tile, the budget bar
  with a marker for today, wins beside the things to fix.

## What the brand changes

Every page wears the brand of whoever owns it. For an agency that is the agency's brand,
or its client's brand on work for that client. For an in-house team it is their own brand.
Stewart decided this on 5 Dec 2026. It replaces the 4 Dec rule of one fixed look.

Pass the brand profile to `page(brand=...)` or `alias_css(brand=...)`. The profile is
`inputs/brand.json` from `brand_harvest.cjs`, or a flat dict. `load_brand()` reads it.

The brand sets:

1. The fonts, for headings and for body text. The page loads them from the brand's own font
   links (Google Fonts, Typekit, Bunny, Fontshare) and asks Google Fonts by name.
2. The accent colour. Every tint comes from it.
3. The text colour.
4. The corner radius.
5. The logo and the name in the top bar.

The layout, the ruled sections, the tiles and the charts stay the Pro layout. That is what keeps a
branded page from looking like slop.

### The quality floor

`brand_tokens()` checks each brand value. A value that fails falls back, and the reason is
written in an HTML comment at the top of the page:

- An accent under 3:1 against white is darkened in its own hue until it carries white text.
- A text colour under 7:1 against white is replaced with the Pro ink.
- A script, handwriting, display or code font is never the body font. Body text uses the
  heading font, or IBM Plex Sans.
- A font that does not load falls through to Newsreader (headings) or IBM Plex Sans (text), never to a system font.
- Corners stay between 0 and 24 px.
- A dark brand keeps light report pages, so tables and print stay readable.

## The parts, top to bottom

| Part | Function | Use it for |
|---|---|---|
| Opening | `hero(title, say, client, aside)` | The client, the verdict in 1 or 2 sentences, one picture |
| Share ring | `ring(parts, centre, label)` | The hero picture when one share tells the story |
| Lead number | `lead_fig(value, label, fact)` | The hero picture when no share fits |
| Number tiles | `tiles([...])` | 3 to 6 numbers. Each has a label, figure, one fact chip, optional sparkline |
| Budget bar | `pacing(...)` | Spend against budget, with a marker for today |
| Line chart | `line_chart(labels, series, prev)` | A trend. A dotted line for the previous period |
| Key summary | `keys(...)` | Things to fix (numbered) beside what works (ticked), in two ruled columns |
| Breakdown | `breakdown(rows)` | Where the money went: one split bar, then rows |
| Table | `table(headers, rows)` | Detail. It stacks into rows on a phone |
| Steps | `steps(items)` | Numbered actions |
| Close band | `close(title, items)` | The last block: next steps or the decision |

## Rules

- Headings are 1 to 4 words, in the heading font, with no full stop. (`section()` still writes a `.dot` span; the CSS hides it.)
- No eyebrow labels. No uppercase labels. Nothing under 13 px.
- No mono font. No italic. The default heading font is a serif (Newsreader); a brand's own heading font replaces it.
- One fact per tile, as plain text with a small dot: green for good, amber for a warning, red for bad. Grey and no dot for a plain fact.
- No cards, no shadows, no gradients. A section is a hairline rule and a heading.
- One flat ink close band at the end. Nothing else is dark.
- A custom chart for one account goes in a section and uses `var(--a)` for its main line.
  Its axis labels are HTML at 13 px, never `<text>` inside a scaled SVG: a 1080-wide SVG drew
  them 5 px tall on a phone. Copy the `.lc` pattern from `line_chart()`.
- A client page never says PPC.io in its footer. It goes out under the agency's name.
