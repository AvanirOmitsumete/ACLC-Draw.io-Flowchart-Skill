"""Run by the git hook after every commit: prints a friendly notice if the flowchart is out of
date or broken. It NEVER stops or fails a commit (it always exits 0), and it stays silent
when everything is fine. Install it with install_hook.py."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*args):
    r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def main():
    sys.path.insert(0, HERE)
    import fclib as L
    try:
        cfg = L.load_config()          # no flowchart.config.json here: nothing to do
    except SystemExit:
        return
    notes = []
    rc, out = run(os.path.join(HERE, "drift.py"), "--fail")
    if rc != 0 and "No flowchart.map.json" not in out:
        notes.append(out)
    rc, out = run(os.path.join(HERE, "check.py"), "--quick", "--against", "HEAD~1")
    if rc != 0:
        notes.append("The flowchart file has a problem:\n" + "\n".join(l for l in out.splitlines() if l.strip()))
    if not notes:
        return
    bar = "=" * 70
    print("\n" + bar)
    print(" FLOWCHART NOTICE  (your commit was saved; nothing is blocked)")
    print(bar)
    for n in notes:
        print(n.strip())
    print(bar + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:             # a notice must never break a commit
        print("flowchart notice skipped: %s" % e)
    sys.exit(0)
