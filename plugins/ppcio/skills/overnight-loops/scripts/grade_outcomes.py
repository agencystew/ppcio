#!/usr/bin/env python3
"""PPC.io 14-Day Self-Grading Memory Loop.

Logs every approved change with its exact baseline metrics and undo file, then
grades it 14 days later against real post-change results:
- VERIFIED_WIN: lifts conversion rate / lowers CPA / improves ROAS -> saves winning pattern
- NEEDS_ROLLBACK: hurts performance beyond guardrail -> auto-queues a 1-Click Undo card
  directly into .ppcio/loops/inbox.json and saves a permanent do-not-repeat rule
- WAITING_ON_DATA: respects conversion lag and low sample size (< 5 conversions)
"""
import argparse
import datetime
import json
import pathlib


def mem_dir(root):
    d = pathlib.Path(root) / ".ppcio" / "memory"
    d.mkdir(parents=True, exist_ok=True)
    return d


def actions_path(root):
    return mem_dir(root) / "actions.json"


def load_actions(root):
    p = actions_path(root)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def save_actions(root, items):
    actions_path(root).write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")


def log_action(root, account, title, change_type, baseline_cpa=0.0, baseline_cvr=0.0, baseline_roas=0.0, rollback_path="", pattern_tag="", approved_at=None, grade_days=14):
    items = load_actions(root)
    ts = approved_at or datetime.datetime.utcnow().date().isoformat()
    due = (datetime.date.fromisoformat(ts[:10]) + datetime.timedelta(days=grade_days)).isoformat()
    entry = {
        "id": f"act-{len(items) + 1:04d}",
        "account": account,
        "title": title,
        "change_type": change_type,
        "pattern_tag": pattern_tag or change_type,
        "approved_at": ts,
        "grade_due_at": due,
        "baseline": {
            "cpa": round(float(baseline_cpa or 0), 2),
            "cvr": round(float(baseline_cvr or 0), 2),
            "roas": round(float(baseline_roas or 0), 2),
        },
        "rollback_path": rollback_path,
        "grade_status": "PENDING",
        "grade_note": "",
    }
    items.append(entry)
    save_actions(root, items)
    return entry


def queue_inbox_card(root, card):
    lp = pathlib.Path(root) / ".ppcio" / "loops"
    lp.mkdir(parents=True, exist_ok=True)
    ip = lp / "inbox.json"
    if ip.exists():
        inbox = json.loads(ip.read_text(encoding="utf-8"))
    else:
        inbox = {"role": "solo", "is_demo": False, "headline": "14-Day Self-Grade Update", "cards": []}
    cards = [c for c in (inbox.get("cards") or []) if c.get("id") != card["id"]]
    cards.insert(0, card)
    inbox["cards"] = cards
    ip.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")


