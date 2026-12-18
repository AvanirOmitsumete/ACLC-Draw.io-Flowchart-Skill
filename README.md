# ACLC Drawio flowchart skill

Create, edit, check and protect **draw.io (`.drawio`) process flowcharts** in any project, so a team can change a flowchart without breaking it.

It is a set of small command-line tools plus a written rulebook. It works with any AI coding agent that can run shell commands (Claude Code, Codex CLI, Cursor, Aider, Gemini CLI and others), and a person can run the tools directly with no AI at all. The project's own language does not matter: it only reads `.drawio` files.

## What it does

- **Check** (`scripts/check.py`): renders every page in the real draw.io viewer and measures the actual arrows. It reports arrows through shapes, diagonals, Z-shaped bends, overlaps, labels touched by lines, text that does not fit, crowded labels, too-short arrows, shapes too close, decisions without exactly Yes/No, and more. It fails only on **new** problems (known ones live in a baseline file).
- **Guards:** fails if a page is saved compressed, if a second copy of the chart is out of date, or if any page or cell id disappeared compared with git `HEAD`.
- **Safe edit tools:** `shift.py` (open up space), `dbfix.py` (straight, parallel REQUEST/RESPONSE database arrows), `sync.py` (keep a second copy identical). They never write an empty or broken file and keep a backup.
- **Drift report** (`scripts/drift.py`): tells you which flowchart pages are out of date because the system's code changed, and who changed it (people or AI, git records both). Fails in a hook/CI if you want it enforced.
- **Outline to flowchart** (`scripts/outline.py`): write your system as plain text (`input:`, `process:`, `decision:` with `yes:`/`no:`, ...) and get a clean, ready-to-open draw.io file. Needs only Python. See `OUTLINE.md`; there is also a prompt you can give any AI to write the outline from your code.
- **Starter template** (`templates/starter.drawio`) and a **rulebook** (`SKILL.md` / `AGENTS.md`) for drawing a new flowchart.

## Requirements

Python 3, Node.js, a web browser such as Google Chrome, Microsoft Edge (already on Windows) or Brave (Firefox and Safari do not work). Only the optional visual check needs it, not making the chart. The tool finds the browser itself, or you can set `browserPath` in the config / `FC_BROWSER`, and internet access (the check loads the draw.io viewer from `viewer.diagrams.net`).

## Quick start: make a flowchart of your system

```
python scripts/outline.py examples/outlines/01-login.txt -o my-flowchart.drawio
```

Then open `my-flowchart.drawio` in draw.io (https://app.diagrams.net or the desktop app). Write your own outline by following `OUTLINE.md`. The check and the other tools below are optional extras for keeping a flowchart clean as a team.

## Install

```
git clone https://github.com/AvanirOmitsumete/ACLC-Draw.io-Flowchart-Skill.git
cd ACLC-Draw.io-Flowchart-Skill
npm install
```

Then, in **your** project root:

```
python /path/to/ACLC-Draw.io-Flowchart-Skill/scripts/init.py path/to/flowchart.drawio
python /path/to/ACLC-Draw.io-Flowchart-Skill/scripts/check.py
```

`init.py` writes `flowchart.config.json` (commit it). In draw.io desktop, untick **File > Properties > Compressed** so the tools can read the file.

### Use it with an AI agent

| Agent | How |
|---|---|
| Claude Code | copy this folder to `~/.claude/skills/drawio-flowchart/` (all projects) or `<project>/.claude/skills/` (one project). `SKILL.md` loads automatically. |
| Codex CLI and others that read `AGENTS.md` | copy `AGENTS.md` into your project (or reference it), and point it at the `scripts/` folder. |
| Cursor / other tools | add the contents of `AGENTS.md` to the tool's rules file. |
| No AI | run the commands in `AGENTS.md` yourself. |

## Config

`flowchart.map.json` / `flowchart.synced.json` belong to `drift.py` (see `AGENTS.md`, section 6).

`flowchart.config.json` keys: `master` (the file you edit), `docsCopy` (optional identical second copy), `baseline`, `loopbackIdPattern`, `legendIdPrefixes`, `minLastSegment`, `minFirstSegment`, `minShapeGap`, `decisionsNeedYesNo`, `playwrightDirs`, `browserPath`. See `SKILL.md` for details and `FINDINGS.md` for what each finding means.

## Limits

Only draw.io files. The drawing rules are conventions (adjustable in the config), not a standard. The check cannot tell whether the steps are true to your system; always compare with the real app. The check runs in the draw.io viewer, which can differ slightly from the desktop app.

## Optional: for teams on GitHub (flowchart notice)

**Students and solo users can skip this section.** Nothing here runs unless you copy the example file into your own project; the tool works fully without it.

If a team wants GitHub to tell everyone when the flowchart is out of date or broken, copy `examples/github-action-flowchart-drift.yml` to `.github/workflows/` in your project. It **never fails a build and never blocks a merge**; it only sends a notice:

- on a **pull request**: one comment on the pull request, updated as people push and changed to "all good" when fixed;
- on a **push to main**: one issue labelled `flowchart-drift` that mentions the person who pushed (everyone watching the repository is notified). It closes itself when the flowchart is back in sync.

Set the repository variable `FLOWCHART_NOTIFY` (for example `@alice @bob`) to mention extra people. It never asks anything.

## License

MIT, see `LICENSE`.
