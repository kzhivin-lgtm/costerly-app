from __future__ import annotations

import json
from typing import Any

from agents import compact_json, detection_version

OCR_PROFILE_BASIC = "basic"
OCR_PROFILE_EVIDENCE = "evidence"
OCR_PROFILE_VIEW = "view_literals"
OCR_PROFILE_ANNOTATED_PAGE = "annotated_page_evidence"
OCR_PROFILES = {
    OCR_PROFILE_BASIC,
    OCR_PROFILE_EVIDENCE,
    OCR_PROFILE_VIEW,
    OCR_PROFILE_ANNOTATED_PAGE,
}

def is_unlocated_image_reading(item: dict) -> bool:
    """Handle fresh readings and saved OCR packages that used the parent as a fallback."""
    basis = item.get("coordinate_basis")
    if basis in {"source_image_bbox_legacy", "unlocalized"}:
        return True
    return not basis and ("source_image_id" in item or "source_image_bbox" in item) and (
        not item.get("bbox") or item["bbox"] == item.get("source_image_bbox")
    )


def build_mistral_ocr_request(
    *,
    model: str,
    document_url: str,
    profile: str = OCR_PROFILE_BASIC,
) -> dict[str, Any]:
    """Build one versioned Mistral OCR request without performing I/O."""
    if profile not in OCR_PROFILES:
        raise ValueError(f"Unknown OCR profile: {profile}")

    is_image = document_url.startswith("data:image/")
    document = (
        {"type": "image_url", "image_url": document_url}
        if is_image
        else {"type": "document_url", "document_url": document_url}
    )
    payload: dict[str, Any] = {
        "model": model,
        "document": document,
        "table_format": "html",
        "extract_header": True,
        "extract_footer": True,
        "include_blocks": True,
        "include_image_base64": False,
        # Preserve ordinary page blocks, even when image annotations are also requested.
        "confidence_scores_granularity": "block",
    }
    if profile == OCR_PROFILE_VIEW:
        payload["extract_header"] = False
        payload["extract_footer"] = False
    if profile in {OCR_PROFILE_VIEW, OCR_PROFILE_ANNOTATED_PAGE}:
        fmt = _literal_format()
        if detection_version.DETECTION_1120:
            spec = fmt["json_schema"]
            spec["schema"], _ = _literal_wire(spec["schema"])
        payload["bbox_annotation_format"] = fmt
    return payload


def _literal_format():
    instruction = (
        "Transcribe every readable printed note, label and dimension value in this "
        "image, including marks inside objects and in its margins. Preserve the original "
        "script, punctuation and printed units. Omit illegible marks. Do not translate, "
        "infer values or complete illegible text. Use one entry per label, note line "
        "or dimension mark, in reading order."
    )
    pixels = detection_version.DETECTION_13
    field = "bbox_px" if pixels else "bbox_1000"
    bbox = {key: {"type": "integer", "minimum": 0, **({} if pixels else {"maximum": 1000})}
            for key in ("x1", "y1", "x2", "y2")}
    result = {
        "type": "json_schema",
        "json_schema": {"name": "drawing_literals", "schema": {
            "type": "object",
            "properties": {"literal_items": {"type": "array", "description": instruction, "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Verbatim printed text, preserving units."},
                    field: {
                        "type": ["object", "null"], "properties": bbox, "required": list(bbox),
                        "description": (
                            "Box enclosing only these glyphs. Use actual pixel coordinates of this extracted image, "
                            "from its upper-left corner, x increasing right, y increasing down. Use the full original "
                            "pixel width and height. Do not normalize or rescale. Return null if the glyphs cannot be located."
                            if pixels else "Box enclosing only these glyphs. Coordinates from 0 to 1000 "
                            "relative to this extracted image, with origin at upper left. Return null if the glyphs cannot be located."
                        ),
                    },
                },
                "required": ["text", field],
            }}},
            "required": ["literal_items"],
        }},
    }
    if not detection_version.DETECTION_13:
        item = result["json_schema"]["schema"]["properties"]["literal_items"]["items"]
        properties = item["properties"]
        item["properties"] = {"text": properties["text"],
                              "category": {"type": "string", "enum": ["text", "dimension"]},
                              "bbox_1000": properties["bbox_1000"]}
        item["required"] = list(item["properties"])
    return result


def _literal_wire(schema):
    """Preserve literal keys a and c. Decode legacy b only for archived receipts."""
    wire, inverse = compact_json.layout(schema)
    if not detection_version.DETECTION_13:
        return wire, inverse
    item = wire["properties"]["literal_items"]["items"]
    fields = item["properties"]
    reader = inverse["literal_items"][1][0]
    box_key, = [k for k, (name, _) in reader.items() if name == "bbox_px"]
    fields["c"] = fields.pop(box_key)
    item["required"] = ["c" if k == box_key else k for k in item["required"]]
    reader["c"] = reader.pop(box_key)
    reader["b"] = ("category", None)
    return wire, inverse


def expand_image_annotations(page):
    """Expand the configurable annotation body only, keeping the original OCR receipt."""
    if not detection_version.DETECTION_1120:
        return
    _, inverse = _literal_wire(_literal_format()["json_schema"]["schema"])
    for image in page.get("images") or ():
        if not isinstance(image, dict):
            continue
        raw = image.get("image_annotation")
        try:
            value = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            continue
        if isinstance(value, dict):
            try:
                expanded = compact_json.expand(value, inverse)
            except ValueError:
                if not detection_version.DETECTION_13:
                    raise
                image["annotation_error"] = "malformed"
                continue
            if detection_version.DETECTION_13 and isinstance(expanded.get("literal_items"), list):
                for item in expanded["literal_items"]:
                    # Archived compact annotations carried an explicit category and thousandths.
                    if isinstance(item, dict) and "category" in item and "bbox_px" in item:
                        item["bbox_1000"] = item.pop("bbox_px")
            if value != expanded:
                image["image_annotation"] = (json.dumps(expanded, ensure_ascii=False)
                                             if isinstance(raw, str) else expanded)
