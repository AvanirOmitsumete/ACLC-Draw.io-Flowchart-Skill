"""Turn a plain-text outline into a clean draw.io flowchart.

  python outline.py my-system.txt -o my-system.drawio
  python outline.py my-system.txt -o my-system.drawio --force     # overwrite (a backup is kept)

Needs only Python 3. No browser, no Node, no internet. See OUTLINE.md for the format.
The same outline always gives the same file. If the outline cannot be drawn cleanly
(an arrow would cross a shape) the tool stops and tells you which lines to change,
instead of writing a messy chart.
"""
import argparse
import collections
import html
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dbfix  # noqa: E402

KINDS = ("page", "start", "input", "process", "output", "decision", "end", "link", "db", "yes", "no")
TERMINAL = ("end", "link", "jump")
LINE = re.compile(r"^(%s):\s*(.*)$" % "|".join(KINDS))
JUMP = re.compile(r"^->\s*#([A-Za-z][\w-]*)\s*$")
IDTAG = re.compile(r"\s+#([A-Za-z][\w-]*)\s*$")

GAP_V = 60          # space between shapes in a column
GAP_YES = 70        # space under a decision before the Yes branch
GAP_COL = 140       # space between columns
TOP = 90
MARGIN = 60


class OutlineError(Exception):
    def __init__(self, line, msg):
        Exception.__init__(self, msg)
        self.line = line
        self.msg = msg


class Step:
    def __init__(self, kind, text, line, sid=None):
        self.kind, self.text, self.line, self.sid = kind, text, line, sid
        self.yes = self.no = None
        self.target = None


# ----------------------------------------------------------------------------- parsing

def read_items(text):
    items = []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise OutlineError(n, "use spaces, not tabs, to indent")
        if not raw.strip() or raw.strip().startswith("//"):
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        if ind % 2:
            raise OutlineError(n, "indent with 2 spaces per level (this line has %d)" % ind)
        items.append((n, ind, raw.strip()))
    return items


def parse_step(n, txt):
    m = JUMP.match(txt)
    if m:
        s = Step("jump", "", n)
        s.target = m.group(1)
        return s
    m = LINE.match(txt)
    if not m:
        raise OutlineError(n, "I do not understand this line. Start it with one of: %s, or '-> #id'" % ", ".join(KINDS))
    kind, rest = m.group(1), m.group(2).strip()
    sid = None
    t = IDTAG.search(rest)
    if t and kind not in ("page", "yes", "no"):
        sid = t.group(1)
        rest = rest[: t.start()].strip()
    if kind in ("start", "input", "process", "output", "decision", "link", "db", "page") and not rest:
        raise OutlineError(n, "'%s:' needs some text after it" % kind)
    return Step(kind, rest, n, sid)


def parse_block(items, i, indent):
    steps = []
    while i < len(items):
        n, ind, txt = items[i]
        if ind < indent:
            break
        if ind > indent:
            raise OutlineError(n, "unexpected extra indentation")
        s = parse_step(n, txt)
        if s.kind in ("yes", "no"):
            raise OutlineError(n, "'%s:' is only allowed directly under a 'decision:'" % s.kind)
        if s.kind == "page":
            raise OutlineError(n, "'page:' must start at the left edge")
        i += 1
        if s.kind == "decision":
            seen = {}
            while i < len(items) and items[i][1] == indent + 2:
                bn, _, btxt = items[i]
                try:
                    b = parse_step(bn, btxt)
                except OutlineError:
                    raise OutlineError(bn, "under a decision only 'yes:' and 'no:' are allowed: a decision has exactly two exits")
                if b.kind not in ("yes", "no"):
                    raise OutlineError(bn, "under a decision only 'yes:' and 'no:' are allowed (a decision has exactly two exits)")
                if b.kind in seen:
                    raise OutlineError(bn, "this decision already has a '%s:' branch" % b.kind)
                block, i = parse_block(items, i + 1, indent + 4)
                if not block:
                    raise OutlineError(bn, "the '%s:' branch needs at least one step (for example an 'output:' that says what happens)" % b.kind)
                seen[b.kind] = block
            for need in ("yes", "no"):
                if need not in seen:
                    raise OutlineError(s.line, "this decision has no '%s:' branch; every decision needs exactly Yes and No" % need)
            if i < len(items) and items[i][1] > indent:
                raise OutlineError(items[i][0], "unexpected indentation after a decision")
            s.yes, s.no = seen["yes"], seen["no"]
        steps.append(s)
    # a branch must not continue after something that ends the flow
    for k, s in enumerate(steps[:-1]):
        if s.kind in TERMINAL:
            raise OutlineError(steps[k + 1].line, "this step can never be reached: the step before it ('%s') ends the flow" % s.kind)
    return steps, i


