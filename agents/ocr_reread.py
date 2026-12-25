"""Choose bounded rereads from observed geometry. All returned regions are hypotheses."""

from collections import defaultdict
from itertools import pairwise
import re

from agents.ocr_adapter import _annotation_dict
from agents.detection_view_text import _box


NUMBER = re.compile(r"[Ø⌀R]?\d+(?:[.,]\d+)?", re.I)


def _numeric_literal(item):
    """Select candidates for checking only. A numeral does not establish a dimension."""
    from agents.detection_version import DETECTION_13
    return item.get("category") == "dimension" or DETECTION_13 and any(
        char.isnumeric() for char in str(item.get("text") or "")
    )


def _regular_run(points):
    """Check a regularly stepped line or a repeated Cartesian grid of numeric labels."""
    total = len(points)
    points = sorted(set(points))
    xs = {x for x, _ in points}
    ys = {y for _, y in points}
    if min(len(xs), len(ys)) >= 4 and len(points) == len(xs) * len(ys) and total > len(points):
        return True
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in pairwise(points)]
    return any(steps[i] == steps[i + 1] == steps[i + 2] for i in range(len(steps) - 2))


def repeated_region(page):
    candidates = []
    for image in page.get("images", []):
        parent = _box(image)
        if not parent:
            continue
        groups = defaultdict(list)
        annotation = _annotation_dict(image.get("image_annotation")) or {}
        for item in annotation.get("literal_items", []):
            if not isinstance(item, dict) or not _numeric_literal(item):
                continue
            box = item.get("bbox_px") or item.get("bbox_1000") or {}
            if isinstance(box, dict) and all(type(box.get(k)) is int for k in ("x1", "y1")):
                groups[str(item.get("text", ""))].append((box["x1"], box["y1"]))
        for text, points in sorted(groups.items(), key=lambda pair: -len(pair[1])):
            if text and len(points) >= 8 and _regular_run(points):
                candidates.append({"reason": "regular_dimension_sequence", "text": text, "count": len(points),
                                   "bbox": parent, "image_id": image.get("id")})
                break
    return max(candidates, key=lambda region: region["count"], default=None)


def _same_position(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = min((a[2]-a[0])*(a[3]-a[1]), (b[2]-b[0])*(b[3]-b[1]))
    return area > 0 and overlap >= 0.6 * area


def targeted_region(page, evidence, fixed_views, google_words, raster_size):
    repeated = repeated_region(page)
    if repeated:
        return repeated
    dims = page.get("dimensions") or {}
    width, height = dims.get("width"), dims.get("height")
    if not width or not height:
        return None
    from agents.detection_version import DETECTION_13
    def is_number(text):
        return any(c.isnumeric() for c in text) if DETECTION_13 else NUMBER.fullmatch(text)
    google = []
    for word in google_words:
        if not is_number(word["text"]) or not word["polygon"] or (word["confidence"] or 0) < .8:
            continue
        xs, ys = zip(*word["polygon"])
        google.append((word["text"], (min(xs)*width/raster_size[0], min(ys)*height/raster_size[1],
                                      max(xs)*width/raster_size[0], max(ys)*height/raster_size[1])))
    number = page["page_number"]
    literals = [(item["text"], _box(item.get("bbox"))) for item in evidence.get("literal_items", [])
                if item.get("page_number") == number and _numeric_literal(item)
                and item.get("coordinate_basis") != "unlocalized" and _box(item.get("bbox"))]
    anchors = [(item["text"], _box(item.get("bbox"))) for item in evidence.get("numeric_labels", [])
               if item.get("page_number") == number and _box(item.get("bbox"))]
    for item in evidence.get("text_blocks", []):
        text = str(item.get("text") or "").strip()
        position = _box(item.get("bbox"))
        if item.get("page_number") == number and is_number(text) and position:
            if item.get("source") == "native_pdf_text":
                anchors.append((text,position))
            else:
                literals.append((text,position))
    for view in fixed_views:
        bounds = _box(view.get("bbox"))
        if view.get("page_number") != number or not bounds:
            continue
        for value, box in google:
            x, y = (box[0] + box[2])/2, (box[1] + box[3])/2
            if not (bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]):
                continue
            other = {v for v, position in literals if _same_position(box, position)}
            if value in other:
                continue
            corroborated = any(v == value and _same_position(box, position) for v, position in anchors)
            anchor_values = {v for v,position in anchors if _same_position(box,position)}
            if anchor_values - {value}:
                other.update(anchor_values - {value})
            if other or corroborated:
                return {"reason": "conflicting_readings" if other else "missing_local_dimension_candidate",
                        "bbox": box, "view_id": view.get("visual_group_id"), "text": value,
                        "mistral_values": sorted(other)}
    return None


def crop_window(region, page_dimensions, raster_size):
    """Convert provider page space to original raster, retain adjacent leaders and captions."""
    w, h = raster_size
    pw, ph = page_dimensions.get("width"), page_dimensions.get("height")
    if not pw or not ph:
        return None
    l, t, r, b = region
    l, r = l*w/pw, r*w/pw
    t, b = t*h/ph, b*h/ph
    dx, dy = max(.045*w, .08*(r-l)), max(.045*h, .08*(b-t))
    bounds = (max(0, int(l-dx)), max(0, int(t-dy)), min(w, int(r+dx+1)), min(h, int(b+dy+1)))
    return bounds if bounds[0] < bounds[2] and bounds[1] < bounds[3] else None
