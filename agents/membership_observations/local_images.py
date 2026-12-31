"""Local measurements in the exact input crop frame. No ID or page constants."""

from itertools import combinations, pairwise

import cv2
import numpy as np

from .feature_probe import polys, repeated
from .joint import registers


def lines(gray):
    raw = cv2.createLineSegmentDetector().detect(gray)[0]
    if raw is None:
        return np.empty((0, 4))
    return raw.reshape(-1, 4).astype(float)


def vertical(data):
    x, y, r, b = data.T
    mask = abs(r - x) < 0.045 * abs(b - y)
    return np.stack(((x + r) / 2, np.minimum(y, b), np.maximum(y, b)), axis=1)[mask]


def rail(data, minimum):
    x, y, r, b = data.T
    mask = (abs(r - x) >= minimum) & (abs(b - y) < 0.03 * abs(r - x))
    return np.stack((np.minimum(x, r), (y + b) / 2, np.maximum(x, r)), axis=1)[mask]


def triangles(data, dim):
    # Inclined edge across a bay, ending on an upright at the upper corner.
    # Short lines on the face are ignored. Group by the supporting upright.
    vs = vertical(data)
    x, y, r, b = data.T
    ok = (
        ((x - r) * (y - b) < 0)
        & (abs(x - r) > 0.4 * abs(y - b))
        & (abs(x - r) < 1.4 * abs(y - b))
        & (abs(y - b) > 0.016 * dim)
    )
    hits = []
    for x, y, r, b in data[ok]:
        X, Y = max(x, r), min(y, b)
        h = vs[:, 2] - vs[:, 1]
        matches = vs[
            (abs(vs[:, 0] - X) < 0.16 * h)
            & (abs(vs[:, 1] - Y) < 0.20 * h)
            & (abs(y - b) > 0.47 * h)
            & (abs(y - b) < 1.28 * h)
        ]
        matches = sorted(matches, key=lambda v: abs(v[0] - X) + abs(v[1] - Y))[:1]
        for cx, cy, bot in matches:
            if not any(
                abs(cx - u) < 0.2 * (bot - cy) and abs(cy - v) < 0.25 * (bot - cy)
                for u, v, _ in hits
            ):
                hits.append((cx, cy, bot))
    return sorted(hits)


def row_evidence(features):
    # At least two distinct gussets, each bearing on the same receding shelf.
    for u, v in combinations(features, 2):
        dx = v[0] - u[0]
        h, k = u[2] - u[1], v[2] - v[1]
        if not max(h, k) * 0.68 < dx < max(h, k) * 6 or min(h, k) < 0.58 * max(h, k):
            continue
        if max(abs(u[1] - v[1]), abs(u[2] - v[2])) > 0.28 * dx:
            continue
        return [u, v]


def double_shelf(data, w):
    candidates = rail(data, 0.30 * w)
    for r1, r2, r3 in combinations(sorted(candidates.tolist(), key=lambda r: r[1]), 3):
        a, b = r2[1] - r1[1], r3[1] - r2[1]
        if min(a, b) < 0.018 * w or abs(a - b) > 0.12 * max(a, b):
            continue
        if max(np.ptp([v[k] for v in (r1, r2, r3)]) for k in (0, 2)) > 0.035 * w:
            continue
        yield (r1, r2, r3)


def tier_match(data, shape):
    for rails in double_shelf(data, shape[1]):
        rows = []
        for top, low in pairwise(rails):
            gap = low[1] - top[1]
            # With tiny bays a post or a diagonal can be broken at its junction.
            # Count distinct diagonals in each tier with an upright at one end.
            band = []
            v = vertical(data)
            v = v[
                (v[:, 1] > top[1] - gap * 0.1)
                & (v[:, 2] < low[1] + gap * 0.1)
                & (v[:, 2] - v[:, 1] > 0.28 * gap)
            ]
            for x, y, r, b in data:
                if not (
                    top[0] < min(x, r) < max(x, r) < top[2]
                    and top[1] < min(y, b) < max(y, b) < low[1]
                ):
                    continue
                if (r - x) * (b - y) >= 0 or not (
                    0.64 * abs(b - y) < abs(x - r) < 1.45 * abs(b - y)
                    and abs(b - y) > 0.28 * gap
                ):
                    continue
                end = max(x, r)
                peak = min(y, b)
                if any(
                    abs(cx - end) < 0.12 * gap
                    and start - 0.1 * gap < peak < stop + 0.1 * gap
                    for cx, start, stop in v
                ):
                    band.append((end, top[1], low[1]))
            if match := row_evidence(sorted(band)):
                rows.append(match)
        if len(rows) == 2:
            return {"rails": rails, "bays": rows}


def perspective_match(data, shape, features):
    # Confirm both triangles reach a run of aligned base segments. The
    # projected distance and slopes change with depth.
    if len(features) < 2:
        return
    x, y, r, b = data.T
    runs = data[(abs(r - x) > 0.04 * shape[0]) & (abs(b - y) < 0.26 * abs(x - r))]
    for u, v in combinations(features, 2):
        if min(u[2] - u[1], v[2] - v[1]) < 0.20 * min(shape) or not row_evidence(
            [u, v]
        ):
            continue
        slope = (v[2] - u[2]) / (v[0] - u[0])
        lengths = []
        for cx, top, bot in (u, v):
            height = bot - top
            parts = [
                (min(l, r), max(l, r))
                for l, t, r, b in runs
                if max(abs(t - bot - slope * (l - cx)), abs(b - bot - slope * (r - cx)))
                < 0.055 * height
                and cx - height < min(l, r) < cx
                and max(l, r) < cx + 0.1 * height
            ]
            if not parts:
                break
            lengths.append(max(p[1] for p in parts) - min(p[0] for p in parts))
        if len(lengths) == 2 and all(
            l > 0.34 * (bot - top)
            for l, (_, top, bot) in zip(lengths, (u, v), strict=True)
        ):
            return {"uprights": [u, v], "base_segments": lengths}


