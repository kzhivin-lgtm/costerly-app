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

FACES = {"front_elevation", "rear_elevation"}
UPRIGHT = FACES | {"side_elevation"}
HORIZONTAL = {"top_view", "bottom_view"}
FLAT = UPRIGHT | HORIZONTAL
PROJECTIONS = FLAT | {"section", "floor_plan", "architectural_plan"}
DETAIL = re.compile(r"(?:detail|узел|фрагмент|деталь|פרט)(?:\s|$|[0-9.\-])", re.I)
NUMBER = re.compile(r"[~≈]?\s*(?:[0-9]+|[0-9]{1,3}(?:[ \u00a0\u202f\u2009][0-9]{3})+)(?:[.,][0-9]+)?")
DASH = r"[-‐‑–\u2014]"
CUT = r"(?:section|разрез|сечение|חתך)"
MARK = re.compile(r"^(?:" + CUT + r"\s+)?([^\W\d_])\s*" + DASH + r"\s*\1$", re.I)
SIDE = re.compile(r"(?:side (?:view|elevation)|вид сбоку|боковой вид|מבט צד)", re.I)
ELEVATION = re.compile(r"^(?:elevation|фасад|חזית)\b", re.I)
PLAN = re.compile(r"(?:plan|top view|план|вид сверху|תו?כנית|מבט על)", re.I)
BOTTOM = re.compile(r"(?:bottom view|вид снизу|מבט מלמטה)", re.I)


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


def raster_axes(gray, bbox, core, readings, *, full_axes=None):
    """Read measured axes. Optionally record which dimensions span the complete core."""
    h, w = gray.shape
    items = []
    for row in readings:
        b = row.get("box")
        if not b or intersection(bbox, b) != area(b) or not re.fullmatch(r"[~≈]?\s*\d[\d\s.,]*", row["text"]):
            continue
        items.append((
            row["text"], [
                round((n - bbox[i % 2]) * (w if i % 2 == 0 else h) / (bbox[i % 2 + 2] - bbox[i % 2]))
                for i, n in enumerate(b)
            ]
        ))
    result = {}
    if not items:
        return result
    for vert, axis in [(False, "x"), (True, "y")]:
        ink = (gray.T if vert else gray) < 210
        l, t, r, d = orient(core, vert)
        side = r - l
        if side < 2 or d <= t:
            continue
        for text, row in items:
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
                    tolerance = max(0.3 * height, 0.023 * side)
                    if all(any(abs(m - end) <= tolerance for m in points) for end in (s, e)):
                        result.setdefault(axis, int(text) if re.fullmatch(r"[1-9][0-9]{0,9}", text) else None)
                        if (full_axes is not None and NUMBER.fullmatch(text.strip())
                                and max(abs(s - l), abs(e - r)) <= 0.04 * side
                                and e - s > 2 * tolerance):
                            full_axes.add(axis)
            if axis in result and (full_axes is None or axis in full_axes):
                break
    return result


def flat_outline(lines, width, height):
    """Four opposed edges and a through divider. A frame alone is insufficient."""
    sides = set()
    divider = False
    for a, b, c, d in lines:
        dx, dy = abs(c - a), abs(d - b)
        horizontal = dx >= dy
        if horizontal:
            run, rise, span, depth, offset = dx, dy, width, height, (b + d) / 2
        else:
            run, rise, span, depth, offset = dy, dx, height, width, (a + c) / 2
        if run >= 0.33 * span and rise > 0.05 * run:
            return False
        if not run or rise > 0.03 * run:
            continue
        lo, hi = sorted((a, c) if horizontal else (b, d))
        if lo > 0.06 * span or hi < 0.94 * span:
            continue
        if offset <= 0.06 * depth or offset >= 0.94 * depth:
            sides.add((horizontal, offset < 0.5 * depth))
        elif 0.12 * depth < offset < 0.88 * depth:
            divider = True
    return len(sides) == 4 and divider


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


def aligned(a, b, axis):
    """Separate projections with substantial overlap along their shared page axis."""
    l, t, r, d = orient(a, axis == "y")
    x, y, u, w = orient(b, axis == "y")
    return (d <= y or w <= t) and min(r, u) - max(l, x) >= 0.75 * max(r - l, u - x)


def footprint_evidence(key, views, measurements):
    """Confirm width on an aligned face and depth on its end, on this sheet only."""
    local = measurements(key)
    if not local["x"] or not local["y"]:
        return False
    for i, face in views.items():
        if face["t"] not in FACES or face.get("mods") or not aligned(
            views[key]["core_bbox"], face["core_bbox"], "x"
        ):
            continue
        widths = local["x"] & measurements(i)["x"]
        if not widths:
            continue
        for j, end in views.items():
            if end["t"] != "side_elevation" or end.get("mods") or not aligned(
                face["core_bbox"], end["core_bbox"], "y"
            ):
                continue
            depths = local["y"] & measurements(j)["x"]
            if any(width != depth for width in widths for depth in depths):
                return True
    return False


