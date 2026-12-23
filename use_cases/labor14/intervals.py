"""Measure projected intervals from the two drawn ticks, in PDF points."""
from collections import Counter, defaultdict
from math import dist
from statistics import median

from agents.detection_dimension_chains import (
    DimensionSpan, PageDimensionSpans, _bind_readings, _TICK_TOLERANCE as EPS,
)
from use_cases.estimation_source_evidence import coords, private


def inside(point, frame):
    return all(lo - EPS <= x <= hi + EPS for x, lo, hi in zip(point, frame, frame[2:]))


def midpoint(a, b):
    return tuple((x + y) / 2 for x, y in zip(a, b))


def strokes(page):
    """Straight strokes in display coordinates, including short dimension ticks."""
    a, b, c, d, e, f = page.rotation_matrix

    def point(p):
        x, y = p
        return a*x + c*y + e, b*x + d*y + f

    lines, ticks, vectors = [], [], []
    for path in page.get_cdrawings():
        if path["type"] not in ("s", "fs"):
            continue
        for op in path["items"]:
            if op[0] != "l":
                continue
            u, v = map(point, op[1:3])
            vectors.append((u, v, path.get("width"), path.get("color"), path["seqno"]))
            x, y = (abs(i - j) for i, j in zip(u, v))
            if .8 <= min(x, y) and max(x, y) <= min(6, 2.2 * min(x, y)):
                ticks.append(midpoint(u, v))
            if min(x, y) <= .15 and max(x, y) > EPS:
                axis = int(y > x)
                lines.append((axis, *sorted((u, v), key=lambda p: p[axis])))
    return lines, ticks, vectors


def complete(rows, labels, spans, lines, ticks):
    """A caption wider than its interval can be offset. Use only unique scale-consistent pairs."""
    if len(rows) < 3:
        return
    scale = median((s.end[s.axis] - s.start[s.axis]) / labels[k][0] for k, s in rows.items())
    available = set(spans)
    for i, a, b in lines:
        if b[i] - a[i] < 4 and all(any(dist(u, t) <= EPS/2 for t in ticks) for u in (a, b)):
            available.add(DimensionSpan(i, tuple(round(x, 1) for x in a), tuple(round(x, 1) for x in b)))
    available.difference_update(rows.values())
    proposals = defaultdict(list)
    for k, (mm, centre, size) in labels.items():
        if k in rows:
            continue
        candidates = []
        for s in available:
            length = s.end[s.axis] - s.start[s.axis]
            if length <= size and abs(length - mm*scale) <= EPS and dist(midpoint(s.start, s.end), centre) <= 1.5*size:
                candidates.append(s)
        if len(candidates) == 1:
            proposals[candidates[0]].append(k)
    for span, keys in proposals.items():
        if len(keys) == 1:
            rows[keys[0]] = span


def bind(geometry, strengths, frame, lines, ticks):
    """Prefer native text over a duplicate OCR observation of the same baseline."""
    x, y, r, b = frame
    crop = PageDimensionSpans(geometry.width, geometry.height, tuple(
        s for s in geometry.spans if inside(s.start, frame) and inside(s.end, frame)))
    fields = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
    labels, rows = {}, {}
    for sources in strengths:
        occurrences = []
        for key, value, (l, t, u, v) in sources:
            centre = midpoint((l, t), (u, v))
            if not inside(centre, frame) or value <= 0:
                continue
            labels[key] = (value, centre, max(u-l, v-t))
            relative = [(l-x)/(r-x), (t-y)/(b-y), (u-x)/(r-x), (v-y)/(b-y)]
            occurrences.append(dict(normalized_bbox=dict(zip(fields, relative)), value_mm=value,
                                    source_fact_ids=[key]))
        for match in _bind_readings(occurrences, dict(zip(fields, frame)), (geometry.width, geometry.height), crop):
            if match.span not in rows.values():
                rows[next(iter(match.source_fact_ids))] = match.span
        complete(rows, labels, crop.spans, lines, ticks)
    return rows, {key: labels[key][0] for key in rows}


def readings(registry, pack, geometry, frame, view, facts):
    """Only use the active File Review item's readings and the resolved document units."""
    sx, sy = frame["source_size"]
    scale = (geometry.width/sx, geometry.height/sy)
    keys = {v: k for k, v in pack["mapping"].items()}
    native, ocr = {}, {}
    for m in registry["measurements"]:
        if view not in m["view_ids"] or not m.get("value_mm"):
            continue
        for src in m["source_ids"]:
            fact = facts.get(src)
            if not fact or not fact.get("bbox") or fact["page_number"] != frame["page"] or private(fact):
                continue
            box = tuple(z * s for z, s in zip(coords(fact["bbox"]), scale*2))
            key = keys.get(m["id"], m["id"])
            target = native if fact["source"] == "native_pdf_text" else ocr
            target.setdefault((box, m["value_mm"]), (key, m["value_mm"], box))
    return native.values(), ocr.values()


def connection(a, b, lines):
    """Adjacent labels on staggered baselines need a drawn common transverse edge."""
    i, j = a.axis, 1 - a.axis
    if b.axis != i or abs(a.end[i] - b.start[i]) > EPS:
        return None
    lo, hi = sorted((a.end[j], b.start[j]))
    if hi-lo <= EPS:
        return "direct"
    middle = (a.end[i] + b.start[i])/2
    edges = sorted((u[j], v[j]) for axis, u, v in lines if axis == j
                   and max(abs(u[i]-middle), abs(v[i]-middle)) <= EPS and u[j] < hi and v[j] > lo)
    for start, end in edges:
        if start > lo + EPS:
            break
        lo = max(lo, end)
        if lo >= hi - EPS:
            return "linked"
    return None


def chains(rows, lines):
    edges = {(k, t): link for k, a in rows.items() for t, b in rows.items()
             if k != t and (link := connection(a, b, lines))}
    direct = [(k, t) for (k, t), link in edges.items() if link == "direct"]
    pairs = [(k, t) for (k, t), link in edges.items()
             if link == "direct" or not any(k == x or t == y for x, y in direct)]
    starts, ends = Counter(k for k, _ in pairs), Counter(t for _, t in pairs)
    following = {k: t for k, t in pairs if starts[k] == ends[t] == 1}
    for start in sorted(following.keys() - set(following.values())):
        path = [start]
        while path[-1] in following and following[path[-1]] not in path:
            path.append(following[path[-1]])
        yield path
