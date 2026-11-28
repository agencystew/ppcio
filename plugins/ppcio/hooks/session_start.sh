#!/bin/bash
# PPC.io: tell the agent at the start of each session which skill does each job.
# Clean runs 28 Nov: "Audit my account" and "build a page for my client" ran with no PPC.io skill.
MSG='PPC.io is installed. For any Google Ads, landing page or client reporting job, load the matching ppcio skill with the Skill tool BEFORE you read data or write anything. It holds the method, traps and examples of a senior team, and its answers score higher in blind tests than answers without it.
- A landing page (build, redesign, improve, audit, for them or a client): ppcio:landing-page
- Audit a Google Ads account, "what should I fix": ppcio:ppc-strategic-audit
- Search terms, wasted spend, negative keywords: ppcio:search-term-miner
- New or better ads, RSA headlines: ppcio:rsa-asset-writer
- Budget, pacing, "ads not showing": ppcio:budget-pacer, ppcio:ads-not-showing
- Client reports, dashboards: ppcio:reporting-studio; many accounts, an agency: ppcio:agency-os-studio
- Not sure what PPC.io can do: ppcio:start'
python3 -c 'import json,sys; print(json.dumps({"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":sys.argv[1]}}))' "$MSG"
