"""Make every database arrow a straight, parallel REQUEST / RESPONSE pair.

A database is a cylinder (style shape=cylinder3). Each arrow between a process
box and a cylinder is re-anchored to the box's left or right side and to the
cylinder's near side, at heights that stay inside both shapes, and any
waypoints are removed so the line is straight. Run it after you add or move a
process box or a cylinder.

  python dbfix.py              # whole file
  python dbfix.py --page page6 # one page
"""
import argparse
import collections
import re

import fclib as L


def set_style(cell, kv):
    m = re.search(r' style="([^"]*)"', cell)
    st = m.group(1)
    for k, v in kv.items():
        pat = r"(?<![\w])%s=[^;]*;?" % k
        if re.search(pat, st):
            st = re.sub(pat, "%s=%s;" % (k, v), st)
        else:
            st += ("" if st.endswith(";") else ";") + "%s=%s;" % (k, v)
    return cell.replace(m.group(0), ' style="%s"' % st, 1)


def fix_page(pid, body, stats):
    cs = L.cells(body)
    V = {c: L.geo(x) for c, x in cs.items() if L.is_vertex(x) and L.geo(x)}
    cyl = {c for c in V if "shape=cylinder" in cs[c]}
    pairs = collections.defaultdict(list)
    for c, x in cs.items():
        if not L.is_edge(x):
            continue
        s = re.search(r' source="([^"]*)"', x)
        d = re.search(r' target="([^"]*)"', x)
        if not (s and d):
            continue
        s, d = s.group(1), d.group(1)
        if s in cyl and d not in cyl:
            pairs[(d, s)].append((c, "resp"))
        elif d in cyl and s not in cyl:
            pairs[(s, d)].append((c, "req"))
    for (P, C), es in pairs.items():
        if P not in V:
            continue
        pb, cb = V[P], V[C]
        if cb[0] >= pb[0] + pb[2] - 1:
            ps, cside = "1", "0"
        elif cb[0] + cb[2] <= pb[0] + 1:
            ps, cside = "0", "1"
        else:
            print("vertical (skipped, cylinder is above/below the box):", pid, P, C)
            continue
        top = max(pb[1] + 6, cb[1] + 14)
        bot = min(pb[1] + pb[3] - 6, cb[1] + cb[3] - 6)
        if bot - top < 24:  # not enough shared height: centre the cylinder on the box
            ny = pb[1] + pb[3] / 2 - cb[3] / 2
            old = cs[C]
            g = L.GEOM.search(old)
            new = old[: g.start()] + L.set_attr(g.group(0), "y", L.fmt(ny)) + old[g.end():]
            body = body.replace(old, new, 1)
            cs[C] = new
            V[C] = (cb[0], ny, cb[2], cb[3])
            cb = V[C]
            stats["cylinders moved"] += 1
            top = max(pb[1] + 6, cb[1] + 14)
            bot = min(pb[1] + pb[3] - 6, cb[1] + cb[3] - 6)
        ys = {}
        if len(es) == 1:
            ys[es[0][0]] = (top + bot) / 2
        else:
            for c, k in es:
                ys[c] = top + (bot - top) * (0.28 if k == "req" else 0.72)
        for c, k in es:
            y = ys[c]
            fp = (y - pb[1]) / pb[3]
            fc = (y - cb[1]) / cb[3]
            if k == "req":
                kv = {"exitX": ps, "exitY": "%.4f" % fp, "entryX": cside, "entryY": "%.4f" % fc}
            else:
                kv = {"exitX": cside, "exitY": "%.4f" % fc, "entryX": ps, "entryY": "%.4f" % fp}
            kv.update({"exitDx": "0", "exitDy": "0", "entryDx": "0", "entryDy": "0"})
            x = cs[c]
            n = set_style(x, kv)
            n = re.sub(r'<Array as="points">.*?</Array>', "", n, flags=re.S)
            body = body.replace(x, n, 1)
            cs[c] = n
            stats["arrows straightened"] += 1
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--page")
    a = ap.parse_args()
    path = a.file or L.load_config()["master_abs"]
    text = L.read_text(path)
    stats = collections.Counter()
    new = L.map_pages(text, lambda pid, b: fix_page(pid, b, stats), only={a.page} if a.page else None)
    print(dict(stats))
    L.safe_write(path, new, text)


if __name__ == "__main__":
    main()
