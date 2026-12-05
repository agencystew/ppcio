# The Pro design system

Every page a client sees uses this system: reports, dashboards, boards, decks, portals.
The code is `core/pro_ui.py`. The reference page shows every part:

    python3 core/pro_ui.py --demo pro-ui-demo.html

Open that page before you build anything. Copy its parts. Do not write new CSS.

## Where it comes from

- The PPC.io app (postclick system): a light canvas, white cards with a thin edge, Figtree,
  one dark hero, headings that end in a coloured full stop, a dark close band.
- The Evergreen Ads weekly report: a sparkline in each number tile, the budget bar with a
  marker for today, wins beside the things to fix.

## What the brand changes

The brand changes 2 things only:

1. The accent colour. Pass it to `page(accent=...)`. Every tint comes from it.
   An accent too pale for white text falls back to the PPC.io purple.
2. The logo. Pass `logo_url` to `page()`.

The brand does not change the font, the layout, the radius or the dark hero.
An agency report in the agency's own font and layout looked like AI slop in every test
on 4 Dec 2026. This system is the fix.

## The parts, top to bottom

| Part | Function | Use it for |
|---|---|---|
| Dark hero | `hero(title, say, client, aside)` | The client, the verdict in 1 or 2 sentences, one picture |
| Share ring | `ring(parts, centre, label)` | The hero picture when one share tells the story |
| Lead number | `lead_fig(value, label, fact)` | The hero picture when no share fits |
| Number tiles | `tiles([...])` | 3 to 6 numbers. Each has a label, figure, one fact chip, optional sparkline |
| Budget bar | `pacing(...)` | Spend against budget, with a marker for today |
| Line chart | `line_chart(labels, series, prev)` | A trend. A dotted line for the previous period |
| Key summary | `keys(...)` | Things to fix (numbered) beside what works (ticked), on dark |
| Breakdown | `breakdown(rows)` | Where the money went: one split bar, then rows |
| Table | `table(headers, rows)` | Detail. It stacks into rows on a phone |
| Steps | `steps(items)` | Numbered actions |
| Close band | `close(title, items)` | The last block: next steps or the decision |

## Rules

- Headings are 1 to 4 words. They end in the accent full stop, which `section()` adds.
- No eyebrow labels. No uppercase labels. Nothing under 13 px.
- No mono font. No serif. No italic.
- One fact chip per tile. Green for good, amber for a warning, red for bad. Grey for a plain fact.
- One dark hero at the top and one dark close band at the end. The key summary may be dark too.
  Nothing else is dark.
- A custom chart for one account goes in a card, uses `var(--a)` for its main line, and uses
  13 px muted text for its axis labels.
