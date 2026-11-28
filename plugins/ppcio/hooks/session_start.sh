#!/bin/bash
# PPC.io: tell the agent at the start of each session which skill does each job.
# Clean runs 28 Nov: "Audit my account" and "build a page for my client" ran with no PPC.io skill.
MSG='PPC.io is installed (24 pre-trained specialist agents, 3 closed-loop 4-version Studios, 44 workflows, 23 deterministic engines). For any paid-search, CRO, landing page, reporting, MER/CFO, CRM lead-quality, or agency ops job, load the matching ppcio skill with the Skill tool BEFORE reading data or writing anything. Blind head-to-head tests prove skill-backed runs outperform plain AI by +1.8 to +2.0 points.
- Landing page (audit, rebuild, improve, new offer, A/B variants, agency batch): ppcio:landing-page
- Client reporting, TapClicks/Swydo/Looker replacement, $0/mo client portal (or instant real-brand demo without a CSV): ppcio:reporting-studio
- Multi-account agency ops, Monday triage, internal audit workbench, Pre-Flight Rollback CSVs (or instant MCC demo): ppcio:agency-os-studio
- Cross-channel Google + Meta MER, attribution over-claim gap, nCAC, Meta-to-Brand halo, CFO profit P&L: ppcio:cross-channel-mer-cfo
- CRM lead quality, junk-lead traps, Cost/SQL, GCLID Offline Conversion (OCT) values & CSV: ppcio:lead-gen-quality
- Deep single-account Google Ads audit / "what should I fix": ppcio:ppc-strategic-audit
- Performance Max incremental ROAS / CFO P&L check: ppcio:pmax-health-check
- Search terms, wasted spend, negative keyword simulation: ppcio:search-term-miner
- New or better RSAs / ad headlines (30/90-char lint): ppcio:rsa-asset-writer
- Quality Score repair / CPC spikes & bidding strategy: ppcio:quality-score-repair, ppcio:bidding-strategy-decision-tree
- Budget pacing, conversion lag, "ads not showing": ppcio:budget-pacer, ppcio:conversion-lag-check, ppcio:ads-not-showing
- New-business audit pitch deck: ppcio:google-ads-audit-sales-presentation
- Connect Google Ads, GA4, Microsoft Clarity, or Meta Ads read-only: ppcio:connect-data-sources
- Not sure what PPC.io can do or activating a licence: ppcio:start'
python3 -c 'import json,sys; print(json.dumps({"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":sys.argv[1]}}))' "$MSG"
