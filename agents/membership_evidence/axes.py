"""Resolve cross-sheet scale and axis rotation, withholding repeated patterns."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from decimal import Decimal as D

from .measurements import (
    center,
    independent,
    options,
    record,
    unique,
    unit,
)
from .registration import (
    axis,
    bounds,
    precision,
    width,
)


def centered(o):
    if not o["m"] or float(o["z"]) <= 0:
        return False
    if o["m"][-1] == "vector":
        return width(o) > 0
    i = axis(o)
    x = sum(bounds(o)) * 0.5
    return width(o) > unit(o) and o["b"][i] - precision(o) <= x <= o["b"][i + 2] + precision(o)


def positions(xs):
    return {k for o in xs for k in (o["id"], o["slot"])}


def matches(left, right):
    # Retain mutually closest numeric occurrences. A tie cannot establish a location.
    best = defaultdict(list)
    opts = []
    for (delta, _, _), l, r in options(left, right):
        if not l.get("m") or not r.get("m") or not independent(l, r):
            continue
        best[0, l["id"]].append(delta)
        best[1, r["id"]].append(delta)
        opts.append((delta, l, r))
    grouped = defaultdict(list)
    for d, l, r in opts:
        if all(d == min(best[key]) and best[key].count(d) == 1 for key in ((0, l["id"]), (1, r["id"]))):
            grouped[axis(l), axis(r)].append((l, r))
    for pair, rows in sorted(grouped.items()):
        if len(rows) < 3:
            continue
        rows.sort(key=lambda v: (float(v[0]["z"]) + float(v[1]["z"]), v[0]["id"], v[1]["id"]))
        a, b = [[t[i] for t in rows] for i in (0, 1)]
        if any(len(set(float(o["z"]) for o in items)) < 3 or not unique(items) for items in (a, b)):
            continue
        if not independent({"s": sum((e["s"] for e in a), [])}, {"s": sum((e["s"] for e in b), [])}):
            continue
        yield pair, a, b


def scale(seq):
    if not all(centered(o) for o in seq):
        return
    # A shared rail labelled in several places is not several independent lengths.
    if len({tuple(o["m"][:4]) for o in seq}) != len(seq):
        return
    value = sum(width(o) for o in seq) / sum(float(o["z"]) for o in seq)
    if all(abs(width(o) - value * float(o["z"])) <= precision(o) + 0.02 * width(o) for o in seq):
        return value


def normalized(seq, s, sign):
    return [sorted(sign * v / s for v in bounds(o)) for o in seq]


def resolved(a, b, sa, sb):
    if not sa or not sb:
        return
    for sign in (1, -1):
        A = normalized(a, sa, 1)
        B = normalized(b, sb, sign)
        # All measured ends must agree on one offset, in physical units.
        lower, upper = float("-inf"), float("inf")
        for l, r, al, br in zip(a, b, A, B):
            eps = max(precision(l) / sa, precision(r) / sb)
            eps += abs(float(l["z"]) - float(r["z"])) * 0.5
            for x, y in zip(al, br):
                lower = max(lower, y - x - eps)
                upper = min(upper, y - x + eps)
        if lower <= upper:
            yield dict(method="intervals", sign=sign, offset=(lower + upper) * 0.5, scales=[sa, sb])


def independent_scale(group, all_rows, i, line):
    used = positions(group)
    sources = {s for o in group for s in o["s"]}
    # Perpendicular dimensions ending at the same boundary give an independent ruler.
    anchors = [
        o
        for o in all_rows
        if centered(o)
        and axis(o) != i
        and not used.intersection(positions([o]))
        and not sources.intersection(o["s"])
        and min(abs(v - line) for v in bounds(o)) <= precision(o)
    ]
    # Two OCR alternatives at a single position cannot cast two votes.
    # Drop that position entirely. Do not pick the reading that gives a convenient scale.
    slots = defaultdict(list)
    for o in anchors:
        slots[o["slot"]].append(o)
    anchors = [g[0] for g in slots.values() if len(g) == 1]
    if len(set(float(o["z"]) for o in anchors)) < 2 or not unique(anchors):
        return
    anchors.sort(key=lambda o: o["id"])
    s = scale(anchors)
    if s:
        return s, anchors


def rail(template, ts, group, all_rows):
    # Never replace a resolved or conflicting native span with an inferred span.
    if not ts or any(o["m"][-1] == "vector" for o in group):
        return
    i = axis(group[0])
    common = set.intersection(*[{tuple(c) for c in o["lines"] if c[0] == i} for o in group])
    if not common:
        return
    for _, l, h, t in sorted(common):
        ref = independent_scale(group, all_rows, i, t)
        if not ref:
            continue
        s, anc = ref
        if not any(not centered(o) for o in group):
            continue
        for sign in (1, -1):
            spans = normalized(template, ts, sign)
            seen = set()
            for edge, origin in [(0, l), (1, h)]:
                shift = origin - s * (min(x[0] for x in spans) if not edge else max(x[1] for x in spans))
                # Both ends of a complete ruler can certify exactly the same transform.
                if round(shift, 8) in seen:
                    continue
                seen.add(round(shift, 8))
                projected = []
                for o, span in zip(group, spans):
                    lo, hi = [s * x + shift for x in span]
                    mid = (lo + hi) / 2
                    if lo < l - precision(o) or hi > h + precision(o):
                        break
                    if not o["b"][i] <= mid <= o["b"][i + 2]:
                        break
                    projected.append([lo, hi])
                else:
                    # Distinct labels must occupy separate positions in the right order.
                    order = lambda vals: sorted(range(len(vals)), key=lambda k: vals[k])
                    c = [center(o["b"], i) for o in group]
                    if len(set(c)) < len(group) or order(c) != order([sum(v) for v in projected]):
                        continue
                    yield dict(
                        method="rail",
                        sign=sign,
                        offset=shift,
                        scales=[ts, s],
                        line=[i, l, h, t],
                        anchors=[o["id"] for o in anc],
                        anchor_sources=[o["s"] for o in anc],
                        projected=projected,
                        edge=edge,
                    )


def extra(e, inv):
    if e["scope"] != "x" or e["registered"]:
        return [], None
    left, right = [inv["x"].get(e[t], []) for t in ("a", "b")]
    hypotheses = []
    for (i, j), a, b in matches(left, right):
        sa = scale(a)
        sb = scale(b)
        plans = list(resolved(a, b, sa, sb))
        if bool(sa) != bool(sb):
            for template, ts, amb, items, end in ((a, sa, b, right, 1), (b, sb, a, left, 0)):
                for t in rail(template, ts, amb, items):
                    plans.append(dict(t, shared_end=end))
        for t in plans:
            hits = [record(l, r, "axis " + t["method"]) for l, r in zip(a, b)]
            hypotheses.append((hits, dict(t, axes=[i, j])))
    if len(hypotheses) != 1:
        return [], None
    return hypotheses[0]


class DocumentAxes:
    """Intersect index postings of an already matched signature, never issue new pairs."""

    def __init__(self, inv):
        self.index = defaultdict(list)
        for u, seq in inv["x"].items():
            for o in seq:
                if o["m"] and centered(o):
                    self.index[D(o["z"])].append(((u, axis(o)), o))
        self.values = sorted(self.index)

    def witnesses(self, hit):
        # A witness must agree with both reported lengths, not transitively chain 2% steps.
        x, y = sorted(map(D, hit["z"]))
        lo = bisect_left(self.values, y * D(".98"))
        hi = bisect_right(self.values, x / D(".98"))
        hits = defaultdict(list)
        for z in self.values[lo:hi]:
            for key, o in self.index[z]:
                hits[key].append(o)
        # Apply the same closest-value rule used to propose the original correspondence.
        for key, seq in hits.items():
            gap = lambda o: max(abs(D(o["z"]) - x), abs(D(o["z"]) - y))
            best = min(map(gap, seq))
            hits[key] = [o for o in seq if gap(o) == best]
        return hits

    def repeated(self, e, hits, inv):
        if not hits:
            return []
        posts = [self.witnesses(h) for h in hits]
        keys = set.intersection(*(set(p) for p in posts))
        source = {o["id"]: o for o in inv["x"][e["a"]]}

        def along(o):
            return sum(bounds(o)) * 0.5 if centered(o) else center(o["b"], axis(o))

        ref = [source[h["ids"][0][0]] for h in hits]

        def ordering(rows):
            return sorted(range(len(rows)), key=lambda i: along(rows[i]))

        order = ordering(ref)
        found = []
        for u, i in sorted(keys):
            if u in (e["a"], e["b"]):
                continue
            seq = [p[u, i] for p in posts]
            # Allow coincident repeated readings, not conflicting endpoints or reuse of a source.
            if any(max(map(along, g)) - min(map(along, g)) > precision(*g) for g in seq):
                continue
            row = [
                min(
                    g,
                    key=lambda o: (abs(D(o["z"]) - D(h["z"][0])) + abs(D(o["z"]) - D(h["z"][1])), o["id"]),
                )
                for g, h in zip(seq, hits)
            ]
            if unique(row) and scale(row) and ordering(row) in (order, order[::-1]):
                found.append(dict(view=u, axis=i, ids=[o["id"] for o in row]))
        return found
