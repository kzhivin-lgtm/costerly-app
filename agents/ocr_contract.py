from __future__ import annotations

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
        instruction = (
            "Transcribe every readable printed note, label and dimension value in this "
            "image, including marks inside objects and in its margins. Preserve the original "
            "script, punctuation and printed units. Omit illegible marks. Do not translate, "
            "infer values or complete illegible text. Use one entry per label, note line "
            "or dimension mark, in reading order."
        )
        bbox = {key: {"type": "integer", "minimum": 0, "maximum": 1000} for key in ("x1", "y1", "x2", "y2")}
        payload["bbox_annotation_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "drawing_literals", "schema": {
                "type": "object",
                "properties": {"literal_items": {"type": "array", "description": instruction, "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "Verbatim printed text, preserving units."},
                        "category": {"type": "string", "enum": ["text", "dimension"]},
                        "bbox_1000": {
                            "type": ["object", "null"], "properties": bbox, "required": list(bbox),
                            "description": (
                                "Box enclosing only these glyphs. Coordinates from 0 to 1000 "
                                "relative to this extracted image, with origin at upper left. Return null if the glyphs cannot be located."
                            ),
                        },
                    },
                    "required": ["text", "category", "bbox_1000"],
                }}},
                "required": ["literal_items"],
            }},
        }
    return payload
