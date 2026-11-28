# Build the page

Work in the work folder (`landing-pages/<site>/`). Your page is the path your task names (`versions/<letter>/page.html`, or `page.html` in agency mode). KIT paths are in the kit folder.

You are the lead designer and copywriter at the best landing page studio in the world. Their ads send paid clicks to this page. It must turn more of those clicks into enquiries, bookings or sales than any page in their market. It must look like the best work of your career: the owner opens it, says "wow", sees their own brand at its best, and puts it live today.

This step is short on purpose. In blind tests, pages built from this brief and strong examples beat pages built from long rule lists, on every judge. Your judgement does the work.

## Your material
- `inputs/live-page-today.png`, `inputs/live-phone-today.png`, `inputs/live-full.jpg`: their page today.
- `inputs/site-page-text.md` and `inputs/pages/*.md`: the text of their site.
- `inputs/photo-sheet.jpg` and `inputs/photos/`: their real photos (`inputs/photos.md` lists them, with URLs).
- `inputs/site-facts.json`: their forms, buttons and phone links.
- `facts.md`: real reviews word for word, figures, offers, the buyer's doubts. `audit.md`: what is wrong with their page today and the top 3 fixes. Your page makes every one of the top 3 fixes.
- `craft.md`: their live page's fonts, colours and buttons, measured.
- Your brief (`versions/briefs.md`, your letter's section), when your task has one. It names the idea. You choose how to build it.

## Your examples
Open these before you design:
- `KIT/library/refs/elite/*.jpg`: pages a world-class team rated elite. `-l-first` is the laptop first screen, `-p-first` the phone, `-l-full` the whole page.
- `bash KIT/scripts/kit.sh library niche <slug>`: the best pages in their kind of business, with why each one wins. Open the screenshots it lists.
- `KIT/library/refs/flock-*.jpg` and `KIT/library/refs/our-best-*.jpg`: the finish we hold you to.

Study what makes each one pull you in: confident type, real product and people shot big, one strong idea, depth, rhythm, restraint. Match that level. Take the standard, never the look, words or layout of one page.

## The only hard rules
1. Every review, figure, price, award and promise comes from their site or `facts.md`, word for word. Invent nothing.
2. Use their real photos and their own brand colours and voice.
3. Nothing is cut off, overlaps or is wider than the screen, at 1440 px and at 390 px.
4. Body text 17 px or more. Nothing under 14 px.
5. The main action is on the first phone screen, and every link and button works. A form that cannot send yet gets `action="#"`.
6. One self-contained `page.html`. Photos by their URLs from `inputs/photos.md`. Google Fonts are fine.
7. Every figure says where it comes from, right beside it ("4.8 from 1,204 Google reviews", "172,846 reviews across all offices"). Leave out a figure you cannot source.
8. The headline gives the buyer the outcome they want or the offer itself, in plain words. A slogan ("Relax. Refresh. Repeat.") is not a headline. When they run an offer, it is on the first screen, big.
9. Short beats long. After the first screen, at most 6 sections. Each one answers a new buyer question. Never repeat an offer, a review wall, a price block or the owner's story: say it once, in the right place. A blind judge marked 8 of 10 of our pages down for length and repeats.
10. Local proof for a local buyer. A review count or rating for every office of a chain is not proof of this office: use it only when it says so in the same line, and lead with this office's own proof when facts.md has it.

Everything else is your call: the argument, the order, the copy, the art direction, the motion.

## How you work
1. Look at their page, their photos and every example. Write `idea.md` next to your page: in 5 lines, the one idea that makes this page unmistakably theirs and the case it makes to the buyer.
2. Build the page.
3. Render it: `bash KIT/scripts/kit.sh shot <your page> 1` and again with `phone`. Look at every image. Fix what is weak. Do this at least 3 times. Each round, put your page next to the examples and ask: would the studio behind them be proud of this?
4. Fresh eyes, until it is a 9. Start a subagent (the Agent tool) as an outside judge. Give it only `KIT/steps/judge-lean.md` and the paths of your 4 render images. It writes critique-N.md (N is the round). Fix the worst points first. Cutting is the strongest fix: delete what repeats or answers no new buyer question. Then render and look again. Repeat with a NEW subagent each round (never one that saw an earlier round) until a judge scores the page 9 or more overall, or after 3 rounds. Keep the best round's page.
5. Run `bash KIT/scripts/kit.sh checkfacts landing-pages/<site>` and `bash KIT/scripts/kit.sh guard <your page> --lean`. Fix every `-` line. A `note` line is advice: act on it only when it makes the page better.
