"""Verify physical continuity using registered views, references, rail returns and partitions."""

from collections import defaultdict
from itertools import chain, combinations, product

import cv2
import numpy as np

from agents.detection_page_fusion import valid
from agents.schemas.detection_registry_schema import compile_detection_v5_semantic_facts

from .measurements import band


def edge(a, b):
    return tuple(sorted((a, b)))


def center(b, i):
    return (b[i] + b[i + 2]) * 0.5


def barrier(a, b, rules):
    i = band(a, b)
    if i is None:
        return False
    x, y = a["box"], b["box"]
    j = 1 - i
    lo, hi = sorted((x, y), key=lambda q: q[j])
    middle = (max(x[i], y[i]) + min(x[i + 2], y[i + 2])) * 0.5
    return any(
        axis == j and lo[j + 2] < t < hi[j] and start < middle < end
        for axis, t, start, end in rules.get(a["p"], [])
    )


def partial(a, b, i, region, boxes):
    # A row needs a pair of parallel faces in each drawing and a physical bearing on both sides.
    axis = 1 - i
    length = min(span(boxes[q]["box"], i) for q in (a, b))
    for s, t in product(region[a]["contacts"][axis], region[b]["contacts"][axis]):
        large, small = (a, b) if s[0][4] - s[0][3] >= t[0][4] - t[0][3] else (b, a)
        if large == b:
            s, t = t, s
        if s[0][4] - s[0][3] < 1.4 * (t[0][4] - t[0][3]):
            continue
        pairs = []
        for x, y in product(s, t):
            if max(abs(x[j] - y[j]) for j in (1, 2)) > 3:
                continue
            if abs((x[2] - x[1]) - (y[2] - y[1])) > 3:
                continue
            pairs.append((x, y))
        hits = []
        for x, y in sorted(pairs, key=lambda r: r[0][1:3]):
            if hits and x[1] - hits[-1][0][2] < max(x[2] - x[1], 0.026 * length):
                continue
            if hits and abs((x[2] - x[1]) - (hits[0][0][2] - hits[0][0][1])) > 3:
                continue
            hits.append((x, y))
        if len(hits) < 3 or hits[-1][0][2] - hits[0][0][1] < 0.15 * length:
            continue
        yield dict(method="bearing", w=large, parts=[large, small], axis=i, hits=hits)


def distinct(rows, d):
    return bool(rows) and max(rows) - min(rows) >= d


def corner(u, v, w, g, reg):
    # u shares the x frame with w; v shares y. Examine both contact directions.
    for i, (a, b) in enumerate(((u, v), (v, u))):
        j = 1 - i
        W = g[w]["box"]
        width, depth = span(W, i), span(W, j)
        ax = reg[a]["st"][j]
        by = reg[b]["st"][j]
        # Stems must have substance in the perpendicular view and continue beyond the rail.
        ends = [x for x, start, stop, _ in ax if stop - start >= 0.26 * span(g[a]["box"], j)]
        stems = [
            (x, start, stop)
            for x, start, stop, _ in reg[w]["st"][j]
            if stop - start >= 0.10 * depth and any(abs(x - z) <= 3 for z in ends)
        ]
        if len(stems) < 2:
            continue
        rails = [r for r in reg[w]["st"][i] if r[2] - r[1] >= 0.09 * width]
        # Both edges of a face land on two stems. A line crossing another is not sufficient.
        for n, (y, l, r, _) in enumerate(rails):
            for y2, l2, r2, _ in rails[n + 1 :]:
                if y2 - y > 0.40 * depth:
                    break
                if y2 - y < 0.055 * depth or max(abs(l2 - l), abs(r2 - r)) > 4:
                    continue

                def stem(t):
                    return next(
                        (
                            [x, s, e]
                            for x, s, e in stems
                            if abs(t - x) <= 3.5
                            and s <= y + 2
                            and e >= y2 - 2
                            and max(y - s, e - y2) > 0.18 * (y2 - y)
                        ),
                        None,
                    )

                left, right = stem(l), stem(r)
                if not left or not right:
                    continue
                side = next(
                    (
                        [x, s, e]
                        for x, s, e, _ in by
                        if max(abs(y - s), abs(y2 - e)) <= max(3, min(7, 0.1 * (y2 - y)))
                    ),
                    None,
                )
                if side:
                    return dict(
                        method="junction",
                        w=w,
                        parts=[a, b],
                        axis=i,
                        rails=[y, l, r, y2, l2, r2],
                        stems=[left, right],
                        profile=side,
                    )


