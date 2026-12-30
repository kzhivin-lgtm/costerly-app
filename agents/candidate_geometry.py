"""7.8. Nominate cross-sheet views using independent 7.3 measurements and native spans."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from decimal import Decimal
from itertools import combinations

TOL = Decimal(".98")


def close(x, y):
    return min(x, y) >= max(x, y) * TOL


def _positions(view):
    slots = defaultdict(lambda: defaultdict(set))
    for occ in view["occurrences"]:
        value = Decimal(str(occ.get("value_mm") or 0))
        if value > 0:
            slot = occ.get("ambiguity_key") or occ["occurrence_id"]
            slots[slot][value].update(occ.get("source_fact_ids") or ())
    values = defaultdict(list)
    for choices in slots.values():
        if len(choices) == 1:
            value, refs = next(iter(choices.items()))
            if refs:
                values[value].append(frozenset(refs))
    return dict(values)


class View:
    """The same numeric value at two positions is still one matching feature."""

    def __init__(self, view, ledger):
        self.values = vals = _positions(view)
        self.totals = set()
        self.extent_axes = set()
        self.closed = set()
        self.axes = defaultdict(set)
        self.runs = defaultdict(set)
        lines = defaultdict(set)
        per = [defaultdict(set), defaultdict(set)]
        for occ in view["occurrences"]:
            d = Decimal(str(occ.get("value_mm") or 0))
            if d not in vals:
                continue
            for sid in occ.get("source_fact_ids", ()):
                span = ledger.get(sid, {}).get("span")
                if not span:
                    continue
                ax = span["axis"]
                start, end = span["start"], span["end"]
                a, b = sorted((start[ax], end[ax]))
                if a == b:
                    continue
                self.axes[d].add(ax)
                if not any(sid in ids for ids in vals[d]):
                    continue
                per[ax][a, b, d].add(occ.get("ambiguity_key") or occ["occurrence_id"])
                lines[ax, a, b, d].add(tuple(sorted((start[1 - ax], end[1 - ax]))))
        for axis, seg in enumerate(per):
            if not seg:
                continue
            lo = min(a for a, b, d in seg)
            hi = max(b for a, b, d in seg)
            outgoing = defaultdict(list)
            for (a, b, d), ids in seg.items():
                outgoing[a].append((b, d, ids))
                if (b - a) >= (hi - lo) * float(TOL):
                    self.totals.add(d)
                    self.extent_axes.add(axis)
            # The neighboring segments must have different physical dimension positions.
            # Coarse dimensional tolerance is used for values, never for closing a path.
            for (a, b, v), ids in seg.items():
                for c, w, ids2 in outgoing.get(b, ()):
                    if not ids.isdisjoint(ids2):
                        continue
                    same = lines[axis, a, b, v] & lines[axis, b, c, w]
                    if not same:
                        continue
                    for end, z, keys in outgoing.get(a, ()):
                        if end == c and keys.isdisjoint(ids | ids2) and close(v + w, z):
                            self.closed.add(z)
                    for end, z, ids3 in outgoing.get(c, ()):
                        if not ids3.isdisjoint(ids | ids2):
                            continue
                        if not same & lines[axis, c, end, z]:
                            continue
                        triple = (v, w, z)
                        for val in triple:
                            self.runs[val].add(triple)
                        for stop, d, keys in outgoing.get(a, ()):
                            if (
                                stop == end
                                and keys.isdisjoint(ids | ids2 | ids3)
                                and close(v + w + z, d)
                            ):
                                self.closed.add(d)


def aligned(v1, v2, x, y):
    return any(
        all(close(i, j) for i, j in zip(first, other))
        for first in v1.runs.get(x, ())
        for second in v2.runs.get(y, ())
        for other in (second, second[::-1])
    )


def perp(view, x, y):
    return any(ax != ay for ax in view.axes.get(x, ()) for ay in view.axes.get(y, ()))


def support(info, a, b, x, y, peers):
    """Rebuild a three-view witness only from exact dimensions of the two current sheets."""
    if x != y:
        return None
    p, q = info[a], info[b]
    candidates = []
    for u in peers:
        if u == a or u == b:
            continue
        if u not in info:
            continue
        t = info[u]
        # Each side has its own measurement. Exclude values that all three share.
        if x in t.values:
            continue
        av = (p.values.keys() & t.values.keys()) - q.values.keys()
        bv = (q.values.keys() & t.values.keys()) - p.values.keys()
        if not av or not bv:
            continue
        if any(
            perp(p, x, i) and perp(q, y, j) and perp(t, i, j) for i in av for j in bv
        ):
            candidates.append(("triangle", u))
        elif not any(r.axes for r in (p, q, t)) and len(av) >= 2 and len(bv) >= 2:
            candidates.append(("complement", u))
        if len(candidates) > 1:
            return None
    return candidates[0] if candidates else None


def _independent(values, x, y):
    return x != y and any(s.isdisjoint(t) for s in values[x] for t in values[y])


def _distinct(matches):
    left, right = set(), set()
    result = []
    for _, x, y in sorted(matches):
        if x not in left and y not in right:
            left.add(x)
            right.add(y)
            result.append((x, y))
    return result


def _evidence(info, peers, a, b, values, signature):
    first, second = info[a], info[b]
    reasons = {"signature"} if signature else set()
    witnesses = set()
    for x, y in values:
        same = x == y and x in first.totals and y in second.totals
        if same:
            if len(values) > 1:
                reasons.add("extent")
            if len(first.extent_axes) == len(second.extent_axes) == 2:
                reasons.add("both_axial_totals")
            if x in first.closed or y in second.closed:
                reasons.add("sum")
        if aligned(first, second, x, y):
            reasons.add("run")
        proof = support(info, a, b, x, y, peers)
        if proof and (same or proof[0] == "complement" or len(values) > 1):
            reasons.add(proof[0])
            witnesses.add(proof[1])
    return reasons, witnesses


def nominations(inventory, pg, ledger):
    info = {row["group_id"]: View(row, ledger) for row in inventory}
    postings = defaultdict(set)
    by_page = defaultdict(lambda: defaultdict(set))
    sheets = defaultdict(set)
    for u, p in pg.items():
        sheets[p].add(u)
    for u, v in info.items():
        for d in v.values:
            postings[d].add(u)
            by_page[pg[u]][d].add(u)
    keys = sorted(postings)
    band = {
        d: keys[bisect_left(keys, d * TOL) : bisect_right(keys, d / TOL)] for d in keys
    }
    for p in sorted(by_page):
        for distance in (1, 2):
            q = p + distance
            if q not in by_page:
                continue
            hits = defaultdict(list)
            for x, owners in by_page[p].items():
                for y in band[x]:
                    for b in by_page[q].get(y, ()):
                        for a in owners:
                            hits[a, b].append((abs(x - y), x, y))
            peers = sheets[p] | sheets[q]
            for (a, b), matches in hits.items():
                values = _distinct(matches)
                signature = False
                if len(values) > 1:
                    # The combination must occur together in an individual view.
                    common = set.intersection(
                        *(postings[x] | postings[y] for x, y in values)
                    )
                    signature = len({pg[i] for i in common}) == 2 and any(
                        _independent(info[a].values, x, i)
                        and _independent(info[b].values, y, j)
                        for (x, y), (i, j) in combinations(values, 2)
                    )
                if distance == 1:
                    reasons, witnesses = _evidence(info, peers, a, b, values, signature)
                elif signature:
                    reasons, witnesses = {"signature"}, set()
                else:
                    continue
                if reasons:
                    yield tuple(sorted((a, b))), reasons, witnesses
