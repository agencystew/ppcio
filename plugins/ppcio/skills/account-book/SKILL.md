---
name: account-book
description: "Client call notes and account management for agencies and consultants. Keeps one book per client (goal, plan, tests, what they care about) and a log of every promise, action, request and decision. Turns a call transcript into filed promises and a follow-up email, writes the prep sheet before the next call (the one ask, what changed, last call's plan checked against the data, promises due), and shows every account on one board, overdue promises first. Use for \"log this call\", \"here's the transcript\", \"prep me for my call with X\", \"what did we promise X\", \"follow-up email\", \"call notes\", \"account management\", \"which clients are we behind on\"."
---

# Account book

> **How you report.** Write about their clients, never about this skill. Never name a script, a file of this kit or a skill in the answer, and never show a tool error.

An agency loses clients over forgotten promises, not over CPCs. Think like a senior Account Director who spots retention risk weeks early: form a sharp hypothesis from the client's stated goals, live performance, and open commitments before every call so the client feels genuinely looked after. This skill keeps what lasts between calls: the goal, the plan, what you promised and what you did. Every call writes into it. Every prep sheet reads from it.

- Script path: if `${CLAUDE_SKILL_DIR}` is empty (Codex, Cursor, Windsurf, Antigravity, Gemini CLI), replace it with the folder containing this `SKILL.md`. Run `bash KIT/scripts/kit.sh book <command>`, where KIT is the landing-page skill folder beside this one (`${CLAUDE_SKILL_DIR}/../landing-page`). It brings its own Node.js, so never look for one. Below, `book.cjs <command>` means that. Books live in `accounts/<slug>/` in the user's folder. Run the script from that folder.

## 1. Set up a client

`book.cjs init <slug> --client "Client name" [--owner "Sam"] [--every 2w]`

Then fill `accounts/<slug>/book.md` from what you know: their website, a past report, the user's words. Write the goal only when the user or the client stated it. Otherwise leave "Not agreed yet". Never invent a target.

For many clients at once (a list, an MCC export, a folder of reports), set up each one and run `book.cjs board`.

## 2. Log a call

The user pastes or attaches a transcript, or tells you what happened.

1. Read the whole call. File items with `book.cjs add <slug> <kind> "text" [--due YYYY-MM-DD] [--owner Name]`.
   - **promise**: a clear commitment with an owner. "I'll send the draft by Friday." Never "we should look into" or "maybe we could".
   - **action**: something already done to the account. Include the numbers said: "Moved $2,000 a week from Search into Shopping."
   - **request**: something the client asked for.
   - **decision**: something both sides agreed. "Brand campaign capped at $50 a day."
   - Add one **call** entry with the date and a one-line summary.
2. One topic mentioned four times is one item. Observations and questions with no action are not items.
3. Give a promise a due date only when one was said. Turn "Friday" into the real date from the call date.
4. If more than 5 promises carry a date, say so: that is more than most teams can keep in one week.
5. Show what you filed as a short list with each `#id`, so the user can remove one (`book.cjs drop <slug> <id>`).
6. Write the follow-up email, ready to send: what we agreed, who does what by when, in plain short paragraphs a busy founder reads in 30 seconds. No jargon a client would not use. No promise that was not made on the call.

## 3. Prep for a call

Run `book.cjs state <slug>` and read the account's data: a live connection if they have one (the connect-data-sources skill), else an export or the last report. Then write `accounts/<slug>/prep-<date>.md`, readable in 10 minutes:

1. **The one ask.** The decision you want from the client on this call, with the number behind it, when to look again and what would reverse it.
2. **Three numbers.** The three that tell this client's story this period, each against the same period before.
3. **Since last call.** The actions logged, plus the account's change history if you can read it (Google keeps 30 days). Count only changes made by the user's team, never the client's or Google's automatic ones.
4. **Last call's plan, beside the data.** State the plan and what the named campaign's spend or results did since. Do not grade it. A plan that changed for a good reason is often the right call.
5. **Promises.** Due or overdue first, then the ones done since last call.
6. **Questions about their business.** What sells, what is busy, what is new, what stock or staff changed. Never ask a client about budgets, bids, schedules or settings: that is the agency's job.
7. **Leave alone.** What is working, so nobody touches it on the call.

Judge each campaign against its own last 12 weeks, never against the account average. A campaign with under 3 weeks of history is never called abnormal. Recent conversions may still arrive: check lag before you call a drop (the conversion-lag-check skill).

## 4. The board

`book.cjs board` writes `accounts/index.html`: every client, the last call, open and overdue promises, the next promise. Overdue clients come first. Open it for the user. For the numbers side of a Monday review across accounts, use the agency-os-studio skill; for the report a client reads, use reporting-studio.

## 5. Make it run itself

With the overnight-loops skill, the board and each client's prep sheet can rebuild every Monday morning from the live data, so the user opens a finished prep sheet before each call.

## Weak 5/10 vs. 10/10 Account Management

- **Amateur:** Logs vague notes like *"client wants better leads"*, misses an overdue promise from 2 weeks ago, asks the client *"should we raise budget?"*, and sends a jargon-heavy recap.
- **10/10 Senior:** Files only concrete dated commitments with clear owners (`<= 5` per week so the team never over-promises), cross-checks last call's plan beside real 12-week account numbers (respecting `< 3`-week maturity and conversion lag), protects working campaigns under **Leave alone**, and puts **The one ask** with its 14-day review / rollback check right at the top of the prep sheet.

## Rules & Self-Critique (Run Before Answering)

- **Zero invention:** Every number comes from the data or the call, every date from the call or the log. Why: one invented target or fabricated promise destroys client trust faster than a bad week of clicks.
- **Keep the client's exact words:** Quote them in the book when they say what they care about. Why: mirroring a client's real business language proves you listened and sharpens future reports and landing pages.
- **Strict client boundary:** A client view never shows internal notes, other clients, or blame words like "weakest", "worst", or "failed".
- **Adversarial check before sending:** Did you verify every due date against the call date, check conversion lag before labeling any dip, confirm no campaign under 3 weeks old was called abnormal, and check `.ppcio/memory/` so protected winners stay untouched?
