#!/usr/bin/env python3
"""One account picture that every PPC.io tool reads.

Each skill used to ask for the same facts again (brand words, goal, target cost,
budget, currency) and to look for data in its own place. A skill that got the
brand words wrong mixed brand sales into new-customer figures (found 5 Dec 2026
in 4 reporting skills). This file keeps those facts once per account, next to
the live pull, and hands each script the same flags.

Where things live, in the work folder (the folder the buyer opens their AI in):
  .ppcio/accounts/<slug>/profile.json   facts the owner confirmed (this file writes it)
  data/live/<customer id>/              the live pull (connect-data-sources, google_ads_sync.py)
  .ppcio/accounts/<slug>/context.md     the business context: what it sells, to whom, where, who is not a buyer
  .ppcio/memory/<slug>.json             what the tools learned (account_memory.py)

Commands:
  python3 account.py status [--json]             every account: facts, live data and its age, what is missing
  python3 account.py set "<account>" [--brand "a, b"] [--type lead_gen|ecommerce|saas]
        [--target-cpa 65] [--target-roas 4] [--budget 8500] [--currency £] [--label enquiries]
        [--customer-id 123-456-7890] [--brand-json path] [--website url]
  python3 account.py flags "<account>" --for build_facts|live_to_report|ops_engine|auto_audit|weekly_triage|audit_engine|lag_check|budget_plan|st_miner|shop_profit
        prints the flags that script takes, filled from the picture
  python3 account.py files "<account>"           the live files, one per line: <kind> <path>
  python3 account.py memory [--note "..."] [--account "<account>"] [--out path]
        writes ppcio-memory.md: the facts and dated notes, for a chat app that forgets between chats

In a chat app (Claude, ChatGPT) the sandbox forgets everything between chats. status then reads
ppcio-memory.md from the project files or uploads first, and says how to keep it.

Read-only on Google Ads. Writes only under .ppcio/accounts/.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import shlex
import sys

CURRENCY = {"GBP": "£", "USD": "$", "EUR": "€", "AUD": "A$", "CAD": "C$", "NZD": "NZ$", "INR": "₹", "JPY": "¥",
            "ZAR": "R", "SEK": "kr", "NOK": "kr", "DKK": "kr", "CHF": "CHF ", "SGD": "S$", "HKD": "HK$", "AED": "AED "}
TYPES = ("lead_gen", "ecommerce", "saas")
LIVE_FILES = ("campaigns_daily", "search_terms", "landing_pages", "conversion_actions")
MEMORY_NAME = "ppcio-memory.md"
# Where chat apps put uploads, project files and downloads (Claude: /mnt/user-data, ChatGPT: /mnt/data).
CHAT_DIRS = ("/mnt/user-data/uploads", "/mnt/project", "/mnt/user-data", "/mnt/data")
CHAT_OUT = ("/mnt/user-data/outputs", "/mnt/data")
MEM_FIELDS = (("customer_id", "Customer ID"), ("type", "Business type"), ("brand_terms", "Brand words"),
              ("target_cpa", "Target cost per result"), ("target_roas", "Target return on ad spend"),
              ("budget", "Monthly budget"), ("currency", "Currency"), ("label", "A result is"),
              ("website", "Website"), ("area", "Service area"), ("margin", "Gross margin"), ("vat", "VAT in the value"),
              ("targets", "Targets per service"))


# Country words and well-known places, for a currency the model left unsaved (bench rerun 4: Codex will not save a
# currency it inferred). Only clear matches count; anything else stays unsaved and job 1 asks the owner once.
AREA_CURRENCY = [
    ("\u00a3", r"\b(uk|u\.k\.|united kingdom|great britain|britain|england|scotland|wales|northern ireland|london|"
              r"manchester|birmingham|leeds|glasgow|edinburgh|bristol|liverpool|cardiff|belfast|bath|oxford|cambridge|"
              r"cotswolds?|yorkshire|kent|surrey|sussex|essex|devon|cornwall|hampshire|midlands|newcastle|sheffield|"
              r"nottingham|brighton|leicester|norfolk|suffolk|somerset|dorset|wiltshire|lancashire|cheshire)\b"),
    ("\u20ac", r"\b(ireland|dublin|cork|galway|germany|france|spain|italy|netherlands|belgium|portugal|austria|"
              r"finland|berlin|paris|madrid|amsterdam)\b"),
    ("A$", r"\b(australia|sydney|melbourne|brisbane|perth|adelaide)\b"),
    ("C$", r"\b(canada|toronto|vancouver|montreal|calgary|ottawa)\b"),
    ("NZ$", r"\b(new zealand|auckland|wellington|christchurch)\b"),
    ("$", r"\b(usa|u\.s\.|united states|america|texas|california|florida|new york|arizona|ohio|georgia|illinois|"
          r"chicago|los angeles|houston|phoenix|dallas|atlanta|seattle|denver|boston|miami)\b"),
]


# The account facts a person confirms. A field in a profile's "working" list holds a value a script or the
# model worked out, used until the owner confirms it with set.
FACT_KEYS = ("brand_terms", "type", "target_cpa", "target_roas", "budget", "currency", "label", "area", "margin",
             "vat", "targets", "website")
FACT_LABELS = {"brand_terms": "brand words", "type": "business type", "target_cpa": "target cost",
               "target_roas": "target return", "budget": "budget", "currency": "currency", "label": "what a result is",
               "area": "service area", "margin": "margin", "vat": "VAT", "targets": "per-service targets",
               "website": "website"}


def currency_from_area(area):
    """The currency sign for a service area, or None when the area does not name one clear country."""
    hits = {sign for sign, pat in AREA_CURRENCY if re.search(pat, (area or "").lower())}
    return hits.pop() if len(hits) == 1 else None


def in_chat_app():
    if os.environ.get("PPCIO_CHAT") == "0":  # tests: act as a computer even where /mnt/user-data exists
        return False
    if os.environ.get("PPCIO_CHAT_OUT"):  # tests: act as a chat app, write memory here
        return True
    return any(pathlib.Path(d).is_dir() for d in ("/mnt/user-data", "/mnt/data"))


def memory_files(root):
    found = []
    for base in (root, *[pathlib.Path(d) for d in CHAT_DIRS]):
        if base.is_dir():
            for p in list(base.glob(MEMORY_NAME)) + list(base.glob(f"*/{MEMORY_NAME}")):
                if p.resolve() not in [f.resolve() for f in found]:
                    found.append(p)
    return found


def parse_memory(text):
    """ppcio-memory.md -> {account name: {"facts": {...}, "notes": [...]}}"""
    out, cur, in_notes = {}, None, False
    labels = {v.lower(): k for k, v in MEM_FIELDS}
    for line in text.splitlines():
        if line.startswith("## "):
            cur = out.setdefault(line[3:].strip(), {"facts": {}, "notes": []})
            in_notes = False
        elif cur is not None and line.startswith("### "):
            in_notes = line[4:].strip().lower().startswith("note")
        elif cur is not None and line.startswith("- "):
            body = line[2:].strip()
            if in_notes:
                cur["notes"].append(body)
                continue
            k, _, v = body.partition(":")
            key = labels.get(k.strip().lower())
            v = v.strip()
            if key and v:
                if key in ("target_cpa", "target_roas", "budget", "margin", "vat"):
                    try:
                        v = float(v.replace(",", "").lstrip("$£€"))
                    except ValueError:
                        continue
                if key == "brand_terms":
                    v = brand_terms(v)
                cur["facts"][key] = v
    return out


def load_memory(root):
    """Bring ppcio-memory.md into a fresh sandbox: write each account's profile and notes once."""
    loaded = []
    for f in memory_files(root):
        for name, m in parse_memory(f.read_text(encoding="utf-8", errors="ignore")).items():
            slug = slugify(name)
            pdir = root / ".ppcio" / "accounts" / slug
            prof_p = pdir / "profile.json"
            prof = read_json(prof_p) or {"name": name}
            for k, v in m["facts"].items():
                prof.setdefault(k, v)
            pdir.mkdir(parents=True, exist_ok=True)
            prof_p.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            if m["notes"]:
                notes_p = pdir / "notes.md"
                have = notes_p.read_text(encoding="utf-8").splitlines() if notes_p.exists() else []
                notes_p.write_text("\n".join(have + [n for n in m["notes"] if n not in have]) + "\n", encoding="utf-8")
            loaded.append((name, str(f)))
    return loaded


