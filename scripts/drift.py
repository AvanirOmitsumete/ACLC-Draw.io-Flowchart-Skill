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

No map? Put "coarseWatch": ["src/**"] in flowchart.config.json for a simple rule: warn when
that code changed after the flowchart file was last committed (no marking needed).

Files (names can be changed in flowchart.config.json: "driftMap", "driftState"):
  flowchart.map.json     {"watch": [globs of source folders], "ignore": [globs],
                          "pages": {"page2": {"paths": [globs]}, ...}}
  flowchart.synced.json  {"page2": {"sha": ..., "hash": ...}, ...}  written by --mark. The hash of the files
                          decides whether a page is in sync (survives squash/rebase); the sha only shows what changed.
"""
import argparse
import hashlib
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


def file_hashes(cfg, ignore):
    """{path: git blob hash of the working-tree content} for tracked + new files."""
    names = [f for f in git(cfg, "ls-files", "-co", "--exclude-standard").split("\n") if f and not ignore(f)]
    names = [f for f in names if os.path.isfile(os.path.join(cfg["root"], f))]
    if not names:
        return {}
    r = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=cfg["root"], input="\n".join(names) + "\n",
                       capture_output=True, text=True, encoding="utf-8")
    return dict(zip(names, r.stdout.split()))


def combine(hashes, pred):
    h = hashlib.sha1()
    for p in sorted(hashes):
        if pred(p):
            h.update(("%s:%s\n" % (p, hashes[p])).encode())
    return h.hexdigest()


def have_commit(cfg, sha):
    return bool(sha) and subprocess.run(["git", "cat-file", "-e", sha + "^{commit}"], cwd=cfg["root"], capture_output=True).returncode == 0


def coarse(cfg, a):
    """Simple mode for projects without a page map: warn when watched code changed
    after the last commit that touched the flowchart file."""
    watch = matcher(cfg["coarseWatch"])
    ignore = matcher(cfg.get("coarseIgnore", []))
    base = git(cfg, "log", "-1", "--format=%H", "--", cfg["master"], check=False).strip()
    if not base:
        files = [f for f in git(cfg, "ls-files").split("\n") if f and watch(f) and not ignore(f)]
        msg = "The flowchart file has never been committed, and %d watched code file(s) exist." % len(files)
        bad = bool(files)
        info = dict(status="no-flowchart-commit", files=files[:12], commits=[])
    else:
        files = [f for f in changed_since(cfg, base) if watch(f) and not ignore(f)]
        bad = bool(files)
        when = git(cfg, "log", "-1", "--format=%h %ad", "--date=short", base, check=False).strip()
        msg = "Code changed in %d file(s) since the flowchart was last updated (%s)." % (len(files), when)
        info = dict(status="drifted" if bad else "ok", base=base[:8], files=files[:12], commits=commits_for(cfg, base, files))
    if a.json:
        print(json.dumps(dict(mode="coarse", pages=[info] if bad else [], message=msg if bad else "ok"), indent=2))
    elif not bad:
        print("OK: no watched code changed since the flowchart was last updated.")
    else:
        print("\nFLOWCHART MAY BE OUT OF DATE\n" + msg)
        for f in info["files"][:12]:
            print("    changed: " + f)
        for c in info["commits"][:8]:
            print("    %s  %s  %s  %s" % (c[0], c[2], c[1], c[3]))
        print("\nOpen the flowchart, update what changed, and commit it. (This is only a notice.)")
    if a.fail and bad:
        sys.exit(1)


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
    if m is None and cfg.get("coarseWatch"):
        return coarse(cfg, a)
    if m is None:
        sys.exit("No %s. Run: python drift.py --init" % os.path.basename(map_path))
    state = load_json(state_path, {})
    head = git(cfg, "rev-parse", "HEAD").strip()
    page_ids = [p["id"] for p in L.pages(L.read_text(cfg["master_abs"]))]
    ignore = matcher(m.get("ignore", []))
    watch = matcher(m.get("watch", ["**"]))
    page_match = {pid: matcher(v.get("paths", [])) for pid, v in m.get("pages", {}).items()}
    allmapped = matcher([g for v in m.get("pages", {}).values() for g in v.get("paths", [])])
    hashes = file_hashes(cfg, ignore)
    is_unmapped = lambda f: watch(f) and not allmapped(f)

    def entry(v):  # old state files stored just a sha string
        return v if isinstance(v, dict) else {"sha": v, "hash": None}

    if a.mark or a.mark_all or a.mark_unmapped:
        targets = page_ids if a.mark_all else (a.mark or [])
        for t in targets:
            if t not in page_match:
                sys.exit("Unknown page id in the map: %s" % t)
        bad = [f for f in dirty_files(cfg) if (any(page_match[t](f) for t in targets) or ((a.mark_all or a.mark_unmapped) and is_unmapped(f))) and not ignore(f)]
        if bad and not a.force:
            sys.exit("Uncommitted changes in files these pages describe:\n  %s\nCommit them first (or use --force)." % "\n  ".join(bad[:10]))
        for t in targets:
            state[t] = {"sha": head, "hash": combine(hashes, page_match[t])}
        if a.mark_all or a.mark_unmapped:
            state["_unmapped"] = {"sha": head, "hash": combine(hashes, is_unmapped)}
        with open(state_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(sorted(state.items())), f, indent=2); f.write("\n")
        print("marked %d page(s)%s as matching the code at %s" % (len(targets), " + unmapped list" if (a.mark_all or a.mark_unmapped) else "", head[:8]))
        return

    report = []
    for pid, pm in page_match.items():
        st = state.get(pid)
        if not st:
            report.append(dict(page=pid, status="never-marked", files=[], commits=[]))
            continue
        st = entry(st)
        cur = combine(hashes, pm)
        if st["hash"] and st["hash"] == cur:
            continue  # content identical to what was reviewed: in sync, whatever the history did
        if have_commit(cfg, st["sha"]):
            files = [f for f in changed_since(cfg, st["sha"]) if pm(f) and not ignore(f)]
            if not files and not st["hash"]:
                continue  # old-format entry, nothing changed since its commit
            report.append(dict(page=pid, status="drifted", base=st["sha"][:8], files=files, commits=commits_for(cfg, st["sha"], files)))
        else:
            report.append(dict(page=pid, status="drifted", base=(st["sha"] or "?")[:8], files=sorted(f for f in hashes if pm(f)), commits=[],
                               note="the commit it was last checked at is gone (squash/rebase); showing all files this page describes"))
    unmapped = []
    ust = state.get("_unmapped")
    if ust:
        ust = entry(ust)
        if not (ust["hash"] and ust["hash"] == combine(hashes, is_unmapped)):
            if have_commit(cfg, ust["sha"]):
                unmapped = sorted(f for f in changed_since(cfg, ust["sha"]) if f in hashes and is_unmapped(f))
            else:
                unmapped = sorted(f for f in hashes if is_unmapped(f))
    unreg = [p for p in page_ids if p not in page_match]

    if a.json:
        print(json.dumps(dict(head=head, pages=report, unmapped=unmapped, pagesMissingFromMap=unreg), indent=2))
    else:
        if not report and not unmapped and not unreg:
            print("OK: every flowchart page matches the code (HEAD %s)." % head[:8])
        for r in report:
            if r["status"] == "never-marked":
                print("\n%s: never marked. Review it, then: drift.py --mark %s" % (r["page"], r["page"]))
            else:
                print("\n%s: OUT OF DATE (code changed since %s)" % (r["page"], r["base"]))
                if r.get("note"):
                    print("    note: " + r["note"])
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