def record_account_memory_note(root, account, key, note):
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in account).strip("-") or "account"
    mp = mem_dir(root) / f"{slug}.json"
    data = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {"account": account, "verified_wins": [], "rejected_advice": []}
    lst = data.setdefault(key, [])
    if note not in lst:
        lst.append(note)
    mp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def grade_action(root, action_id, post_cpa=0.0, post_cvr=0.0, post_roas=0.0, post_conversions=0, as_of=None):
    items = load_actions(root)
    today = datetime.date.fromisoformat(as_of[:10]) if as_of else datetime.date.today()
    target = next((x for x in items if x["id"] == action_id), None)
    if not target:
        raise ValueError(f"Action {action_id} not found")

    due = datetime.date.fromisoformat(target["grade_due_at"][:10])
    if today < due or int(post_conversions) < 5:
        target["grade_status"] = "WAITING_ON_DATA"
        target["grade_note"] = (
            f"Waiting for 14-day window ({target['grade_due_at']}) and at least 5 real conversions "
            f"(currently {post_conversions}) so conversion lag does not trigger a false alarm."
        )
        save_actions(root, items)
        return target

    b = target["baseline"]
    deltas = []
    verdict = "NEUTRAL"

    if b["cpa"] > 0 and post_cpa > 0:
        pct = round(((post_cpa - b["cpa"]) / b["cpa"]) * 100.0, 1)
        deltas.append(f"CPA ${b['cpa']:.2f} -> ${post_cpa:.2f} ({pct:+.1f}%)")
        if pct <= -10.0:
            verdict = "VERIFIED_WIN"
        elif pct >= 15.0:
            verdict = "NEEDS_ROLLBACK"
    elif b["cvr"] > 0 and post_cvr > 0:
        pct = round(((post_cvr - b["cvr"]) / b["cvr"]) * 100.0, 1)
        deltas.append(f"CVR {b['cvr']:.2f}% -> {post_cvr:.2f}% ({pct:+.1f}%)")
        if pct >= 12.0:
            verdict = "VERIFIED_WIN"
        elif pct <= -15.0:
            verdict = "NEEDS_ROLLBACK"
    elif b["roas"] > 0 and post_roas > 0:
        pct = round(((post_roas - b["roas"]) / b["roas"]) * 100.0, 1)
        deltas.append(f"ROAS {b['roas']:.2f}x -> {post_roas:.2f}x ({pct:+.1f}%)")
        if pct >= 12.0:
            verdict = "VERIFIED_WIN"
        elif pct <= -15.0:
            verdict = "NEEDS_ROLLBACK"

    summary_delta = "; ".join(deltas) or "Evaluated against 14-day baseline"
    target["grade_status"] = verdict
    target["graded_at"] = today.isoformat()
    target["post"] = {"cpa": post_cpa, "cvr": post_cvr, "roas": post_roas, "conversions": int(post_conversions)}
    target["grade_note"] = summary_delta
    save_actions(root, items)

    now_iso = datetime.datetime.utcnow().isoformat() + "Z"
    if verdict == "NEEDS_ROLLBACK":
        record_account_memory_note(root, target["account"], "rejected_advice", f"Avoid repeating '{target['title']}' ({summary_delta}).")
        queue_inbox_card(root, {
            "id": f"grade-rb-{target['id']}",
            "account": target["account"],
            "priority": "urgent",
            "category": "14-Day Self-Grade -> Undo Ready",
            "title": f"{target['account']}: '{target['title']}' hurt results ({summary_delta})",
            "summary": "Your 14-day self-grading check caught a regression after lag settled. Approve below to download the 1-Click Undo file and lock this lesson into account memory.",
            "impact_label": "Undo ready",
            "recommended_action": "Approve 1-Click Undo to restore the previous winning setup.",
            "safety_note": "Permanent rule saved so this move is not suggested again here.",
            "rollback_path": target.get("rollback_path") or "",
            "status": "pending",
            "loop_id": "self_grade",
            "created_at": now_iso,
        })
    elif verdict == "VERIFIED_WIN":
        record_account_memory_note(root, target["account"], "verified_wins", f"{target['pattern_tag']}: {target['title']} ({summary_delta})")
        queue_inbox_card(root, {
            "id": f"grade-win-{target['id']}",
            "account": target["account"],
            "priority": "win",
            "category": "14-Day Self-Grade -> Verified Win",
            "title": f"{target['account']}: '{target['title']}' worked ({summary_delta})",
            "summary": "Verified 14 days later on real post-lag conversions. Saved to your local playbook so future audits protect it and similar accounts can test the same pattern.",
            "impact_label": "Verified Win",
            "recommended_action": "Keep live (saved to institutional memory).",
            "safety_note": "Protected as a verified winner.",
            "status": "pending",
            "loop_id": "self_grade",
            "created_at": now_iso,
        })
    return target


def main():
    p = argparse.ArgumentParser(description="PPC.io 14-Day Self-Grading Memory Loop")
    sub = p.add_subparsers(dest="cmd", required=True)

    lg = sub.add_parser("log-action", help="Record an approved change with baseline metrics for 14-day grading")
    lg.add_argument("--root", default=".")
    lg.add_argument("--account", required=True)
    lg.add_argument("--title", required=True)
    lg.add_argument("--change-type", default="optimization")
    lg.add_argument("--pattern-tag", default="")
    lg.add_argument("--baseline-cpa", type=float, default=0.0)
    lg.add_argument("--baseline-cvr", type=float, default=0.0)
    lg.add_argument("--baseline-roas", type=float, default=0.0)
    lg.add_argument("--rollback-path", default="")
    lg.add_argument("--approved-at", default=None)

    gr = sub.add_parser("grade", help="Grade a logged change against post-change results")
    gr.add_argument("--root", default=".")
    gr.add_argument("--action-id", required=True)
    gr.add_argument("--post-cpa", type=float, default=0.0)
    gr.add_argument("--post-cvr", type=float, default=0.0)
    gr.add_argument("--post-roas", type=float, default=0.0)
    gr.add_argument("--post-conversions", type=int, default=0)
    gr.add_argument("--as-of", default=None)

    args = p.parse_args()
    if args.cmd == "log-action":
        res = log_action(
            args.root, args.account, args.title, args.change_type,
            args.baseline_cpa, args.baseline_cvr, args.baseline_roas,
            args.rollback_path, args.pattern_tag, args.approved_at,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "grade":
        res = grade_action(
            args.root, args.action_id,
            args.post_cpa, args.post_cvr, args.post_roas,
            args.post_conversions, args.as_of,
        )
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