def cell(a, b, w, g, reg, calls):
    # Two different, independently addressed faces must bracket one closed cell.
    for s, t in product(calls[a][w], calls[b][w]):
        if s["label"] == t["label"] or s["ref"] == t["ref"]:
            continue
        p, q = s["box"], t["box"]
        W = g[w]["box"]
        i = min((0, 1), key=lambda h: abs(center(p, h) - center(q, h)))
        j = 1 - i
        size = max(span(p, i), span(q, i))
        at = (center(p, i) + center(q, i)) * 0.5
        if abs(center(p, i) - center(q, i)) > size:
            continue
        lo, hi = sorted([center(p, j), center(q, j)])
        if hi - lo < 4 * size:
            continue
        bars = [
            row
            for row in reg[w]["st"][i]
            if lo + size < row[0] < hi - size and row[1] + size < at < row[2] - size
        ]
        walls = reg[w]["st"][j]
        candidates = []
        for (y, l, r, _), (y2, l2, r2, _) in combinations(bars, 2):
            if not 1.5 * size < y2 - y < min(0.62 * (hi - lo), 0.45 * span(W, j)):
                continue
            if max(abs(l - l2), abs(r - r2)) > size * 0.4 or r - l > 0.65 * span(W, i):
                continue

            def return_wall(x):
                return next(
                    (
                        [z, st, end]
                        for z, st, end, _ in walls
                        if abs(x - z) <= 4 and st <= y + 4 and end >= y2 - 4
                    ),
                    None,
                )

            left, right = return_wall(l), return_wall(r)
            if left and right:
                candidates.append([l, y, r, y2, left, right])
        if not candidates:
            continue
        # Opposed labels addressing different enclosures are not proof of a shared body.
        base = min(candidates, key=lambda t: t[3] - t[1])
        if any(h[3] < base[1] - size * 0.5 or h[1] > base[3] + size * 0.5 for h in candidates):
            continue
        return dict(method="cell", w=w, parts=[a, b], axis=i, calls=[s, t], cell=base)


def fact(a, b, claim):
    w = claim["w"]
    m = claim["method"]
    if m == "bearing":
        parts = ["projecting shelf bank", "vertical bearing"]
        msg = f"The section shows {len(claim['hits'])} projecting strips meeting the bearing at the levels of the full elevation."
    elif m == "junction":
        parts = ["parallel uprights", "transverse panel"]
        msg = "The two uprights in the plan land on both edges of the panel seen in the end view."
    else:
        parts = ["opposed cabinet faces", "common returns"]
        msg = "The two indicated faces terminate on opposite sides of a closed cabinet bay bounded by the returns in the plan."
    return dict(
        group_id_a=a,
        group_id_b=b,
        evidence_type="direct_shared_structure",
        strength="standard",
        source_fact_ids=["registry_view:" + z for z in sorted({a, b, w})],
        observation=msg,
        structural_witness=dict(
            kind="endpoint_complete_view_contains_partial" if w in (a, b) else "third_view_shows_both",
            witness_view_id=w,
            joined_parts=parts,
            connection=msg,
        ),
    )


def current(f, ids):
    # Apply the existing Registry validator to the observed physical join.
    ok, log = compile_detection_v5_semantic_facts(
        [f],
        visual_groups=[dict(group_id=i, evidence_class="object_evidence") for i in ids],
        source_facts=[dict(fact_id="registry_view:" + i) for i in ids],
    )
    return "ok" if ok else log["rejected"][0]["reason"]


def run(queue, groups, regions, rules, links, calls):
    pending = {}
    competitors = defaultdict(set)
    ids = set(regions)
    for u, v in queue:
        a, b = edge(u, v)
        if a == b or (a, b) in pending or not {a, b} <= ids:
            raise ValueError("Invalid Membership endpoints")
        active = []
        pending[a, b] = active
        k = band(groups[a], groups[b])
        if k is not None:
            result = next(partial(a, b, k, regions, groups), None)
            if result:
                active.append(result)
        for w in sorted(links.get(a, set()) & links.get(b, set()) & ids - {a, b}):
            i, j = (band(groups[z], groups[w]) for z in (a, b))
            if {i, j} != {0, 1}:
                continue
            m, n = (a, b) if i == 0 else (b, a)
            result = corner(m, n, w, groups, regions)
            if result:
                active.append(result)
        for w in sorted(set(calls.get(a, {})) & set(calls.get(b, {})) & ids - {a, b}):
            result = cell(a, b, w, groups, regions, calls)
            if result:
                active.append(result)
        for c in active:
            w = c["w"]
            c["A"] = current(fact(a, b, c), ids)
            c["separated"] = any(barrier(groups[z], groups[w], rules) for z in (a, b) if z != w)
            if not c["separated"] and c["method"] == "junction":
                for z, y in ((a, b), (b, a)):
                    competitors[w, z].add(y)
    output = []
    for (a, b), row in pending.items():
        for c in row:
            c["conflict"] = c["method"] == "junction" and any(
                len(competitors[c["w"], z]) > 1 for z in (a, b)
            )
            c["C"] = c["A"] == "ok" and not c["separated"] and not c["conflict"]
            c["B"] = c["C"] and c["method"] == "bearing"
        output.append(
            dict(
                u=a,
                v=b,
                A=any(c["A"] == "ok" for c in row),
                B=any(c["B"] for c in row),
                C=any(c["C"] for c in row),
                proofs=row,
            )
        )
    return output


