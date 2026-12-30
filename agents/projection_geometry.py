"""Projection geometry in the display frame. No Type, Role or item assignments."""

from collections import defaultdict
from itertools import product, permutations

from agents.detection_page_fusion import center, valid


def lengths(view, ledger):
    """Record anchored spans and the shortest nontrivial runs. A repeated OCR copy is not a run."""
    axes = defaultdict(set)
    spans = set()
    for occ in view["occurrences"]:
        val = str(occ["value_mm"])
        for f in occ.get("source_fact_ids", ()):
            row = ledger.get(f, {})
            if not (z := row.get("span")):
                continue
            k = z["axis"]
            start, end = sorted(
                [tuple(z["start"]), tuple(z["end"])], key=lambda a: a[k]
            )
            if start == end:
                continue
            axes[val].add(k)
            spans.add((k, start, end, val))
    incoming = defaultdict(set)
    runs = set()
    for k, a, b, v in spans:
        incoming[k, b].add(v)
    for k, a, b, v in spans:
        for prev in incoming[k, a]:
            runs.add((k, *sorted([prev, v])))
    return axes, runs


def alignment(tri, top, geometries):
    # Test both orthogonal rotations of the drawing and either orientation of the plan.
    # One compatible run is stronger than an incidental shared height and width.
    others = [g for g in tri["views"] if g != top]
    x, y = others
    common = {frozenset((a, b)): vals for a, b, vals in tri["dimensions"]}

    def score(i, j, ax, bx):
        a, chain = geometries[i]
        b, other = geometries[j]
        match = sorted((u, v) for k, u, v in chain if k == ax and (bx, u, v) in other)
        vals = common[frozenset((i, j))]
        direct = [v for v in vals if ax in a.get(v, ()) and bx in b.get(v, ())]
        return dict(
            views=[i, j],
            axes=[ax, bx],
            support=bool(direct or match),
            runs=match,
            direct=direct,
            missing=[v for v in vals if not a.get(v) or not b.get(v)],
        )

    variants = []
    for width, plan_width in product((0, 1), repeat=2):
        edges = [
            score(top, x, plan_width, width),
            score(top, y, 1 - plan_width, width),
            score(x, y, 1 - width, 1 - width),
        ]
        variants.append(
            dict(
                edges=edges,
                confirmed=sum(r["support"] for r in edges),
                run_count=sum(bool(r["runs"]) for r in edges[:2]),
                direct_count=sum(len(r["direct"]) for r in edges),
            )
        )
    return max(
        variants, key=lambda v: (v["confirmed"], v["run_count"], v["direct_count"])
    )


def registered(align, index, items, ledger, scale):
    # Test the same printed width
    # in a common drawing column or row. Alignment alone cannot prove identity.
    if not align["edges"][2]["support"]:
        return None
    for n, edge in enumerate(align["edges"][:2]):
        ax, bx = edge["axes"]
        if ax != bx or not align["edges"][1 - n]["support"]:
            continue
        first, second = edge["views"]

        def widths(uid):
            seen = []
            for o in items[uid]["occurrences"]:
                for sid in o.get("source_fact_ids", []):
                    f = ledger.get(sid, {})
                    b = valid(f.get("bbox"))
                    if not b:
                        continue
                    span = f.get("span")
                    if span and span["axis"] != ax:
                        continue
                    pos = (b[ax] + b[ax + 2]) / 2
                    scale = min(b[2] - b[0], b[3] - b[1])
                    ends = (
                        sorted((span["start"][ax], span["end"][ax])) if span else None
                    )
                    seen.append((str(o["value_mm"]), pos, scale, ends))
            return seen

        for a, b in product(widths(first), widths(second)):
            if a[0] != b[0] or a[0] not in edge["direct"] + edge["missing"]:
                continue
            if not (a[3] or b[3]):
                continue
            tol = min(a[2], b[2])
            if abs(a[1] - b[1]) > tol:
                continue
            if a[3] and b[3]:
                # Native spans on this sheet are in PDF points. Use the smaller label
                # height in its PDF frame, derived from the document page dimensions.
                if (
                    scale
                    and max(abs(u - v) for u, v in zip(a[3], b[3])) <= tol * scale[ax]
                ):
                    return True
            else:
                u, v = [valid(index[i].get("core_bbox")) for i in edge["views"]]
                if u and v and max(abs(u[j] - v[j]) for j in (ax, ax + 2)) <= tol:
                    return True
    return None


def layout(ids, index, dimensions, labels):
    # A plan above/below a view shares one projected coordinate.
    # A companion on the left/right shares the other. Rectangular proximity alone
    # is insufficient. Look for corresponding measured labels in both directions.
    boxes = {i: valid(index[i].get("core_bbox") or index[i].get("bbox")) for i in ids}
    coords = defaultdict(lambda: defaultdict(set))
    for uid in ids:
        for o in dimensions[uid]["occurrences"]:
            for sid in o.get("source_fact_ids", ()):
                b = labels.get(sid)
                if b:
                    coords[uid][str(o["value_mm"])].add(
                        (*center(b), min(b[2] - b[0], b[3] - b[1]))
                    )

    def align(i, j, ax):
        u, v = boxes[i], boxes[j]
        if not (u and v):
            return set()

        def overlap(k):
            return min(u[k + 2], v[k + 2]) - max(u[k], v[k])

        if overlap(ax) <= 0 or overlap(1 - ax) > 0:
            return set()
        return {
            value
            for value in coords[i].keys() & coords[j].keys()
            if any(
                abs(a[ax] - b[ax]) <= min(a[2], b[2])
                for a, b in product(coords[i][value], coords[j][value])
            )
        }

    for one, front, three in permutations(ids):
        a = align(front, one, 0)
        if not a:
            continue
        b = align(front, three, 1)
        if b and len(a | b) > 1:
            return True
    return None
