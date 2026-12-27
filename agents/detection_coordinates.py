"""Pixel transforms for oriented Detection pages, model images and source crops."""

from dataclasses import dataclass
from io import BytesIO
from math import ceil, floor, isfinite

from PIL import Image, ImageOps

from agents.detection_shared_sources import KEYS


def edge_slack(span):
    """Three percent of the local extent along this axis, in the current pixel frame."""
    return max(1, min(6, int(span * .03)))


def near_contains(outer, inner):
    """Only for matching or repairing edges. Never count a partial crop as fully covered."""
    for axis in (0, 1):
        start, end = inner[axis], inner[axis + 2]
        low, high = outer[axis], outer[axis + 2]
        if start >= end or low >= high:
            return False
        if low <= start and end <= high:
            continue
        spill = max(0, low - start) + max(0, end - high)
        if spill * 2 >= end - start or spill > edge_slack(end - start):
            return False
    return True


def fit_reading(box, width, height):
    """Clip minor OCR overshoot in provider pixels. Preserve raw provider coordinates separately."""
    if not box or not all(isfinite(v) for v in (*box, width, height)):
        return None
    if not near_contains((0, 0, width, height), box):
        return None
    x, y, u, v = box
    return max(0, x), max(0, y), min(width, u), min(height, v)


@dataclass(frozen=True)
class PixelMap:
    """Top-left origin, right and bottom edges exclusive. X and Y scale independently."""

    source: tuple[float, float]
    target: tuple[int, int]

    def __post_init__(self):
        if min(*self.source, *self.target) <= 0:
            raise ValueError("invalid page dimensions")

    def inverse(self):
        return PixelMap(self.target, self.source)

    def points(self, coords):
        # Vector endpoints can be reversed or have zero span on either axis.
        return [
            round(v * self.target[i % 2] / self.source[i % 2])
            for i, v in enumerate(coords)
        ]

    def named_box(self, box):
        return dict(zip(KEYS, self.box([box[k] for k in KEYS]), strict=True))

    def from_window(self, point, window, reading_size):
        """Provider pixels to page pixels through the exact raster window, without rounding."""
        return tuple(
            (window[i] + value * (window[i + 2] - window[i]) / reading_size[i])
            * self.target[i]
            / self.source[i]
            for i, value in enumerate(point)
        )

    def box(self, coords, *, enclosing=False):
        """Map a rectangle already validated in the source. Crops include partial pixels."""
        if enclosing:
            l, t, r, b = [
                (floor if i < 2 else ceil)(v * self.target[i % 2] / self.source[i % 2])
                for i, v in enumerate(coords)
            ]
        else:
            l, t, r, b = self.points(coords)
        return self.bounded(l, t, r, b)

    def bounded(self, l, t, r, b):
        # A thin stroke can project to less than one pixel, including at a page edge.
        w, h = self.target
        l, t = max(0, min(w - 1, l)), max(0, min(h - 1, t))
        return [l, t, max(l + 1, min(w, r)), max(t + 1, min(h, b))]


def indexed_crops(usage):
    """Review images are rendered before the registry issues canonical view IDs."""
    issued = usage.get("issued_view_ids", {})
    return {
        issued.get(row["group_id"], row["group_id"]): row
        for row in usage.get("v5_9_review_crop_audit", ())
        if row.get("page_crop_bbox")
    }


def crop_center(box, crop, turn):
    """Page evidence to the padded, resized and counterclockwise-rotated view actually sent."""
    if (
        not crop
        or not (frame := crop.get("page_crop_bbox"))
        or not (size := crop.get("crop_dimensions"))
    ):
        return []
    left, top, right, bottom = (frame[k] for k in KEYS)
    w, h = size["width"], size["height"]
    x, y = (box[0] + box[2]) / 2 - left, (box[1] + box[3]) / 2 - top
    if not (0 <= x < right - left and 0 <= y < bottom - top):
        return []
    x, y = x * w / (right - left), y * h / (bottom - top)
    for _ in range(turn % 4):
        x, y, w, h = y, w - x, h, w
    return [min(w - 1, round(x)), min(h - 1, round(y))]


def overview_maps(frames, contexts):
    """Page-to-overview transforms for requests that carry full-page context."""
    sizes = {
        r["page_number"]: r["fusion_dimensions"]
        for r in frames
        if r.get("fusion_dimensions")
    }
    return {
        p: PixelMap(
            (sizes[p]["width"], sizes[p]["height"]), tuple(row["overview_size"])
        )
        for row in contexts
        if (p := row["page_number"]) in sizes and row.get("overview_size")
    }


def oriented_size(image):
    return (
        image.size[::-1] if image.getexif().get(274, 1) in (5, 6, 7, 8) else image.size
    )


def visual_tokens(size):
    return ((size[0] + 27) // 28) * ((size[1] + 27) // 28)


def model_size(size, *, high_resolution):
    """Fit both Claude vision limits before sending, excluding right/bottom padding.

    https://platform.claude.com/docs/en/build-with-claude/vision-coordinates
    """
    edge, budget = (2576, 4784) if high_resolution else (1568, 1568)
    longest = max(size)

    def scaled(length):
        return tuple(max(1, round(v * length / longest)) for v in size)

    low, high = 1, min(longest, edge)
    while low < high:
        mid = (low + high + 1) // 2
        if visual_tokens(scaled(mid)) <= budget:
            low = mid
        else:
            high = mid - 1
    return scaled(low)


def encode_image(image, size):
    if image.size != size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    output = BytesIO()
    image.convert("RGB").save(output, "JPEG", quality=91)
    return output.getvalue()


def model_image(data, size):
    """Send precisely the pixels described by the model input, applying EXIF once."""
    with Image.open(BytesIO(data)) as image:
        if (
            image.size == size
            and image.getexif().get(274, 1) == 1
            and image.format in ("JPEG", "PNG")
        ):
            return data
        return encode_image(ImageOps.exif_transpose(image), size)