def span(b, i):
    return b[2 + i] - b[i]


def horizontal_runs(binary, length):
    """Open rows and measure connected strokes without labelling the blank page.

    Horizontal dilation cannot fill a row cleared by erosion. Keep each
    occupied pair of scanlines plus one blank pair between disjoint runs.
    This preserves both eight-connectivity and OpenCV's two-row scan order.
    """
    kernel = np.ones((1, length), np.uint8)
    narrow = cv2.erode(binary, kernel)
    occupied = narrow.any(axis=1)
    if not occupied.any():
        return ()
    blocks = np.maximum.reduceat(occupied, np.arange(0, occupied.size, 2))
    keep = blocks.copy()
    keep[1:] |= blocks[:-1]
    index = None
    if not keep.all():
        index = np.flatnonzero(np.repeat(keep, 2)[: occupied.size])
        narrow = narrow[index]
    runs = cv2.dilate(narrow, kernel)
    stats = cv2.connectedComponentsWithStats(runs, connectivity=8)[2][1:]
    if index is not None:
        stats[:, cv2.CC_STAT_TOP] = index[stats[:, cv2.CC_STAT_TOP]]
    return stats


def linework(gray, b):
    if not gray.size:
        return
    for i, m in enumerate((gray, gray.T.copy())):
        h, w = m.shape
        limit = max(9, round(0.045 * w)) // 2 * 2 + 1
        # Opening individual rows first keeps hatching from making one large filled outline.
        binary = (m <= 222).astype("uint8")
        for x, y, l, t, count in horizontal_runs(binary, limit):
            if t > max(5, min(0.04 * h, 0.16 * l)) or count < l * t * 0.32:
                continue
            yield [i, round(float(y + t * 0.5 + b[1 - i]), 2), int(x + b[i]), int(x + l + b[i]), "p"]


def select(b, source):
    rows = [[], []]
    for i, t, x, y, origin in source:
        if not (b[1 - i] - 1 <= t <= b[3 - i] + 1 and b[i] - 2 <= x < y <= b[i + 2] + 2):
            continue
        if y - x < max(8, span(b, i) * 0.043):
            continue
        rows[i].append([t, x, y, origin])
    return [sorted(r) for r in rows]


def support(box, strokes, axis):
    # A strip has two observed parallel faces. It meets a longer support at a T.
    w = span(box, axis)
    d = span(box, 1 - axis)
    bars = [x for x in strokes[axis] if x[2] - x[1] >= 0.17 * w]
    stems = [s for s in strokes[1 - axis] if s[2] - s[1] >= 0.15 * d]

    def near(a, b):
        return abs(a - b) <= max(4, min(13, w * 0.029))

    seen = set()
    result = []
    for n, (y, x, r, z) in enumerate(bars):
        for h, l, t, q in bars[n + 1 :]:
            thickness = h - y
            if thickness > min(0.055 * d, (r - x) * 0.28):
                break
            if thickness < 3 or not near(x, l) or not near(r, t):
                continue
            (h + y) * 0.5
            for sx, sy, ey, s in stems:
                if sy > y + 2 or ey < h - 2:
                    continue
                if not (near(sx, x) or near(sx, r)):
                    continue
                if min(y - sy, ey - h) < max(2, thickness * 0.35):
                    continue
                tag = round(sx / 2), round(y / 2), round(h / 2)
                if tag in seen:
                    continue
                seen.add(tag)
                result.append([round(sx, 2), round(y, 2), round(h, 2), round(x, 2), round(r, 2), z + q + s])
    return result


