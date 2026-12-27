"""Recognize tightly spaced dimensions only against measured physical intervals."""

from itertools import pairwise
from statistics import median

import numpy as np

from agents.detection_page_fusion import center, rectangle, valid


def _spans(mask):
    changes = np.diff(np.pad(mask.astype(np.int8), 1))
    return list(
        zip(
            np.flatnonzero(changes == 1).tolist(),
            np.flatnonzero(changes == -1).tolist(),
        )
    )


def _cluster(points, eps):
    groups = []
    for x in sorted(points):
        if not groups or x - groups[-1][0] > eps:
            groups.append([])
        groups[-1].append(x)
    return [median(g) for g in groups]


def _stations(ink, band, h):
    """Intersect marks with the dimension line without assuming a slash direction."""
    i, j = band
    d = max(1, round(0.08 * h))
    if i < d or j + d > len(ink):
        return []
    above, below = [], []
    for row, runs in ((i - d, above), (j + d - 1, below)):
        runs.extend((l + r) / 2 for l, r in _spans(ink[row]) if r - l <= 0.65 * h)
    # Slashes and perpendicular extension lines cross the rail. Opposite
    # edges of dots, arrowheads and closed ends straddle the same axis.
    pairs = []
    for a in above:
        if below:
            b = min(below, key=lambda b: abs(a - b))
            if abs(a - b) <= 2 * d + (j - i) + 1:
                pairs.append((a + b) / 2)
    return _cluster(pairs, max(1.5, 0.09 * h))


def _rails(gray, origin, box, segments):
    x0, y0 = origin
    l, t, r, b = box
    h = b - t
    level = np.percentile(gray, 85)
    ink = gray < level - 20
    lo, hi = max(0, int(l - x0)), min(gray.shape[1], int(r - x0))
    if hi <= lo:
        return
    tracks = []
    for band in _spans(ink[:, lo:hi].mean(axis=1) >= 0.82):
        if band[1] - band[0] > max(3, 0.22 * h):
            continue
        y = sum(band) / 2
        ticks = _stations(ink, band, h)
        y += y0
        row = min(int(y - y0), len(ink) - 1)
        for left, right in _spans(ink[row]):
            if left <= lo + 2 and right >= hi - 2:
                tracks.append(
                    [y, [x + x0 for x in ticks if left - 2 <= x <= right + 2]]
                )
    # In vector PDFs separate baseline paths can delimit an interval
    # even when there is no explicit end symbol.
    eps = max(1.5, 0.09 * h)
    for a, y, c, z in segments:
        if abs(y - z) > eps or abs(a - c) < 2 or not y0 <= y <= y0 + len(gray):
            continue
        if max(a, c) < x0 or min(a, c) > x0 + gray.shape[1]:
            continue
        track = next((q for q in tracks if abs(q[0] - y) <= eps), None)
        if track is None:
            track = [y, []]
            tracks.append(track)
        track[1].extend((a, c))
    for y, ends in tracks:
        ends = _cluster(ends, eps)
        if len(ends) >= 2:
            yield y, ends


def _matches(box, text, rails, totals):
    l, t, r, b = box
    mid = (t + b) / 2
    h = b - t
    for y, marks in rails:
        if len(marks) < 3 or not 0.25 * h <= abs(y - mid) <= 1.5 * h:
            continue
        for x, cy, total in totals:
            if (cy - y) * (y - mid) <= 0 or abs(cy - y) > 2 * h:
                continue
            for outer, ends in rails:
                if (outer - cy) * (cy - y) <= 0 or abs(outer - cy) > 1.6 * h:
                    continue
                for start, end in pairwise(ends):
                    if not start < x < end or abs(x - (start + end) / 2) > h:
                        continue
                    if start > l + 0.4 * h or end < r - 0.4 * h:
                        continue
                    ticks = [
                        v for v in marks if start - 0.14 * h <= v <= end + 0.14 * h
                    ]
                    if (
                        len(ticks) < 3
                        or abs(ticks[0] - start) > 0.14 * h
                        or abs(ticks[-1] - end) > 0.14 * h
                    ):
                        continue
                    step = (end - start) / total
                    if step < 1:
                        continue
                    values = [round((v - u) / step) for u, v in pairwise(ticks)]
                    if min(values) < 1 or sum(values) != total:
                        continue
                    if any(
                        abs(v - u - length * step) > min(1.6, 0.48 * step)
                        for (u, v), length in zip(pairwise(ticks), values)
                    ):
                        continue
                    # Never create numbers from scale. The printed digits must
                    # reproduce exactly one consecutive series of intervals.
                    for i, u in enumerate(ticks[:-2]):
                        if abs(u - l) > 0.45 * h:
                            continue
                        for j in range(i + 2, len(ticks)):
                            if (
                                abs(ticks[j] - r) > 0.45 * h
                                or "".join(map(str, values[i:j])) != text
                            ):
                                continue
                            yield (
                                tuple(
                                    (
                                        str(values[k]),
                                        round(ticks[k]),
                                        round(ticks[k + 1]),
                                    )
                                    for k in range(i, j)
                                ),
                                total,
                            )