def side_evidence(key, views, texts, spans):
    """Check same-sheet projections without grouping products."""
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
        if (u - x) <= 1.5 * (c - a):
            continue
        if min(d, w) - max(b, y) < 0.75 * max(w - y, d - b):
            # One core can include another projection above the face.
            if (side and views[key]["t"] == "side_elevation" and (c <= x or u <= a)
                    and abs(w - d) <= 0.03 * (d - b)):
                return "side_title_and_baseline"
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


def cut_label(meta):
    return any(re.search(r"\b" + CUT + r"\b", s, re.I) or MARK.fullmatch(s.strip())
               for s, _ in meta.get("margin_text", ()))


def titles(meta):
    _, top, _, bottom = meta["core_in_crop"]
    return [s.strip() for s, (_, y, _, z) in meta.get("margin_text", ()) if z <= top or y >= bottom]


def protected_projection(meta):
    return cut_label(meta) or any(DETAIL.match(s) for s in titles(meta))


def largest(spans, key, axis):
    return max(spans.get(key, {}).get(axis, ()), default=None)


def paired(key, other, axis, views, spans):
    value = largest(spans, key, axis)
    return bool(value and value == largest(spans, other, axis)
                and aligned(views[key]["core_bbox"], views[other]["core_bbox"], axis))


def projection_evidence(key, views, meta, spans, protected=()):
    """Return a projection only with affirmative evidence. An empty reason is abstention."""
    before = views[key]["t"]
    if cut_label(meta):
        return "section", ""
    if before in UPRIGHT:
        reason = side_evidence(key, views, [s.strip() for s, _ in meta.get("margin_text", ())], spans)
        if reason:
            return "side_elevation", reason
    local = spans.get(key, {})
    if not local.get("x"):
        return "section", ""
    patterns = (("top_view", PLAN), ("bottom_view", BOTTOM), ("elevation", ELEVATION))
    directions = {kind for s in titles(meta) for kind, pattern in patterns if pattern.fullmatch(s)}
    if len(directions) != 1:
        return "section", ""
    direction = directions.pop()
    # Match widths in page coordinates, never in independently resized crop pixels.
    core = views[key]["core_bbox"]
    for i, other in views.items():
        if i == key or other.get("mods") or other["t"] not in UPRIGHT:
            continue
        box = other["core_bbox"]
        if direction == "elevation":
            # A generic elevation label alone cannot distinguish an end from a face.
            if before in FACES and core[2] - core[0] > 1.5 * (box[2] - box[0]) and aligned(core, box, "y"):
                return before, "measured_elevation_title"
        elif other["t"] in FACES and i not in protected and paired(key, i, "x", views, spans):
            return direction, "plan_title_and_aligned_width"
    return "section", ""


def measured_triple(key, views, spans, types, protected):
    """A face, footprint and end must reproduce three different overall dimensions."""
    def eligible(i, kinds):
        return (i not in protected and types.get(i) in kinds
                and (i == key or not views[i].get("mods")))

    for face in views:
        if face == key or not eligible(face, FACES):
            continue
        for plan in views:
            if not eligible(plan, HORIZONTAL) or not paired(face, plan, "x", views, spans):
                continue
            width = largest(spans, plan, "x")
            depth = largest(spans, plan, "y")
            height = largest(spans, face, "y")
            if not depth or not height or len({width, depth, height}) != 3:
                continue
            for end in (views if plan == key else (key,)):
                if end in (face, plan) or not eligible(end, UPRIGHT):
                    continue
                if paired(face, end, "y", views, spans) and depth == largest(spans, end, "x"):
                    return "three_measured_projections"
    return ""


def whole_view(key, views, spans, meta, types, protected, projection_reason):
    """Only a complete projection can disprove a lone detail modifier."""
    if projection_reason == "plan_title_and_aligned_width":
        return projection_reason
    if (types[key] in FACES and any(ELEVATION.match(s) for s in titles(meta))
            and largest(spans, key, "x") and largest(spans, key, "y")):
        for i, other in views.items():
            if i == key or "reference" in other.get("mods", ()):
                continue
            if types.get(i) in UPRIGHT | {"section"} and paired(key, i, "y", views, spans):
                return "elevation_caption_two_axes_shared_height"
            if types.get(i) in HORIZONTAL and paired(key, i, "x", views, spans):
                return "elevation_caption_two_axes_shared_width"
    if types[key] in FLAT:
        return measured_triple(key, views, spans, types, protected)
    return ""


