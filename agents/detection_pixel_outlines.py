"""Measure closed, rectilinear technical outlines in existing Membership crops."""

from io import BytesIO
from itertools import combinations

from agents.schemas.detection_visual_map_schema import normalize_detection_view_kind

_WIDTH_ELEVATIONS = {"elevation", "front_elevation", "rear_elevation"}
OUTLINE_PROJECTIONS = frozenset({
    *_WIDTH_ELEVATIONS, "side_elevation", "left_elevation", "right_elevation",
    "plan_view", "section",
})


def _line_boxes(mask, *, minimum_span, horizontal):
    import cv2
    import numpy as np

    shape = (1, minimum_span) if horizontal else (minimum_span, 1)
    lines = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones(shape, dtype=np.uint8))
    boxes = cv2.connectedComponentsWithStats(lines)[2][1:]
    cross_axis_limit = (mask.shape[0] if horizontal else mask.shape[1]) * 0.03
    if horizontal:
        return sorted(
            ((y + (h - 1) / 2, x, x + w - 1)
             for x, y, w, h, _ in boxes if w >= minimum_span and h <= cross_axis_limit),
        )
    return [
        (x + (w - 1) / 2, y, y + h - 1)
        for x, y, w, h, _ in boxes if h >= minimum_span and w <= cross_axis_limit
    ]


def _outline_mask(crop_bytes: bytes):
    import numpy as np
    from PIL import Image

    try:
        with Image.open(BytesIO(crop_bytes)) as image:
            grayscale = image.convert("L")
            original_width, original_height = grayscale.size
            grayscale.thumbnail((640, 640))
            width, height = grayscale.size
            mask = (np.asarray(grayscale) < 215).astype(np.uint8)
    except OSError:
        return None
    return mask, original_width / width, original_height / height


def _closed_rectangle(mask) -> tuple[float, float] | None:
    height, width = mask.shape
    horizontal_span, vertical_span = round(0.55 * width), round(0.55 * height)
    if min(horizontal_span, vertical_span) < 10:
        return None
    horizontal = _line_boxes(mask, minimum_span=horizontal_span, horizontal=True)
    vertical = _line_boxes(mask, minimum_span=vertical_span, horizontal=False)
    best_area = 0
    outline = None
    for (top, top_left, top_right), (bottom, bottom_left, bottom_right) in combinations(horizontal, 2):
        span_y = bottom - top
        if span_y < vertical_span:
            continue
        sides = [x for x, start, end in vertical if start <= top + 0.02 * height and end >= bottom - 0.02 * height]
        left = [x for x in sides if abs(x - top_left) <= 0.04 * width and x >= bottom_left - 0.02 * width]
        right = [x for x in sides if abs(x - top_right) <= 0.04 * width and x <= bottom_right + 0.02 * width]
        if not left or not right:
            continue
        span_x = max(right) - min(left)
        if span_x >= horizontal_span and span_x * span_y > best_area:
            best_area = span_x * span_y
            outline = (span_x, span_y)
    return outline


def rectangular_outline_size(crop_bytes: bytes) -> tuple[float, float] | None:
    """Use only rectangular boundaries closed by long lines on all four sides."""
    if (source := _outline_mask(crop_bytes)) is not None:
        mask, scale_x, scale_y = source
        if (size := _closed_rectangle(mask)) is not None:
            return size[0] * scale_x, size[1] * scale_y
    return None


def _horizontal_span(mask) -> float | None:
    """Measure a long edge between perpendicular strokes extending into the drawing."""
    height, width = mask.shape
    horizontal = _line_boxes(mask, minimum_span=max(10, round(0.55 * width)), horizontal=True)
    vertical = _line_boxes(mask, minimum_span=max(10, round(0.12 * height)), horizontal=False)
    spans = []
    for y, start, end in horizontal:
        for direction in (-1, 1):
            sides = [
                x for x, top, bottom in vertical
                if abs((top if direction == 1 else bottom) - y) <= 0.02 * height
            ]
            left = [x for x in sides if abs(x - start) <= 0.04 * width]
            right = [x for x in sides if abs(x - end) <= 0.04 * width]
            if left and right:
                spans.append(max(right) - min(left))
    return max(spans, default=None)