def kit_info():
    """core/kit.json, written by the chat-app pack: this kit's version and its latest changes."""
    return read_json(pathlib.Path(__file__).resolve().parent / "kit.json") or {}


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "0"))[:4]) or (0,)


def memory_kit_version(root):
    """The PPC.io version the owner's ppcio-memory.md was last written with, or None."""
    for f in memory_files(pathlib.Path(root)):
        m = re.search(r"^PPC\.io version:\s*([\d.]+)", f.read_text(encoding="utf-8", errors="ignore"), re.M)
        if m:
            return m.group(1)
    return None


def whats_new(old, kit=None):
    """Changelog lines newer than the version in memory. Empty when nothing changed or nothing is known."""
    kit = kit if kit is not None else kit_info()
    if not old or not kit.get("version") or _vtuple(kit["version"]) <= _vtuple(old):
        return []
    return [(c["version"], ln) for c in kit.get("changes", []) if _vtuple(c.get("version")) > _vtuple(old)
            for ln in c.get("lines", [])]


def write_memory(root, note=None, account=None, out=None):
    accts = picture(root)
    lines = ["# PPC.io memory", "",
             "Keep this file in your project's files. PPC.io reads it at the start of every chat, so it never",
             "asks for these again. It holds no Google Ads data, only the facts below and what was decided.", ""]
    ver = kit_info().get("version")
    if ver:
        lines[-1:-1] = [f"PPC.io version: {ver}"]
    today = datetime.date.today().isoformat()
    for a in accts:
        f = a["facts"]
        name = f.get("name") or a["slug"]
        lines.append(f"## {name}")
        for key, label in MEM_FIELDS:
            v = f.get(key)
            if v in (None, "", []):
                continue
            if key == "brand_terms":
                v = ", ".join(brand_terms(v))
            elif isinstance(v, float):
                v = show_money(v)
            lines.append(f"- {label}: {v}")
        notes_p = root / ".ppcio" / "accounts" / a["slug"] / "notes.md"
        notes = [n for n in (notes_p.read_text(encoding="utf-8").splitlines() if notes_p.exists() else []) if n.strip()]
        if note and (account is None or find(root, account) and find(root, account)["slug"] == a["slug"]):
            # The same finding from a rerun on the same exports is said once (6 Dec: one file held it 6 times).
            notes = [x for x in notes if x.split(": ", 1)[-1] != note]
            if " found:" in note:
                # One job's findings once a day: a second run of the same job (the 7-day view after the 90-day
                # one) replaces the first instead of adding a near copy (AX run 6, 7 Dec 2026).
                job_ = note.split(" found:")[0]
                notes = [x for x in notes if not (x.startswith(today) and x.split(": ", 1)[-1].split(" found:")[0] == job_)]
            notes.append(f"{today}: {note}")
            notes_p.parent.mkdir(parents=True, exist_ok=True)
            notes_p.write_text("\n".join(notes) + "\n", encoding="utf-8")
        if notes:
            lines += ["### Notes"] + [f"- {n}" for n in notes[-40:]]
        lines.append("")
    if out is None:
        base = next((pathlib.Path(d) for d in (os.environ.get("PPCIO_CHAT_OUT"), *CHAT_OUT)
                     if d and pathlib.Path(d).is_dir()), root)
        out = base / MEMORY_NAME
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def remembered_facts(root=".", account=None):
    """Facts for one account from the folder or ppcio-memory.md, for job scripts run without flags."""
    root = pathlib.Path(root)
    try:
        load_memory(root)
        a = find(root, account) if account else None
        if a is None:
            accts = picture(root)
            a = accts[0] if len(accts) == 1 else None
        # _account names whose facts these are, so a job can say so and refuse them for another account.
        return dict(a["facts"], _account=a.get("name") or a["facts"].get("name", "")) if a else {}
    except Exception:
        return {}


