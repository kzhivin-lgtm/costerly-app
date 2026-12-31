"""Native corner and scope evidence. Ratios are in the drawing's own printed units."""

import math
from collections import defaultdict
from itertools import permutations

from agents.detection_page_fusion import valid
from agents.membership_evidence.structure import edge

from .recover import printed

# Source measurements use a verified 200 dpi coordinate frame.
PX = 200 / 72


def unique(seq):
    return seq[0] if len(seq) == 1 else None


def titles(cat, readings):
    out = defaultdict(list)
    for u, g in cat.items():
        if g["representation_kind"] != "title_block":
            continue
        rows = readings[u]
        labels = [r for r in rows if r["text"].strip().casefold() == "drawing name"]
        for h in labels:
            _, top, _, bottom = valid(h["bbox"])
            ids = [
                (printed(r["text"]), r["fact_id"])
                for r in rows
                if printed(r["text"])
                and bottom < valid(r["bbox"])[1] < bottom + 4 * (bottom - top)
            ]
            if len(ids) == 1:
                mark, value = ids[0]
                out[g["page_number"]].append((mark, h["fact_id"], value))
    return {p: v[0] for p, v in out.items() if len(v) == 1}


def registers(measures, axis):
    return [
        (float(m["raw"]), m["id"], l, r, pos)
        for m in measures
        if m["s"] and str(m["raw"]).isdigit()
        for i, l, r, pos in m["vec"]
        if i == axis and float(m["raw"]) > 0
    ]


def span(measures):
    slots = registers(measures, 0)
    return max(slots, key=lambda x: x[3] - x[2], default=None)


def joint_segments(paths, box):
    # Use actual PDF endpoints, excluding filled walls and hatches.
    x, y, r, b = [x / PX for x in box]
    for q in paths:
        if q["type"] != "s":
            continue
        for v in q["items"]:
            if v[0] != "l":
                continue
            (a, c), (e, f) = v[1:]
            if x <= min(a, e) and max(a, e) <= r and y <= min(c, f) and max(c, f) <= b:
                yield q["seqno"], a, c, e, f


def junction(lines, origin_x, origin_y, step, depth, scale):
    # A straight cabinet edge must terminate on the interior of an inclined
    # return, at the offset and depth established by the elevations.
    tol = scale * 0.65  # printed rounding plus vector endpoint precision
    for m, x, y, e, f in lines:
        if abs(y - f) > tol or abs(x - e) < depth * scale:
            continue
        x = min(x, e)
        if (
            abs(x - origin_x - step * scale) > tol
            or abs(y - origin_y - depth * scale) > tol
        ):
            continue
        for n, i, j, k, l in lines:
            if (
                m == n
                or abs(l - j) < depth * scale
                or abs(i - k) < tol
                or not min(j, l) < y < max(j, l)
            ):
                continue
            if abs(min(j, l) - origin_y) > tol:
                continue
            px = i + (y - j) * (k - i) / (l - j)
            if (
                abs(px - x) < 0.3
            ):  # original PDF points, not a distance between view boxes
                return {
                    "paths": [m, n],
                    "contact_pdf_pt": [round(x, 3), round(y, 3)],
                    "gap_pt": round(abs(px - x), 4),
                }
    return None


def anchors(plan_rows, sa, sb, scale):
    marks = []
    for row in plan_rows:
        if row["source"] != "native_pdf_text" or not row["text"].isdigit():
            continue
        x, y, r, b = valid(row["bbox"])
        marks.append(
            (
                int(row["text"]),
                (x + r) / 2 / PX,
                (y + b) / 2 / PX,
                row["fact_id"],
                (r - x) / PX,
                (b - y) / PX,
            )
        )
    for u, v in permutations(marks, 2):
        if u[0] + v[0] != sa[0] or u[1] >= v[1] or min(u[0], v[0]) <= 0:
            continue
        if abs(u[2] - v[2]) > min(u[5], v[5]) * 0.5:
            continue
        if abs((v[1] - u[1]) - sa[0] * scale / 2) > scale:
            continue
        for w in marks:
            if w[0] == sb[0] and w[1] < u[1] and w[5] > w[4]:
                yield (
                    u[0],
                    u[1] - u[0] * scale / 2,
                    w[2] - w[0] * scale / 2,
                    [u[3], v[3], w[3]],
                )


