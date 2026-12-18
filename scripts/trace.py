#!/usr/bin/env python3
"""Check that an outline is backed by the real code.

In the outline, put a source comment on the line ABOVE each step that comes
from code:

    // src: backend/routes/login.py:42
    decision: Password correct?

Optionally add text that must appear on that line:

    // src: backend/routes/login.py:42 ~ verify_password

This script checks that every cited file exists, the line number exists, and
(when given) the text after '~' is on that line or within 3 lines of it. It
also lists decision / process / db steps that have no source comment.
It cannot prove the chart is right; it proves that every claim points at code
a person can open and compare.

  python trace.py outline.txt [--root PROJECT_DIR] [--strict]

--strict makes uncited steps an error too (default: only a warning).
Exit code 1 if a citation is broken (or, with --strict, a step is uncited).
"""
import argparse
import os
import re
import sys

SRC = re.compile(r"^//\s*src:\s*(.+?)\s*$")
CITE = re.compile(r"^(.*?):(\d+)(?:\s*~\s*(.+))?$")
NEEDS = ("process", "decision", "db")
STEP = re.compile(r"^(page|start|input|process|output|decision|end|link|db|yes|no):")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outline")
    ap.add_argument("--root", default=".")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    with open(a.outline, encoding="utf-8") as f:
        lines = f.read().splitlines()
    bad, uncited, cited = [], [], 0
    pending = []
    cache = {}
    for n, raw in enumerate(lines, 1):
        t = raw.strip()
        m = SRC.match(t)
        if m:
            cm = CITE.match(m.group(1))
            if not cm:
                bad.append((n, "cannot read this source comment; use 'src: path/file.py:LINE' (optional ' ~ text')"))
                continue
            path, ln, want = cm.group(1).strip(), int(cm.group(2)), cm.group(3)
            full = os.path.join(a.root, path)
            if not os.path.isfile(full):
                bad.append((n, "file not found: %s" % path)); continue
            if full not in cache:
                with open(full, encoding="utf-8", errors="replace") as f:
                    cache[full] = f.read().splitlines()
            src = cache[full]
            if ln < 1 or ln > len(src):
                bad.append((n, "%s has only %d lines, no line %d" % (path, len(src), ln))); continue
            if want:
                near = " ".join(src[max(0, ln - 4):ln + 3])
                if want.strip().lower() not in near.lower():
                    bad.append((n, "'%s' not found near %s:%d (the code may have moved)" % (want.strip(), path, ln))); continue
            cited += 1
            pending.append(n)
            continue
        if not t or t.startswith("//"):
            continue
        sm = STEP.match(t)
        if sm and sm.group(1) in NEEDS:
            prev = lines[n - 2].strip() if n >= 2 else ""
            if db_follows_cited(lines, n, sm.group(1)) or SRC.match(prev):
                continue
            uncited.append((n, t))
    for n, msg in bad:
        print("%s:%d: %s" % (a.outline, n, msg))
    for n, t in uncited:
        print("%s:%d: no source comment above: %s" % (a.outline, n, t[:60]))
    print("%d citation(s) checked, %d broken, %d step(s) without a source" % (cited, len(bad), len(uncited)))
    return 1 if bad or (a.strict and uncited) else 0


def db_follows_cited(lines, n, kind):
    """A 'db:' line is covered when the process line above it is cited."""
    if kind != "db":
        return False
    j = n - 2
    while j >= 0 and (not lines[j].strip() or lines[j].strip().startswith("//") and not SRC.match(lines[j].strip())):
        j -= 1
    if j >= 0 and lines[j].strip().startswith("process:"):
        return j >= 1 and bool(SRC.match(lines[j - 1].strip()))
    return False


if __name__ == "__main__":
    sys.exit(main())
