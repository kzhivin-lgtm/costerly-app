"""Register projections, positions and chain endpoints in the same physical frame."""

from collections import defaultdict
from decimal import Decimal as D
from itertools import combinations

from .measurements import (
    band,
    center,
    checked_chain,
    close,
    independent,
    mid,
    options,
    profile,
    reason,
    reserve,
    unique,
    unit,
)


def point(o):
    return (center(o["b"], 0), center(o["b"], 1))


def precision(*items):
    # Registration tolerance is based on label resolution, not length of the whole object.
    return max(2.0, min(map(unit, items)) * 0.25)


def axis(o):
    return o["m"][0]


def distance(p, q):
    return max(abs(x - y) for x, y in zip(p, q))


def shift_pair(l, r):
    return tuple(y - x for x, y in zip(point(l), point(r)))


def row(o):
    return o["m"][3]


def full(o):
    a, l, h, t, kind = o["m"]
    return kind == "vector" or abs(mid(o) - (l + h) / 2) <= unit(o) * 0.6


def bounds(o):
    return o["m"][1:3]


def width(o):
    return o["m"][2] - o["m"][1]


def physical_parent(o, peer):
    """A continuous raster rail may continue past the measured part.
    Allow exactly one supported endpoint and a centred printed total."""
    if full(o):
        return bounds(o)
    if not full(peer) or width(o) <= width(peer) or o["m"][4] != "raster":
        return
    a = axis(o)
    l, h = bounds(o)
    w = width(peer)
    candidates = [(s, t) for s, t in ((l, l + w), (h - w, h)) if o["b"][a] <= (s + t) / 2 <= o["b"][a + 2]]
    if len(candidates) == 1:
        return candidates[0]


def touched_edge(child, outer, px):
    """One-sided endpoint support for an off-centre raster label on a subdivided line."""
    a = axis(child)
    lo, hi = bounds(child)
    if child["m"][4] != "raster":
        return set()
    return {
        side
        for side, p in enumerate((outer[0] + px / 2, outer[1] - px / 2))
        if child["b"][a] <= p <= child["b"][a + 2] and lo <= p <= hi
    }


def diff(a, b):
    return abs(float(a["z"]) - float(b["z"]))


def valid(opts):
    return [(l, r) for _, l, r in opts if independent(l, r) and l["m"] and r["m"]]


def rigid(matches):
    """A repeated two-dimensional drawing must register at independent non-collinear points."""
    allowed = set()
    axial = [(l, r, shift_pair(l, r)) for l, r in matches if axis(l) == axis(r) and diff(l, r) == 0]
    for l, r, shift in axial:
        if (l["id"], r["id"]) in allowed:
            continue
        others = [
            (a, b, q)
            for a, b, q in axial
            if a["slot"] != l["slot"]
            and b["slot"] != r["slot"]
            and distance(q, shift) <= precision(l, r, a, b)
        ]
        if not any(axis(a) != axis(l) for a, _, _ in others):
            continue
        for (a, b, x), (c, d, y) in combinations(others, 2):
            if len({axis(a), axis(c), axis(l)}) != 2:
                continue
            if len({l["z"], a["z"], c["z"]}) != 3:
                continue
            if not unique([l, a, c]) or not unique([r, b, d]) or distance(x, y) > precision(a, b, c, d):
                continue
            lx, ly = point(l)
            ax, ay = point(a)
            cx, cy = point(c)
            # Reject three positions that only define one measurement row.
            if abs((lx - cx) * (ay - cy) - (ax - cx) * (ly - cy)) <= max(unit(l), unit(a), unit(c)) ** 2:
                continue
            allowed.update([(l["id"], r["id"]), (a["id"], b["id"]), (c["id"], d["id"])])
            break
    if allowed:
        # A single rigid translation has to explain every proposed landmark.
        # Separate clusters with mutually exclusive shifts cannot certify one another.
        ranges = [(shift, precision(l, r)) for l, r, shift in axial if (l["id"], r["id"]) in allowed]
        for a in (0, 1):
            if max(p[a] - tol for p, tol in ranges) > min(p[a] + tol for p, tol in ranges):
                return set()
    return allowed