def shelf_target(gray, measures):
    # The source matches ONE technical group only if it contains the
    # corresponding triangles plus two measured equal-height openings.
    s = sorted(registers(measures, 1), key=lambda x: (x[4], x[2]))
    for p, q, r in zip(s, s[1:], s[2:], strict=False):
        if not (
            p[0] == r[0] > q[0] > 0
            and abs(p[3] - q[2]) < 2
            and abs(q[3] - r[2]) < 2
            and max(abs(p[4] - r[4]), abs(p[4] - q[4])) < 2
        ):
            continue
        if tris := repeated(polys(gray)):
            return {"cells": tris, "chain": [t[1] for t in (p, q, r)]}


def merge(points, tol):
    groups = []
    for p in sorted(points):
        if not groups or p - groups[-1][0] > tol:
            groups.append([])
        groups[-1].append(p)
    return [float(np.median(g)) for g in groups]


def return_edges(data, x, top, bottom):
    # Opposite slopes landing at the same edge distinguish a corner
    # from the flat three-module layouts used for cabinetry.
    h = bottom - top
    X, Y, R, B = data.T
    for side in (-1, 1):
        keep = (R - X) * side > 0
        by_edge = []
        for y, sign in [(top, -1), (bottom, 1)]:
            start = np.where(keep, X, R)
            z = np.where(keep, Y, B)
            near = (np.abs(start - x) < 0.04 * h) & (np.abs(z - y) < 0.04 * h)
            mask = (
                near
                & ((np.where(keep, B, Y) - z) * sign > 0.06 * h)
                & (np.abs(X - R) > 0.1 * h)
            )
            if mask.any():
                by_edge.append(data[mask][0].tolist())
        if len(by_edge) == 2:
            return by_edge


def corners(data, shape):
    vs = vertical(data)
    for l, top, r in rail(data, 0.32 * shape[1]):
        w = r - l
        # Ignore the image frame. Both inside posts must meet the top rail.
        if w > 0.94 * shape[1]:
            continue
        aligned = [
            (x, b)
            for x, y, b in vs
            if l < x < r and abs(y - top) < 0.032 * w and b - y > 0.4 * w
        ]
        xs = merge(
            [x for x, b in aligned if l + 0.10 * w < x < r - 0.10 * w], 0.025 * w
        )
        if len(xs) != 2:
            continue
        base = [b for x, b in aligned if any(abs(x - z) < 0.025 * w for z in xs)]
        if not base or np.ptp(base) > 0.035 * w:
            continue
        bottom = float(np.median(base))
        sides = next(
            (ret for x in (l, r) if (ret := return_edges(data, x, top, bottom))), None
        )
        if sides:
            yield {"bounds": [l, *xs, r], "height": [top, bottom], "return": sides}


def panel_matches(pattern, corner):
    a, f, b, g, c = pattern
    target = np.array([a + f / 2, b + (f + g) / 2, c + g / 2])
    observed = np.diff(corner["bounds"])
    # Tolerance is one frame width. Do not simply choose the closest of
    # two competing views. The visible face must have all three openings.
    return max(abs(observed / observed.sum() * target.sum() - target)) <= max(f, g)


def repeated_face(measures):
    horizontal = registers(measures, 0)
    if not horizontal:
        return
    full = max(horizontal, key=lambda m: m[3] - m[2])
    segs = sorted([x for x in horizontal if x[1] != full[1]], key=lambda x: x[2])
    if len(segs) < 3 or len({x[0] for x in segs}) > 1:
        return
    if any(abs(m[3] - n[2]) > 2 for m, n in pairwise(segs)):
        return
    if not (segs[-1][3] - segs[0][2] > 0.95 * (full[3] - full[2])):
        return
    return {
        "outer": full[0],
        "cells": [v[0] for v in segs],
        "ids": [v[1] for v in [full, *segs]],
    }


def foreground(data, shelves, w):
    # A wider horizontal edge below the shelves, flanked by vertical ends.
    # Only the joints visible immediately beneath the edge are observed.
    t = shelves["rails"][-1]
    vs = vertical(data)
    for outer, inner in combinations(sorted(rail(data, 0.15 * w).tolist()), 2):
        l, y, x = outer
        mid, y2, r = inner
        if l >= t[0] or r <= t[2] or r - l > 0.95 * w or min(y, y2) <= t[1]:
            continue
        if abs(y - y2) > 0.015 * w or abs(x - mid) > 0.018 * w:
            continue
        xs = merge(
            [
                u
                for u, start, stop in vs
                if l - 0.01 * w < u < r + 0.01 * w
                and abs(start - (y + y2) / 2) < 0.012 * w
                and stop - start > 0.06 * (r - l)
            ],
            0.015 * w,
        )
        if len(xs) < 3 or max(abs(xs[0] - l), abs(xs[-1] - r)) > 0.02 * w:
            continue
        return {
            "edge": [l, y, r, y2],
            "uprights": xs,
            "visible_divisions": [(u - xs[0]) / (xs[-1] - xs[0]) for u in xs[1:-1]],
        }
