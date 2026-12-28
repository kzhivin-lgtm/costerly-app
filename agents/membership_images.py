"""6.2. One image per issued island, independent of Membership grouping or transport."""

from collections import defaultdict
from contextlib import closing
from io import BytesIO
from math import ceil, sqrt

from PIL import Image, ImageOps

from agents.detection_coordinates import KEYS, PixelMap
from agents.detection_page_fusion import valid


MIN_SIDE = 768
MAX_SIDE = 1536
FIXED_SIDES = {"fixed_768": MIN_SIDE, "fixed_1536": MAX_SIDE}
JPEG_QUALITY = 85


def _features(facts):
    """Index localized OCR once. Ignore page-level prose and unlocated observations."""
    labels = defaultdict(list)
    for fact in facts:
        if fact.get("coordinate_basis") == "unlocalized":
            continue
        box = valid(fact.get("bbox"))
        if not box or not str(fact.get("text") or "").strip():
            continue
        x, y, r, b = box
        labels[fact["page_number"]].append(((x + r) / 2, (y + b) / 2, min(r - x, b - y)))
    return labels


def _adaptive_side(box, labels, line_count):
    """Protect small labels and crowded PDF line work using the already indexed evidence."""
    x, y, r, b = box
    width, height = r - x, b - y
    small = sorted(h for cx, cy, h in labels if x <= cx < r and y <= cy < b and h >= 2)
    # The lower quintile dampens isolated punctuation and unusually large headings.
    feature = small[(len(small) - 1) // 5] if small else None
    text_scale = 14 / feature if feature else 0
    # Average spacing proxy in two dimensions. Sparse line work gets no extra budget.
    line_scale = 32 * sqrt(line_count / (width * height)) if line_count >= 32 else 0
    target = ceil(max(width, height) * min(1, max(text_scale, line_scale)))
    return max(MIN_SIDE, min(MAX_SIDE, target)), feature


def _page_image(number, size, pages, originals):
    """Use a matching full OCR raster when present. Never fetch or rerender a page."""
    raw = originals.get(number)
    if raw:
        try:
            with Image.open(BytesIO(raw)) as image:
                if image.size == size and image.getexif().get(274, 1) == 1:
                    image.load()
                    return image, "ocr"
        except (OSError, ValueError):
            pass
    image = Image.open(BytesIO(pages[number - 1]))
    ImageOps.exif_transpose(image, in_place=True)
    return image, "review"


def build_island_images(*, page_images, visual_groups, coordinate_frames, originals,
                        islands, source_facts, resolution="fixed_1536"):
    """Crop each BBox exactly once. Both boxes remain in the original page frame."""
    if resolution != "adaptive" and resolution not in FIXED_SIDES:
        raise ValueError("Unknown island image resolution")
    if len(visual_groups) != len(islands) or {g["group_id"] for g in visual_groups} != islands.keys():
        raise ValueError("An image is required for each issued island")
    by_page = defaultdict(list)
    for group in visual_groups:
        by_page[group["page_number"]].append(group)
    labels = _features(source_facts) if resolution == "adaptive" else {}
    crops, audit = [], []
    for page, groups in by_page.items():
        dims = coordinate_frames[page]["fusion_dimensions"]
        size = dims["width"], dims["height"]
        image, origin = _page_image(page, size, page_images, originals)
        with closing(image):
            transform = PixelMap(size, image.size)
            for group in groups:
                key = group["group_id"]
                view = islands[key]
                box = valid(group["bbox"])
                if not box or not (0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1]):
                    raise ValueError(f"Invalid island BBox for {key}")
                window = transform.box(box, enclosing=True)
                count = len(view.get("vector_indices") or ())
                feature = None
                if resolution == "adaptive":
                    side, feature = _adaptive_side(box, labels.get(page, ()), count)
                else:
                    side = FIXED_SIDES[resolution]
                tile = image.crop(window)
                if tile.mode != "RGB":
                    tile = tile.convert("RGB")
                tile.thumbnail((side, side), Image.Resampling.LANCZOS)
                out = BytesIO()
                tile.save(out, "JPEG", quality=JPEG_QUALITY)
                data = out.getvalue()
                crops.append(dict(group_id=key, page_number=page, bytes=data))
                audit.append(dict(
                    group_id=key, page_number=page, resolution=resolution,
                    coordinate_frame="fusion_to_" + origin,
                    raster=origin, raster_size=list(image.size), source_bbox=dict(group["bbox"]),
                    crop_bbox=dict(zip(KEYS, window, strict=True)),
                    page_crop_bbox=dict(zip(KEYS, transform.inverse().box(window), strict=True)),
                    crop_dimensions=dict(width=tile.width, height=tile.height),
                    vector_count=count, label_size=feature, byte_count=len(data),
                ))
    return crops, audit
