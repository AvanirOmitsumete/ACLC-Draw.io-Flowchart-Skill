"""Check the flowchart before you commit. Exit code 0 = safe, 1 = problems.

  python check.py                  # structure guards + visual checks, all pages
  python check.py --pages 6 7      # only these pages (1-based file order)
  python check.py --shots 6        # also write screenshots (p06.png ...)
  python check.py --list           # page number <-> page id <-> name table
  python check.py --quick          # structure guards only (no browser, no network)
  python check.py --allow-removal  # you really did delete cells or pages
  python check.py --update-baseline  # accept the current findings (see SKILL.md)

Needs for the visual checks: Node, a web browser (Chrome, Edge or Brave; not Firefox/Safari), Playwright (one-time `npm install`
in the skill folder), and internet access (the draw.io viewer is loaded from
viewer.diagrams.net).
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import fclib as L

HERE = os.path.dirname(os.path.abspath(__file__))


def structure_guards(cfg, master_text, ref, allow_removal):
    root = cfg["root"]
    docs_path = cfg["docs_abs"]
    bad = []
    try:
        tree = ET.fromstring(master_text)
    except ET.ParseError as e:
        return ["Master is not well-formed XML: %s" % e]
    ps = L.pages(master_text)
    if len(ps) != master_text.count("<diagram"):
        bad.append("A <diagram> tag could not be read.")
    for d in tree.iter("diagram"):
        if d.find("mxGraphModel") is None:
            bad.append("Page '%s' is COMPRESSED (base64). In draw.io: File > Properties > untick "
                       "'Compressed', then save again. The tools cannot read compressed pages." % d.get("name"))
    ids = [p["id"] for p in ps]
    if len(ids) != len(set(ids)):
        bad.append("Duplicate page ids: %s" % sorted({i for i in ids if ids.count(i) > 1}))
    if docs_path:
        if os.path.exists(docs_path):
            if L.read_text(docs_path) != master_text:
                bad.append("The docs copy differs from the master. Run sync.py (in the skill's scripts folder).")
        else:
            bad.append("The docs copy is missing. Run sync.py.")
    old = L.git_show(root, ref, cfg["master"])
    if old is None:
        print("note: no committed version at %s to compare with; skipping removal guard" % ref)
    else:
        old_pages = {p["id"]: L.cells(p["body"]) for p in L.pages(old)}
        new_pages = {p["id"]: L.cells(p["body"]) for p in ps}
        for pid, oc in old_pages.items():
            if pid not in new_pages:
                (bad if not allow_removal else []).append("Page %s was removed." % pid)
                continue
            gone = sorted(set(oc) - set(new_pages[pid]))
            if gone and not allow_removal:
                bad.append("Page %s lost %d cell id(s): %s%s. Renaming or deleting ids can break the "
                           "loop-back and database-arrow logic. If intended, re-run with --allow-removal."
                           % (pid, len(gone), ", ".join(gone[:8]), " ..." if len(gone) > 8 else ""))
        for pid in new_pages:
            if pid not in old_pages:
                print("note: new page %s (remember to list it in the overview page / docs)" % pid)
    return bad


def build_html(master_text, outdir):
    os.makedirs(outdir, exist_ok=True)
    ps = L.pages(master_text)
    for i, p in enumerate(ps, 1):
        xml = "<mxfile><diagram%s>%s</diagram></mxfile>" % (p["attrs"], p["body"])
        cfg = json.dumps({"highlight": "#0000ff", "nav": False, "resize": False, "toolbar": "", "xml": xml})
        h = ('<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">'
             '<div class="mxgraph" id="g" data-mxgraph="%s"></div>'
             '<script src="https://viewer.diagrams.net/js/viewer-static.min.js"></script></body>'
             % html.escape(cfg, quote=True))
        with open(os.path.join(outdir, "p%02d.html" % i), "w", encoding="utf-8") as f:
            f.write(h)
    return ps


def run_node(script, cfg, outdir, idx, cfgfile=None):
    args = ["node", os.path.join(HERE, script), cfg["root"], outdir] + ([cfgfile] if cfgfile else []) + [str(i) for i in idx]
    env = dict(os.environ, FC_PW_DIRS=os.pathsep.join(cfg["playwrightDirs"]))
    if cfg.get("browserPath") and not env.get("FC_BROWSER"):
        env["FC_BROWSER"] = os.path.join(cfg["root"], cfg["browserPath"]) if not os.path.isabs(cfg["browserPath"]) else cfg["browserPath"]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", env=env)
    if r.returncode != 0:
        sys.exit("node %s failed:\n%s\n%s" % (script, r.stdout, r.stderr))
    return r.stdout


def parse_findings(out):
    res = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("PAGE") or line == "ok":
            continue
        res.append(line)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--pages", type=int, nargs="*")
    ap.add_argument("--shots", type=int, nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--against", default="HEAD")
    ap.add_argument("--allow-removal", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    a = ap.parse_args()
    cfg = L.load_config()
    master = a.file or cfg["master_abs"]
    text = L.read_text(master)

    if a.list:
        for i, p in enumerate(L.pages(text), 1):
            print("%2d  %-8s %s" % (i, p["id"], html.unescape(p["name"] or "")))
        return

    problems = structure_guards(cfg, text, a.against, a.allow_removal)
    for p in problems:
        print("FAIL:", p)
    if a.quick or any("COMPRESSED" in p or "well-formed" in p for p in problems):
        print("\nstructure: %s" % ("PROBLEMS" if problems else "ok"))
        sys.exit(1 if problems else 0)

    outdir = a.out or tempfile.mkdtemp(prefix="flowchart-check-")
    ps = build_html(text, outdir)
    idx = a.pages or list(range(1, len(ps) + 1))
    print("checking %d page(s) in the draw.io viewer ..." % len(idx))
    cfgfile = os.path.join(outdir, "config.json")
    with open(cfgfile, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    findings = parse_findings(run_node("check.cjs", cfg, outdir, idx, cfgfile))
    if a.shots:
        print(run_node("shot.cjs", cfg, outdir, a.shots))

    # Page filter for the baseline: only compare the pages that were checked.
    checked = {ps[i - 1]["id"] for i in idx}
    base = []
    if os.path.exists(cfg["baseline_abs"]):
        base = [l.rstrip("\r\n") for l in open(cfg["baseline_abs"], encoding="utf-8") if l.strip() and not l.startswith("#")]
    base_here = [b for b in base if b.split("|")[1] in checked] if base else []

    def pid_of(line):
        parts = line.split("|")
        return parts[1] if len(parts) > 1 else ""

    new = sorted(set(findings) - set(base))
    fixed = sorted(set(base_here) - set(findings))

    if a.update_baseline:
        if a.pages:
            sys.exit("--update-baseline needs a full run (no --pages).")
        with open(cfg["baseline_abs"], "w", encoding="utf-8", newline="\n") as f:
            f.write("# Accepted findings. One line per known/intentional item. See SKILL.md before editing.\n")
            for l in sorted(set(findings)):
                f.write(l + "\n")
        print("baseline updated: %d accepted finding(s)" % len(set(findings)))
        return

    if fixed:
        print("\n%d accepted finding(s) no longer appear (good; refresh the baseline when you are done):" % len(fixed))
        for l in fixed:
            print("  gone:", l)
    if new:
        print("\nNEW findings:")
        for l in new:
            print("  " + l)
    print("\nscreens/html: %s" % outdir)
    print("RESULT: %s" % ("FAIL" if (new or problems) else "ok (no new findings)"))
    sys.exit(1 if (new or problems) else 0)


if __name__ == "__main__":
    main()
