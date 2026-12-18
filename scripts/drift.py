"""Find out which flowchart pages are out of date because the system's code changed.

Git records every change no matter who made it (a person, an AI assistant, a merge),
so this works for all of them. Each flowchart page is mapped to the source files it
describes, and a state file remembers, per page, the commit at which that page was
last confirmed to match the code.

  python drift.py                  # report: which pages are out of date, what changed, who changed it
  python drift.py --fail           # same, exit code 1 if any page drifted (hooks / CI)
  python drift.py --json           # machine-readable report (for an AI agent)
  python drift.py --mark page2 page3   # I updated / reviewed these pages: advance them to HEAD
  python drift.py --mark-all       # first-time setup, or after a full review (also accepts unmapped files)
  python drift.py --mark-unmapped  # accept the list of changed files no page describes
  python drift.py --init           # write starter flowchart.map.json (edit it!)

Files (names can be changed in flowchart.config.json: "driftMap", "driftState"):
  flowchart.map.json     {"watch": [globs of source folders], "ignore": [globs],
                          "pages": {"page2": {"paths": [globs]}, ...}}
  flowchart.synced.json  {"page2": "<commit sha>", ...}   written by --mark
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

import fclib as L


def git(cfg, *args, check=True):
    r = subprocess.run(["git"] + list(args), cwd=cfg["root"], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout


def glob_re(g):
    g = g.replace("\\", "/")
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"; i += 3
        elif g.startswith("**", i):
            out += ".*"; i += 2
        elif g[i] == "*":
            out += "[^/]*"; i += 1
        elif g[i] == "?":
            out += "[^/]"; i += 1
        else:
            out += re.escape(g[i]); i += 1
    return re.compile("^" + out + "$")


def matcher(globs):
    rx = [glob_re(g) for g in globs]
    return lambda p: any(r.match(p) for r in rx)


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def changed_since(cfg, base):
    """Files that differ between `base` and the working tree, plus new untracked files."""
    files = set(git(cfg, "diff", "--name-only", base).split("\n"))
    files |= set(git(cfg, "ls-files", "--others", "--exclude-standard").split("\n"))
    return sorted(f for f in files if f)


def commits_for(cfg, base, files, limit=15):
    if not files:
        return []
    anc = subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=cfg["root"]).returncode == 0
    rng = ["%s..HEAD" % base] if anc else ["-n", "10", "HEAD"]
    out = git(cfg, "log", "--format=%h%x09%an%x09%ad%x09%s", "--date=short", "-n", str(limit), *rng, "--", *files, check=False)
    return [l.split("\t", 3) for l in out.splitlines() if l]


def dirty_files(cfg):
    out = git(cfg, "status", "--porcelain")
    return {l[3:].strip().strip('"') for l in out.splitlines()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fail", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--mark", nargs="+", metavar="PAGE")
    ap.add_argument("--mark-all", action="store_true")
    ap.add_argument("--mark-unmapped", action="store_true", help="accept the current list of unmapped changed files")
    ap.add_argument("--force", action="store_true", help="mark even with uncommitted changes in mapped files")
    ap.add_argument("--init", action="store_true")
    a = ap.parse_args()
    cfg = L.load_config()
    map_path = os.path.join(cfg["root"], cfg.get("driftMap", "flowchart.map.json"))
    state_path = os.path.join(cfg["root"], cfg.get("driftState", "flowchart.synced.json"))

    if a.init:
        if os.path.exists(map_path):
            sys.exit("%s already exists." % map_path)
        ids = [p["id"] for p in L.pages(L.read_text(cfg["master_abs"]))]
        m = {"watch": ["src/**"], "ignore": ["**/__pycache__/**", "**/*.test.*", "**/node_modules/**"],
             "pages": {i: {"paths": []} for i in ids}}
        with open(map_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(m, f, indent=2); f.write("\n")
        print("wrote", map_path, "- fill in the 'paths' of each page and the 'watch' folders.")
        return

    m = load_json(map_path, None)
    if m is None:
        sys.exit("No %s. Run: python drift.py --init" % os.path.basename(map_path))
    state = load_json(state_path, {})
    head = git(cfg, "rev-parse", "HEAD").strip()
    page_ids = [p["id"] for p in L.pages(L.read_text(cfg["master_abs"]))]
    ignore = matcher(m.get("ignore", []))
    watch = matcher(m.get("watch", ["**"]))
    page_match = {pid: matcher(v.get("paths", [])) for pid, v in m.get("pages", {}).items()}

    if a.mark or a.mark_all or a.mark_unmapped:
        targets = page_ids if a.mark_all else (a.mark or [])
        for t in targets:
            if t not in page_match:
                sys.exit("Unknown page id in the map: %s" % t)
        bad = [f for f in dirty_files(cfg) if any(page_match[t](f) for t in targets) and not ignore(f)]
        if bad and not a.force:
            sys.exit("Uncommitted changes in files these pages describe:\n  %s\nCommit them first (or use --force)." % "\n  ".join(bad[:10]))
        for t in targets:
            state[t] = head
        if a.mark_all or a.mark_unmapped:
            state["_unmapped"] = head
        with open(state_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(sorted(state.items())), f, indent=2); f.write("\n")
        print("marked %d page(s)%s as matching the code at %s" % (len(targets), " + unmapped list" if (a.mark_all or a.mark_unmapped) else "", head[:8]))
        return

    report, unmapped_all = [], set()
    for pid, pm in page_match.items():
        base = state.get(pid)
        if not base:
            report.append(dict(page=pid, status="never-marked", files=[], commits=[]))
            continue
        if subprocess.run(["git", "cat-file", "-e", base + "^{commit}"], cwd=cfg["root"], capture_output=True).returncode != 0:
            report.append(dict(page=pid, status="unknown-commit", base=base, files=[], commits=[]))
            continue
        files = [f for f in changed_since(cfg, base) if pm(f) and not ignore(f)]
        if files:
            report.append(dict(page=pid, status="drifted", base=base[:8], files=files, commits=commits_for(cfg, base, files)))
    # source files that no page describes: compared with the "_unmapped" marker
    ubase = state.get("_unmapped")
    if ubase and subprocess.run(["git", "cat-file", "-e", ubase + "^{commit}"], cwd=cfg["root"], capture_output=True).returncode == 0:
        allmapped = matcher([g for v in m.get("pages", {}).values() for g in v.get("paths", [])])
        for f in changed_since(cfg, ubase):
            if watch(f) and not ignore(f) and not allmapped(f):
                unmapped_all.add(f)
    unmapped = sorted(unmapped_all)
    unreg = [p for p in page_ids if p not in page_match]

    if a.json:
        print(json.dumps(dict(head=head, pages=report, unmapped=unmapped, pagesMissingFromMap=unreg), indent=2))
    else:
        if not report and not unmapped and not unreg:
            print("OK: every flowchart page matches the code (HEAD %s)." % head[:8])
        for r in report:
            if r["status"] == "never-marked":
                print("\n%s: never marked. Review it, then: drift.py --mark %s" % (r["page"], r["page"]))
            elif r["status"] == "unknown-commit":
                print("\n%s: last-synced commit %s is not in this clone (history rewritten?). Review, then --mark." % (r["page"], r["base"][:8]))
            else:
                print("\n%s: OUT OF DATE (code changed since %s)" % (r["page"], r["base"]))
                for f in r["files"][:12]:
                    print("    changed: " + f)
                if len(r["files"]) > 12:
                    print("    ... and %d more" % (len(r["files"]) - 12))
                for c in r["commits"]:
                    print("    %s  %s  %s  %s" % (c[0], c[2], c[1], c[3]))
                if dirty_files(cfg) & set(r["files"]):
                    print("    (includes uncommitted changes)")
        if unmapped:
            print("\nChanged source files that NO page describes (new feature? add them to the map or the chart):")
            for f in unmapped[:25]:
                print("    " + f)
        if unreg:
            print("\nPages in the .drawio but missing from the map: " + ", ".join(unreg))
        if report or unmapped or unreg:
            print("\nTo update: read the diffs for each page, change the page by the drawing rules, run check.py, then drift.py --mark <page>.")
    bad = bool(report or unmapped or unreg)
    if a.fail and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