def profiles(b, strokes, i):
    # Group contacts only on a common bearing line with a consistent far termination.
    w, d = span(b, i), span(b, 1 - i)
    rows = support(b, strokes, i)
    groups = []
    for x, y, h, l, r, src in rows:
        far = r if abs(x - l) < abs(x - r) else l
        for a, t, g in groups:
            if abs(x - a) < max(3, min(12, w * 0.015)) and abs(t - far) < max(4, min(22, w * 0.032)):
                g.append([x, y, h, l, r, src])
                break
        else:
            groups.append([x, far, [[x, y, h, l, r, src]]])
    keep = []
    for a, t, m in groups:
        if len(m) < 3:
            continue
        # Keep one representative when the same joint is observed in two channels.
        markers = []
        for row in sorted(m, key=lambda r: (r[1], r[2] - r[1], r[5])):
            if any(abs(row[1] - z[1]) <= 2.5 and abs(row[2] - z[2]) <= 2.5 for z in markers):
                continue
            markers.append(row)
        if len(markers) >= 3 and max(z[2] for z in markers) - min(z[1] for z in markers) >= 0.15 * d:
            keep.append(markers)
    return keep


def breaklines(gray):
    """Find uninterrupted partitions spanning at least half a sheet.

    The odd opening kernel covers at least half the axis. Every retained
    run crosses a central pixel, and adjacent runs are 8-connected.
    Scan those runs directly, without convolving a page-sized vertical kernel.
    """
    result = []
    for axis, image in enumerate((gray, gray.T)):
        h, w = image.shape
        threshold = round(h * 0.50) // 2 * 2 + 1
        mid = h // 2
        starts = []
        for center in {mid - 1, mid} if 2 * threshold == h else (mid,):
            ink = image[center] < 225
            if center != mid:
                ink &= image[mid] >= 225
            xs = np.flatnonzero(ink)
            if not len(xs):
                continue
            # Sentinel rows also cover strokes touching an image edge.
            blank = np.pad(image[:, xs] >= 225, ((1, 1), (0, 0)), constant_values=True)
            lo = center - np.argmax(blank[center::-1], axis=0)
            hi = center + 1 + np.argmax(blank[center + 2 :], axis=0)
            keep = hi - lo >= threshold
            starts.extend(zip(xs[keep], lo[keep], hi[keep]))
        if not starts:
            continue
        xs, lo, hi = np.asarray(sorted(starts)).T
        starts = np.r_[0, np.flatnonzero(np.diff(xs) > 1) + 1]
        ends = np.r_[starts[1:], len(xs)]
        for first, last in zip(starts, ends):
            width = int(last - first)
            if width < max(6, w * 0.004):
                result.append(
                    [
                        axis,
                        float(xs[first] + width * 0.5),
                        int(lo[first:last].min()),
                        int(hi[first:last].max()),
                    ]
                )
    return result


def features(gray, b, paths):
    # An empty path sequence already selects the raster-only observation.
    source = chain(linework(gray, b), ((*r, "v") for r in paths))
    st = select(b, source)
    return dict(st=st, contacts=[profiles(b, st, i) for i in (0, 1)])


def continuous(st, start, stop, where, tolerance=2):
    # Follow one coordinate, allowing line-width error but never walking across adjacent uprights.
    for x in sorted(
        {t for t, l, h, s in st if abs(t - where) <= tolerance and l <= start + 1 and h >= start - 1}
    ):
        b = start
        for l, h in sorted((l, h) for t, l, h, s in st if abs(t - x) <= 1.25):
            if l > b + 1.5:
                break
            b = max(b, h)
            if b >= stop - 1:
                return True
    return False


def through(c, reg):
    axis = c["axis"]
    hits = c["hits"]
    for i, u in enumerate(c["parts"]):
        first = hits[0][i]
        last = hits[-1][i]
        if not continuous(reg[u]["st"][axis], first[1], last[2], first[0]):
            return False
    return True


def pointer(gray, box, call, i, target):
    # Work along the ray from the OCR label toward the addressed interior. Inspect the actual head.
    j = 1 - i
    b = call["box"]
    a = gray if i == 0 else gray.T
    mid = center(b, i) - box[i]
    level = center(b, j) - box[j]
    direction = 1 if target > center(b, j) else -1
    em = max(span(b, 0), span(b, 1))
    gap = abs(target - center(b, j))
    left = max(0, round(mid - 1.9 * em))
    right = min(a.shape[1], round(mid + 1.9 * em + 1))
    ys = (round(level), round(level + direction * min(3.1 * em, gap)))
    lo = max(0, min(ys))
    hi = min(a.shape[0], max(ys) + 1)
    if hi <= lo or right <= left:
        return None
    im = a[lo:hi, left:right]
    if direction < 0:
        im = im[::-1]
    n, labels, stats, _ = cv2.connectedComponentsWithStats((im < 215).astype(np.uint8))
    for k, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if w < 0.78 * em or w > 3 * em or not 0.24 * w <= h <= 0.84 * w or y < 0.55 * em:
            continue
        if abs(x + w * 0.5 + left - mid) > 0.58 * em:
            continue
        pts = labels[y : y + h, x : x + w] == k
        # Triangle or chevron, hollow or filled. The wide end faces the letter, the tip faces the bay.
        spans = []
        for row in pts:
            xs = np.flatnonzero(row)
            if len(xs):
                spans.append((float(xs[-1] - xs[0] + 1), float((xs[-1] + xs[0]) * 0.5)))
        if len(spans) < h * 0.78:
            continue
        part = max(1, int(h * 0.25))
        near = np.median([v for v, z in spans[:part]])
        far = np.median([v for v, z in spans[-part:]])
        if near < 0.65 * w or far > 0.39 * w or abs(spans[-1][1] - w * 0.5) > 0.22 * w:
            continue
        if (
            np.mean(
                [abs(width / w - (1 - r / max(1, len(spans) - 1))) for r, (width, _) in enumerate(spans)]
            )
            > 0.22
        ):
            continue
        tip_j = int((lo + y + h - 1 if direction > 0 else hi - y - h) + box[j])
        tip_i = int(left + x + round(spans[-1][1]) + box[i])
        if direction * (target - tip_j) <= 0:
            continue
        return [tip_i, tip_j, direction]
    return None


