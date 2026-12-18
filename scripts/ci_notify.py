"""Tell the team when the flowchart is out of date or broken, without ever failing a build.

Used by the GitHub Actions example (examples/github-action-flowchart-drift.yml).
Needs the `gh` command line tool (already installed on GitHub's runners) and GH_TOKEN.

  pull request:  posts ONE comment on the pull request (updated on every push to it,
                 and changed to "all good" when the problem is fixed).
  push to main:  opens ONE issue labelled "flowchart-drift" that mentions the person who
                 pushed (GitHub notifies everyone watching the repository and the people
                 mentioned). Later pushes edit that issue in place; it is closed when the
                 flowchart is back in sync. Works for solo projects that push straight to
                 the default branch (main, master, ...).

It never exits with an error because of GitHub problems (forks, missing permissions).
Use --dry-run to print what would be posted.
"""
import argparse
import json
import os
import subprocess
import sys

MARK = "<!-- flowchart-drift-notice -->"
LABEL = "flowchart-drift"
MAX_CHARS = 6000


def clip(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            t = f.read().strip()
    except OSError:
        return "(no output)"
    t = t.replace("~~~", "~ ~ ~")          # cannot break out of the code block
    if len(t) > MAX_CHARS:
        t = t[:MAX_CHARS] + "\n... (cut, see the workflow log)"
    return t or "(no output)"


def rc(path):
    try:
        with open(path, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def gh(args, dry, input_text=None):
    if dry:
        print("gh " + " ".join(args))
        if input_text:
            print(input_text)
        return ""
    r = subprocess.run(["gh"] + args, capture_output=True, text=True, encoding="utf-8", input=input_text)
    if r.returncode != 0:
        print("note: gh %s failed (%s); skipping the notice" % (args[0], r.stderr.strip()[:200]))
        return None
    return r.stdout


def build(a, bad_integrity, bad_drift):
    who = ("@" + a.actor) if a.actor else "the author"
    where = ("this pull request" if a.event == "pr" else "the latest push to main (%s)" % (a.sha or "")[:8])
    lines = [MARK, "### Flowchart notice", ""]
    if not (bad_integrity or bad_drift):
        lines += ["The flowchart matches the code and the file is intact. Nothing to do."]
        return "\n".join(lines) + "\n"
    lines += ["%s: the flowchart needs attention after %s. **Nothing is blocked.** This is only a heads-up so the chart does not go stale." % (who, where), ""]
    if bad_drift:
        lines += ["**Pages out of date (the code they describe changed):**", "", "~~~", clip(a.drift_file), "~~~", ""]
    if bad_integrity:
        lines += ["**The flowchart file has a problem:**", "", "~~~", clip(a.integrity_file), "~~~", ""]
    lines += ["**How to fix it:** %s" % a.docs, "(short version: run `drift.py`, update the listed pages, run `check.py`, then `drift.py --mark <page>`, and commit `flowchart.synced.json`.)", ""]
    if a.notify:
        lines += ["cc " + a.notify, ""]
    if a.run_url:
        lines += ["[Workflow run](%s)" % a.run_url]
    return "\n".join(lines) + "\n"


def do_pr(a, body, problems):
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    out = gh(["api", "repos/%s/issues/%s/comments?per_page=100" % (repo, a.pr)], a.dry_run) if not a.dry_run else "[]"
    if out is None:
        return
    existing = [c for c in json.loads(out or "[]") if MARK in (c.get("body") or "")]
    if existing:
        if problems or "Nothing to do" not in (existing[-1].get("body") or ""):
            gh(["api", "--method", "PATCH", "repos/%s/issues/comments/%s" % (repo, existing[-1]["id"]), "-F", "body=@-"], a.dry_run, body)
    elif problems:
        gh(["pr", "comment", str(a.pr), "--body-file", "-"], a.dry_run, body)
    elif a.dry_run:
        print("(no problems and no earlier comment: nothing to post)")


def do_push(a, body, problems):
    gh(["label", "create", LABEL, "--color", "fbca04", "--description", "Flowchart is out of date or broken", "--force"], a.dry_run)
    out = gh(["issue", "list", "--label", LABEL, "--state", "open", "--json", "number", "--limit", "5"], a.dry_run)
    if out is None:
        return
    open_issues = [i["number"] for i in json.loads(out or "[]")]
    if problems:
        if open_issues:   # update the one issue in place: no new comment (and no new email) per push
            gh(["issue", "edit", str(open_issues[0]), "--body-file", "-"], a.dry_run, body)
        else:
            gh(["issue", "create", "--title", "Flowchart needs updating after a push", "--label", LABEL, "--body-file", "-"], a.dry_run, body)
    else:
        for n in open_issues:
            gh(["issue", "comment", str(n), "--body-file", "-"], a.dry_run, body)
            gh(["issue", "close", str(n), "--reason", "completed"], a.dry_run)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", choices=["pr", "push"], required=True)
    ap.add_argument("--integrity-file", required=True)
    ap.add_argument("--integrity-rc", required=True, help="file holding the exit code of check.py")
    ap.add_argument("--drift-file", required=True)
    ap.add_argument("--drift-rc", required=True, help="file holding the exit code of drift.py")
    ap.add_argument("--pr")
    ap.add_argument("--actor", default="")
    ap.add_argument("--sha", default="")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--docs", default="the flowchart section of the README")
    ap.add_argument("--notify", default="", help='extra people to mention, e.g. "@alice @bob"')
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    bi, bd = rc(a.integrity_rc) != 0, rc(a.drift_rc) != 0
    problems = bi or bd
    body = build(a, bi, bd)
    if problems:   # visible on the run page even if nobody gets an email
        print("::warning title=Flowchart notice::The flowchart is out of date or broken. Nothing is blocked. See %s" % a.docs)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        try:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(body.replace(MARK, "") + "\n")
        except OSError:
            pass
    if a.event == "pr":
        if not a.pr:
            sys.exit("--pr is needed for --event pr")
        do_pr(a, body, problems)
    else:
        do_push(a, body, problems)
    print("flowchart notice: %s" % ("problems reported" if problems else "all good"))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # a notice must never break a build
        print("note: could not post the flowchart notice: %s" % e)