def anchored(matches, axis_pair):
    """Register a common parent and homologous inner measurement, independent of the full crop."""
    locks = set()
    for u, v in matches:
        axes = axis(u), axis(v)
        if axes != axis_pair or diff(u, v):
            continue
        p = physical_parent(u, v)
        q = physical_parent(v, u)
        if not p or not q:
            continue
        w = p[1] - p[0]
        if abs(w - (q[1] - q[0])) > precision(u, v):
            continue
        if w < max(2 * unit(u), 2 * unit(v)):
            continue
        for l, r in matches:
            if (axis(l), axis(r)) != axes or diff(l, r) or D(l["z"]) >= D(u["z"]):
                continue
            if not unique([u, l]) or not unique([v, r]):
                continue
            if any(abs(row(big) - row(small)) > 10 * unit(big) for big, small in ((u, l), (v, r))):
                continue
            # The smaller reading has to measure a resolvable part of the common extent.
            px = w * float(D(l["z"]) / D(u["z"]))
            if px < max(unit(l), unit(r)):
                continue
            dl = mid(l) - sum(p) / 2
            dr = mid(r) - sum(q) / 2
            if max(abs(dl), abs(dr)) + (px / 2) > w / 2 + precision(u, v, l, r):
                continue
            if abs(dl - dr) > precision(u, v, l, r) and not touched_edge(l, p, px).intersection(
                touched_edge(r, q, px)
            ):
                continue
            if min(abs(dl), abs(dr)) <= max(unit(l), unit(r)):
                continue
            if full(l) and full(r):
                if abs(width(l) - width(r)) > precision(l, r):
                    continue
                if any(abs(width(o) - px) > precision(o, u, v) for o in (l, r)):
                    continue
            locks.add((u["id"], v["id"]))
            locks.add((l["id"], r["id"]))
    return locks


def projection_repair(groups, inv, pairs, old):
    """A clipped core does not erase the locations of owned measurement lines."""
    fixed, turn = old
    grid = defaultdict(set)
    extra = {}
    for e in pairs:
        if e["scope"] != "q":
            continue
        a, b = e["a"], e["b"]
        g, h = groups[a], groups[b]
        base = band(g, h)
        hits = set()
        for _, l, r in options(inv["q"].get(a, []), inv["q"].get(b, [])):
            if not independent(l, r) or not close(l, r):
                continue
            i = axis(l)
            if base == i:
                hits.add(i)
                continue
            if base is not None or diff(l, r) or not full(l) or not full(r):
                continue
            if distance(bounds(l), bounds(r)) > precision(l, r):
                continue
            # Use only the clipped views' own endpoint, never move a crop or steal its neighbours.
            if not any(not (q["box"][i] <= mid(o) <= q["box"][i + 2]) for q, o in ((g, l), (h, r))):
                continue
            if min(g["box"][3 - i], h["box"][3 - i]) > max(g["box"][1 - i], h["box"][1 - i]):
                continue
            hits.add(i)
        if len(hits) == 1:
            ax = next(iter(hits))
            grid[a].add((b, ax))
            grid[b].add((a, ax))
            if base is None:
                extra[a, b] = extra[b, a] = ax
    possible = defaultdict(set)
    for centre, targets in grid.items():
        for (u, i), (v, j) in combinations(targets, 2):
            if i == j or band(groups[u], groups[v]) is not None:
                continue
            if (centre, u) not in extra and (centre, v) not in extra:
                continue
            possible[u, v].add((1 - i, 1 - j))
            possible[v, u].add((1 - j, 1 - i))
    more = {
        k: next(iter(v)) for k, v in possible.items() if len(v) == 1 and k not in turn and k not in fixed
    }
    return extra, more


def repeated(o, rows):
    """Separate measurements of the same extent at two sides of a projection."""
    if not full(o):
        return False
    for other in rows:
        if not other["m"] or axis(o) != axis(other) or diff(o, other) or not unique([o, other]):
            continue
        if abs(row(other) - row(o)) <= 2 * max(unit(o), unit(other)):
            continue
        if abs(mid(o) - mid(other)) > precision(o, other):
            continue
        if distance(bounds(o), bounds(other)) <= precision(o, other):
            return True
        if other["m"][4] == "raster" and min(
            abs(left - right) for left, right in zip(bounds(o), bounds(other))
        ) <= precision(o, other):
            return True
    return False


