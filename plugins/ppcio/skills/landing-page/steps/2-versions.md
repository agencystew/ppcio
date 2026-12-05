# Stage 3: 4 versions of their page

Goal: the owner sees 4 real, finished pages side by side about 15 minutes after the audit, with your pick named. Two keep their page and fix it. Two are new designs in their brand. You never wait for their choice: you finish your pick while they look.

This is what an elite landing page team brings to the first meeting: not one idea, but a spread, from "your page, done right" to "the bold one", each built for real.

## 0. The licence (first, before any work)

Run `bash KIT/scripts/kit.sh licence`. When it prints `FREE`, stop here: the versions come with the PPC.io licence. Say so in one line, and offer what the free version gives now: the fixes to their current page, as words they can paste. When they paste a key, run `bash KIT/scripts/kit.sh unlock <key>` and start at part 1.

## 1. The shared notes

Do steps 1 and 2 of `KIT/steps/3-build.md` (`buyer.md`, `keep.md`, `case.md`, `brand.md`). All 4 versions are built on them.

## 2. The 4 briefs

| Letter | Name the owner sees | What it is |
|---|---|---|
| A | Your page, fixed | Their live page itself (`inputs/live.html`, a copy of it as their browser drew it), with the audit's fixes made inside their layout. Same sections, look and photos. |
| B | Your look, new layout | Their look and brand (colours, type, photos, header, buttons), with a new order of sections built for the buyer: a new top of the page (outcome, proof, action), proof moved up, the offer clear, the doubts answered. A keeps their sections. B changes them. |
| C | New design | Their brand in the library style that fits their buyer best. |
| D | The bold one | The most ambitious page: one signature moment only this business could have, made from their own material. |

With no live page (a new business or a new offer), A and B become 2 more library styles: C is the best fit, A and B the next two.

Before you start the builders:
1. For C: run `bash KIT/scripts/kit.sh library board landing-pages/<site>/versions/styles.html <niche> <words for what they sell>`. Pick the style whose "Works" fits this buyer best and whose "Weak" matters least.
2. For D: list 3 signature moments that only this business could have (their mark, their process, their place, the moment the buyer needs them, their proof). Pick the strongest.
3. Write `versions/briefs.md`: one `## A`, `## B`, `## C` and `## D` section, each with the name the owner sees, then 2 to 4 lines:
   - A: the 5 to 10 fixes from the audit you will make inside their page, worst first.
   - B: the new order of sections, top to bottom, in one line each.
   - C: `Style <number>, <domain>.` and one sentence on how their page takes it.
   - D: the signature moment, and how the first screen shows it.
   - B, C and D: a line `Own idea: <one fact from facts.md, word for word> -> <how one section below the hero shows it>`. Each version takes a different fact. It is shown as one thing (a document, a receipt, a map, a timeline, a photo with the fact on it), never a set of cards (build-lean.md rule 14).

## 3. Build all 4 at the same time

Start 4 `lp-builder` agents in ONE message, one per letter, with the task "version A", "version B", "version C" or "version D". Tell each the work folder and KIT as full paths. In the same message, run:

    bash KIT/scripts/kit.sh await landing-pages/<site> versions/a/note.md versions/b/note.md versions/c/note.md versions/d/note.md

(timeout 600000 ms; when it prints STILL RUNNING, run it again and write nothing). Each version reaches the board as soon as it is done: run `bash KIT/scripts/kit.sh board <site>` whenever one more note.md exists, so the owner can watch them arrive in the studio.

In an app without agents, build them yourself in this order: A and C first, then run the board and send it, then B and D.

What each builder does (the agent file has the full task):
- Writes `versions/<letter>/page.html`, renders it (`kit.sh shot landing-pages/<site>/versions/<letter>/page.html 1`, and again with `phone`), opens the images and fixes what looks wrong.
- Runs `kit.sh checkfacts` and the guard. Version A runs the guard with `--version a`: their own design marks stay, every other fault gets fixed.
- A only: runs `kit.sh likeness` on its laptop and phone first screens against `inputs/live-page-today.png` and `inputs/live-phone-today.png`. Under 50 means A no longer looks like their page: undo the change that broke it. (Their page against a copy of itself scores 95 to 99; a redesign scores -7 to 39.)
- D only: runs `kit.sh likeness` on its first screen against `inputs/live-page-today.png`. Over 40 means D still looks like their page: change the first screen, not the words.
- Writes `versions/<letter>/note.md` last: line 1 the name the owner sees, line 2 one plain sentence on the idea ("Your crew and vans lead, with the 4.9 rating beside the call button"), then for A a `## Changes` list (`- Now: ... | New: ... | Why: ...`).

## 4. The board and your pick

When all 4 notes exist, open the 4 laptop and 4 phone first screens next to `inputs/live-page-today.png`. Pick the version most likely to win this buyer, by the audit's diagnosis, not by taste alone. Write `versions/pick.md`: line 1 the letter, line 2 one plain sentence on why ("It answers the price question on the first screen, which your page never does").

Run `bash KIT/scripts/kit.sh board <site>`. It draws `versions/board.html` (their page today and the 4 versions, laptop and phone) and prints the board message under MESSAGE TO SEND NOW. Send it word for word. Do not wait for their answer: go to stage 4 in the same turn with your pick. When they name another letter later, switch to it (run `kit.sh pick <site> <letter>`): their choice always wins over yours.

## 5. The pick becomes the page

`kit.sh pick <site> <letter>` copies the picked version to `page.html` and its notes to `plan.md` and `directions/choice.md`, so the review rounds in `KIT/steps/4-review.md` run on it. Only the pick goes through the rounds: the others stay as they are on the board.

## 6. Next moves

The page-ready message ends with 3 next moves, one of each size, from `KIT/steps/next-moves.md`. After each later change, end with 1 move never offered before. Keep the list in `progress.md` under `## Moves offered`.
