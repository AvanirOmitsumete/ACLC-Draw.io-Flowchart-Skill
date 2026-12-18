"""Install a git hook that tells you after each commit if the flowchart is out of date or broken.

  python install_hook.py               # install in the current project
  python install_hook.py --uninstall   # remove it

It only prints a notice. It never blocks a commit. Git hooks are not shared through git, so each
person who wants the notice runs this once in their own copy of the project.
Run it from the project folder (the one with flowchart.config.json).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

MARK = "# flowchart-notice-hook"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace an existing post-commit hook (a backup is kept)")
    a = ap.parse_args()
    r = subprocess.run(["git", "rev-parse", "--git-path", "hooks/post-commit"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("This folder is not a git project. Run `git init` first, or cd into your project.")
    hook = os.path.abspath(r.stdout.strip())
    here = os.path.dirname(os.path.abspath(__file__))
    notice = os.path.join(here, "hook_notice.py").replace("\\", "/")
    py = sys.executable.replace("\\", "/")
    ours = os.path.exists(hook) and MARK in open(hook, encoding="utf-8", errors="replace").read()
    if a.uninstall:
        if ours:
            os.remove(hook)
            print("removed", hook)
        else:
            print("no flowchart hook installed here")
        return
    if os.path.exists(hook) and not ours:
        if not a.force:
            sys.exit("A different post-commit hook already exists (%s). Use --force to replace it (a backup is kept)." % hook)
        shutil.copyfile(hook, hook + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(os.path.dirname(hook), exist_ok=True)
    with open(hook, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\n%s (never blocks a commit)\n"%s" "%s" || true\nexit 0\n' % (MARK, py, notice))
    try:
        os.chmod(hook, 0o755)
    except OSError:
        pass
    print("installed", hook)
    print("After each commit you will see a notice if the flowchart is out of date or broken. Remove it with: python install_hook.py --uninstall")


if __name__ == "__main__":
    main()