def arrows(c, regions, g, images):
    w = c["w"]
    i = c["axis"]
    l, y, r, t = c["cell"][:4]
    heads = [pointer(images(w), g[w]["box"], call, i, (y + t) * 0.5) for call in c["calls"]]
    if not all(heads) or heads[0][-1] == heads[1][-1]:
        return None
    if not all(l < x < r and (z < y if d == 1 else z > t) for x, z, d in heads):
        return None
    return heads


def sheet_boundaries(a, b, rules):
    k = band(a, b)
    if k is None:
        return []
    x, y = a["box"], b["box"]
    j = 1 - k
    lo, hi = sorted((x, y), key=lambda q: q[j])
    middle = (max(x[k], y[k]) + min(x[k + 2], y[k + 2])) * 0.5
    return [
        r for r in rules.get(a["p"], []) if r[0] == j and lo[j + 2] < r[1] < hi[j] and r[2] < middle < r[3]
    ]


def slab(rule, rules, gray):
    # A long isolated line is a divider. Exempt only an outlined, capped and hatched band.
    axis, t, l, h = rule
    im = gray if axis == 1 else gray.T
    length = h - l
    for i, v, a, b in rules:
        if i != axis or max(abs(a - l), abs(b - h)) > max(4, length * 0.007):
            continue
        y, z = sorted([round(t), round(v)])
        if not 8 < z - y < min(0.14 * length, 0.1 * im.shape[0]):
            continue
        if min(np.max((im[y + 2 : z - 2, max(0, x - 4) : x + 5] < 223).mean(axis=0)) for x in (l, h)) < 0.8:
            continue
        inside = (im[y + 3 : z - 3, l + 4 : h - 4] < 225).astype(np.uint8)
        if min(inside.shape) < 3:
            continue
        # A diagonal fill crosses all sections, unlike a gap or labels touching an edge.
        density = [float(s.mean()) for s in np.array_split(inside, 8, axis=1)]
        if min(density) < 0.04 or max(density) > 0.7 or max(density) > min(density) * 2.2:
            continue
        score = max(
            float((inside[:-2, 2:] * inside[2:, :-2]).mean()),
            float((inside[:-2, :-2] * inside[2:, 2:]).mean()),
        )
        if score < 0.34 * inside.mean():
            continue
        return [y, z, l, h]
    return None


def check_claim(a, b, c, groups, reg, rules, images, whole):
    m = c["method"]
    w = c["w"]
    out = dict(c)
    obstacles = []
    for z in (a, b):
        if z == w:
            continue
        p = groups[w]["p"]
        obstacles.extend(sheet_boundaries(groups[z], groups[w], rules))
    if bool(obstacles) != bool(c["separated"]):
        raise ValueError("Inconsistent page partition evidence")
    out["unbroken"] = m != "bearing" or through(c, reg)
    out["heads"] = arrows(c, reg, groups, images) if m == "cell" else None
    out["aim"] = m != "cell" or bool(out["heads"])
    out["slabs"] = []
    if m == "cell" and out["aim"] and obstacles:
        out["slabs"] = [slab(rule, rules[p], whole(p)) for rule in obstacles]
    out["exempt"] = bool(out["slabs"]) and all(out["slabs"])
    out["C2"] = (
        (not c["separated"] or out["exempt"])
        and c["A"] == "ok"
        and not c["conflict"]
        and out["unbroken"]
        and out["aim"]
    )
    return out


