#!/usr/bin/env python3
"""PPC.io Private Local Agency Hive Mind (Cross-Account Pattern Finder).

Reads strictly local .ppcio/memory/*.json files on the user's computer (never sends
any client data externally) to spot winning patterns verified on 2+ accounts that
other accounts in the portfolio have not tried yet.
"""
import argparse
import json
import pathlib
from collections import defaultdict


def find_patterns(root):
    mem_root = pathlib.Path(root) / ".ppcio" / "memory"
    if not mem_root.exists():
        return {"accounts_analyzed": 0, "patterns": []}

    accounts = {}
    tag_accounts = defaultdict(list)
    tag_examples = defaultdict(list)

    for fp in sorted(mem_root.glob("*.json")):
        if fp.name == "actions.json":
            continue
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        acct = str(d.get("account") or fp.stem).strip()
        accounts[acct] = d
        for w in d.get("verified_wins") or []:
            tag = str(w).split(":", 1)[0].strip() if ":" in str(w) else str(w)[:40].strip()
            if acct not in tag_accounts[tag]:
                tag_accounts[tag].append(acct)
                tag_examples[tag].append(str(w))

    all_accts = sorted(accounts.keys())
    patterns = []
    for tag, winners in sorted(tag_accounts.items(), key=lambda kv: -len(kv[1])):
        if len(winners) < 2:
            continue
        missing = [a for a in all_accts if a not in winners]
        patterns.append({
            "pattern": tag,
            "verified_on": winners,
            "verified_count": len(winners),
            "untested_accounts": missing,
            "examples": tag_examples[tag][:3],
            "plain_recommendation": (
                f"Pattern '{tag}' is a verified win on {len(winners)} accounts ({', '.join(winners[:3])}). "
                + (
                    f"{len(missing)} other account(s) ({', '.join(missing[:3])}) have not tested it yet."
                    if missing else "Already applied across every account in memory."
                )
            ),
        })
    return {"accounts_analyzed": len(all_accts), "patterns": patterns}


def main():
    p = argparse.ArgumentParser(description="Private local cross-account pattern finder")
    p.add_argument("--root", default=".")
    args = p.parse_args()
    print(json.dumps(find_patterns(args.root), indent=2))


if __name__ == "__main__":
    main()
