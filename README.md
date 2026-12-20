# ACLC Drawio flowchart skill

Create, edit, check and protect **draw.io (`.drawio`) process flowcharts** in any project, so a team can change a flowchart without breaking it.

It is a set of small command-line tools plus a written rulebook. It works with any AI coding agent that can run shell commands (Claude Code, Codex CLI, Cursor, Aider, Gemini CLI and others), and a person can run the tools directly with no AI at all. The project's own language does not matter: it only reads `.drawio` files.

## The problem this solves

This is for students and teams who need an accurate flowchart of their system without drawing it by hand. Flowcharts usually go wrong in four ways, and each part of this tool answers one:

1. **They take hours to draw.** Write the steps as plain text (an outline) and the tool draws a clean chart for you.
2. **They get messy or broken.** Arrows cross shapes, run diagonally or overlap labels, and teammates' edits make it worse or silently delete pages. The check and the guards catch this before it is committed.
3. **They go out of date.** The code changes and nobody updates the chart. Drift detection and the optional notice tell the team.
4. **They can be wrong from the start.** Someone draws what they think the system does. Source comments and `trace.py` tie every step to real code, so it can be compared with the real system.

## What it does

- **Check** (`scripts/check.py`): renders every page in the real draw.io viewer and measures the actual arrows. It reports arrows through shapes, diagonals, Z-shaped bends, overlaps, labels touched by lines, text that does not fit, crowded labels, too-short arrows, shapes too close, decisions without exactly Yes/No, and more. It fails only on **new** problems (known ones live in a baseline file).
- **Guards:** fails if a page is saved compressed, if a second copy of the chart is out of date, or if any page or cell id disappeared compared with git `HEAD`.
- **Safe edit tools:** `shift.py` (open up space), `dbfix.py` (straight, parallel REQUEST/RESPONSE database arrows), `sync.py` (keep a second copy identical). They never write an empty or broken file and keep a backup.
- **Drift report** (`scripts/drift.py`): tells you which flowchart pages are out of date because the system's code changed, and who changed it (people or AI, git records both). Fails in a hook/CI if you want it enforced.
- **Outline to flowchart** (`scripts/outline.py`): write your system as plain text (`input:`, `process:`, `decision:` with `yes:`/`no:`, ...) and get a clean, ready-to-open draw.io file. Needs only Python, or no install at all with the web page in `docs/index.html`. See `OUTLINE.md`; `scripts/trace.py` checks that every step cites real code, so you can prove the chart matches the system; there is also a prompt you can give any AI to write the outline from your code.
- **Starter template** (`templates/starter.drawio`) and a **rulebook** (`SKILL.md` / `AGENTS.md`) for drawing a new flowchart.

## What it does and does not do

Making a flowchart of your system has two parts:

1. **Reading the system** is done by an AI assistant (or by you). It follows what the code really does: the user action, the checks, what is saved, the error paths. The rulebook (`SKILL.md` / `AGENTS.md`) tells the AI to follow the code, not to invent steps, and to write the result as an outline.
2. **Drawing and checking** is done by the scripts: `outline.py` (or the web page) draws the chart, `trace.py` checks the outline against the code, `check.py` checks the drawing is tidy, and `drift.py` tells you later when the code changed but the chart did not.

The scripts cannot read your code and understand it, so **the tool cannot know that an outline is true**. That is why every step gets a `// src: path/file:LINE` comment above it: you (or `trace.py`) can open that line and see the chart is right. Before you trust a chart, click through the running app and compare. See `OUTLINE.md`, "Make it match your real system".

## Good to know

- **How to ask an AI.** Open your project in your AI coding assistant (with this skill loaded or copied in) and say, for example: *"Make a flowchart of this system using the drawio-flowchart skill. Cite the code for every step and run trace.py."* Then open the `.drawio` file and compare it with the running app.
- **Treat the result as a first draft.** It is only as good as the reading of the code. Check the `// src:` lines and click through the real app.
- **Limits of the generator.** The chart gets wide when there are many decisions (each No branch gets its own column). A jump back (`-> #id`) works only from the first step of a branch and cannot point at a decision. Only one `db:` per process step. When something cannot be drawn cleanly, the tool stops and gives a line number instead of drawing a mess.
- **How much it has been tested.** It has been used on one real project (a school scheduling system) and on four small example outlines. It has not yet been tried on many different systems, so report anything that draws badly.

## Requirements

Python 3, Node.js, a web browser such as Google Chrome, Microsoft Edge (already on Windows) or Brave (Firefox and Safari do not work). Only the optional visual check needs it, not making the chart. The tool finds the browser itself, or you can set `browserPath` in the config / `FC_BROWSER`, and internet access (the check loads the draw.io viewer from `viewer.diagrams.net`).

## Quick start: make a flowchart of your system

```
python scripts/outline.py examples/outlines/01-login.txt -o my-flowchart.drawio
```

Then open `my-flowchart.drawio` in draw.io (https://app.diagrams.net or the desktop app).

**No Python?** You do not need it to make a chart. Download this repository (green Code button, then Download ZIP), unzip it and double-click `docs/index.html`. It opens in any browser, works offline, uploads nothing, and gives the same file as `outline.py`. (If you do want Python: on Windows install it from the Microsoft Store or python.org and run `py` or `python`; on macOS and Linux use `python3`, which is usually already installed.)

(The checks further down need Python and Node.js, but they are optional.) Write your own outline by following `OUTLINE.md`. The check and the other tools below are optional extras for keeping a flowchart clean as a team.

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

## Optional: get a notice when the flowchart is out of date or broken

**You can skip this section.** Nothing here runs unless you set it up, and the tool works fully without it. Everything below only **notifies**; none of it ever blocks a commit, a push or a merge, and none of it asks questions. It works for solo projects and for projects where everything goes straight to `main` (no branches, no pull requests).

**1. On your own computer, after every commit (one command):**
```
python scripts/install_hook.py
```
If the flowchart is out of date or broken you see a boxed notice right after `git commit`. If everything is fine you see nothing. Each person runs this once in their own copy. Remove it with `--uninstall`.

**2. On GitHub, after every push to your default branch (`main`, `master`, ...) and on pull requests:** copy `examples/github-action-flowchart-drift.yml` to `.github/workflows/` in your project. You get a yellow warning on the Actions run page, plus one issue labelled `flowchart-drift` that mentions the person who pushed (updated on later pushes, closed when fixed). On a pull request it posts one comment instead. Set the repository variable `FLOWCHART_NOTIFY` (for example `@alice @bob`) to mention extra people.

**How does it know the flowchart is "not updated"?** Two ways, pick one in `flowchart.config.json`:
- **Simple (best for beginners):** `"coarseWatch": ["src/**"]` (or `python scripts/init.py my.drawio --coarse-watch "src/**"`). It warns when those code files changed after the flowchart file was last committed. To clear the notice, update the flowchart and commit it. There is nothing to mark.
- **Precise (teams):** a map of code files to flowchart pages, see `AGENTS.md` section 6 (`drift.py`).

## License

MIT, see `LICENSE`.
