---
name: drawio-flowchart
description: Create, edit, check and protect draw.io (.drawio) process flowcharts in any project. Use when someone wants a flowchart for a system, adds or changes steps or pages in an existing .drawio file, fixes messy arrows (overlaps, diagonals, crowded labels, text that does not fit), or wants teammates to be able to edit the chart without breaking it. Gives drawing rules, safe edit scripts, and a check that must pass before commit.
---

# draw.io flowcharts: make them, keep them clean

Works on **uncompressed** `.drawio` files in any repository. One config file per project (`flowchart.config.json`); everything else is shared by all projects.

`<skill>` below means this folder (the one that holds this SKILL.md, for example `~/.claude/skills/drawio-flowchart` or wherever this repo was cloned). Run every command **from the project root**.

## 0. One-time setup

1. **Per machine:** `cd <skill> && npm install` (installs Playwright for the visual check). Chrome and Node must be installed, and the check needs internet (it loads the draw.io viewer from `viewer.diagrams.net`).
2. **Per project:** `python <skill>/scripts/init.py path/to/flowchart.drawio` (options: `--docs-copy other/copy.drawio`, `--loopback-pattern REGEX`, `--legend-prefix lg`). This writes `flowchart.config.json`. Commit that file.
3. Run `python <skill>/scripts/check.py --list` (page table), then `python <skill>/scripts/check.py`. Fix what it reports. Only for findings you have looked at and decided are intentional: `python <skill>/scripts/check.py --update-baseline`, then commit `flowchart.baseline.txt` and say why in the commit message.
4. Tell teammates: in draw.io desktop, **File > Properties > untick "Compressed"**. Compressed files cannot be read by the tools; the check fails on them.

### Config keys (`flowchart.config.json`)

| Key | Meaning |
|---|---|
| `master` | the .drawio file you edit (required) |
| `docsCopy` | optional second copy that must stay byte-identical (use `sync.py`) |
| `baseline` | accepted findings file (default `flowchart.baseline.txt`) |
| `loopbackIdPattern` | regex for ids of junction/merged loop-back edges the check should ignore (empty = none) |
| `legendIdPrefixes` | ids starting with these are legend shapes and are ignored (e.g. `["lg"]`) |
| `minLastSegment`, `minFirstSegment`, `minShapeGap` | spacing limits in px (30 / 20 / 22) |
| `decisionsNeedYesNo` | `false` if your diamonds legitimately have other exits |
| `playwrightDirs` | extra folders (relative to the project) whose `node_modules` hold Playwright |

## 1. Starting a flowchart for a system that has none

Fastest route (no drawing): write an outline and generate the file. Format and an AI prompt are in `OUTLINE.md`.

1. Read the code / UI to list the screens and features: one page per screen or feature.
2. Write `outline.txt` (see `OUTLINE.md`; decisions have `yes:`/`no:`, loops use `#id` and `-> #id`).
3. `python <skill>/scripts/outline.py outline.txt -o flowchart.drawio` (stops with a line number if something cannot be drawn cleanly). No Python on the device: open `docs/index.html` in a browser instead; it gives identical output.
4. `python <skill>/scripts/init.py flowchart.drawio`, then `python <skill>/scripts/check.py` and look at `--shots 1`.
5. Edit in draw.io from there. Give new shapes the same style as existing ones (see the drawing rules).

Or draw by hand: copy `<skill>/templates/starter.drawio` and build on it, one page per screen, real steps (what the user does, what the system checks, what is saved), every decision with Yes and No, every input that can fail with an error output and a way back. Give every cell a short readable id (`a_save`, `d_chk`) and pages stable ids (`page1`...).

Either way: run `dbfix.py`, `check.py`, look at screenshots, and compare the chart with the real app before committing. The tool cannot tell whether the steps are true.

## Making the chart match the real system

The generator draws what the outline says; it cannot know if the outline is true. To keep it honest:

1. **Trace, do not guess.** For each screen/feature, follow the real code path from the user action to the end: validation, saves (which table), errors, redirects. Include only what the code does. If you cannot find it, leave it out or mark it `// TODO unsure`, never invent it.
2. **Cite the code.** Put `// src: path/file.py:LINE` on the line above every `process:`, `decision:` and `db:` (optionally `~ text` that must appear near that line). Both branches of each decision must come from the real code (the else / error path), not from imagination.
3. **Run `python <skill>/scripts/trace.py outline.txt --root <project>`.** It fails on missing files, wrong line numbers or text that is no longer there, and lists steps with no source. Add `--strict` to require sources everywhere.
4. **Compare with the running app.** Open the chart next to the real screens and click through the main path and one error path per decision. Fix the outline, regenerate.
5. **Report to the user** which parts were verified in code, which only in the UI, and which are unsure. Never claim it is exact without steps 1-4.

## 2. Drawing rules