def parse(text):
    items = read_items(text)
    pages, cur = [], None
    chunks = []
    for it in items:
        n, ind, txt = it
        if ind == 0 and txt.startswith("page:"):
            title = txt[5:].strip()
            if not title:
                raise OutlineError(n, "'page:' needs a title")
            cur = [title, n, []]
            chunks.append(cur)
        else:
            if cur is None:
                cur = ["Flowchart", n, []]
                chunks.append(cur)
            cur[2].append(it)
    if not chunks:
        raise OutlineError(1, "the outline is empty")
    for title, n, its in chunks:
        steps, i = parse_block(its, 0, 0)
        if i < len(its):
            raise OutlineError(its[i][0], "unexpected indentation")
        if not steps:
            raise OutlineError(n, "page '%s' has no steps" % title)
        pages.append((title, n, steps))
    return pages


# ----------------------------------------------------------------------------- sizes

def wrap(words_text, cpl):
    lines, cur = [], ""
    for w in words_text.split():
        if cur and len(cur) + 1 + len(w) > cpl:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def size_for(kind, text):
    """Return (width, height, lines). Lines are what we expect draw.io to show."""
    longest = max([len(w) for w in text.split()] + [1])
    if kind in ("start", "end"):
        lines = wrap(text, 32)
        return max(220, int(longest * 6.8) + 40), max(50, len(lines) * 16 + 24), lines
    if kind == "process":
        lines = wrap(text, 30)
        return max(260, int(longest * 6.8) + 40), max(60, len(lines) * 16 + 28), lines
    if kind in ("input", "output"):
        lines = ["Input" if kind == "input" else "Output"] + wrap(text, 24)
        return max(260, int(longest * 6.8) + 44 + 40), max(64, len(lines) * 16 + 32), lines
    if kind == "decision":
        lines = wrap(text, 16)
        return max(280, int(longest * 13.6) + 40), max(110, len(lines) * 30 + 40), lines
    if kind == "link":
        lines = wrap(text, 20)
        return max(200, int(longest * 6.8) + 50), max(70, len(lines) * 16 + 44), lines
    if kind == "database":
        lines = ["Database"] + wrap("Table: " + re.sub(r"^table:\s*", "", text, flags=re.I), 18)
        return max(170, int(longest * 6.8) + 50), max(100, len(lines) * 16 + 56), lines
    raise ValueError(kind)


# ----------------------------------------------------------------------------- layout

class Node:
    pass