def strips(st, b, i, minfrac, rail=True):
    # Two physically observed faces of the support.
    w, d = span(b, i), span(b, 1 - i)
    bars = [z for z in st[i] if z[2] - z[1] >= minfrac * w]
    for n, (y, l, r, s) in enumerate(bars):
        for h, a, c, m in bars[n + 1 :]:
            # A divider rail must be thin relative to the whole view. For a shelf in section,
            # use the observed projection and the run depth, not the width of its crop.
            cap = 0.025 * w + 4 if rail else float("inf")
            if h - y > min(0.05 * d, 0.22 * (r - l), cap):
                break
            if h - y < 3:
                continue
            yield y, h - y, l, r, a, c


def thin_distinct(arr):
    out = []
    for x in sorted(arr):
        if not out or x - out[-1] > 1.75:
            out.append(x)
    return out


def combs(reg, b, i):
    w = span(b, i)
    d = span(b, 1 - i)
    st = reg["st"]
    cross = [q for q in st[1 - i] if q[2] - q[1] >= max(0.10 * d, 0.055 * w)]
    if len(cross) < 5:
        return []
    profiles = []
    done = set()
    for y, t, l, r, a, c in strips(st, b, i, 0.33):
        lo = max(l, a)
        hi = min(r, c)
        if hi - lo < 0.33 * w or min(abs(l - a), abs(r - c)) > 0.035 * w:
            continue
        for sign in (-1, 1):
            # The terminating face is the one nearest the incoming dividers.
            level = y + (t if sign == 1 else 0)
            lim = min(4.0, max(1.6, t * 0.48))
            xs = thin_distinct(
                [
                    x
                    for x, s, e, _ in cross
                    if lo - 2 <= x <= hi + 2 and abs((s if sign == 1 else e) - level) <= lim
                ]
            )
            if len(xs) < 5:
                continue
            near = [
                [(x + v) * 0.5, v - x]
                for x, v in zip(xs, xs[1:])
                if max(2.4, 0.42 * t) <= v - x <= 1.62 * t
            ]
            if len(near) < 2 or not distinct([x[0] for x in near], 0.08 * w):
                continue
            key = round(level), sign, round(lo), round(hi), tuple(round(x) for x in xs)
            if key in done:
                continue
            done.add(key)
            profiles.append(
                dict(axis=i, at=level, thickness=t, side=sign, lo=lo, hi=hi, stops=xs, webs=near)
            )
    return profiles


def linked_comb(a, b, i, p, q, g):
    # Common frame only. Never fit new scale or offset to force a join.
    width = min(span(g[z]["box"], i) for z in (a, b))
    for x, y in product(p, q):
        if x["side"] == y["side"]:
            continue
        t = min(x["thickness"], y["thickness"])
        if abs(x["thickness"] - y["thickness"]) > max(2, 0.48 * t):
            continue
        # The start or end of the beam is localized to within its thickness.
        end = next(
            (
                (x[e] + y[e]) * 0.5
                for e in ("lo", "hi")
                if abs(x[e] - y[e]) <= max(x["thickness"], y["thickness"]) + 1
            ),
            None,
        )
        if end is None:
            continue
        tol = max(2, min(4, t * 0.65))
        hits = [
            [(u + v) / 2, du, dv]
            for (u, du), (v, dv) in product(x["webs"], y["webs"])
            if abs(u - v) <= tol and abs(du - dv) <= 2
        ]
        if not distinct([a[0] for a in hits], 0.08 * width):
            continue
        singles = [(u + v) / 2 for u, v in product(x["stops"], y["stops"]) if abs(u - v) <= tol]
        seq = [end]
        for stop in sorted([h[0] for h in hits] + singles, key=lambda z: abs(end - z)):
            if min(abs(stop - z) for z in seq) > 0.064 * width:
                seq.append(stop)
        if len(seq) < 4 or abs(seq[-1] - end) < 0.3 * width:
            continue
        gaps = [abs(v - u) for u, v in zip(seq, seq[1:])]
        if max(gaps) < 1.18 * min(gaps):
            continue
        w = max([(x["hi"] - x["lo"], a), (y["hi"] - y["lo"], b)])[1]
        if x["hi"] - x["lo"] == y["hi"] - y["lo"]:
            w = a if x["side"] == 1 else b
        return dict(method="comb", w=w, parts=[a, b], axis=i, rails=[x, y], common=hits, stops=seq)


def mean(a, y, z, x, r):
    region = a[max(0, round(y)) : round(z), max(0, round(x)) : round(r)]
    return float(region.mean()) if region.size else 0