def prove(plan, a, b, ev, readings, lines):
    ma, mb = (ev.doc["q"][u] for u in (a, b))
    sa, sb = span(ma), span(mb)
    if not sa or not sb or sa[0] == sb[0]:
        return
    scales = [(s[3] - s[2]) / s[0] / PX for s in (sa, sb)]
    if not math.isclose(*scales, rel_tol=0.01):
        return
    scale = sum(scales) / 2
    shared = {
        x["z"][0]
        for x in ev.rows[edge(a, b)]["dims"]
        if x["why"] == "registered" and x["z"][0] == x["z"][1]
    }
    levels = []
    for left in registers(ma, 1):
        for right in registers(mb, 1):
            if left[0] != right[0] or abs(left[3] - right[3]) > PX * scale:
                continue
            if not any(
                row["why"] == "registered"
                and {left[1], right[1]} == {z for side in row["ids"] for z in side}
                for row in ev.rows[edge(a, b)]["dims"]
            ):
                continue
            levels.append((left[0], left[1], right[1]))
    if len({x[0] for x in levels}) < 2 or len(shared) < 2:
        return
    for step, x, y, refs in anchors(readings[plan], sa, sb, scale):
        for offset in registers(ma, 0):
            if offset[0] != step or abs(offset[2] - sa[2]) > PX:
                continue
            for start in registers(ma, 0):
                if abs(start[2] - offset[3]) > PX:
                    continue
                for end in registers(mb, 0):
                    if start[0] != end[0] or abs(end[3] - sb[3]) > PX:
                        continue
                    joint = junction(lines, x, y, step, end[0], scale)
                    if joint:
                        return dict(
                            views=[a, b],
                            widths=[sa[0], sb[0]],
                            step=step,
                            depth=end[0],
                            levels=sorted(levels),
                            plan_refs=refs,
                            occurrences=[sa[1], sb[1], offset[1], start[1], end[1]],
                            **joint,
                        )


def ownership_case(ctx, ts, base, readings, headings, pdf):
    # Restrict re-evaluation to disputed sets with an issued
    # comparison, a single two-way addressed plan and no separating evidence.
    cat = ctx["catalog"]
    ev = ctx["provisional"]
    pending = set(base.pending)
    proof = []
    for triple in ev.doc["tri"]:
        if not set(triple) <= pending or len(set(triple)) != 3:
            continue
        p = unique(list(set(triple) & set(ts.sources)))
        if not p:
            continue
        peers = set(triple) - {p}
        if not peers <= ts.technical:
            continue
        pair = edge(*peers)
        token = ts.by_edge.get(frozenset(pair))
        page = cat[p]["page_number"]
        if (
            token not in ts.pairs
            or page not in headings
            or any(cat[x]["page_number"] != page for x in peers)
        ):
            continue
        if pair in base.hard or ev.rows[pair].get("partition"):
            continue
        pointers = [
            r
            for arr in ev.outside.values()
            for r in arr
            if r["source"] == p
            and r["method"] == "scoped_pointer"
            and len(set(r["refs"])) >= 2
            and r["label"]
        ]
        if {v["target"] for v in pointers} != peers or len(
            {v["label"] for v in pointers}
        ) != 2:
            continue
        paths = pdf.paths(page)
        if not paths:
            continue
        lines = list(joint_segments(paths, valid(cat[p]["bbox"])))
        for a, b in permutations(sorted(peers)):
            measured = prove(p, a, b, ev, readings, lines)
            if measured:
                proof.append(
                    dict(
                        pair=token,
                        plan=p,
                        page=page,
                        mark=headings[page][0],
                        title_refs=headings[page][1:],
                        arrows=sorted(
                            (r["label"], r["target"], r["refs"]) for r in pointers
                        ),
                        **measured,
                    )
                )
    return proof
