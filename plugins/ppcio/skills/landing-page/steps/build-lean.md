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
7. Every figure says where it comes from, right beside it ("4.8 from 1,204 Google reviews", "172,846 reviews across all offices"). Leave out a figure you cannot source. A rating goes on the page only when their own site shows it (inputs/site-page-text.md, inputs/pages/, live-parts.json). A rating from facts.md "## Outside proof" stays off the page.
8. The headline gives the buyer the outcome they want or the offer itself, in plain words. A slogan ("Relax. Refresh. Repeat.") is not a headline. When they run an offer, it is on the first screen, big.
9. Short beats long. After the first screen, at most 6 sections. Each one answers a new buyer question. Never repeat an offer, a review wall, a price block or the owner's story: say it once, in the right place. A blind judge marked 8 of 10 of our pages down for length and repeats.
10. Local proof for a local buyer. A review count or rating for every office of a chain is not proof of this office: use it only when it says so in the same line, and lead with this office's own proof when facts.md has it.

11. On the phone, nothing hides behind a sticky bar, and there is one call button per screen, never two stacked. A bottom bar hides whenever any part of a form is on screen, also while the form comes into view from below.
12. Every page has a form (or their booking tool inside the page), even when their live page has none and even when the call is the main action: a buyer who will not call must be able to ask for a visit or a quote without leaving the page. A "Book online" link to their site may stay as a second way in, never the only one. The form sits near the top and comes back in the middle of the page, not only at the end. Every form and booking has its strongest proof right beside it or just above it: a rating with its count and source, or one named review.
13. No template patterns: no grid of equal icon cards, no numbered 3 steps, no pricing tiers with progress bars, no stock photos. Each section uses a real photo or a real detail of this business.
14. One idea of its own below the hero. In the 1 Dec blind test, every page ran the same stack under the hero (review cards, steps, offer cards, FAQ), and the judges marked pull down for it. The one page they praised turned a free visit into a "$0 work order" card a buyer remembers. Pick one fact only this business has (from facts.md: an offer, a promise, a number, its history, how it works) and give it one section, shown as one thing, never a set of cards: a document, a receipt, a map, a timeline, a photo with the fact on it. Put `data-own-idea="<that fact, word for word from facts.md>"` on that section. The guard checks it.
15. Their language: a US business gets US spelling ("license", "color", "center", "inquiry"). A list of places or services never wraps with a dot or bar at the start or end of a line: give each item its own element in a wrapping flex row with a gap.
16. Their tags (inputs/tracking-tags.html) go live with the page, and a chat bubble or pop-up they load can cover your form on a phone. The guard loads them and names the element; hide it on phones or move it clear with CSS in your page.

## Pull is where pages lose
Blind judges score our pages 8 on fit and brand and 7 on pull: "strong, but not something you remember". Every page needs one signature element that a visitor would describe to a friend afterwards, made from their own material (their photos, product, numbers, place, history), shown big: full width on laptop, full screen on phone. A small clever card is not a signature element.

Everything else is your call: the argument, the order, the copy, the art direction, the motion.

## How you work
1. Look at their page, their photos and every example. Write 3 different big ideas in `ideas.md` next to your page, each with its signature element. They must differ in idea, not in colour. When your brief names the idea, write 3 different ways to show that idea.
2. Build the first screen of each as `first-1.html`, `first-2.html` and `first-3.html` next to your page. Render each on laptop and phone: `bash KIT/scripts/kit.sh shot first-1.html f1` and `bash KIT/scripts/kit.sh shot first-1.html f1 phone`, then f2 and f3 for the others (each lands in its own `rf1`, `rf1-phone` folder). Start a subagent with `KIT/steps/judge-lean.md` and the 6 renders: it scores PULL and BRAND for each and picks one. When you cannot start a subagent, open the 6 renders yourself, score each with `KIT/steps/judge-lean.md` as a harsh outsider, and pick. Never skip this step: the 3 first screens are what lifts pull. Write the 3 scores, the winner and why in `idea.md`.
3. Build the full page from the winner.
4. Render it: `bash KIT/scripts/kit.sh shot <your page> 1` and again with `phone`. Look at every image. Fix what is weak. Do this at least 3 times. Each round, put your page next to the examples and ask: would the studio behind them be proud of this?
5. Fresh eyes, until it is a 9. Start a subagent (the Agent tool) as an outside judge. When you cannot start one, the guard and your own harsh score against `KIT/steps/judge-lean.md` do this job. Give it only `KIT/steps/judge-lean.md` and the paths of your 4 render images. It writes critique-N.md (N is the round). Fix the worst points first. Cutting is the strongest fix: delete what repeats or answers no new buyer question. Then render and look again. Repeat with a NEW subagent each round (never one that saw an earlier round) until a judge scores the page 9 or more overall, or after 3 rounds. Keep the best round's page.
6. Run `bash KIT/scripts/kit.sh checkfacts landing-pages/<site>` and `bash KIT/scripts/kit.sh guard <your page> --lean`. Fix every `-` line. A `note` line is advice: act on it only when it makes the page better.