def layout_page(title, steps, pitch_extra):
    nodes, edges, ids = [], [], {}
    used_ids = set()
    ctx = {"n": 0, "e": 0, "maxcol": 0, "dbright": False}

    def new_id(sid, line):
        if sid:
            if sid in used_ids or re.match(r"^(n|e)\d+$|^title$", sid):
                raise OutlineError(line, "the id #%s is already used or reserved" % sid)
            used_ids.add(sid)
            return sid
        while True:
            ctx["n"] += 1
            nid = "n%d" % ctx["n"]
            if nid not in used_ids:
                used_ids.add(nid)
                return nid

    def add_node(step, kind, col, w, h, lines):
        nd = Node()
        nd.id = new_id(step.sid if step else None, step.line if step else 0)
        nd.kind, nd.col, nd.w, nd.h, nd.lines = kind, col, w, h, lines
        nd.line = step.line if step else 0
        nd.text = step.text if step else ""
        nd.x = col * pitch_extra["pitch"]      # centre x
        nd.y = 0
        nodes.append(nd)
        return nd

    def bottom(n):
        return n.y + n.h

    def cy(n):
        return n.y + n.h / 2

    def add_edge(src, tgt, mode, label=None, line=0):
        ctx["e"] += 1
        e = dict(id="e%d" % ctx["e"], src=src, tgt=tgt, label=label, points=[], line=line, mode=mode, off=None)
        if mode == "seq":
            if src.col == tgt.col:
                mode = "v"
            elif src.col > tgt.col:
                mode = "merge"
            else:
                raise OutlineError(tgt.line, "cannot draw an arrow from the left column back to the right one here")
        if mode in ("v", "dec-yes"):
            e["exit"], e["entry"] = (0.5, 1), (0.5, 0)
            if mode == "dec-yes":
                e["off"] = (24, 0)
        elif mode == "dec-no":
            e["exit"], e["entry"] = (1, 0.5), (0, 0.5)
            e["off"] = (0, -12)
        elif mode in ("merge", "jump"):
            if tgt.kind == "decision":
                raise OutlineError(line or tgt.line, "an arrow cannot join a decision from the side (its side is the No exit). Put a 'process:' step before the decision and point to that instead")
            e["exit"] = (0.5, 1) if mode == "merge" else (0.5, 0)
            e["entry"] = (1, 0.5)
            e["points"] = [(src.x, cy(tgt))]
        edges.append(e)
        return e

    def place_block(steps, col, y, incoming, first=False):
        last = None
        for s in steps:
            if s.kind == "db":
                if last is None or last.kind != "process":
                    raise OutlineError(s.line, "'db:' must come straight after a 'process:' step")
                if getattr(last, "db", None):
                    raise OutlineError(s.line, "one 'db:' per process step (add another process step for another table)")
                last.db = s
                continue
            if s.kind == "jump":
                if not incoming or len(incoming) != 1 or incoming[0]["mode"] != "seq":
                    raise OutlineError(s.line, "a jump ('-> #id') must come straight after a step in the same branch")
                src = incoming[0]["src"]
                if s.target not in ids:
                    raise OutlineError(s.line, "I cannot find an earlier step with the id #%s (jumps can only go back to a step that appears above, and the step needs '#%s' at the end of its line)" % (s.target, s.target))
                tgt = ids[s.target]
                add_edge(src, tgt, "jump", line=s.line)
                incoming = []
                continue
            if not incoming and not (first and last is None and not nodes):
                raise OutlineError(s.line, "this step can never be reached: nothing leads to it")
            kind = {"database": "database"}.get(s.kind, s.kind)
            w, h, lines = size_for(kind, s.text)
            nd = add_node(s, kind, col, w, h, lines)
            top = y
            for inc in incoming:
                if inc["mode"] == "dec-no":
                    top = cy(inc["src"]) - h / 2
            for inc in incoming:
                if inc["mode"] == "seq" and inc["src"].col > col:
                    top = max(top, bottom(inc["src"]) + 45 - h / 2)
            nd.y = top
            if s.sid:
                ids[s.sid] = nd
            for inc in incoming:
                add_edge(inc["src"], nd, inc["mode"], inc.get("label"), s.line)
            last = nd
            if s.kind in ("end", "link"):
                incoming, y = [], bottom(nd) + GAP_V
                continue
            if s.kind == "decision":
                ctx["maxcol"] += 1
                ncol = ctx["maxcol"]
                yes_ends, y_yes = place_block(s.yes, col, bottom(nd) + GAP_YES,
                                              [dict(src=nd, mode="dec-yes", label="Yes")])
                no_ends, y_no = place_block(s.no, ncol, cy(nd),
                                            [dict(src=nd, mode="dec-no", label="No")])
                incoming = yes_ends + no_ends
                y = max(y_yes, y_no)
                last = nd
                continue
            incoming = [dict(src=nd, mode="seq")]
            y = bottom(nd) + GAP_V
        return incoming, y

    open_ends, _ = place_block(steps, 0, TOP, [], first=True)

    # databases next to their process
    for nd in list(nodes):
        db = getattr(nd, "db", None)
        if not db:
            continue
        w, h, lines = size_for("database", db.text)
        d = Node()
        ctx["n"] += 1
        d.id = new_id(db.sid, db.line)
        d.kind, d.col, d.w, d.h, d.lines, d.line, d.text = "database", nd.col, w, h, lines, db.line, db.text
        if nd.col == 0:
            d.x = nd.x - nd.w / 2 - 120 - w / 2
        else:
            d.x = nd.x + nd.w / 2 + 120 + w / 2
            ctx["dbright"] = True
        d.y = cy(nd) - h / 2
        nodes.append(d)
        left = nd.col == 0
        for label, a, b, off in (("REQUEST", nd, d, -12), ("RESPONSE", d, nd, 12)):
            ctx["e"] += 1
            if left:
                ex, en = ((0, 0.5), (1, 0.5)) if a is nd else ((1, 0.5), (0, 0.5))
            else:
                ex, en = ((1, 0.5), (0, 0.5)) if a is nd else ((0, 0.5), (1, 0.5))
            edges.append(dict(id="e%d" % ctx["e"], src=a, tgt=b, label=label, points=[], line=db.line,
                              mode="db", exit=ex, entry=en, off=(0, off)))
    return nodes, edges, open_ends, ctx


