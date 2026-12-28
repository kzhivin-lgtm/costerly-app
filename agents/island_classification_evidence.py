"""Local Classification evidence for ambiguous Type changes. No model or OCR calls.

Inputs are the provisional island inventory, raw Classification metadata
and crop pixels (without number band), the existing native stroke buffer
from OCR and reconciled OCR before rereading. No document IDs, paths or
benchmark labels are used to determine a type.
"""

from collections import defaultdict
import re
from agents.ocr_dimension_chain import _spans, _stations
from agents.detection_dimensions import orient, DimensionPage, _scale, Run
from agents.detection_page_fusion import center
from agents.island_inventory import area, intersection

FLAT = {"front_elevation", "rear_elevation", "side_elevation", "bottom_view", "top_view"}
UPRIGHT = {"front_elevation", "rear_elevation", "side_elevation"}
DASH = r"[-‐‑–\u2014]"
CUT = r"(?:section|разрез|сечение|חתך)"
MARK = re.compile(r"^(?:" + CUT + r"\s+)?([^\W\d_])\s*" + DASH + r"\s*\1$", re.I)
SIDE = re.compile(r"(?:side (?:view|elevation)|вид сбоку|боковой вид|מבט צד)", re.I)
ELEVATION = re.compile(r"^(?:elevation|фасад|חזית)\b", re.I)


def native_spans(strokes, readings, views):
    """Unique native spans at the dominant scale. Omit weak observations."""
    page = DimensionPage(dict(strokes=strokes, runs={}, ends=[]))
    candidates = []
    anchors = []
    for seq, row in enumerate(readings):
        text = "".join(row["text"].split())
        original = row.get("box")
        if (
            not original
            or not text.isascii()
            or not text.isdecimal()
            or len(text) > 10
            or not 5 <= int(text) <= 99999
        ):
            continue
        for vertical in (False, True):
            rect = orient(original, vertical)
            x, y = center(rect)
            size = rect[3] - rect[1]
            if rect[2] - rect[0] < 0.75 * size:
                continue
            candidates.append(
                Run(2 * seq + int(vertical), text, tuple(original), int(vertical) * 90, size, None)
            )
            for lo, level, hi in set(map(tuple, page.rails_at(vertical, x - 0.4 * size, x + 0.4 * size))):
                if hi - lo >= 8 and abs(level - y) < 1.25 * size:
                    anchors.append(((hi - lo) / int(text), int(text)))
    page.scale = _scale(anchors)
    found = defaultdict(lambda: {"x": set(), "y": set()})
    if not page.scale:
        return found
    for run in candidates:
        segments = page.spans(run)
        if len(segments) != 1:
            continue
        a, _, b = segments[0]
        owners = []
        for key, view in views.items():
            if intersection(view["bbox"], run.box) != area(run.box):
                continue
            x, _, u, _ = orient(view["core_bbox"], run.vertical)
            if min(u, b) - max(a, x) < 0.8 * (b - a) or b - a < 0.30 * (u - x):
                continue
            if x - 0.09 * (u - x) <= a and b <= u + 0.09 * (u - x):
                owners.append(key)
        if len(owners) == 1:
            found[owners[0]]["xy"[run.vertical]].add(int(run.text))
    return found


