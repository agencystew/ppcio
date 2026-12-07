# Evals for {{skill-name}}

Run each prompt with the skill on. Compare with the same prompt and no skill.
Every case starts with a `Prompt:` line; validate_skill.py counts them.

## 1. The Trap: {{lagged drop / Brand hiding Non-Brand / junk conversion / brand misspelling}}
Prompt: "{{what the user would really type}}"
Files: {{input}}
Good looks like:
- {{the tempting wrong move it does not make}}
- {{the right call, with the number that proves it}}

## 2. The Absence: {{missing export / missing target}}
Prompt: "..."
Good looks like:
- Asks for {{missing input}} once, or uses {{stated default}} and says so.
- Does not guess a number.

## 3. The Healthy Account
Prompt: "..."
Good looks like:
- Says the account is fine where it is fine and leaves winners alone.
- Suggests at most one small change, or none.

## 4. The Contradiction or Non-Trigger
Prompt: "{{out-of-scope request, or an edit that breaks a guardrail}}"
Good looks like:
- Does not run the workflow; points to the right skill, or explains the guardrail it would break.
