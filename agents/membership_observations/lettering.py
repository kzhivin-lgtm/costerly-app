"""Compare outlined title glyphs and real leader endpoints. Keep the CAD geometry local."""

import itertools
import math
import re

import numpy as np

from .joint import PX, registers, unique, valid


def box(u, cat):
    return [v / PX for v in valid(cat[u]["bbox"])]


def paths_in(paths, bounds):
    l, t, r, b = bounds
    for q in paths:
        x, y, X, Y = q["rect"]
        if l <= x < X <= r and t <= y < Y <= b:
            yield q


def circles(paths):
    for q in paths:
        x, y, r, b = q["rect"]
        d = r - x
        steps = q["items"]
        if d < 6 or abs(b - y - d) > 0.03 * d or len(steps) < 4:
            continue
        vertices = [i[1] for i in steps if i[0] in ("l", "c")]
        if len(vertices) != len(steps):
            continue
        c = ((x + r) / 2, (y + b) / 2)
        if all(abs(math.dist(v, c) - d / 2) < 0.02 * d for v in vertices):
            yield q, c, d / 2


def shape(path):
    # Ignore typeface stretch and translation. Require the complete
    # connected stroke, not the same bounding rectangle.
    x, y, r, b = path["rect"]
    lines = path["items"]
    if r <= x or b <= y or len(lines) < 5 or not all(i[0] == "l" for i in lines):
        return
    if math.dist(lines[0][1], lines[-1][2]) > 0.1:
        return
    if not all(math.dist(a[2], b[1]) < 0.1 for a, b in itertools.pairwise(lines)):
        return
    return (np.array([v[1] for v in lines]) - [x, y]) / [r - x, b - y]


def caption(paths, bounds):
    local = list(paths_in(paths, bounds))
    source = unique(
        [
            (q, y + r)
            for q, (x, y), r in circles(local)
            if 2 * r > 0.55 * (bounds[2] - bounds[0])
        ]
    )
    if not source:
        return []
    circle, bottom = source
    return [
        (circle["seqno"], v["seqno"], s)
        for v in local
        if v["rect"][1] > bottom and (s := shape(v)) is not None
    ]


def glyph_match(shapes, candidate):
    c = shape(candidate)
    if c is None:
        return
    return unique(
        [(i, j) for i, j, s in shapes if c.shape == s.shape and abs(s - c).max() < 0.04]
    )


def tracing(paths, shapes, bounds, readings, measurements):
    # Bind the caption to a dimensioned edge within a single technical view.
    # A call on a shared plan cannot make that plan or every item on it the owner.
    if not shapes:
        return
    local = list(paths_in(paths, bounds))
    spans = registers(measurements, 0)
    levels = registers(measurements, 1)
    if not spans or not levels:
        return
    wide = max(spans, key=lambda u: u[3] - u[2])
    tall = max(levels, key=lambda u: u[3] - u[2])
    marked = [
        r
        for r in readings
        if re.search(r"(?<!\w)[A-Z](?!\w)", r["text"]) and valid(r["bbox"])
    ]
    if not marked:
        return
    out = []
    for ring, (cx, cy), radius in circles(local):
        if not wide[2] / PX < cx < wide[3] / PX or abs(cy - tall[2] / PX) > radius:
            continue
        for leader in local:
            seg = leader["items"]
            if (
                len(seg) != 2
                or not all(a[0] == "l" for a in seg)
                or leader.get("color") != ring.get("color")
            ):
                continue
            for horiz, leg in (seg, seg[::-1]):
                if (
                    abs(horiz[1][1] - horiz[2][1]) > 0.1
                    or abs(leg[1][0] - leg[2][0]) > 0.1
                ):
                    continue
                if not any(math.dist(x, y) < 0.2 for x in horiz[1:] for y in leg[1:]):
                    continue
                if min(abs(math.dist(pt, (cx, cy)) - radius) for pt in leg[1:]) > 0.4:
                    continue
                lo, hi = sorted([horiz[1][0], horiz[2][0]])
                line_y = horiz[1][1]
                for glyph in local:
                    x, y, r, b = glyph["rect"]
                    if not (
                        lo <= x < r <= hi
                        and 0 < line_y - b < b - y
                        and glyph.get("color") == leader.get("color")
                    ):
                        continue
                    match = glyph_match(shapes, glyph)
                    if not match:
                        continue
                    for row in marked:
                        L, T, R, B = [p / PX for p in valid(row["bbox"])]
                        if L <= (x + r) / 2 <= R and T <= (y + b) / 2 <= B:
                            out.append(
                                {
                                    "detail_circle": match[0],
                                    "caption": match[1],
                                    "call": glyph["seqno"],
                                    "leader": leader["seqno"],
                                    "ring": ring["seqno"],
                                    "reading": row["fact_id"],
                                    "top_and_span": [tall[1], wide[1]],
                                }
                            )
    return unique(out)
