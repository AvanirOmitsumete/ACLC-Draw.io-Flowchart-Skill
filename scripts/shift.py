"""Move everything at or below (or right of) a line, to open up space.

  python shift.py --page page14 --axis y --from-cell x_db2 --by 20
  python shift.py --page page4  --axis y --from 300 --by 20 --dry-run
  python shift.py --page page14 --axis x --from-cell q_done --by 30

Moves vertices AND the waypoints / floating end points of edges, so arrows
stay attached. When you make several shifts on one page, do the LOWEST one first and work
upwards, so the Y values of the upper ones stay true. Re-run dbfix.py afterwards.
"""
import argparse
import re

import fclib as L


def shift(body, axis, thr, d):
    k = "y" if axis == "y" else "x"

    def vx(m):
        c = m.group(0)
        if not L.is_vertex(c):
            return c
        g = L.GEOM.search(c)
        if not g:
            return c
        v = float(L.attr(g.group(0), k, 0))
        if v >= thr - 0.5:
            c = c[: g.start()] + L.set_attr(g.group(0), k, L.fmt(v + d)) + c[g.end():]
        return c

    body = L.CELL.sub(vx, body)

    def pt(m):
        t = m.group(0)
        if 'as="offset"' in t:
            return t
        v = L.attr(t, k)
        if v is not None and float(v) >= thr - 0.5:
            t = L.set_attr(t, k, L.fmt(float(v) + d))
        return t

    return L.POINT.sub(pt, body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--page", required=True, help="page id, e.g. page14")
    ap.add_argument("--axis", choices=["x", "y"], default="y")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--from", dest="frm", type=float, help="threshold coordinate")
    g.add_argument("--from-cell", help="use this cell's own x/y as the threshold")
    ap.add_argument("--by", type=float, required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = L.load_config()
    path = a.file or cfg["master_abs"]
    text = L.read_text(path)
    if a.page not in [p["id"] for p in L.pages(text)]:
        raise SystemExit("No page with id %s" % a.page)

    def fn(pid, body):
        thr = a.frm
        if a.from_cell:
            cs = L.cells(body)
            if a.from_cell not in cs:
                raise SystemExit("Cell %s not on %s" % (a.from_cell, pid))
            gx = L.geo(cs[a.from_cell])
            thr = gx[1] if a.axis == "y" else gx[0]
        print("%s: shifting %s >= %g by %g" % (pid, a.axis, thr, a.by))
        return shift(body, a.axis, thr, a.by)

    new = L.map_pages(text, fn, only={a.page})
    if a.dry_run:
        print("dry run: nothing written")
        return
    L.safe_write(path, new, text)
    print("Next: run dbfix.py, then check.py (both in this scripts folder)")


if __name__ == "__main__":
    main()