def raster_profiles(reg, b, i, gray):
    # Look for a common vertical bearing exposed by a hatch boundary, and for solid transverse strips.
    j = 1 - i
    w = span(b, i)
    d = span(b, j)
    st = reg["st"]
    uprights = [x for x, l, r, _ in st[j] if r - l >= 0.23 * d]
    seen = []
    for y, t, l, r, aa, cc in strips(st, b, i, 0.18, rail=False):
        if max(abs(l - aa), abs(r - cc)) > max(3, min(0.022 * w, 13)):
            continue
        if t < 5 or r - l < 5 * t:
            continue
        if not any(
            abs(y - o[0]) <= 2 and abs(l - o[2]) <= 3 and abs(t - o[1]) <= 2 and abs(r - o[3]) <= 3
            for o in seen
        ):
            seen.append([y, t, l, r])
    if len(seen) < 4:
        return {}
    groups = []
    for v in sorted(seen):
        y, t, l, r = v
        for run in groups:
            first = run[0]
            if abs(t - first[1]) <= 2.5 and max(abs(l - first[2]), abs(r - first[3])) <= max(
                4, min(0.022 * w, 13)
            ):
                if y - run[-1][0] > max(0.03 * d, 2 * t):
                    run.append(v)
                break
        else:
            groups.append([v])
    out = defaultdict(list)
    a = None
    for run in groups:
        if len(run) < 4 or run[-1][0] - run[0][0] < 0.20 * d:
            continue
        if a is None:
            image = gray()
            a = ((image if i == 0 else image.T) < 227).astype("uint8")
        dark = []
        trans = defaultdict(list)
        for y, t, l, r in run:
            z = y - b[j]
            lo = l - b[i]
            hi = r - b[i]
            pad = max(1, round(t * 0.2))
            fill = mean(a, z + pad, z + t - pad, lo, hi)
            border = max(mean(a, z - t, z - pad, lo, hi), mean(a, z + t + pad, z + 2 * t, lo, hi))
            if fill > 0.38 and fill - border > 0.25:
                dark.append([y, t, l, r])
            for x in uprights:
                if not l < x < r or min(x - l, r - x) > 0.36 * (r - l):
                    continue
                width = min(t, 0.16 * (r - l))
                u = x - b[i]
                left = mean(a, z + pad, z + t - pad, u - width, u - 1)
                right = mean(a, z + pad, z + t - pad, u + 1, u + width)
                # One side is an actual patch of dense hatch. The projecting side is clear.
                if x - l < r - x:
                    left, right = right, left
                if right > 0.58 and right - left > 0.42:
                    trans[x].append([y, t, l, r])
        if len(dark) >= 4:
            out["wide"].append(dark)
        for x, levels in trans.items():
            if len(levels) >= 4 and continuous(st[j], levels[0][0], levels[-1][0] + levels[-1][1], x):
                out["short"].append((x, levels))
    return out


def matched_stack(a, b, i, p, q, g):
    for short, wide, P, Q in ((a, b, p, q), (b, a, q, p)):
        for (x, S), T in product(P.get("short", []), Q.get("wide", [])):
            if T[0][3] - T[0][2] < 1.4 * (S[0][3] - S[0][2]):
                continue
            matches = [
                (s, t)
                for s, t in product(S, T)
                if abs(s[0] - t[0]) <= 3 and abs(s[0] + s[1] - t[0] - t[1]) <= 3
            ]
            if len(matches) < 4:
                continue
            if matches[-1][0][0] - matches[0][0][0] < 0.18 * min(span(g[z]["box"], 1 - i) for z in (a, b)):
                continue
            return dict(method="hatch", w=wide, parts=[short, wide], axis=i, support=x, levels=matches)


def approve(a, b, claim, ids):
    row = fact(a, b, claim)
    if claim["method"] == "comb":
        msg = "Multiple paired divider ends stop against the two faces of the continuous horizontal rail in a common nonuniform sequence."
        parts = ["dividers", "continuous bearing rail"]
    else:
        msg = "The section shows projecting shelf landings against an uninterrupted bearing at the levels of the visible transverse strips."
        parts = ["shelves", "continuous bearing"]
    row["observation"] = msg
    row["structural_witness"].update(connection=msg, joined_parts=parts)
    claim["validation"] = current(row, ids)
    return claim["validation"] == "ok"


def reverse(v):
    return dict(
        v,
        lo=-v["hi"],
        hi=-v["lo"],
        stops=sorted(-x for x in v["stops"]),
        webs=sorted([-x, y] for x, y in v["webs"]),
    )


def physical_order(a, b, i, p, q, g):
    evidence = []
    # Keep original measurement tolerances. Try each physical anchor, independent of reading order.
    for x, y in product(p, q):
        if x["side"] == y["side"]:
            continue
        for backwards in (False, True):
            left, right = (reverse(x), reverse(y)) if backwards else (x, y)
            c = linked_comb(a, b, i, [left], [right], g)
            if not c:
                continue
            if backwards:
                c["rails"] = [x, y]
                c["common"] = [[-r, s, t] for r, s, t in c["common"]]
                c["stops"] = [-r for r in c["stops"]]
            c["anchor"] = "high" if backwards else "low"
            # Equal span and two opposite localizations leave no unique containing view.
            evidence.append(c)
    if len({c["w"] for c in evidence}) != 1:
        return None
    return max(evidence, key=lambda c: (len(c["common"]), len(c["stops"])))