1. **No diagonals.** Straight, or exactly one bend (L-shape). No Z-shapes: align the shapes instead of adding bends.
2. **Arrows never cross a shape** that isn't their source or target, and never run along a shape's border.
3. **Every diamond has exactly two exits, labelled Yes and No** (a label may continue: "No: stay on page").
4. **Database arrows** between a process box and a cylinder (`shape=cylinder3`) are a **straight, parallel REQUEST / RESPONSE pair**. After moving a box or cylinder, run `dbfix.py`.
5. **Arrows that go to the same shape merge in a T** (one shared last segment). Deliberate merged loop-back groups are allowed if the project defines them with `loopbackIdPattern`.
6. **Labels are not touched by any line** and don't sit on other labels. Move a label with the edge's offset (`<mxPoint as="offset"/>`): about `y=-12` for a label above a horizontal arrow, `x=24` for one beside a vertical arrow.
7. **Text fits inside its shape.** Enlarge the shape or shorten the text.
8. **Spacing:** last arrow segment at least 30 px, shapes at least 22 px apart, nothing touching or overlapping.
9. **Style:** black and white, `strokeWidth=1.5`. Copy a shape of the right kind: start/end rounded `arcSize=50` bold; process plain rectangle; decision `rhombus`; input/output `shape=parallelogram`; database `shape=cylinder3`; link to another page `shape=offPageConnector`; arrows `edgeStyle=orthogonalEdgeStyle;endArrow=block;endFill=1`.
10. **Keep ids and page ids stable.** Scripts and the removal guard depend on them.

## 3. Changing an existing chart

Before: work on a branch, never on `main`; the flowchart files must be clean in git so `git checkout -- <file>` undoes anything.

By hand in draw.io (most changes): edit the master, save in place.

By script (many shapes, database arrows):

| Need | Command |
|---|---|
| Open up space | `python <skill>/scripts/shift.py --page page14 --axis y --from-cell x_db2 --by 20` (try `--dry-run` first; for several shifts on one page do the lowest first) |
| Re-straighten all database arrows | `python <skill>/scripts/dbfix.py` (or `--page page6`) |
| Refresh the second copy | `python <skill>/scripts/sync.py` |

All scripts build the full result in memory, refuse if it is empty, loses pages or is invalid XML, back up to your temp folder (`flowchart-backups/`) and swap the file atomically. If you write your own script, use `fclib.safe_write` the same way. Never open the master for writing before the new text is computed (that once produced a 0-byte file).

## 4. The check (before every commit)

`python <skill>/scripts/check.py` (options: `--quick` guards only, `--pages 6 7`, `--shots 6`, `--list`, `--allow-removal`, `--against REF`).

- **Structure guards:** valid XML; no compressed pages; no duplicate page ids; the `docsCopy` equals the master; no page or cell id has disappeared compared with git `HEAD` (use `--allow-removal` only if you really deleted things).
- **Visual checks** (real draw.io viewer, every page): arrows through shapes, diagonals, bends, overlaps, labels touched by lines, text not fitting, crowded labels, too-short arrow ends, shapes too close, diamonds with wrong exits, edges along borders, empty shapes, dangling arrows.
- **Baseline diff:** it fails **only on findings not in the baseline**. Don't `--update-baseline` just to turn it green.

Then open the changed pages as screenshots and look; open them once in draw.io desktop too (it renders slightly differently from the viewer). A finding table with fixes is in `FINDINGS.md`.

## 5. If something goes wrong

- Broken file: `git checkout -- <master> <docsCopy>`; script backups are in your temp folder.
- "COMPRESSED": untick Compressed in File > Properties and save again.
- "lost cell id": undo the deletion, or add `--allow-removal` if intended.
- Playwright not found: `cd <skill> && npm install`.
- Timeout loading the viewer: network hiccup, rerun.

## 6. Keeping the chart in sync with the code (drift)

People and AI assistants change the system without touching the flowchart. `scripts/drift.py` finds those pages, because git records every change whoever made it.

- Setup: `python <skill>/scripts/drift.py --init` writes `flowchart.map.json`. For each page id list the source files it describes (`paths`, globs like `src/pages/login/**`); `watch` lists the source folders to monitor and `ignore` the noise. Fill the map, then `python <skill>/scripts/drift.py --mark-all` once, when you are sure the chart matches the code. Commit both `flowchart.map.json` and `flowchart.synced.json`.
- See what drifted: `python <skill>/scripts/drift.py`. For each out-of-date page it lists the changed files and the commits (hash, date, **author**, subject), includes uncommitted changes, and lists changed source files **no page describes** (a new feature that is not on the chart yet). `--json` gives the same for an AI agent; `--fail` exits 1 (use in a hook or CI; `ci_notify.py` turns it into a non-blocking notice on GitHub).
- Fix it: for each page read the changes (`git diff <base>..HEAD -- <files>` using the base shown), update the page by the drawing rules, run `check.py`, then `python <skill>/scripts/drift.py --mark <page>`. `--mark` refuses while the files that page describes have uncommitted changes. `--mark-unmapped` accepts the "no page describes it" list once you added the files to the map or decided they do not matter.
- A page counts as in sync when the content of the files it describes is identical to what was reviewed (a content hash), so squash merges and rebases do not cause false alarms. The commit sha in the state file is only used to show what changed.
- The map is coarse on purpose; refine it when a page is flagged too often or never.
- Drift cannot tell whether a change really affects the flow (a CSS tweak flags a page too). It tells you where to look; a person or the AI decides, then marks.

For AI agents: when asked to "sync the flowchart", run `drift.py --json`, handle each drifted page as above, never `--mark` a page you have not actually reviewed, and report which pages you changed and which you only reviewed.

Notices without pull requests (solo / everything on `main`): `python <skill>/scripts/install_hook.py` prints a notice after each commit when the flowchart is out of date or broken (never blocks). For projects without a page map set `"coarseWatch": ["src/**"]` in `flowchart.config.json`: it warns when that code changed after the flowchart file was last committed. `examples/github-action-flowchart-drift.yml` does the same on GitHub for pushes to the default branch (issue + warning) and pull requests (comment). All of these only notify.
