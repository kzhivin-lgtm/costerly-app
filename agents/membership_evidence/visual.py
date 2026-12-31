"""Compare projected landmarks after removing room outlines and clipped boundaries."""

import statistics
from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import combinations, product

import cv2
import numpy as np

from .measurements import band, bounds
from .structure import horizontal_runs


def masks(ink):
    # Compare both possible drawing axes, retaining source coordinates.
    for axis, m in enumerate((ink, ink.T.copy())):
        h, w = m.shape
        line = max(8, round(0.085 * w))
        k = np.ones((1, 2 * max(1, round(0.002 * w)) + 1), "uint8")
        binary = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
        for x, y, dx, dy, n in horizontal_runs(binary, line // 2 * 2 + 1):
            if dx >= line and dy <= max(5, 0.036 * h) and n >= 0.24 * dx * dy:
                yield axis, float(y + dy * 0.5), float(x), float(x + dx)


def screen(box, raw):
    # Both ends of a stroke need to be visible. Never fabricate an edge at the crop limit.
    result = [[], []]
    for a, t, l, h in raw:
        if (
            box[1 - a] - 1 <= t <= box[3 - a] + 1
            and box[a] - 2 <= l < h <= box[a + 2] + 2
            and h - l >= max(7, 0.075 * (box[a + 2] - box[a]))
        ):
            result[a].append((t, l, h))

    def group(rows):
        # Collapse duplicate boundaries of one stroke before extracting the turns.
        runs = []
        for t, l, h in sorted(rows):
            for j in range(len(runs) - 1, -1, -1):
                q, x, y = runs[j]
                # Runs are sorted by their original ordinate, also after extension.
                if t - q > 1.25:
                    runs.append((t, l, h))
                    break
                if l <= y + 2 and h >= x - 2:
                    runs[j] = (q, min(x, l), max(y, h))
                    break
            else:
                runs.append((t, l, h))
        return sorted(runs)

    return [group(r) for r in result]


def cluster(values, gap):
    out = []
    for t in sorted(values):
        if not out or t - out[-1][0] > gap:
            out.append([t])
        else:
            out[-1].append(t)
    return [sum(row) / len(row) for row in out]


def scan(box, lines, source):
    good = []
    for axis in (0, 1):
        base, walls = lines[axis], lines[1 - axis]
        width = box[axis + 2] - box[axis]
        height = box[3 - axis] - box[1 - axis]
        ex, ey = max(2.5, 0.006 * width), max(2.5, 0.006 * height)
        for y, l, h in base:
            if h - l < 0.43 * width:
                continue
            for direction in (1, -1):
                sides = [
                    (t, (b - y if direction == 1 else y - a))
                    for t, a, b in walls
                    if a - ey <= y <= b + ey and l - ex <= t <= h + ex
                ]
                sides = [(t, d) for t, d in sides if d >= max(0.115 * height, 7)]
                left = [z for z in sides if abs(z[0] - l) <= ex]
                right = [z for z in sides if abs(z[0] - h) <= ex]
                if not left or not right:
                    continue
                (x, lp), (r, rp) = [
                    max(w, key=lambda z: (z[1], -abs(z[0] - t))) for w, t in ((left, l), (right, h))
                ]
                reach = min(lp, rp)
                gates = [
                    direction * (t - y)
                    for t, a, b in base
                    if abs(a - x) <= ex
                    and abs(b - r) <= ex
                    and max(0.115 * height, 7) <= direction * (t - y) <= reach + ey
                ]
                if gates:
                    reach = max(gates)
                features = [
                    (t - x) / (r - x)
                    for t, d in sides
                    if d >= reach * 0.54 and x + 0.042 * (r - x) < t < r - 0.042 * (r - x)
                ]
                stops = cluster(features, max(0.016, 3 / (r - x)))
                good.append(
                    dict(
                        axis=axis,
                        lo=round(x, 2),
                        hi=round(r, 2),
                        base=round(y, 2),
                        end=round(y + direction * reach, 2),
                        closed=bool(gates),
                        stops=[round(m, 4) for m in stops],
                        source=source,
                    )
                )
    return good


def length(s):
    return s["hi"] - s["lo"]


def spans(box, raw, raster):
    allrows = raster + raw
    out = []
    for i in (0, 1):
        # Keep the dominant perimeter and a bounded number of nested returns.
        rows = [a for a in allrows if a["axis"] == i]
        if not rows:
            continue
        depth = lambda r: abs(r["base"] - r["end"])
        width = max(map(length, rows))
        rows.sort(
            key=lambda r: (
                -round(length(r) / max(2, width * 0.006)),
                -int(r["closed"]),
                -round(depth(r) / 3),
                -len(r["stops"]),
                r["source"],
            )
        )
        saved = []
        for r in rows:
            if length(r) < 0.80 * width:
                continue
            if saved and (
                r["lo"] < saved[0]["lo"] - 0.01 * width or r["hi"] > saved[0]["hi"] + 0.01 * width
            ):
                continue
            if any(max(abs(r[k] - s[k]) for k in ("lo", "hi")) <= max(3, 0.007 * width) for s in saved):
                continue
            if saved and not r["closed"]:
                continue
            saved.append(dict(r, nesting=len(saved)))
            if len(saved) == 3:
                break
        out.extend(saved)
    return out


def material(gray):
    # Measure occupancy across an extended, stationary material band.
    # A single solid line, a divider grid and a pale blank border are insufficient.
    h, w = gray.shape
    thick = max(8, round(min(h, w) * 0.012))
    if min(h, w) < 16:
        return []
    step = max(5, int(w / 28))
    dark = (255 - gray).astype("float32") / 255
    cells = cv2.resize(dark, (max(1, w // step), h), interpolation=cv2.INTER_AREA)
    lower = np.sort(cells, axis=1)[:, int(0.35 * cells.shape[1])]
    dense = (lower > 0.055).astype("uint8")
    dense = cv2.morphologyEx(dense[:, None], cv2.MORPH_CLOSE, np.ones((3, 1), "uint8")).ravel()
    delta = np.diff(np.r_[0, dense.astype("int16"), 0])
    strips = []
    for a, b in zip(np.flatnonzero(delta == 1), np.flatnonzero(delta == -1)):
        a = int(a)
        b = int(b)
        if b - a < thick or b - a > 0.255 * h or min(a, h - b) > 0.28 * h:
            continue
        part = dark[a + 2 : b - 2]
        if min(part.shape) < 3:
            continue
        x = np.abs(cv2.Sobel(part, cv2.CV_32F, 1, 0, ksize=3))
        y = np.abs(cv2.Sobel(part, cv2.CV_32F, 0, 1, ksize=3))
        diagonal = float(np.minimum(x, y).sum() / max(0.01, np.maximum(x, y).sum()))
        # Filled slabs are tested for continuity. For hatching require diagonal ink.
        solid = float(np.mean(np.mean(part > 0.28, axis=0) > 0.68))
        if solid > 0.65 or diagonal > 1 / 3:
            strips.append([a, b, "fill" if solid > 0.65 else "hatch"])
    return strips


def shell(gray, box):
    return {
        str(i): [[a + box[i], b + box[i], typ] for a, b, typ in material(m)]
        for i, m in ((0, gray.T), (1, gray))
    }


def wall(t, axis, mask):
    # Stroke thickness or anti-aliasing can move the ink slightly off its printed boundary.
    for a, b, _ in mask[str(axis)]:
        pad = max(2, 0.16 * (b - a))
        if a - pad <= t <= b + pad:
            return (a, b)


def clipped(span, mask):
    i = span["axis"]
    j = 1 - i
    hits = [wall(span[k], i if k in ("lo", "hi") else j, mask) for k in ("lo", "hi", "base", "end")]
    # Do not reject an object simply because it sits on a floor or meets one wall.
    if hits[0] and hits[0] == hits[1] or hits[2] and hits[2] == hits[3]:
        return "inside material"
    if sum(bool(t) for t in hits) >= 2:
        return "room envelope"
    return None


def projection_limits(box, lines, mask):
    # An interior landmark must be a return on connected ink. Remove the material,
    # isolated dimension strokes, short marks and the bounding frame itself.
    out = [[], []]
    for i in (0, 1):
        j = 1 - i
        W = box[i + 2] - box[i]
        H = box[j + 2] - box[j]
        dx = max(2.5, min(8, 0.006 * W))
        dy = max(2.5, min(8, 0.006 * H))
        lengths = [r for r in lines[i] if r[2] - r[1] >= 0.08 * W and not wall(r[0], j, mask)]
        for t, l, h in lines[j]:
            if h - l < 0.135 * H or wall(t, i, mask):
                continue
            if min(t - box[i], box[i + 2] - t) <= max(3, 0.018 * W):
                continue
            candidates = [
                (z, x, y)
                for z, x, y in lengths
                if x - dx <= t <= y + dx
                and l - dy <= z <= h + dy
                and (min(abs(z - l), abs(z - h)) <= dy or min(abs(t - x), abs(t - y)) <= dx)
            ]
            if not candidates:
                continue
            # A T junction at one end on a long rail is eligible. A whole ordered
            # sequence of returns along that rail is still needed by the matcher.
            reach = max(row[0] for row in candidates) - min(row[0] for row in candidates)
            if reach < 0.08 * H and not any(
                y - x >= 0.2 * W and min(abs(z - l), abs(z - h)) <= dy for z, x, y in candidates
            ):
                continue
            # Keep the positions of parallel rails in the source frame so successive
            # corners must be on one connected run. A row of unconnected dashes fails.
            out[i].append(
                [round(t, 2), round(l, 2), round(h, 2), [[round(v, 2) for v in r] for r in candidates]]
            )
    return out


def observe(gray, box, native):
    """Extract the contour and the room-free landmarks from one set of raster strokes."""
    mask = shell(gray, box)
    _, ink = cv2.threshold(gray, 211, 255, cv2.THRESH_BINARY_INV)
    raster = [[a, t + box[1 - a], l + box[a], h + box[a]] for a, t, l, h in masks(ink)]
    printed, drawn = screen(box, raster), screen(box, native)
    raw = spans(box, scan(box, drawn, "native"), scan(box, printed, "raster"))
    local = projection_limits(box, printed, mask)
    extra = projection_limits(box, drawn, mask)
    clean = [s for s in raw if not clipped(s, mask)]
    marks = [sorted(local[i] + extra[i]) for i in (0, 1)]
    return raw, dict(clean=clean, marks=marks), gather(ink, box, native, mask)


def thin(ink, axis):
    m = ink if not axis else ink.T.copy()
    h, w = m.shape
    # A thin, long crop can contain several short working members.
    k = int(max(10, 0.048 * min(h, w), 0.022 * w)) // 2 * 2 + 1
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 3), "uint8"))
    for x, y, dx, dy, n in horizontal_runs(m, k):
        if dx >= k and dy <= max(5, min(0.035 * h, 0.13 * dx)) and n >= 0.24 * dx * dy:
            yield axis, float(y + dy * 0.5), float(x), float(x + dx)


def strokes(box, segments, mask):
    groups = [[], []]
    for a, t, l, h in segments:
        w = box[a + 2] - box[a]
        d = box[3 - a] - box[1 - a]
        if not (box[a] - 2 <= l < h <= box[a + 2] + 2 and box[1 - a] - 1 <= t <= box[3 - a] + 1):
            continue
        if h - l < max(9, 0.04 * min(w, d), 0.018 * w) or wall(t, 1 - a, mask):
            continue
        groups[a].append((t, l, h))
    return [sorted(set(g)) for g in groups]


def connect(rows, w):
    # Test collinearity and supported extent before crossing a gap.
    groups = []
    for t, l, h in rows:
        if not groups or t - groups[-1][0][0] > 1.55:
            groups.append([])
        groups[-1].append((t, l, h))
    for group in groups:
        frags = []
        for t, l, h in sorted(group, key=lambda q: (q[1], -q[2])):
            if frags and l <= frags[-1][1] + 1.5:
                frags[-1][1] = max(h, frags[-1][1])
            else:
                frags.append([l, h])
        rail = []
        for l, h in frags:
            if rail:
                a, b = rail[-1]
                gap = l - b
                if gap > min(0.07 * w, 0.55 * min(b - a, h - l)):
                    yield group[0][0], rail
                    rail = []
            rail.append((l, h))
        if rail:
            yield group[0][0], rail


def detect(box, segments, mask, source):
    groups = strokes(box, segments, mask)
    book = [[], []]
    for i in (0, 1):
        j = 1 - i
        w = box[i + 2] - box[i]
        d = box[j + 2] - box[j]
        edge = max(2.5, min(6, 0.004 * w))
        back = max(2.5, min(6, 0.004 * d))
        cross = [
            (t, l, h)
            for t, l, h in groups[j]
            if h - l >= max(0.09 * d, 9) and min(t - box[i], box[i + 2] - t) > 0.018 * w
        ]
        positions = [t for t, l, h in cross]
        for z, rail in connect(groups[i], w):
            start, end = rail[0][0], rail[-1][1]
            if end - start < 0.16 * w or sum(h - l for l, h in rail) < 0.76 * (end - start):
                continue
            joints = []
            for x, y in rail:
                for t, l, h in cross[bisect_left(positions, x - edge) : bisect_right(positions, y + edge)]:
                    if not l - back <= z <= h + back:
                        continue
                    if min(abs(z - l), abs(z - h)) > back and min(abs(t - x), abs(t - y)) > edge:
                        continue
                    joints.append([round(t, 2), round(l, 2), round(h, 2)])
            if len(joints) >= 3:
                book[i].append(dict(z=round(z, 2), rail=rail, points=sorted(joints), source=source))
    return book


def gather(ink, box, native, mask):
    raster = [
        (j, t + box[1 - j], lo + box[j], hi + box[j]) for a in (0, 1) for j, t, lo, hi in thin(ink, a)
    ]
    return dict(pixel=detect(box, raster, mask, "pixel"), vector=detect(box, native, mask, "vector"))


def scale(seq):
    # Two distinct calibrated lengths. Use a drawing's own scale, not its partner's readings.
    support = defaultdict(set)
    for o in seq:
        if not o.get("m"):
            continue
        l, h = bounds(o)
        v = float(o["z"])
        if h - l >= 24 and v > 0:
            support[v].add(round((h - l) / v, 6))
    rows = sorted((min(values), v) for v, values in support.items() if max(values) <= min(values) * 1.025)
    bins = [tuple(y for y, _ in rows if abs(x - y) <= 0.025 * min(x, y)) for x, _ in rows]
    if bins:
        winner = max(bins, key=len)
        if len(winner) >= 2 and len(winner) > len(rows) / 2:
            return statistics.median(winner)


def alignment(a, b):
    # Allow coordinate uncertainty from the stroke width. Never compare a large outside with an inside
    # just because their widths differ by less than the old 3% rule.
    tol = max(3, 0.010 * min(length(a), length(b)))
    return all(abs(a[t] - b[t]) <= tol for t in ("lo", "hi"))


def similar_length(a, b, ratio):
    x, y = length(a), length(b) * ratio
    return abs(x - y) <= max(2.8 * max(1, ratio), 0.011 * min(x, y))


def pattern(a, b):
    l, r = a["stops"], b["stops"]
    if not l or len(l) != len(r):
        return
    # A regular grid, a bisector or a fine repetitive hatch is not distinctive.
    for z in (l, r):
        n = [0] + z + [1]
        gaps = [y - x for x, y in zip(n, n[1:])]
        if len(z) > 12 or max(gaps) - min(gaps) < 0.085:
            return
    if len(l) == 1 and (not a["closed"] or not b["closed"]):
        return
    tolerance = max(0.014, min(0.026, 3 / min(length(a), length(b))))
    for sign, row in ((1, r), (-1, [1 - x for x in r[::-1]])):
        if all(abs(x - y) <= tolerance for x, y in zip(l, row)):
            return sign


def compare(g, h, one, two, calibration, axis):
    same = g["p"] == h["p"]
    reg = band(g, h)
    sa, sb = calibration
    scale_known = bool(sa and sb)
    ratio = sa / sb if scale_known and (not same or abs(sa / sb - 1) > 0.05) else 1.0
    rows = []
    for a, b in product(one, two):
        i, j = a["axis"], b["axis"]
        direct = reg == i == j and alignment(a, b)
        second = any(
            x["axis"] != i
            and y["axis"] != j
            and x["nesting"] == y["nesting"] == 0
            and similar_length(x, y, ratio)
            for x, y in product(one, two)
        )
        if axis and (i, j) != axis and not second:
            continue
        # A calibrated length alone on another sheet is insufficient without a second
        # geometric observation (a common profile or a second axis).
        mapped = axis == (i, j)
        profile = pattern(a, b)
        size_ok = similar_length(a, b, ratio)
        if same and direct and similar_length(a, b, 1.0):
            reason = "registered"
        elif size_ok and mapped and (same or scale_known):
            reason = "projected"
        elif size_ok and second and (same or scale_known):
            reason = "two axes"
        elif same and size_ok and i == j == reg and scale_known:
            reason = "translated"
        else:
            reason = None
        # An ordered pattern permits an independent translation, quarter turn and
        # reflection. Without scale, require multiple landmarks and both aspect ratios.
        if profile and not reason:
            if scale_known or same:
                if not size_ok:
                    profile = None
            elif len(a["stops"]) < 2 or not any(
                x["axis"] != i and y["axis"] != j and similar_length(x, y, length(a) / length(b))
                for x, y in product(one, two)
            ):
                profile = None
        if reason or profile:
            rows.append(
                dict(
                    alignment=reason,
                    pattern=profile,
                    a=a,
                    b=b,
                    ratio=round(ratio, 5),
                    mapped=mapped,
                    calibrated=scale_known,
                )
            )
    return rows


def profiles(limits, resolution):
    by_rail = defaultdict(list)
    for t, l, h, rails in limits:
        for z, x, y in rails:
            by_rail[z, x, y].append(t)
    result = []
    for rail, pts in sorted(by_rail.items()):
        seq = [round(x, 2) for x in cluster(pts, resolution)]
        if len(seq) >= 3:
            result.append((rail, seq))
    return result


def returns(left, right, one, two):
    # Direct same-sheet registration only. Each of three returns must land on a single
    # continuous rail per view. Ignore unmatched remote ink, close doublets and regular grids.
    a = band(left, right)
    if a is None:
        return
    boxes = [v["box"] for v in (left, right)]
    w = min(z[a + 2] - z[a] for z in boxes)
    tol = max(3, min(10, 0.007 * w))
    sides = [profiles(x["marks"][a], tol) for x in (one, two)]
    for rail, xs in sides[0]:
        for beam, ys in sides[1]:
            pts = []
            for x in xs:
                near = [y for y in ys if abs(y - x) <= tol]
                if len(near) == 1 and sum(abs(near[0] - v) <= tol for v in xs) == 1:
                    pts.append((x, near[0]))
            if len(pts) < 3:
                continue
            for lo, mid, hi in zip(pts, pts[1:], pts[2:]):
                if any(
                    b - a < max(3 * tol, 0.035 * w)
                    for idx in range(2)
                    for a, b in [(lo[idx], mid[idx]), (mid[idx], hi[idx])]
                ):
                    continue
                if min(hi[i] - lo[i] for i in range(2)) < 0.16 * w:
                    continue
                if any(
                    abs((mid[i] - lo[i]) - (hi[i] - mid[i])) < max(2 * tol, 0.12 * (hi[i] - lo[i]))
                    for i in range(2)
                ):
                    continue
                # Interior crossings on the rail cannot be ignored when counting openings.
                if any(
                    any(lo[i] + tol < t < hi[i] - tol and abs(t - mid[i]) > tol for t in seq)
                    for i, seq in enumerate((xs, ys))
                ):
                    continue
                return dict(axis=a, positions=[lo, mid, hi], rails=[rail, beam])


def bilateral(rows, one, two):
    # A normalised pattern with no registered boundary needs another observed axis.
    for r in rows:
        if not r["pattern"]:
            continue
        if r["alignment"]:
            return True
        for x in one:
            if x["axis"] == r["a"]["axis"] or not x["closed"]:
                continue
            for y in two:
                if y["axis"] == r["b"]["axis"] or not y["closed"]:
                    continue
                if abs(length(x) / length(y) - length(r["a"]) / length(r["b"])) <= 0.015 * length(
                    x
                ) / length(y):
                    return True
    return False


def decisions(rows, g, h, f, s):
    contours = any(r["alignment"] for r in rows)
    specific = bilateral(rows, f["clean"], s["clean"])
    extra = returns(g, h, f, s)
    return dict(edges=contours, corroborated=specific, extra=extra)


def measure(g, i):
    return g["box"][i + 2] - g["box"][i]


def tolerance(width):
    return max(3.0, min(9.0, 0.007 * width))


def correspondence(xs, ys, tol):
    # Mutual and unambiguous among the visible ends, not a nearest-item assignment.
    evidence = []
    for x in xs:
        close = [y for y in ys if abs(x - y) <= tol]
        if len(close) == 1 and sum(abs(t - close[0]) <= tol for t in xs) == 1:
            evidence.append((round(x, 2), round(close[0], 2)))
    return evidence


def raw(view, span, res):
    i = span["axis"]
    start, end = span["lo"], span["hi"]
    w = end - start
    # Separate a partition from its two drawn edges and from a narrow end trim.
    # Previous profiles() only emitted rails with three or more positions,
    # including when a fitted interior had two genuine divisions.
    by_line = defaultdict(list)
    for t, _, _, lines in view["marks"][i]:
        for line in lines:
            by_line[tuple(line)].append(t)
    for rail, pts in sorted(by_line.items()):
        joints = cluster(pts, max(2 * res, 0.016 * w))
        z, l, h = rail
        xs = [x for x in joints if start + 0.05 * w < x < end - 0.05 * w]
        if len(xs) < 2 or h - l < 0.24 * w:
            continue
        yield rail, xs


def fitted(earlier, left, right, axis):
    for t in earlier:
        p, q = t["a"], t["b"]
        if t["alignment"] != "registered" or p["axis"] != axis or q["axis"] != axis:
            continue
        if p in left["clean"] and q in right["clean"]:
            continue
        w = min(p["hi"] - p["lo"], q["hi"] - q["lo"])
        tol = tolerance(w)
        for (a, xs), (b, ys) in product(in_frame(left, p, tol), in_frame(right, q, tol)):
            common = correspondence(xs, ys, tol)
            if len(common) < 2:
                continue
            # Two unequal internal sections with corresponding end positions on both sides.
            for pair in combinations(common, 2):
                if min(pair[1][i] - pair[0][i] for i in range(2)) < max(3 * tol, 0.07 * w):
                    continue

                def characteristic(g, i):
                    for_x = [g["lo"], pair[0][i], pair[1][i], g["hi"]]
                    gaps = np.diff(for_x)
                    return bool(max(gaps) - min(gaps) > 0.14 * w)

                if characteristic(p, 0) and characteristic(q, 1):
                    return dict(
                        axis=axis,
                        registered=pair,
                        rails=[a, b],
                        extents=[[s["lo"], s["hi"]] for s in (p, q)],
                    )


def prepare_segments(g, axes, mode):
    ready = [[], []]
    for i in (0, 1):
        w = measure(g, i)
        tol = tolerance(w)
        modes = ["pixel", "vector"] if mode == "on" else ["pixel"]
        for src in modes:
            for r in axes[src][i]:
                points = cluster([j[0] for j in r["points"]], max(4.5, 1.23 * tol))
                if 3 <= len(points) <= 28:
                    ready[i].append((r, points))
    return ready


def segmented(u, v, s, t, axis):
    if axis is None:
        return
    w = min(measure(g, axis) for g in (u, v))
    tol = tolerance(w)
    for (a, xs), (b, ys) in product(s[axis], t[axis]):
        common = correspondence(xs, ys, tol)
        if len(common) < 3:
            continue
        # The endpoints of a ray must be observed, never reconstructed inside a gap.
        # A partial match needs at least three distinct returns on a real sub-run.
        for n in (4, 3):
            for j in range(len(common) - n + 1):
                part = common[j : j + n]
                good = True
                for i, seq in enumerate((xs, ys)):
                    coords = [p[i] for p in part]
                    gaps = [y - x for x, y in zip(coords, coords[1:])]
                    extent = coords[-1] - coords[0]
                    if (
                        min(gaps) < 2 * tol
                        or extent < 0.16 * w
                        or max(gaps) - min(gaps) < max(2 * tol, 0.12 * extent)
                    ):
                        good = False
                        break
                    interior = [
                        z
                        for z in seq
                        if coords[0] + tol < z < coords[-1] - tol and all(abs(z - x) > tol for x in coords)
                    ]
                    if len(interior) > n - 3:
                        good = False
                        break
                    if max(gaps) > 0.86 * extent:
                        good = False
                        break
                if good:
                    return dict(
                        axis=axis,
                        positions=part,
                        rails=[r["rail"] for r in (a, b)],
                        source=[r["source"] for r in (a, b)],
                    )


def incremental(left, right, before, lf, rf, seg1, seg2):
    axis = band(left, right)
    if axis is None:
        return None, None
    return fitted(before, lf, rf, axis), segmented(left, right, seg1, seg2, axis)


def in_frame(view, span, res):
    for rail, xs in raw(view, span, res):
        z, l, h = rail
        pad = max(2 * res, 0.016 * (h - l))
        inner = [x for x in xs if l + pad < x < h - pad]
        if len(inner) >= 2:
            yield rail, inner