def collisions(title, nodes, edges):
    """Every arrow is axis-aligned and must not cross a shape it does not belong to."""
    problems = []
    for e in edges:
        s, t = e["src"], e["tgt"]
        p0 = (s.x - s.w / 2 + e["exit"][0] * s.w, s.y + e["exit"][1] * s.h)
        p1 = (t.x - t.w / 2 + e["entry"][0] * t.w, t.y + e["entry"][1] * t.h)
        pts = [p0] + list(e["points"]) + [p1]
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 0.5 and abs(a[1] - b[1]) > 0.5:
                problems.append((e["line"], "an arrow would have to be diagonal"))
                continue
            for n in nodes:
                if n is s or n is t:
                    continue
                x0, x1 = n.x - n.w / 2 - 6, n.x + n.w / 2 + 6
                y0, y1 = n.y - 6, n.y + n.h + 6
                if (min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0):
                    problems.append((e["line"], "the arrow from line %d to line %d would pass over the step on line %d. "
                                     "Jumps and merges work best from the first step of a branch; or shorten the branch, or end it with 'end:'"
                                     % (s.line, t.line, n.line)))
        # the last piece must be long enough to show the arrowhead
        a, b = pts[-2], pts[-1]
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 30:
            problems.append((e["line"], "an arrow would be too short to see"))
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            ox = min(a.x + a.w / 2, b.x + b.w / 2) - max(a.x - a.w / 2, b.x - b.w / 2)
            oy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
            if ox > -22 and oy > -22:
                problems.append((b.line, "the steps on line %d and line %d would touch or overlap" % (a.line, b.line)))
    return problems


# ----------------------------------------------------------------------------- output

def esc_text(lines):
    return html.escape("<br>".join(html.escape(l, quote=False) for l in lines), quote=True)


STYLES = {
    "start": "rounded=1;arcSize=50;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=2;fontStyle=1;fontSize=12;",
    "end": "rounded=1;arcSize=50;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=2;fontStyle=1;fontSize=12;",
    "process": "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=11;",
    "input": "shape=parallelogram;perimeter=parallelogramPerimeter;whiteSpace=wrap;html=1;fixedSize=1;size=22;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=11;",
    "output": "shape=parallelogram;perimeter=parallelogramPerimeter;whiteSpace=wrap;html=1;fixedSize=1;size=22;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=11;",
    "decision": "rhombus;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=11;",
    "link": "shape=offPageConnector;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=11;fontStyle=1;",
    "database": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=8;fillColor=#ffffff;strokeColor=#000000;strokeWidth=1.5;fontSize=10;",
}
EDGE = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;strokeColor=#000000;"
        "strokeWidth=1.5;fontSize=10;fontColor=#000000;labelBackgroundColor=#ffffff;")


def fmt(v):
    return ("%g" % round(v, 2))