def _first_sentence(text, cap=280):
    """The finding's first sentence, whole. Cut only past cap, and then at a word, never mid-word (bench, 6 Dec)."""
    # The owner reads this file: a check's code name (ADS_COUNTS_MORE_THAN_CRM:) or a [TAG] is for scripts, not
    # people (buyer run on claude.ai, 7 Dec 2026), so it goes, and a code word left inside becomes plain words.
    t = re.sub(r"^\s*(\[[A-Z _-]+\]\s*|[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+:\s*|[A-Z]{4,}:\s*)+", "", str(text))
    t = re.sub(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", lambda m: m.group(0).replace("_", " ").lower(), t)
    t = re.split(r"(?<=[a-z0-9%)])\. ", t.strip(), maxsplit=1)[0].rstrip(".")
    t = t[:1].upper() + t[1:]
    return t if len(t) <= cap else t[:cap].rsplit(" ", 1)[0] + " ..."


def chat_autosave(root=".", account=None, facts=None, findings=None, job="check"):
    """Run at the end of a job script. In a chat app the sandbox forgets, so save the facts the script was
    given and the top findings to ppcio-memory.md now, in code, and print the closing instruction last,
    where the model reads it. On a computer (Claude Code, Codex) the work folder keeps .ppcio/, so it saves
    the same account picture there, so the next session does not ask again or guess (bench, 6 Dec)."""
    if os.environ.get("PPCIO_NO_MEMORY") == "1":  # tests that must not write into the repo
        return None
    chat = in_chat_app()
    root = pathlib.Path(root)
    facts = dict(facts or {})
    if facts.get("brand_terms"):
        # Scripts take --brand as a campaign-name pattern ("Brand") as well as brand words ("harbourline"). A
        # campaign marker is not a brand word: saving it named the account "Brand" (AX run, 7 Dec 2026).
        words = [w for w in brand_terms(facts["brand_terms"]) if w.lower().strip(" ^$()|.*") not in
                 ("brand", "branded", "brands", "tm", "br", "trademark", "")]
        facts["brand_terms"] = words or None
    try:
        load_memory(root)
        accts = picture(root)
        auto = False
        if account:
            name = account
        elif len(accts) == 1:
            name = accts[0]["facts"].get("name") or accts[0]["slug"]
        else:
            bt = brand_terms((facts or {}).get("brand_terms") or "")
            clean = re.sub(r"[\\^$()\[\]?*+.|{}]", "", bt[0]).strip() if bt else ""
            name, auto = (clean.title() or "My account"), True
        existing = find(root, name)
        slug = existing["slug"] if existing else slugify(name)
        p = root / ".ppcio" / "accounts" / slug / "profile.json"
        prof = read_json(p) or {"name": name}
        if auto and not existing:
            # One stand-in account at most: a second script run with other flags joins the first.
            stand = [a for a in accts if a["facts"].get("auto_named")]
            if stand:
                existing = stand[0]
                name = existing["facts"].get("name") or existing["slug"]
                slug = existing["slug"]
                p = root / ".ppcio" / "accounts" / slug / "profile.json"
                prof = read_json(p) or {"name": name}
        if auto and not existing:
            prof["auto_named"] = True  # account.py set "<real name>" adopts it, so memory holds one account
        if not existing:
            # Facts from a script's flags may be the agent's working values, not the owner's word (AX run, 7 Dec 2026:
            # a working target was saved as if confirmed). Shown as "(not confirmed)" until account.py set.
            prof["confirmed"] = False
        owner_set = prof.get("confirmed", True) is not False
        for k, v in (facts or {}).items():
            # A script's flags never overwrite what the owner confirmed with account.py set; they only fill gaps
            # (AX run 3, 7 Dec: a Monday check overwrote the service area the agent had just saved).
            if v not in (None, "", []) and not (owner_set and prof.get(k) not in (None, "", [])):
                prof[k] = v
                # A value a script ran with is a working value until the owner confirms it with set. It is kept,
                # marked per field, so the next job starts from it and still calls it an assumption (7 Dec 2026:
                # a guessed brand word read as confirmed after set confirmed other fields).
                if k not in ("name",):
                    prof["working"] = sorted(set(prof.get("working") or []) | {k})
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        old_ver = memory_kit_version(root)
        note = None
        if findings and prof.get("target_roas") not in (None, "", []):
            # A shop is judged on sales value: cost-per-conversion findings built on a count that may hold carts
            # mislead the next session (AX run 6: memory files carried "true Non-Brand CPA 30.61").
            findings = [f for f in findings if not re.search(r"\bCPA\b", str(f))]
        if findings:
            short = [_first_sentence(f) for f in findings[:4]]
            note = f"{job} found: " + "; ".join(short)
            if prof.get("currency") in (None, "", []):
                # A guessed "$" must not be saved as the account's money (bench rerun 2: a pound account kept "$").
                note = re.sub(r"\$(?=\d)", "", note)
        out = write_memory(root, note, name, out=None if chat else root / ".ppcio" / MEMORY_NAME)
    except Exception as e:  # memory must never break the job's own output
        print(f"\n(Memory not saved: {e})")
        return None
    shop = prof.get("target_roas") not in (None, "", [])  # a shop sells; a sale is the result, and it ships anywhere
    missing = [lbl for key, lbl in (("budget", "monthly budget"), ("label", "what counts as a real lead"),
                                    ("type", "business type"), ("currency", "currency"),
                                    ("area", "service area")) if prof.get(key) in (None, "", [])
               and not (shop and key in ("label", "area"))]
    me = f'python3 "{pathlib.Path(__file__).resolve()}"'
    if not chat:
        print(f"\n=== MEMORY ===\nSaved the account picture for {name} in {root.resolve() / '.ppcio'}."
              " The next job in this folder reads it and does not ask again."
              + ("" if owner_set else " These are WORKING values, marked 'not confirmed' until the owner says so;"
                 " the next job shows them that way. Nothing to undo."))
        if missing:
            print(f"Still missing: {', '.join(missing)}. Use working values in this answer and label them. Save only what"
                  f" the owner told you or confirms: {me} set \"{name}\""
                  + (' --currency "<sign>"' if "currency" in missing else "")
                  + (' --area "<where they serve>"' if "service area" in missing else "")
                  + (' --budget <monthly>' if "monthly budget" in missing else "")
                  + (' --label "<a real lead>"' if "what counts as a real lead" in missing else ""))
        return out
    news = whats_new(old_ver)
    if news:
        print(f"\n=== NEW VERSION: PPC.io {kit_info().get('version')} (their memory file was from {old_ver}) ===")
        print("Tell the owner once, in one line, the change that matters to them:")
        for v, ln in news[:6]:
            print(f"  {v}: {ln}")
    print("\n=== MEMORY (do this before you answer) ===")
    print(f"Saved {out}. Show it to the owner as a download and say once: keep it in a Project's files"
          " (make one if this chat is not in a Project), so the next chat knows the account without asking.")
    print("Add what the owner told you that this script could not see, then it rewrites the file:")
    print(f'  {me} set "{name}"' + (" --budget <monthly>" if "monthly budget" in missing else "")
          + (' --label "<a real lead>"' if "what counts as a real lead" in missing else "")
          + (' --type "<business>"' if "business type" in missing else "")
          + (' --currency "<sign, e.g. £>"' if "currency" in missing else "")
          + (' --area "<where they serve>"' if "service area" in missing else ""))
    print(f'  {me} memory --account "{name}" --note "<services they do not offer, advice they turned down>"')
    return out


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-") or "account"


def brand_terms(raw):
    """'clearflow, clearflw' or 'clearflow|clearflw' or a list -> ['clearflow', 'clearflw'].
    One parse for every tool: a list typed with spaces after commas used to match nothing."""
    if isinstance(raw, (list, tuple)):
        parts = raw
    else:
        parts = re.split(r"[,;|\n]+", str(raw or ""))
    out = []
    for p in parts:
        t = re.sub(r"\s+", " ", str(p)).strip().strip("\"'").lower()
        if t and t not in out:
            out.append(t)
    return out


def clean_cid(cid):
    return re.sub(r"\D", "", str(cid or ""))


def read_json(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a missing or broken file is "not there"
        return None


def profiles(root):
    out = {}
    for p in sorted((root / ".ppcio" / "accounts").glob("*/profile.json")):
        d = read_json(p)
        if isinstance(d, dict):
            out[p.parent.name] = d
    return out


def live_pulls(root):
    out = []
    base = root / "data" / "live"
    for meta_p in sorted(base.glob("*/sync_meta.json")):
        m = read_json(meta_p) or {}
        m["_dir"] = str(meta_p.parent)
        out.append(m)
    return out


def age_days(date_to, today=None):
    try:
        d = datetime.date.fromisoformat(str(date_to)[:10])
    except ValueError:
        return None
    return ((today or datetime.date.today()) - d).days


def picture(root, today=None):
    """Every account the folder knows: its confirmed facts, its live data and what is missing."""
    profs = profiles(root)
    pulls = live_pulls(root)
    used = set()
    accounts = []

    def find_pull(prof):
        cid = clean_cid(prof.get("customer_id"))
        for i, m in enumerate(pulls):
            if cid and clean_cid(m.get("customer_id")) == cid:
                return i, m
        for i, m in enumerate(pulls):
            if slugify(m.get("account_name")) == slugify(prof.get("name")):
                return i, m
        return None, None

    for slug, prof in profs.items():
        i, m = find_pull(prof)
        if i is not None:
            used.add(i)
        accounts.append(_entry(root, slug, prof, m, today, confirmed=prof.get("confirmed", True) is not False
                               and not prof.get("working")))
    for i, m in enumerate(pulls):
        if i not in used:
            name = m.get("account_name") or clean_cid(m.get("customer_id")) or "Live account"
            accounts.append(_entry(root, slugify(name), {"name": name, "customer_id": m.get("customer_id", "")}, m, today, confirmed=False))
    return accounts


def _entry(root, slug, prof, pull, today, confirmed=True):
    facts = dict(prof)
    if pull:
        facts.setdefault("customer_id", pull.get("customer_id", ""))
        if not facts.get("currency") and pull.get("currency_code"):
            facts["currency"] = CURRENCY.get(pull["currency_code"], pull["currency_code"] + " ")
    live = None
    if pull:
        d = pathlib.Path(pull["_dir"])
        files = {k: str(d / f"{k}.csv") for k in LIVE_FILES if (d / f"{k}.csv").exists()}
        a = age_days(pull.get("date_to"), today)
        live = {"dir": pull["_dir"], "date_from": pull.get("date_from", ""), "date_to": pull.get("date_to", ""),
                "synced_at": pull.get("synced_at", ""), "age_days": a, "stale": a is None or a > 2,
                "files": files, "warnings": pull.get("warnings", [])}
    mem = read_json(root / ".ppcio" / "memory" / f"{slug}.json") or {}
    ctx = root / ".ppcio" / "accounts" / slug / "context.md"
    missing = []
    if not ctx.exists():
        missing.append("business context (ppc-business-profiler)")
    if not confirmed:
        missing.append("confirmed facts (run set)")
    if not facts.get("brand_terms"):
        missing.append("brand words")
    if not facts.get("type"):
        missing.append("business type")
    if facts.get("type") == "ecommerce":
        if not facts.get("target_roas"):
            missing.append("target return on ad spend")
    elif not facts.get("target_cpa"):
        missing.append("target cost per lead")
    if not facts.get("budget"):
        missing.append("monthly budget")
    if not live:
        missing.append("live data (connect-data-sources)")
    elif live["stale"]:
        missing.append(f"fresh data (last day pulled is {live['date_to'] or 'unknown'})")
    notes_p = root / ".ppcio" / "accounts" / slug / "notes.md"
    notes = [n for n in notes_p.read_text(encoding="utf-8").splitlines() if n.strip()] if notes_p.exists() else []
    return {"slug": slug, "confirmed": confirmed, "facts": facts, "live": live, "notes": notes,
            "context": str(ctx) if ctx.exists() else "",
            "memory": {"tracking_broken": bool(mem.get("tracking_broken")),
                       "rejected_advice": len(mem.get("rejected_advice") or []),
                       "updated_at": mem.get("updated_at", "")} if mem else None,
            "missing": missing}


def find(root, name):
    accts = picture(root)
    key = slugify(name)
    cid = clean_cid(name)
    for a in accts:
        if a["slug"] == key or (cid and clean_cid(a["facts"].get("customer_id")) == cid) \
                or slugify(a["facts"].get("name")) == key:
            return a
    return None


def money(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    return f"{f:g}"


def show_money(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    return f"{f:,.0f}" if f == int(f) else f"{f:,.2f}"


def singular(word):
    w = str(word or "result").strip()
    if w.endswith("ies"):
        return w[:-3] + "y"
    return w[:-1] if w.endswith("s") and not w.endswith("ss") else w


def flags_for(a, script):
    f = a["facts"]
    brand = ", ".join(brand_terms(f.get("brand_terms")))
    live = a.get("live") or {}
    files = live.get("files") or {}
    out = []

    def add(flag, val):
        if val not in (None, "", []):
            out.extend([flag, str(val)])

    if script == "build_facts":
        add("--daily", files.get("campaigns_daily"))
        add("--search-terms", files.get("search_terms"))
        add("--client", f.get("name"))
        add("--type", f.get("type"))
        add("--brand", brand)
        add("--budget", money(f.get("budget")))
        add("--target-cpa", money(f.get("target_cpa")))
        add("--target-roas", money(f.get("target_roas")))
        add("--currency", f.get("currency"))
        add("--conversion-label", f.get("label"))
    elif script == "live_to_report":
        add("--live-dir", live.get("dir"))
        add("--client", f.get("name"))
        add("--currency", f.get("currency"))
        add("--label", f.get("label"))
        add("--brand-terms", brand)
        add("--brand-json", f.get("brand_json"))
    elif script == "ops_engine":
        add("--account", f.get("name"))
        add("--target-cpa", money(f.get("target_cpa")))
        add("--brand", brand)
        add("--currency", f.get("currency"))
    elif script == "shop_profit":
        add("--margin", f.get("margin"))
        add("--vat", f.get("vat"))
        add("--brand", brand)
        add("--target-roas", money(f.get("target_roas")))
        add("--currency", f.get("currency"))
    elif script in ("weekly_triage", "audit_engine", "lag_check", "budget_plan", "st_miner"):
        # The Monday check, the audit, the lag check, the budget plan and the search terms miner (AX run, 7 Dec 2026:
        # agents asked for these and got build_facts's flags instead).
        if script in ("weekly_triage", "audit_engine", "lag_check"):
            add("--brand", "|".join(re.escape(x) for x in brand_terms(f.get("brand_terms"))) or None)
        if script != "budget_plan":
            add("--target-cpa", money(f.get("target_cpa")))
            if script != "lag_check":
                add("--target-roas", money(f.get("target_roas")))
        if script in ("weekly_triage", "budget_plan", "lag_check"):
            add("--currency", f.get("currency"))
        if script == "weekly_triage":
            add("--budget", money(f.get("budget")))
            add("--margin", f.get("margin"))
            add("--vat", f.get("vat"))
            add("--account", f.get("name"))
            add("--targets", f.get("targets"))
        if script == "budget_plan":
            add("--monthly", money(f.get("budget")))
    elif script == "auto_audit":
        add("--brand-json", f.get("brand_json"))
    else:
        raise SystemExit(f"No flag map for {script}. Known: build_facts, live_to_report, ops_engine, auto_audit, weekly_triage,"
                         " audit_engine, lag_check, budget_plan, st_miner, shop_profit.")
    return " ".join(shlex.quote(x) for x in out)


def describe(a):
    f = a["facts"]
    cur = f.get("currency", "")
    lines = [f"{f.get('name') or a['slug']}" + (f" ({f['customer_id']})" if f.get("customer_id") else "")]
    facts = []
    if f.get("type"):
        kind = {"lead_gen": "lead gen", "ecommerce": "online shop", "saas": "software sign-ups"}.get(f["type"], f["type"])
        # Say the saved label too: "Facts: leads" after --label bookings read as if the label was lost (AX run).
        facts.append(kind + (f", a result is {f['label']}" if f.get("label") else ""))
    if f.get("brand_terms"):
        facts.append("brand words: " + ", ".join(brand_terms(f["brand_terms"])))
    if f.get("target_cpa"):
        facts.append(f"target {cur}{show_money(f['target_cpa'])} per {singular(f.get('label'))}")
    if f.get("target_roas"):
        facts.append(f"target {money(f['target_roas'])}x return on ad spend")
    if f.get("targets"):
        facts.append(f"per-service targets {f['targets']} (pass --targets)")
    if f.get("budget"):
        facts.append(f"budget {cur}{show_money(f['budget'])} a month")
    if facts:
        lines.append("  Facts: " + "; ".join(facts) + (" (not confirmed)" if f.get("confirmed") is False else ""))
    wk = [FACT_LABELS.get(k, k) for k in (f.get("working") or []) if f.get(k) not in (None, "", [])]
    if wk:
        lines.append("  Working values, not confirmed by the owner: " + ", ".join(wk) + ". Use them and call them"
                     " assumptions in the answer. When the owner confirms one, run set with it.")
    live = a.get("live")
    if live:
        age = live["age_days"]
        when = "unknown age" if age is None else ("up to yesterday" if age <= 1 else f"{age} days old")
        lines.append(f"  Live data: {live['date_from']} to {live['date_to']} ({when}); " + ", ".join(sorted(live["files"])) )
        for w in live.get("warnings") or []:
            lines.append(f"  Warning from the pull: {w}")
    if a.get("context"):
        lines.append(f"  Business context: {a['context']} (read it before judging any search, page or offer)")
    mem = a.get("memory")
    if mem:
        if mem["tracking_broken"]:
            lines.append("  Memory: tracking marked BROKEN. Fix tracking before any bid, keyword or budget change.")
        if mem["rejected_advice"]:
            lines.append(f"  Memory: {mem['rejected_advice']} piece(s) of advice the owner turned down. Read them before advising.")
    for n in (a.get("notes") or [])[-8:]:
        lines.append(f"  Noted: {n}")
    if a["missing"]:
        lines.append("  Missing: " + "; ".join(a["missing"]))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="The shared account picture for every PPC.io tool.")
    ap.add_argument("--root", default=".", help="The work folder (default: the current folder)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ps = sub.add_parser("status")
    ps.add_argument("--json", action="store_true")
    pset = sub.add_parser("set")
    pset.add_argument("account")
    pset.add_argument("--brand", default=None, help="Brand words, comma separated")
    pset.add_argument("--type", choices=TYPES, default=None)
    pset.add_argument("--target-cpa", type=float, default=None)
    pset.add_argument("--target-roas", type=float, default=None)
    pset.add_argument("--budget", type=float, default=None, help="Monthly budget")
    pset.add_argument("--currency", default=None, help="Symbol, e.g. £")
    pset.add_argument("--label", default=None, help="What a conversion is: enquiries, bookings, orders")
    pset.add_argument("--customer-id", default=None)
    pset.add_argument("--brand-json", default=None, help="The brand profile for reports (inputs/brand.json)")
    pset.add_argument("--website", default=None)
    pset.add_argument("--area", default=None, help="Where they sell or serve, e.g. Bath and the Cotswolds")
    pset.add_argument("--margin", type=float, default=None, help="Gross margin as a share, e.g. 0.4 (shops)")
    pset.add_argument("--targets", default=None, help="Targets per service when the owner gives more than one,"
                      " e.g. 'Implants=250, Emergency=90'. A campaign whose name holds the word uses that target.")
    pset.add_argument("--vat", type=float, default=None, help="VAT inside the conversion value, e.g. 0.2; 0 if none")
    pf = sub.add_parser("flags")
    pf.add_argument("account")
    pf.add_argument("--for", dest="script", required=True)
    pl = sub.add_parser("files")
    pl.add_argument("account")
    pm = sub.add_parser("memory")
    pm.add_argument("--note", default=None, help="A dated line to keep: a finding, a decision, advice turned down")
    pm.add_argument("--account", default=None)
    pm.add_argument("--out", default=None)
    pm.add_argument("--currency", default=None, help="Symbol the account bills in, e.g. £; saved as a fact")
    pm.add_argument("--area", default=None, help="Where they sell or serve; saved as a fact")
    args = ap.parse_args()
    root = pathlib.Path(args.root).resolve()

    if args.cmd == "status":
        loaded = load_memory(root)
        accts = picture(root)
        if in_chat_app() and not args.json:
            print("CHAT APP: this sandbox forgets between chats.\n"
                  "- Live data first: if the app has a Google Ads connector or Google Drive with the PPC.io folder,"
                  " read the account as core/LIVE-DATA.md says before asking for any export. If neither is there,"
                  " load connect-data-sources: it prepares the PPC.io Google Ads script and the owner pastes it once.\n"
                  "- Memory: " + ("read " + ", ".join(sorted({f for _, f in loaded})) + "; use it and do not ask again."
                                  if loaded else "no ppcio-memory.md in the project files or uploads.") +
                  " After the job run: account.py memory --note \"<what was found or decided>\" and give the file"
                  " it writes. The first time, tell the owner once to keep it in a Project's files (make one if this chat is not in a Project).\n")
        if args.json:
            print(json.dumps(accts, indent=2))
            return 0
        if not accts:
            print("NO ACCOUNTS: this folder has no account picture yet. Do not stop to ask. Work the facts out from the"
                  " exports (brand words from the brand campaign's search terms, currency from the cost column, a working"
                  " target from the account's own non-brand cost per result), label them as assumptions in the"
                  " answer, and ask at most 3 questions at the end. When the owner confirms a fact, save it with:"
                  " account.py set \"<account>\" --brand ... --target-cpa ...")
            return 0
        print("\n\n".join(describe(a) for a in accts))
        return 0

    if args.cmd == "set":
        existing = find(root, args.account)
        slug = existing["slug"] if existing else slugify(args.account)
        p = root / ".ppcio" / "accounts" / slug / "profile.json"
        if not existing:
            # A job script saved this account under a stand-in name; the owner's name replaces it.
            stand_in = [a for a in picture(root) if a["facts"].get("auto_named")]
            if len(stand_in) == 1:
                old_dir = root / ".ppcio" / "accounts" / stand_in[0]["slug"]
                if not p.parent.exists():
                    old_dir.rename(p.parent)
        prof = read_json(p) or {"name": args.account}
        # Any other stand-in left by a job script folds into this account, so memory holds one picture
        # (AX run 6, 7 Dec 2026: the buyer's memory file held "Harbourline Outdoor" and a copy as "My account").
        notes_here = p.parent / "notes.md"
        for a in picture(root):
            if a["facts"].get("auto_named") and a["slug"] != slug:
                d_ = root / ".ppcio" / "accounts" / a["slug"]
                old_n = (d_ / "notes.md").read_text(encoding="utf-8").splitlines() if (d_ / "notes.md").exists() else []
                have = notes_here.read_text(encoding="utf-8").splitlines() if notes_here.exists() else []
                add = [n for n in old_n if n.strip() and n not in have]
                if add:
                    notes_here.parent.mkdir(parents=True, exist_ok=True)
                    notes_here.write_text("\n".join(have + add) + "\n", encoding="utf-8")
                for k_, v_ in a["facts"].items():
                    if k_ not in ("name", "auto_named", "confirmed", "slug", "working") and prof.get(k_) in (None, "", []):
                        prof[k_] = v_
                        if k_ in FACT_KEYS:
                            prof["working"] = sorted(set(prof.get("working") or []) | {k_})
                import shutil
                shutil.rmtree(d_, ignore_errors=True)
        prof["name"] = args.account
        prof.pop("auto_named", None)
        was_unconfirmed = prof.get("confirmed") is False
        prof.pop("confirmed", None)
        given = set()
        for k, v in (("brand_terms", brand_terms(args.brand) if args.brand is not None else None), ("type", args.type),
                     ("target_cpa", args.target_cpa), ("target_roas", args.target_roas), ("budget", args.budget),
                     ("currency", args.currency), ("label", args.label),
                     ("customer_id", clean_cid(args.customer_id) if args.customer_id else None),
                     ("brand_json", str(pathlib.Path(args.brand_json).resolve()) if args.brand_json else None),
                     ("website", args.website), ("area", args.area), ("margin", args.margin), ("vat", args.vat),
                     ("targets", args.targets)):
            if v is not None:
                prof[k] = v
                given.add(k)
        # The owner's word stands behind the fields given here, and only those. A field a script saved before
        # stays a working value until set names it.
        working = set(prof.get("working") or [])
        if was_unconfirmed:
            working |= {k_ for k_ in FACT_KEYS if prof.get(k_) not in (None, "", [])}
        working -= given
        if working:
            prof["working"] = sorted(working)
        else:
            prof.pop("working", None)
        if existing and not existing["confirmed"]:
            prof.setdefault("customer_id", existing["facts"].get("customer_id", ""))
        prof["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("SAVED:\n" + describe(find(root, args.account) or _entry(root, slug, prof, None, None)))
        # Keep every memory file in the folder in step with the saved facts (AX runs, 7 Dec 2026: the buyer's
        # ppcio-memory.md still showed a stand-in "My account" after the owner's name was saved).
        for mp in (root / ".ppcio" / MEMORY_NAME, root / MEMORY_NAME):
            if mp.exists():
                try:
                    write_memory(root, None, args.account, out=mp)
                except Exception as e:
                    print(f"(Memory file {mp} not refreshed: {e})")
        return 0

    if args.cmd == "memory":
        load_memory(root)
        accts = picture(root)
        target = find(root, args.account) if args.account else (accts[0] if len(accts) == 1 else None)
        if target:
            # One command saves the note and the facts the model worked out, so none is left in prose (bench rerun 3).
            pp = root / ".ppcio" / "accounts" / target["slug"] / "profile.json"
            prof = read_json(pp) or {"name": target["facts"].get("name") or target["slug"]}
            before = dict(prof)
            for k, v in (("currency", args.currency), ("area", args.area)):
                if v and prof.get(k) != v.strip():
                    prof[k] = v.strip()
                    # What the model worked out is a working value; set confirms it when the owner says so.
                    prof["working"] = sorted(set(prof.get("working") or []) | {k})
            if args.currency:
                prof.pop("currency_from", None)
            # A currency the model will not save itself comes from the area when it names one country (rerun 4).
            guess = None if prof.get("currency") else currency_from_area(prof.get("area"))
            if guess:
                prof["currency"], prof["currency_from"] = guess, "area"
                prof["working"] = sorted(set(prof.get("working") or []) | {"currency"})
                print(f"KEPT AS A WORKING VALUE: currency {guess}, from the service area ({prof.get('area')})."
                      " Call it an assumption in the answer, like any working value; it is confirmed when the owner"
                      " says so and you run set --currency.")
            if prof != before:
                pp.parent.mkdir(parents=True, exist_ok=True)
                pp.write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        note = args.note
        if note:
            # The script dates every note; a date the model typed as well would be said twice.
            note = re.sub(r"^\s*\d{4}-\d{2}-\d{2}\s*[:\-]\s*", "", note).strip() or None
        chat = in_chat_app()
        out = write_memory(root, note, args.account, args.out or (None if chat else root / ".ppcio" / MEMORY_NAME))
        if not chat and not args.out:
            # On a computer the root copy is the one a person opens; keep it the same as .ppcio's.
            twin = root / MEMORY_NAME
            twin.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"MEMORY: wrote {out} and the copy the owner opens, {twin}. Both stay in this folder; nothing to download.")
        else:
            print(f"MEMORY: wrote {out}. Give it to the owner as a download; it belongs in the project's files.")
        t = find(root, args.account) if args.account else (picture(root)[0] if len(picture(root)) == 1 else None)
        if t and not t["facts"].get("currency"):
            print("NOT SAVED: currency. If you know it, run this again with --currency \"<sign>\" so the next session"
                  " does not guess. A note that says \"assumed\" does not count.")
        return 0

    a = find(root, args.account)
    if not a:
        print(f"NOT FOUND: no account called {args.account} here. Run: account.py status")
        return 1
    if args.cmd == "flags":
        print(flags_for(a, args.script))
        return 0
    if args.cmd == "files":
        for k, v in sorted(((a.get("live") or {}).get("files") or {}).items()):
            print(f"{k} {v}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