def chain_split(image, page_size, rows, marks, vectors):
    """Require a corroborated total, aligned endpoints and unambiguous printed digits."""
    solutions = {}
    for row in rows:
        digits = "".join(row["text"].split())
        pos = valid(row.get("bbox"))
        if not pos or not digits.isdecimal() or not 2 <= len(digits) <= 16:
            continue
        vertical = (pos[3] - pos[1]) > (pos[2] - pos[0])

        def orient(a, b, c, d, vertical=vertical):
            return (b, a, d, c) if vertical else (a, b, c, d)

        box = orient(*pos)
        l, t, r, b = box
        h = b - t
        if h < 5:
            continue
        totals = []
        for mark in marks:
            q = valid(mark.get("bbox"))
            val = str(mark.get("text", "")).strip()
            if (
                not q
                or mark.get("method") != "agreement"
                or not val.isdecimal()
                or len(val) > 7
                or int(val) < 2
            ):
                continue
            x, y = center(orient(*q))
            if (
                abs(x - (l + r) / 2) < 13 * h
                and 0.55 * h <= abs(y - (t + b) / 2) <= 3 * h
            ):
                totals.append((x, y, int(val)))
        if not totals:
            continue
        width, height = page_size[::-1] if vertical else page_size
        crop = (
            max(0, int(l - 25 * h)),
            max(0, int(t - 5 * h)),
            min(width, int(r + 25 * h)),
            min(height, int(b + 5 * h)),
        )
        rect = orient(*crop)
        bounds = [
            round(v * image.size[i % 2] / page_size[i % 2]) for i, v in enumerate(rect)
        ]
        if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            continue
        tile = image.crop(bounds).convert("L")
        if image.size != page_size:
            tile = tile.resize((rect[2] - rect[0], rect[3] - rect[1]))
        gray = np.asarray(tile)
        rails = list(
            _rails(
                gray.T if vertical else gray,
                crop[:2],
                box,
                (orient(*v) for v in vectors),
            )
        )
        for spans, total in _matches(box, digits, rails, totals):
            pieces = [
                dict(
                    text=text,
                    bbox=rectangle(orient(a, t, c, b)),
                    source="dimension_chain",
                    page_number=row["page_number"],
                    coordinate_basis="page_pixels",
                )
                for text, a, c in spans
            ]
            solutions[(vertical, spans, total)] = (pieces, total)
    return next(iter(solutions.values())) if len(solutions) == 1 else None


def chain_decision(page, region, readings, image, dims, comparison, vectors):
    """Resolve the requested occurrence only, retaining original readings in the receipt."""
    from agents.ocr_conflicts import complete_readings

    if (
        region.get("reason") != "conflicting_readings"
        or region.get("conflict_kind") != "dimension"
    ):
        return None
    result = chain_split(
        image,
        (dims["width"], dims["height"]),
        complete_readings(readings),
        comparison.get("marks", ()),
        vectors,
    )
    if result is None:
        return None
    pieces, total = result
    return dict(
        page_number=page,
        region=region,
        observations=[*readings, *pieces],
        accepted=list(range(len(readings), len(readings) + len(pieces))),
        status="confirmed",
        method="dimension_chain",
        total=total,
    )