def record(reg, box, i):
    out = combs(reg, box, i)
    for q in out:

        def supported(at):
            y = q["at"]
            side = q["side"]
            t = q["thickness"]
            # Require a return on the same side as the dividers. Its length must already qualify as a stem.
            return any(
                abs(x - at) <= t + 1
                and l - 2 <= y <= h + 2
                and (h - y if side == 1 else y - l) >= max(0.10 * span(box, 1 - i), 0.055 * span(box, i))
                for x, l, h, _ in reg["st"][1 - i]
            )

        q["returns"] = {e: supported(q[e]) for e in ("lo", "hi")}
    return out


def confirmed(a, b, i, p, q, g):
    c = physical_order(a, b, i, p, q, g)
    if not c:
        return None
    end = "lo" if c["anchor"] == "low" else "hi"
    pts = c["stops"].copy()
    if not all(r["returns"][end] for r in c["rails"]):
        pts = pts[1:]
    if len(pts) < 3:
        return None
    # Adjacent spaces can differ by up to four localization errors if the underlying pitch is uniform.
    err = max(2, min(4, min(r["thickness"] for r in c["rails"]) * 0.65))
    lengths = [abs(v - u) for u, v in zip(pts, pts[1:])]
    if max(lengths) - min(lengths) <= 4 * err:
        return None
    c["verified_landings"] = pts
    return c


class Cache:
    def __init__(self):
        self.combs = {}
        self.stacks = {}

    def flush(self):
        self.combs.clear()
        self.stacks.clear()


def study(inp, images, whole, cache=None, keys=None, mode="off"):
    q, g, reg, rules, links, calls = inp
    if cache is None:
        cache = Cache()
    if keys is None:
        keys = {u: u for u in reg}
    base = run(*inp)
    rows = []
    for orig in base:
        a, b = orig["u"], orig["v"]
        old = [check_claim(a, b, c, g, reg, rules, images, whole) for c in orig["proofs"]]
        guards = any(c["C2"] for c in old)
        extra = []
        i = band(g[a], g[b])
        if i is not None and not barrier(g[a], g[b], rules):

            def gather(u):
                box = g[u]["box"]
                t = (keys[u], i, mode)
                s = (keys[u], i)
                if t not in cache.combs:
                    cache.combs[t] = record(reg[u], box, i)
                if s not in cache.stacks:
                    pix = dict(st=[[line for line in v if line[3] == "p"] for v in reg[u]["st"]])
                    cache.stacks[s] = raster_profiles(pix, box, 1 - i, lambda: images(u))
                return cache.combs[t], cache.stacks[s]

            # Enumerate contacts in source order. A repeated bay can otherwise switch witnesses on ID change.
            left, right = sorted((a, b), key=lambda u: tuple(g[u]["box"]))
            p, h = gather(left)
            r, j = gather(right)
            for c in [confirmed(left, right, i, p, r, g), matched_stack(left, right, 1 - i, h, j, g)]:
                if c and approve(a, b, c, set(reg)):
                    extra.append(c)
        comb = any(c["method"] == "comb" for c in extra)
        hatch = any(c["method"] == "hatch" for c in extra)
        rows.append(
            dict(
                u=a,
                v=b,
                C=orig["C"],
                guards=guards,
                comb=comb,
                hatch=hatch,
                C2=guards or comb or hatch,
                proofs=old,
                extras=extra,
            )
        )
    return base, rows


def pointer_lookup(r, doc, reading):
    byid = {x["fact_id"]: x for x in reading}
    g = r["groups"]
    out = defaultdict(lambda: defaultdict(list))
    for q in doc.get("proofs", []):
        for t in q["evidence"]:
            a, w = t["target"], t["source"]
            if w not in g or a not in g or set(q["pair"]) != {a, w}:
                continue
            for ref in t["refs"]:
                x = byid.get(ref)
                if (
                    not x
                    or x["page_number"] != g[w]["p"]
                    or x["text"].strip().casefold() != t["label"].casefold()
                ):
                    continue
                b = valid(x.get("bbox"))
                box = g[w]["box"]
                if not b or not all(box[i] <= center(b, i) <= box[i + 2] for i in range(2)):
                    continue
                out[a][w].append(dict(box=b, label=t["label"], ref=ref))
    return out
