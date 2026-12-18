# Outline format: write your system as plain text, get a flowchart

Write the steps of your system in a text file, then run:

```
python scripts/outline.py my-system.txt -o my-system.drawio
```

Open `my-system.drawio` in draw.io. Needs only Python 3 (no browser, no Node, no internet). The same outline always gives the same chart.

## Example

```
page: Login
start: User opens the login page
input: Enter username and password #credentials
process: Look up the user
db: users
decision: Password correct?
  yes:
    process: Open the dashboard
    end: Login finished
  no:
    output: Show "Wrong username or password"
    -> #credentials
```

More examples are in `examples/outlines/`.

## The step types (one per line: `type: text`)

| Line | Shape | Use it for |
|---|---|---|
| `page: Title` | new page | one page per screen or feature (optional; without it you get one page) |
| `start: text` | rounded | where the flow begins |
| `input: text` | slanted box labelled Input | something the user types or picks |
| `process: text` | rectangle | something the system does or checks |
| `db: table name` | cylinder | the database table the **process line above it** reads and writes (drawn with REQUEST and RESPONSE arrows) |
| `output: text` | slanted box labelled Output | something shown to the user |
| `decision: question?` | diamond | a yes/no question (see below) |
| `end: text` | rounded | where the flow stops |
| `link: Page name` | off-page connector | "continue on another page" |
| `-> #id` | arrow back | send the flow back to an earlier step (see below) |

Steps run from top to bottom in the order you write them. Lines starting with `//` are notes and are ignored. Indent with **2 spaces** (never tabs).

## Decisions

Every decision has exactly two branches, `yes:` and `no:`, each indented, with its steps indented one more level:

```
decision: Name already used?
  yes:
    output: Show "Name already used"
  no:
    process: Save the name
```

- **Yes goes straight down; No goes to the right.** Write the question so that the normal path is "Yes" ("Name is free?" rather than "Name already used?") for a tidier chart.
- Each branch needs at least one step (for example an `output:` that says what happens).
- If both branches continue, they join again at the next step after the decision.
- A branch that stops ends with `end:` or `link:`, or goes back with `-> #id`.

## Going back (loops)

Add `#name` at the end of the step you want to return to, then end the branch with `-> #name`:

```
input: Enter the building name #name
...
  no:
    output: Show "Name is required"
    -> #name
```

Rules: the target must be **above** the jump, must not be a decision (point to the step before it), and the jump works best straight after the **first** step of a branch. If a jump would make an arrow cross another shape, the tool stops and tells you which lines to change instead of drawing a messy chart.

## What the tool checks for you

It stops, with the line number, when a step type is unknown, a decision does not have exactly Yes and No, an id is missing or used twice, a step can never be reached (it follows an `end:`), a tab is used, or an arrow would cross a shape. It refuses to overwrite an existing file unless you pass `--force` (and then keeps a backup).

## Make it match your real system

Put `// src: path/file.py:LINE` on the line above each `process:`, `decision:` and `db:`, then run `python scripts/trace.py my-system.txt --root path/to/project`. It fails if a cited file, line or text does not exist, and lists steps with no source. Then compare the chart with the running app. See `SKILL.md`, "Making the chart match the real system".

## Let an AI write the outline for you

Paste this to any AI assistant that can read your project, then save its answer as `my-system.txt`:

> Read my project's code. For each screen or feature, write an outline in this exact format, one `page:` per screen: lines of the form `start:`, `input:`, `process:`, `db:`, `output:`, `decision:`, `end:`, `link:`, `-> #id`; indent with 2 spaces; every `decision:` has exactly a `yes:` and a `no:` branch, each with at least one step; put the normal path under `yes:`; use `#name` on a step and `-> #name` to go back to it; a `db:` line goes straight after the `process:` that uses it. Describe what really happens in the code (validation, saves, errors), not just the screen names; do not invent steps, and if unsure write `// TODO unsure`. Put `// src: path/file:LINE` on the line above every `process:`, `decision:` and `db:`. Output only the outline.

Then run `outline.py` (or paste the outline into `docs/index.html` in a browser, no Python needed), open the file in draw.io, and compare it with your real screens. The tool draws what you write; it cannot know whether the outline is true.