def split(o, rows):
    """A printed whole independently confirmed by two ordered, bounded parts."""
    if not bounds(o)[0] < mid(o) < bounds(o)[1]:
        return False
    by_row = defaultdict(list)
    for p in rows:
        if not p["m"] or axis(o) != axis(p) or D(p["z"]) >= D(o["z"]):
            continue
        if abs(row(p) - row(o)) <= precision(o, p):
            continue
        if bounds(o)[0] < mid(p) < bounds(o)[1]:
            by_row[round(row(p))].append(p)
    for seq in by_row.values():
        if len(seq) != 2 or not unique([o, *seq]) or sum(D(p["z"]) for p in seq) != D(o["z"]):
            continue
        u, v = sorted(seq, key=mid)
        left, right = bounds(o)
        cut = left + width(o) * float(D(u["z"]) / D(o["z"]))
        if distance([mid(u), mid(v)], [(left + cut) / 2, (right + cut) / 2]) > precision(o, u, v):
            continue
        if any(
            t["m"][4] == "raster" and distance(bounds(t), [left, right]) > precision(t, o) for t in (u, v)
        ):
            continue
        if any(
            t["m"][4] == "vector" and distance(bounds(t), want) > precision(t, o)
            for t, want in [(u, [left, cut]), (v, [cut, right])]
        ):
            continue
        return True
    return False


def complementary(l, r, ls, rs):
    if axis(l) == axis(r) or diff(l, r):
        return False
    if abs(width(l) - width(r)) > precision(l, r):
        return False
    return (repeated(l, ls) and split(r, rs)) or (repeated(r, rs) and split(l, ls))


def match(r, e, inv, proj, fix, vec):
    a, b, sc = e["a"], e["b"], e["scope"]
    ls, rs = [inv[sc].get(v, []) for v in (a, b)]
    if not ls or not rs:
        return []
    force, turn = (d.get((a, b)) for d in proj)
    aligned = band(r["groups"][a], r["groups"][b])
    extra, newturn = fix
    opts = list(options(ls, rs))
    pairs = valid(opts)
    if not pairs and not e["chain"]:
        return []
    rigidset = rigid(pairs)
    locks = {ax: anchored(pairs, ax) for ax in {(axis(l), axis(q)) for l, q in pairs}}
    axes = {ax for ax, ids in locks.items() if ids and ax[0] == ax[1]}
    # Compare independent matched locations when a width and a height are equal.
    # A layout-only turn cannot overrule a better supported span on the same view.
    support = {
        ax: {(l["z"], round(mid(l)), round(mid(q))) for l, q in pairs if (l["id"], q["id"]) in ids}
        for ax, ids in locks.items()
    }
    constrained = defaultdict(list)
    if not force and turn:
        for ax in axes:
            if len(support[ax]) <= len(support.get(turn, ())):
                continue
            for endpoint in (0, 1):
                if ax[endpoint] != turn[endpoint]:
                    continue
                # A parent measurement can constrain other children on the same
                # rail even if their IDs differ. Leave unrelated intervals alone.
                for l, q in pairs:
                    if (l["id"], q["id"]) not in locks[ax]:
                        continue
                    part, peer = (l, q) if endpoint == 0 else (q, l)
                    hull = physical_parent(part, peer)
                    if hull:
                        constrained[endpoint].append((part, hull))
    edge = []
    for k, l, q in opts:
        if not independent(l, q) or not l["m"] or not q["m"]:
            continue
        i, j = axis(l), axis(q)
        ids = l["id"], q["id"]
        if force and (i, j) != force:
            continue
        witness = reason(l, q, opts, ls, rs, force, turn, aligned)
        anchored_pair = ids in locks.get((i, j), set())
        if witness == "translated":
            if ids in rigidset:
                witness = "2D shift"
            elif anchored_pair and sc == "q":
                witness = "bounded shift"
            else:
                witness = None
        if not witness and ids in rigidset:
            # A single label on one axis can have two independent landmarks
            # on the other. Do not require another one-dimensional shift.
            witness = "2D shift"
        if (i, j) == turn and any(
            lo <= mid(child) <= hi and abs(row(child) - row(parent)) <= 10 * unit(parent)
            for endpoint, child in enumerate((l, q))
            for parent, (lo, hi) in constrained[endpoint]
        ):
            continue
        if not witness and sc == "q":
            if (
                i == j == extra.get((a, b))
                and close(l, q)
                and full(l)
                and full(q)
                and distance(bounds(l), bounds(q)) <= precision(l, q)
            ):
                witness = "owned span"
            elif (
                (i, j) == newturn.get((a, b))
                and full(l)
                and full(q)
                and reason(l, q, opts, ls, rs, force, (i, j), aligned)
            ):
                witness = "owned turn"
            elif i != j and (i, j) in (force, turn) and anchored_pair:
                witness = "inner span"
            elif aligned is None and not turn and not force and complementary(l, q, ls, rs):
                witness = "repeated and partitioned"
        if not witness:
            continue
        distance_key = abs(mid(l) - mid(q)) if aligned == i == j else abs(profile(l, ls) - profile(q, rs))
        priority = 0 if witness == "registered" else 1 if anchored_pair else 2
        edge.append(((k[0], priority, distance_key, k[1], k[2]), l, q, witness))
    result = reserve(edge)
    if vec:
        for c in checked_chain(e, ls, rs, force, aligned):
            if not any(x["z"] == c["z"] for x in result):
                result.append(c)
    return result


