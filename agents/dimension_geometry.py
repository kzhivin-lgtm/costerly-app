"""7.1. Bind printed labels to PDF spans, retaining alternative endpoints and level markers."""

import re
from collections import defaultdict
from math import hypot

from agents.detection_dimension_chains import (
    DimensionSpan,
    PageDimensionSpans,
    _bind_readings,
)
from agents.detection_page_fusion import center, rectangle, valid
from agents.dimension_paths import axial_rail, compact_mark


def near(a, b):
    return hypot(a[0] - b[0], a[1] - b[1])


def segments(paths, convert, native):
    # The additional test is independent of the symbol's orientation.
    # Prefer the application's tick intervals to overlapping line endpoints.
    marks = defaultdict(list)
    endlines = defaultdict(list)
    lines = set()

    def add_mark(point, kind):
        marks[round(point[0]), round(point[1])].append((point, kind))

    for d in paths:
        rect = d["rect"]
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        compact = compact_mark(w, h)
        if compact:
            mid = convert(((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2))
            items = d["items"]
            if sum(it[0] == "c" for it in items) >= 3 and max(w, h) <= 1.45 * min(w, h):
                add_mark(mid, "dot" if d["type"] in ("f", "fs") else "circle")
            else:
                pts = {convert(it[i]) for it in items if it[0] == "l" for i in (1, 2)}
                # An open V or a triangular head is located by its common vertex.
                if (
                    2 <= len(items) <= 3
                    and len(pts) == 3
                    and all(it[0] == "l" for it in items)
                ):
                    for tip in pts:
                        b, c = [v for v in pts if v != tip]
                        if near(b, c) < min(near(tip, b), near(tip, c)):
                            add_mark(tip, "arrow")
                if len(pts) == 2 and len(items) == 1 and min(w, h) >= 0.45 * max(w, h):
                    add_mark(mid, "stroke")
        if d["type"] not in ("s", "fs"):
            continue
        for it in d["items"]:
            if it[0] != "l":
                continue
            a, b = convert(it[1]), convert(it[2])
            dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
            if not axial_rail(dx, dy):
                continue
            axis = int(dy > dx)
            a, b = sorted((a, b), key=lambda p: p[axis])
            lines.add((axis, a, b))
            # Perpendicular witness must extend past a putative dimension line.
            endlines[axis, round((a[1 - axis] + b[1 - axis]) / 2)].append(
                (a[axis], b[axis])
            )
    occupied = {
        (s.axis, tuple(round(x, 1) for x in s.start), tuple(round(x, 1) for x in s.end))
        for s in native
    }

    def mark_at(p):
        options = []
        x, y = map(round, p)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                options.extend(
                    (near(p, q), kind)
                    for q, kind in marks.get((x + i, y + j), ())
                    if near(p, q) <= 0.65
                )
        return min(options)[1] if options else None

    def crossing(p, axis):
        for delta in (0, -1, 1):
            for lo, hi in endlines.get((1 - axis, round(p[axis]) + delta), ()):
                if lo + 0.45 <= p[1 - axis] <= hi - 0.45:
                    return True
        return False

    out = {}
    for axis, a, b in sorted(lines):
        if near(a, b) < 7:
            continue
        span = DimensionSpan(
            axis, tuple(round(x, 1) for x in a), tuple(round(x, 1) for x in b)
        )
        if (axis, span.start, span.end) in occupied:
            continue
        ma, mb = mark_at(a), mark_at(b)
        if ma and ma == mb:
            out[span] = ma
        elif crossing(a, axis) and crossing(b, axis):
            out[span] = "extension"
    return out


def symbol(points):
    # A stalk crosses the shelf, then turns diagonally back to its short end.
    a, b, c, d = points
    axis = 0 if abs(c[0] - d[0]) > abs(c[1] - d[1]) else 1
    cross = 1 - axis
    length = abs(d[axis] - c[axis])
    height = abs(b[cross] - a[cross])
    if min(length, height) <= 0:
        return
    if (
        abs(a[axis] - b[axis]) > 0.02 * height
        or abs(c[cross] - d[cross]) > 0.02 * length
    ):
        return
    u = (b[axis] - c[axis]) / (d[axis] - c[axis])
    v = (c[cross] - a[cross]) / (b[cross] - a[cross])
    if not (0.1 < u < 0.5 and 0.25 < v < 0.75 and 1.25 <= length / height <= 5):
        return
    return (axis, c[axis], d[axis], a[cross], c[cross])


def auxiliary_geometry(paths, transform, native):
    levels = []
    for path in paths:
        rows = path["items"]
        if len(rows) != 3 or any(r[0] != "l" for r in rows):
            continue
        a, b, c = rows
        if a[2] != b[1] or b[2] != c[1]:
            continue
        points = list(map(transform, (a[1], a[2], b[2], c[2])))
        level = symbol(points) or symbol(points[::-1])
        if level:
            levels.append(level)
    return tuple(segments(paths, transform, native).items()), tuple(levels)


def sheet_geometry(page, size):
    extra = dict(page.endpoints)
    kinds = {
        "tick": page.spans,
        "marks": tuple(s for s in extra if extra[s] != "extension"),
        "extension": tuple(s for s in extra if extra[s] == "extension"),
    }
    by_kind = {
        k: PageDimensionSpans(page.width, page.height, v) for k, v in kinds.items() if v
    }
    scale = size[0] / page.width, size[1] / page.height
    levels = [
        (
            axis,
            x * scale[axis],
            end * scale[axis],
            top * scale[1 - axis],
            base * scale[1 - axis],
        )
        for axis, x, end, top, base in page.levels
    ]
    # Index by the perpendicular coordinate. _bind_readings accepts at most
    # 14 PDF points of separation and still performs the exact final test.
    index = {}
    for name, geometry in by_kind.items():
        bins = defaultdict(list)
        for span in geometry.spans:
            bins[span.axis, int(span.start[1 - span.axis] // 14)].append(span)
        index[name] = geometry, bins
    return (index, extra), levels


def bind_labels(rows, sizes, read, *, page_data=None):
    # Values play no part in the spatial lookup. Never derive a length from a PDF line.
    if not read:
        return {}, {}
    pages = {}
    markers = {}
    anchors = {}
    for row in rows:
        p = row["page_number"]
        size = sizes.get(p)
        box = valid(row.get("bbox"))
        if not size or not box or min(size) <= 0:
            continue
        if p not in pages:
            page = read(p)
            if page and min(page.width, page.height) > 0:
                if page_data is not None:
                    page_data[p] = page
                pages[p], markers[p] = sheet_geometry(page, size)
            else:
                pages[p] = None
        key = row["fact_id"]
        if pages[p]:
            anchors[key] = bind(pages[p], box, size, key)
    return anchors, markers


def bind(geo, box, size, sid):
    if not geo:
        return None
    idx, kinds = geo
    w, h = size
    x, y, r, t = box
    raw = {
        "normalized_bbox": rectangle((x / w, y / h, r / w, t / h)),
        "source_fact_ids": [sid],
        "value_mm": "1",
    }
    for name, (page, bins) in idx.items():
        pos = ((x + r) * page.width / (2 * w), (y + t) * page.height / (2 * h))
        spans = tuple(
            span
            for axis in (0, 1)
            for delta in (-1, 0, 1)
            for span in bins.get((axis, int(pos[1 - axis] // 14) + delta), ())
        )
        if not spans:
            continue
        g = PageDimensionSpans(page.width, page.height, spans)
        matches = _bind_readings([raw], rectangle((0, 0, w, h)), size, g)
        if not matches:
            continue
        span = matches[0].span
        if name == "extension":
            # A plain rectangle is not evidence. An offset label near the middle of
            # a dimension line with two protruding extension lines is required.
            axis = span.axis
            along = center(box)[axis] * (g.width / w, g.height / h)[axis]
            across = center(box)[1 - axis] * (g.width / w, g.height / h)[1 - axis]
            shift = abs(across - span.start[1 - axis])
            if not (
                1 <= shift <= 10
                and abs(along - (span.start[axis] + span.end[axis]) / 2) <= 2.5
            ):
                continue
        return (name if name == "tick" else kinds[span], span)
    return None


def levels(facts, found, anchors):
    out = {}
    bypage = defaultdict(list)
    for f in facts:
        if f["page_number"] not in found or anchors.get(f["fact_id"]):
            continue
        if not re.fullmatch(r"\d+(?:[.,]\d+)?", f["text"].strip()):
            continue
        b = valid(f["bbox"])
        if b:
            bypage[f["page_number"]].append((f, b))
    for p, items in found.items():
        for marker in items:
            axis, x, end, top, base = marker
            cross = 1 - axis
            lo, hi = sorted([x, end])
            t, h = sorted([top, base])
            bound = []
            nearby = []
            for f, b in bypage[p]:
                if not t <= center(b)[cross] <= h:
                    continue
                if not 0.4 * (h - t) <= b[cross + 2] - b[cross] <= 2 * (h - t):
                    continue
                if max(b[axis], lo) < min(b[axis + 2], hi):
                    bound.append(f)
                elif min(abs(center(b)[axis] - j) for j in [lo, hi]) <= hi - lo:
                    nearby.append(f)
            for f in bound:
                out[f["fact_id"]] = {"reason": "level", "proof": [], "marker": marker}
            # Do not extend the search unless another independent reading of
            # the same text on the shelf confirms this OCR displacement.
            for f in nearby:
                proof = [
                    o["fact_id"]
                    for o in bound
                    if o["source"] != f["source"]
                    and o["text"] == f["text"]
                    and set(o["island_ids"]).intersection(f["island_ids"])
                ]
                if proof:
                    out[f["fact_id"]] = {
                        "reason": "level",
                        "proof": proof,
                        "marker": marker,
                    }
    return out