def raster_axes(gray, bbox, core, readings):
    """Return axes measured by long external dimension lines with two end marks."""
    h, w = gray.shape
    items = []
    for row in readings:
        b = row.get("box")
        if not b or intersection(bbox, b) != area(b) or not re.fullmatch(r"[~≈]?\s*\d[\d\s.,]*", row["text"]):
            continue
        items.append(
            [
                round((n - bbox[i % 2]) * (w if i % 2 == 0 else h) / (bbox[i % 2 + 2] - bbox[i % 2]))
                for i, n in enumerate(b)
            ]
        )
    if not items:
        return set()
    result = set()
    for vert, axis in [(False, "x"), (True, "y")]:
        ink = (gray.T if vert else gray) < 210
        l, t, r, d = orient(core, vert)
        side = r - l
        if side < 2 or d <= t:
            continue
        for row in items:
            a, y, c, z = orient(row, vert)
            mid, cy = (a + c) / 2, (y + z) / 2
            if not l <= mid <= r or c - a < 0.66 * (z - y) or not (cy < t or cy > d):
                continue
            height = max(z - y, 2)
            start, stop = (0, t) if cy < t else (d, len(ink))
            if stop <= start:
                continue
            band = ink[start:stop, l:r]
            for i, j in _spans(band.mean(axis=1) > 0.60):
                u, v = start + i, start + j
                if v - u > 0.30 * height or abs((u + v) / 2 - cy) > 1.5 * height:
                    continue
                for s, e in _spans(ink[(u + v) // 2]):
                    if e - s < 0.55 * side or not s < mid < e or s < l - 0.12 * side or e > r + 0.12 * side:
                        continue
                    if abs(mid - (s + e) / 2) > max(0.09 * (e - s), 0.75 * height):
                        continue
                    points = _stations(ink, (u, v), height)
                    if all(
                        any(abs(m - w) <= max(0.3 * height, 0.023 * side) for m in points) for w in (s, e)
                    ):
                        result.add(axis)
            if axis in result:
                break
    return result


def paired_caption(meta):
    """A peripheral caption with one repeated letter, no competing title on that line."""
    l, t, r, b = meta["core_in_crop"]
    labels = meta.get("margin_text", ())
    marks = set()
    explicit = False
    for text, box in labels:
        text = text.strip()
        match = MARK.fullmatch(text)
        if not match:
            continue
        a, y, c, z = box
        h = min(c - a, z - y)
        if h <= 0 or min(abs(l - a), abs(t - y), abs(r - c), abs(b - z)) > 5 * h:
            continue
        if any(
            gy - h <= (y + z) / 2 <= gz + h
            and (gc < a - 3 * h or ga > c + 3 * h)
            and any(ch.isalpha() for ch in s)
            for s, (ga, gy, gc, gz) in labels
        ):
            continue
        marks.add(match[1].casefold())
        explicit |= bool(re.match(CUT + r"\s", text, re.I))
    return len(marks) == 1, explicit


def side_evidence(key, views, meta, spans):
    """Check same-sheet projections without grouping products."""
    texts = [s.strip() for s, b in meta.get("margin_text", ())]
    if any(re.search(r"\b" + CUT + r"\b", s, re.I) or MARK.fullmatch(s) for s in texts):
        return ""
    side = any(SIDE.fullmatch(s) for s in texts)
    generic = any(ELEVATION.match(s) for s in texts)
    if not side and not generic:
        return ""
    a, b, c, d = views[key]["core_bbox"]
    local = spans.get(key)
    for i, v in views.items():
        if i == key or v.get("mods") or v["t"] not in UPRIGHT:
            continue
        x, y, u, w = v["core_bbox"]
        if (u - x) <= 1.5 * (c - a) or min(d, w) - max(b, y) < 0.75 * max(w - y, d - b):
            continue
        if side:
            return "side_title_and_aligned_face"
        face = spans.get(i)
        if not face or not local or not face["y"].intersection(local["y"]):
            continue
        for j, third in spans.items():
            if j in (key, i) or views[j].get("mods") or views[j]["t"] not in FLAT:
                continue
            # Three distinct axes must close across three distinct views.
            for height in face["y"] & local["y"]:
                for width in face["x"] & third["x"]:
                    for depth in local["x"] & third["y"]:
                        if len({width, height, depth}) == 3 and width > depth:
                            return "elevation_and_three_projections"
    return ""


def resolve(key, views, predicted, meta, spans, raster=()):
    """Return Type and internal reason. Views and spans are restricted to this page."""
    v = views[key]
    before, mods = v["t"], v.get("mods", ())
    if not predicted or "reference" in mods:
        return predicted, ""
    axes = {axis for axis, values in spans.get(key, {}).items() if values} | set(raster)
    if predicted == "render" and axes == {"x", "y"} and before in FLAT and not mods:
        return before, "measured_projection"
    if predicted in FLAT | {"architectural_plan", "floor_plan"} and axes:
        mark, named = paired_caption(meta)
        if mark and (before == "section" or named):
            return "section", "local_cut"
    if predicted == "section" and before in UPRIGHT and not mods:
        reason = side_evidence(key, views, meta, spans)
        if reason:
            return "side_elevation", reason
    return predicted, ""


def corrections(indexed, labels, pages, batches):
    """Use only the evidence already supplied to OCR and Classification."""
    import cv2
    import json
    import numpy as np
    from agents.ocr_comparison import ACTIVE_COMPARISON

    vectors = getattr(ACTIVE_COMPARISON.get(), "vector_pages", {})
    grouped = defaultdict(dict)
    pending = defaultdict(list)
    for batch in batches:
        for row in batch:
            key = row["key"]
            view = indexed[key]
            sheet = view["p"]
            grouped[sheet][key] = view
            t = labels.get(key)
            if not t or "reference" in view.get("mods", ()):
                continue
            meta = json.loads(row["text"])
            if (
                (t == "render" and view["t"] in FLAT and not view.get("mods"))
                or (t == "section" and view["t"] in UPRIGHT and not view.get("mods"))
                or (t in FLAT | {"architectural_plan", "floor_plan"} and paired_caption(meta)[0])
            ):
                pending[sheet].append((key, t, meta, row))

    changes = []
    for sheet, candidates in pending.items():
        geometry = vectors.get(sheet)
        views = grouped[sheet]
        strokes = geometry.get("strokes") if isinstance(geometry, dict) else getattr(geometry, "lines", None)
        readings = pages[sheet].get("ev", ())
        spans = native_spans(strokes, readings, views) if strokes is not None else {}
        for key, predicted, meta, row in candidates:
            axes = ()
            if predicted != "section" and sum(bool(v) for v in spans.get(key, {}).values()) < (
                2 if predicted == "render" else 1
            ):
                w, h = meta["crop_size"]
                gray = cv2.imdecode(np.frombuffer(row["images"][0], np.uint8), cv2.IMREAD_GRAYSCALE)
                axes = raster_axes(gray[:h, :w], views[key]["bbox"], meta["core_in_crop"], readings)
            t, reason = resolve(key, views, predicted, meta, spans, axes)
            if reason:
                changes.append(dict(id=key, before=predicted, after=t, why=reason))
    return changes
