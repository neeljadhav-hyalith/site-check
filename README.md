# site-check

A Claude skill that checks your website after every upload: the files, the live page, and Google 2 days later. It catches the silent problems first: a missing analytics tag, a form that captures nothing, a page Google will not list. It reports 1 table, worst first, and fixes nothing without your yes.

Built by Neel Jadhav, Hyalith AI. More free tools: https://hyalith.ai/resources

## Install

**Claude Code:** copy this folder into `~/.claude/skills/site-check/` (or your project's `.claude/skills/`). Then ask Claude: "check the site".

**Claude.ai:** Settings > Capabilities > Skills > Upload skill, and upload a zip of this folder.

## Run the script on its own

Needs Python 3, no other installs.

```
python scripts/site_check.py path/to/your/site --analytics G-XXXXXXX --new /blog/new-post/
```

## What is inside

- `SKILL.md`: the instructions Claude follows: the order, the guardrails, the 3 checks, how to rank what it finds.
- `scripts/site_check.py`: the static sweep. Reads every `.html` file in the folder.

## Licence

MIT. Use it, change it, share it.
