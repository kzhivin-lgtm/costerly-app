"""Calculation only. Accept raster tick intervals with unambiguous independent OCR."""
import cv2
import numpy as np


def _ticks(image):
    for axis, plane in enumerate((image, image.T)):
        ink = cv2.adaptiveThreshold(plane, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 23, 14)
        lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 55), np.uint8))
        cross = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((21, 1), np.uint8))
        for x, y, w, h, _ in cv2.connectedComponentsWithStats(lines)[2][1:]:
            mid = int(y + h // 2)
            if h > 7 or mid < 8 or mid + 9 >= plane.shape[0]:
                continue
            ticks = []
            for t in np.flatnonzero(cross[mid]):
                if x - 5 <= t <= x + w + 5 and np.all(ink[mid-8:mid+9, t]):
                    if ticks and t - ticks[-1][-1] <= 3:
                        ticks[-1].append(int(t))
                    else:
                        ticks.append([int(t)])
            centers = [int(np.median(group)) for group in ticks]
            for start, end in zip(centers, centers[1:]):
                if end - start >= 55:
                    yield axis, start, end, mid


def _label_boxes(records, sizes):
    for row in records:
        bbox = row.get("normalized_bbox")
        if not bbox or not row.get("value_mm"):
            continue
        yield row, [bbox[key] * size for key, size in zip(
            ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y"), sizes * 2)]


def _bind_pairs(view, sizes, labels, spans):
    # Each of the two labels needs a matching external interval on its own axis.
    for cell in view["candidates"]:
        left, top, right, bottom = cell["bbox"]
        inside = sorted(((x0, (y0+y1)/2, y1-y0, row) for row, (x0, y0, x1, y1) in labels
                         if left < x0 < x1 < right and top < y0 < y1 < bottom), key=lambda item: item[0])
        if len(inside) != 2 or abs(inside[0][1]-inside[1][1]) > .5 * min(r[2] for r in inside):
            continue
        pair = []
        for i, (_, _, _, row) in enumerate(inside):
            bounds = cell["bbox"][i::2]
            matches = [s for s in spans if s["axis"] == "xy"[i] and s["value_mm"] == float(row["value_mm"])
                       and max(abs(x * sizes[i] / 1000 - y) for x, y in zip(s["bounds"], bounds))
                       <= .1 * (bounds[1] - bounds[0])]
            if len(matches) == 1:
                pair.append((matches[0], row["occurrence_id"]))
        if len(pair) == 2:
            for span, label in pair:
                span.setdefault("cell_labels", {})[cell["id"]] = label


def raster_spans(path, view, records, validate):
    if not records or not any(c.get("source") == "raster_cell" for c in view["candidates"]) or not path.is_file():
        return [], []
    sizes = (view["width"], view["height"])
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape[::-1] != sizes:
        return [], []
    ticks = list(_ticks(image))
    labels = list(_label_boxes(records, sizes))
    proposed = []
    for row, (x0, y0, x1, y1) in labels:
        center = ((x0+x1)/2, (y0+y1)/2)
        hits = [(i, a, b, t) for i, a, b, t in ticks
                if abs((a+b)/2 - center[i]) <= .12 * (b-a) and abs(t - center[1-i]) <= 38]
        if len(hits) == 1:
            i, a, b, t = hits[0]
            proposed.append(dict(view_id=view["view_id"], page=view["page"], notation="raster_ticks",
                                 axis="xy"[i], across=t*1000/sizes[1-i], bounds=[u*1000/sizes[i] for u in (a,b)],
                                 label=row["original_text"], value_mm=float(row["value_mm"]),
                                 source_id=row["occurrence_id"], source_refs=row["source_refs"],
                                 unit_basis=row["unit_basis"]))
    kept, rejected = validate(view, proposed)
    spans = []
    for row in kept:
        if sum(s["axis"] == row["axis"] and s["bounds"] == row["bounds"] for s in kept) == 1:
            spans.append(row)
        else:
            rejected.append({**row, "reason": "ambiguous_raster_interval"})
    _bind_pairs(view, sizes, labels, spans)
    return spans, rejected
