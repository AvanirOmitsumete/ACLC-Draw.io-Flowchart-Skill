"""Set up a project for the drawio-flowchart skill. Run from the project root:

  python <skill>/scripts/init.py path/to/flowchart.drawio [--docs-copy other/copy.drawio]
        [--loopback-pattern REGEX] [--legend-prefix lg]

Writes flowchart.config.json in the current folder. It does NOT accept any findings;
afterwards run check.py once, read what it reports, fix what is wrong, and only then
run check.py --update-baseline for the findings that are intentional.
"""
import argparse
import json
import os
import sys

import fclib as L

ap = argparse.ArgumentParser()
ap.add_argument("master")
ap.add_argument("--docs-copy")
ap.add_argument("--loopback-pattern", default="")
ap.add_argument("--legend-prefix", action="append", default=[])
ap.add_argument("--playwright-dir", action="append", default=[])
ap.add_argument("--coarse-watch", action="append", default=[], help="source globs (e.g. 'src/**'): warn when they change after the flowchart was last updated")
a = ap.parse_args()
if not os.path.isfile(a.master):
    sys.exit("File not found: %s" % a.master)
cfg_path = os.path.join(os.getcwd(), L.CONFIG_NAME)
if os.path.exists(cfg_path):
    sys.exit("%s already exists; edit it by hand." % cfg_path)
cfg = {
    "master": os.path.relpath(a.master).replace("\\", "/"),
    "docsCopy": os.path.relpath(a.docs_copy).replace("\\", "/") if a.docs_copy else None,
    "baseline": "flowchart.baseline.txt",
    "loopbackIdPattern": a.loopback_pattern,
    "legendIdPrefixes": a.legend_prefix,
    "minLastSegment": 30,
    "minFirstSegment": 20,
    "minShapeGap": 22,
    "decisionsNeedYesNo": True,
    "playwrightDirs": a.playwright_dir,
    "coarseWatch": a.coarse_watch,
}
with open(cfg_path, "w", encoding="utf-8", newline="\n") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")
text = L.read_text(a.master)
print("wrote", cfg_path)
print("pages found:", len(L.pages(text)), "| compressed pages:", text.count("<diagram") - text.count("<mxGraphModel"))
print("Next: python check.py --list ; python check.py")