def intervals(chain, seq):
    """Only continuous subruns of a fully checked printed partition. Never arbitrary subsets."""
    by_id = {o["id"]: o for o in seq}
    outer, left, right = [by_id[i] for i in chain["hull"]]
    rail = [left] + [by_id[i] for i in chain["ids"]] + [right]
    if not unique([outer, *rail]):
        return
    if sum(D(o["z"]) for o in rail) != D(outer["z"]):
        return
    sums = [D(0)]
    for p in rail:
        sums.append(sums[-1] + D(p["z"]))
    ticks = [bounds(outer)[0] + width(outer) * float(t / sums[-1]) for t in sums]
    # Keep the original candidate total fixed. All lengths are positive, so each
    # right endpoint has at most one admissible left endpoint.
    start = {v: i for i, v in enumerate(sums)}
    for j in range(2, len(sums)):
        i = start.get(sums[j] - D(chain["z"]))
        if i is None or j - i < 2:
            continue
        parts = rail[i:j]
        rest = [outer] + rail[:i] + rail[j:]
        yield dict(
            chain,
            ids=[p["id"] for p in parts],
            s=[s for p in parts for s in p["s"]],
            hull=[p["id"] for p in rest],
            hull_s=[s for p in rest for s in p["s"]],
            parts=[p["z"] for p in parts],
            lo=ticks[i],
            hi=ticks[j],
            origin=outer,
            original=chain["ids"] == [p["id"] for p in parts],
        )


def confirmed(r, e, inv, proj, chains, prior):
    if e["scope"] != "q":
        return prior
    a, b = e["a"], e["b"]
    common = band(r["groups"][a], r["groups"][b])
    result = prior.copy()
    seen = {tuple(map(D, t["z"])) for t in result}
    for u, v, index in [(a, b, 0), (b, a, 1)]:
        force, turn = [m.get((u, v)) for m in proj]
        proposals = defaultdict(list)
        for c in chains.get(u, []):
            targets = [o for o in inv["q"].get(v, []) if D(o["z"]) == D(c["z"]) and o["m"] and full(o)]
            if not targets:
                continue
            for s in intervals(c, inv["q"][u]):
                i = s["axis"]
                for o in targets:
                    j = axis(o)
                    if force and (i, j) != force:
                        continue
                    if not independent(s, o) or set(s["hull_s"]).intersection(o["s"]):
                        continue
                    tol = precision(s["origin"], o)
                    if abs(width(o) - (s["hi"] - s["lo"])) > tol:
                        continue
                    direct = i == j == common
                    if direct:
                        gap = distance([s["lo"], s["hi"]], bounds(o))
                        if gap > tol:
                            continue
                    else:
                        # An off-axis witness requires an independently mapped direction
                        # or a directly registered orthogonal side, and exactly one run.
                        gap = None
                    proposals[i, j].append((s, o, gap, (i, j) in (force, turn)))
        direct = {k for k, values in proposals.items() if len(values) == 1 and values[0][2] is not None}
        for (i, j), values in sorted(proposals.items()):
            if len(values) != 1:
                continue
            c, o, gap, mapped = values[0]
            if gap is None and not mapped and (1 - i, 1 - j) not in direct:
                continue
            key = (D(c["z"]), D(o["z"]))
            if key in seen:
                continue
            ids = [c["ids"], [o["id"]]]
            src = [c["s"], o["s"]]
            if index:
                ids.reverse()
                src.reverse()
            seen.add(key)
            result.append(
                dict(
                    z=[c["z"], c["z"]],
                    ids=ids,
                    s=src,
                    source=index,
                    why="inset" if c["original"] else "reanchored",
                    parts=c["parts"],
                    hull=c["hull"],
                    hull_s=c["hull_s"],
                    rail=[i, c["lo"], c["hi"], c["t"]],
                    witnesses=c["witnesses"],
                    target=o["m"],
                    gap=gap,
                )
            )
    return result
