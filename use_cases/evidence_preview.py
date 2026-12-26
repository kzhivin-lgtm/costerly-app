"""Render one verified OCR region as a bounded source-derived preview."""

from __future__ import annotations

from io import BytesIO
from typing import Any, Mapping

from PIL import Image, ImageOps

from agents.detection_coordinates import PixelMap


def crop_ocr_region_to_webp(
    *,
    page_image: bytes,
    page_dimensions: Mapping[str, Any],
    bbox: Mapping[str, Any],
    padding_ratio: float = 0.06,
) -> bytes:
    """Crop pixel-coordinate OCR bbox with bounded padding, never resize source geometry."""
    if not 0 <= padding_ratio <= 0.2:
        raise ValueError("padding_ratio must be between 0 and 0.2")
    try:
        source_width = float(page_dimensions["width"])
        source_height = float(page_dimensions["height"])
        left = float(bbox["top_left_x"])
        top = float(bbox["top_left_y"])
        right = float(bbox["bottom_right_x"])
        bottom = float(bbox["bottom_right_y"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("page dimensions and bbox must be numeric") from exc
    if source_width <= 0 or source_height <= 0 or not (0 <= left < right <= source_width and 0 <= top < bottom <= source_height):
        raise ValueError("bbox must be inside the OCR page dimensions")
    with Image.open(BytesIO(page_image)) as source:
        ImageOps.exif_transpose(source, in_place=True)
        image = source.convert("RGB")
        transform = PixelMap((source_width, source_height), image.size)
        pad_x = (right - left) * padding_ratio
        pad_y = (bottom - top) * padding_ratio
        crop = image.crop(transform.box(
            (left - pad_x, top - pad_y, right + pad_x, bottom + pad_y), enclosing=True,
        ))
        if crop.width < 1 or crop.height < 1:
            raise ValueError("bbox produced an empty crop")
        result = BytesIO()
        crop.save(result, format="WEBP", quality=82, method=6)
        return result.getvalue()