def review_projection(key, views, spans, metadata, types, protected):
    """Check a whole-page snapshot. Never promote a reference or an unproven detail."""
    view = views[key]
    mods = view.get("mods")
    if (key in protected or types[key] not in PROJECTIONS
            or (mods and mods != ["detail"]) or (not mods and view["t"] not in PROJECTIONS)):
        return types[key], "", ""
    meta = metadata[key]
    proposed, reason = projection_evidence(key, views, meta, spans, protected)
    whole = ""
    if mods:
        whole = whole_view(key, views, spans, meta, types, protected, reason)
        if not whole:
            return types[key], "", ""
    if reason and proposed != types[key] and view["t"] in PROJECTIONS:
        return proposed, reason, whole
    return types[key], "", whole


def resolve(key, views, predicted, meta, spans, raster=(), protected=()):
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
    if predicted == "section" and before in FLAT and not mods and key not in protected:
        return projection_evidence(key, views, meta, spans, protected)
    return predicted, ""


def corrections(indexed, labels, pages, batches):
    """Use only the evidence already supplied to OCR and Classification."""
    import cv2
    import json
    import numpy as np
    from agents.island_checks import linework
    from agents.ocr_comparison import ACTIVE_COMPARISON

    vectors = getattr(ACTIVE_COMPARISON.get(), "vector_pages", {})
    grouped = defaultdict(dict)
    rows = {}
    metadata = {}
    pending = defaultdict(list)
    for batch in batches:
        for row in batch:
            key = row["key"]
            view = indexed[key]
            sheet = view["p"]
            grouped[sheet][key] = view
            rows[key] = row
            t = labels.get(key)
            if not t or "reference" in view.get("mods", ()):
                continue
            meta = metadata[key] = json.loads(row["text"])
            if (
                (t == "render" and view["t"] in FLAT and not view.get("mods"))
                or (t in PROJECTIONS and (view["t"] in PROJECTIONS or view.get("mods") == ["detail"]))
                or (t in FLAT | {"architectural_plan", "floor_plan"} and paired_caption(meta)[0])
            ):
                pending[sheet].append(key)

    changes = []
    for sheet, candidates in pending.items():
        geometry = vectors.get(sheet)
        views = grouped[sheet]
        strokes = geometry.get("strokes") if isinstance(geometry, dict) else getattr(geometry, "lines", None)
        readings = pages[sheet].get("ev", ())
        spans = native_spans(strokes, readings, views) if strokes is not None else {}
        raster = {}
        protected = {i for i in views if i in metadata and protected_projection(metadata[i])}
        single_axis = set()

        def measurements(key, required=2):
            native = spans.get(key, {})
            if key not in raster and sum(map(bool, native.values())) < required:
                row = rows[key]
                info = metadata.get(key) or json.loads(row["text"])
                w, h = info["crop_size"]
                gray = cv2.imdecode(np.frombuffer(row["images"][0], np.uint8), cv2.IMREAD_GRAYSCALE)
                core = info["core_in_crop"]
                full = set() if labels.get(key) == "render" else None
                raster[key] = raster_axes(gray[:h, :w], views[key]["bbox"], core, readings, full_axes=full)
                if full and len(full) == 1 and full == (set(raster[key]) | {a for a in native if native[a]}):
                    l, t, r, b = core
                    if r - l >= 18 and b - t >= 18:
                        lines = linework(np.ascontiguousarray(gray[t:b, l:r]))
                        if flat_outline(lines, r - l, b - t):
                            single_axis.add(key)
            values = raster.get(key, {})
            return {axis: native.get(axis) or ({values[axis]} if values.get(axis) else set()) for axis in "xy"}

        types = {i: labels[i] for i in views if i in labels}
        reasons = {}
        for key in candidates:
            predicted, meta = labels[key], metadata[key]
            if predicted == "render" or (predicted != "section" and paired_caption(meta)[0]):
                measurements(key, 2 if predicted == "render" else 1)
            t, reason = resolve(key, views, predicted, meta, spans, raster.get(key, ()), protected)
            before = views[key]["t"]
            if (not reason and before in HORIZONTAL and predicted in FACES | {"section"}
                    and not views[key].get("mods") and key not in protected
                    and footprint_evidence(key, views, measurements)):
                t, reason = before, "shared_width_and_depth"
            types[key], reasons[key] = t, reason

        # All modifier and Type checks see the same page, regardless of iteration order.
        for key in candidates:
            v = views[key]
            t, reason = types[key], reasons[key]
            whole = ""
            if key in single_axis and key not in protected:
                t, reason = v["t"], "single_axis_flat_projection"
            elif not (labels[key] == "section" and v["t"] in FLAT and not v.get("mods")):
                # Unmodified flat views labelled section were checked in resolve.
                t, signal, whole = review_projection(key, views, spans, metadata, types, protected)
                reason = signal or reason
            if reason or whole:
                change = dict(id=key, before=labels[key], after=t, why=reason or whole)
                if whole:
                    change["removed_detail"] = whole
                changes.append(change)
    return changes