def measure_view_outlines(visual_groups, required_pairs, crops, crop_audit):
    """Measure each eligible crop once in the pixel frame of its source page."""
    groups = {row["group_id"]: row for row in visual_groups}
    rectangles = {
        view for left, right in required_pairs if comparable_outlines(groups[left], groups[right])
        for view in (left, right)
    }
    width_only = {
        view for left, right in required_pairs if comparable_horizontal_spans(groups[left], groups[right])
        for view in (left, right)
    }
    eligible = rectangles | width_only
    frames = {row["group_id"]: row for row in crop_audit if "crop_dimensions" in row}
    sizes = {}
    horizontal_spans = {}
    for crop in crops:
        group_id = crop["group_id"]
        if group_id not in eligible or group_id not in frames:
            continue
        if (source := _outline_mask(crop["bytes"])) is None:
            continue
        mask, scale_x, scale_y = source
        frame = frames[group_id]
        # Older saved crops used just the review raster. Fresh measurements use page pixels.
        bbox, dimensions = frame.get("page_crop_bbox") or frame["crop_bbox"], frame["crop_dimensions"]
        scale_x *= (bbox["bottom_right_x"] - bbox["top_left_x"]) / dimensions["width"]
        scale_y *= (bbox["bottom_right_y"] - bbox["top_left_y"]) / dimensions["height"]
        size = _closed_rectangle(mask) if group_id in rectangles else None
        if size is not None:
            sizes[group_id] = (round(size[0] * scale_x), round(size[1] * scale_y))
        if group_id in width_only:
            width = size[0] if size is not None else _horizontal_span(mask)
            if width:
                horizontal_spans[group_id] = round(width * scale_x)
    return sizes, horizontal_spans


def comparable_outlines(left: dict, right: dict) -> bool:
    left_kind, right_kind = (
        normalize_detection_view_kind(str(view.get("representation_kind") or ""))
        for view in (left, right)
    )
    return bool(
        left.get("page_number") and left["page_number"] == right.get("page_number")
        and left_kind == right_kind and left_kind in OUTLINE_PROJECTIONS
    )


def comparable_horizontal_spans(left: dict, right: dict) -> bool:
    kinds = {
        normalize_detection_view_kind(str(view.get("representation_kind") or ""))
        for view in (left, right)
    }
    return bool(
        left.get("page_number") and left["page_number"] == right.get("page_number")
        and "plan_view" in kinds and kinds & _WIDTH_ELEVATIONS
    )


def compare_horizontal_spans(left: int, right: int) -> dict:
    return {"left_px": left, "right_px": right, "match": abs(left - right) <= max(2, 0.03 * max(left, right))}


def compare_outline_sizes(left: tuple[int, int], right: tuple[int, int]) -> dict:
    return {
        "left_px": list(left),
        "right_px": list(right),
        "match": all(abs(a - b) <= max(2, 0.03 * max(a, b)) for a, b in zip(left, right, strict=True)),
    }


def same_page_outline_context(visual_groups, required_pairs, sizes, horizontal_spans) -> list[str]:
    """Present matching measured sizes to the existing Membership request."""
    groups = {row["group_id"]: row for row in visual_groups}
    matched = {
        view for left, right in required_pairs
        if left in sizes and right in sizes and comparable_outlines(groups[left], groups[right])
        and compare_outline_sizes(sizes[left], sizes[right])["match"]
        for view in (left, right)
    }
    return [
        f"P{groups[view]['page_number']}|{view} drawn outline {sizes[view][0]}x{sizes[view][1]} page px"
        for view in sorted(matched)
    ] + [
        f"P{groups[left]['page_number']}|{left} and {right} share a drawn horizontal span "
        f"({horizontal_spans[left]} and {horizontal_spans[right]} page px). Compare this axis only."
        for left, right in required_pairs
        if left in horizontal_spans and right in horizontal_spans
        and comparable_horizontal_spans(groups[left], groups[right])
        and compare_horizontal_spans(horizontal_spans[left], horizontal_spans[right])["match"]
    ]
