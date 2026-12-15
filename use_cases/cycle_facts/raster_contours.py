"""Closed, aligned cell candidates for Calculation crops without CAD linework.

All distances are crop pixels in the existing 1100 px wide frame. A cell is
only a proposal to Front. It has no manufacturing role or physical scale.
"""
from collections import defaultdict

import cv2
import numpy as np


def _strokes(ink):
    # Bridge antialiasing gaps without closing breaks around dimension labels.
    joined = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8))
    strokes = cv2.morphologyEx(joined, cv2.MORPH_OPEN, np.ones((1, 44), np.uint8))

    # A long interrupted dimension line can otherwise cut several doors in two.
    count, labels, stats, _ = cv2.connectedComponentsWithStats(strokes)
    keep = np.arange(count) != 0
    by_row = defaultdict(list)
    for idx, (_, y, width, height, _) in enumerate(stats[1:], 1):
        if width > strokes.shape[1] * .2:
            by_row[round((y + height / 2) / 4)].append(idx)
    for parts in by_row.values():
        if len(parts) > 1 and sum(stats[i, 2] for i in parts) > .68 * strokes.shape[1]:
            keep[parts] = False
    return keep[labels].astype(np.uint8)


def _rectangles(gray):
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                cv2.THRESH_BINARY_INV, 19, 12)
    net = _strokes(ink) | _strokes(ink.T).T
    net = cv2.dilate(net, np.ones((5, 5), np.uint8))
    contours, hierarchy = cv2.findContours(net, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    for i, contour in enumerate(contours):
        x, y, w, h = cv2.boundingRect(contour)
        # Only closed interiors with long enough sides and little concavity.
        if hierarchy[0, i, 3] < 0 or w < 44 or h < 34 or w * h < 6000:
            continue
        if cv2.contourArea(contour) >= .92 * w * h:
            yield (x, y, x + w, y + h)


def _adjacent(a, b):
    x, y, r, s = a
    left, top, right, bottom = b
    return ((max(abs(x - left), abs(r - right)) <= 8 and min(abs(y - bottom), abs(s - top)) <= 14)
            or (max(abs(y - top), abs(s - bottom)) <= 8 and min(abs(x - right), abs(r - left)) <= 14))


def raster_cells(pixels):
    # Avoid large allocations on extreme portrait crops or dense drawing grids.
    if pixels.width * pixels.height > 5_000_000 or pixels.n != 3:
        return []
    rgb = np.frombuffer(pixels.samples_mv, dtype=np.uint8).reshape(pixels.height, pixels.width, 3)
    boxes = list(_rectangles(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)))
    if len(boxes) > 100:
        return []
    cells = [a for a in boxes if any(_adjacent(a, b) for b in boxes if b != a)]
    return sorted(cells, key=lambda b: (b[1], b[0]))


def raster_candidates(pixels):
    cells = raster_cells(pixels)
    return [
        {"id": f"C{i:02}", "area": (right - left) * (bottom - top),
         "bbox": [left, top, right, bottom], "source": "raster_cell",
         "polygon": [[left, top], [right, top], [right, bottom], [left, bottom]]}
        for i, (left, top, right, bottom) in enumerate(cells, 1)
    ]