def page_xml(pid, title, nodes, edges):
    minx = min(n.x - n.w / 2 for n in nodes)
    dx = MARGIN - minx
    cells = ['<mxCell id="title" value="%s" style="text;html=1;fontSize=16;fontStyle=1;align=left;verticalAlign=middle;" vertex="1" parent="1">'
             '<mxGeometry x="%s" y="20" width="520" height="30" as="geometry"/></mxCell>' % (html.escape(title, quote=True), fmt(MARGIN))]
    maxx = maxy = 0
    for n in nodes:
        x, y = n.x - n.w / 2 + dx, n.y
        maxx, maxy = max(maxx, x + n.w), max(maxy, y + n.h)
        cells.append('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1"><mxGeometry x="%s" y="%s" width="%s" height="%s" as="geometry"/></mxCell>'
                     % (n.id, esc_text(n.lines if n.kind in ("input", "output", "database") else n.lines),
                        STYLES[n.kind], fmt(x), fmt(y), fmt(n.w), fmt(n.h)))
    for e in edges:
        st = EDGE + "exitX=%s;exitY=%s;exitDx=0;exitDy=0;entryX=%s;entryY=%s;entryDx=0;entryDy=0;" % (
            fmt(e["exit"][0]), fmt(e["exit"][1]), fmt(e["entry"][0]), fmt(e["entry"][1]))
        inner = ""
        if e["points"]:
            inner += '<Array as="points">%s</Array>' % "".join('<mxPoint x="%s" y="%s"/>' % (fmt(px + dx), fmt(py)) for px, py in e["points"])
        if e["off"]:
            inner += '<mxPoint x="%s" y="%s" as="offset"/>' % (fmt(e["off"][0]), fmt(e["off"][1]))
        geo = '<mxGeometry relative="1" as="geometry">%s</mxGeometry>' % inner if inner else '<mxGeometry relative="1" as="geometry"/>'
        cells.append('<mxCell id="%s" value="%s" style="%s" edge="1" parent="1" source="%s" target="%s">%s</mxCell>'
                     % (e["id"], html.escape(e["label"] or "", quote=True), st, e["src"].id, e["tgt"].id, geo))
    body = '<mxGraphModel dx="1000" dy="800" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="%d" pageHeight="%d" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>%s</root></mxGraphModel>' % (
        int(maxx + MARGIN * 2), int(maxy + MARGIN * 2), "".join(cells))
    body = dbfix.fix_page(pid, body, collections.Counter())
    return body


def build(text):
    pages = parse(text)
    titles = [p[0] for p in pages]
    out, warnings = [], []
    for k, (title, line0, steps) in enumerate(pages, 1):
        pitch = {"pitch": 0}
        # first pass: find the widest shape so columns never touch
        for attempt in range(3):
            nodes, edges, open_ends, ctx = layout_page(title, steps, pitch)
            maxw = max(n.w for n in nodes)
            want = maxw + GAP_COL + (290 if ctx["dbright"] else 0)
            if pitch["pitch"] >= want:
                break
            pitch["pitch"] = want
        probs = collisions(title, nodes, edges)
        if probs:
            line, msg = sorted(probs)[0]
            raise OutlineError(line, msg)
        if open_ends:
            warnings.append("page '%s': a branch continues but nothing follows it (line %d). Add an 'end:' step." % (title, open_ends[0]["src"].line))
        for n in nodes:
            if n.kind == "link" and n.text not in titles:
                warnings.append("line %d: 'link: %s' does not match any page title in this outline (fine if it is another file)." % (n.line, n.text))
        out.append('<diagram name="%s" id="page%d">%s</diagram>' % (html.escape(title, quote=True), k, page_xml("page%d" % k, title, nodes, edges)))
    return '<mxfile host="app.diagrams.net">' + "".join(out) + "</mxfile>", warnings, pages


def main():
    ap = argparse.ArgumentParser(description="Outline text -> draw.io flowchart")
    ap.add_argument("outline")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--force", action="store_true", help="overwrite an existing file (a backup is kept)")
    a = ap.parse_args()
    with open(a.outline, encoding="utf-8") as f:
        text = f.read()
    try:
        xml, warnings, pages = build(text)
    except OutlineError as e:
        sys.exit("%s:%d: %s" % (a.outline, e.line, e.msg))
    if os.path.exists(a.out):
        if not a.force:
            sys.exit("%s already exists. Use --force to overwrite it (a backup is kept)." % a.out)
        shutil.copyfile(a.out, a.out + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(xml)
    os.replace(tmp, a.out)
    print("wrote %s: %d page(s), %d bytes" % (a.out, len(pages), len(xml.encode("utf-8"))))
    for w in warnings:
        print("warning:", w)
    print("Next: open it in draw.io, then check it:  python check.py   (see README)")


if __name__ == "__main__":
    main()
