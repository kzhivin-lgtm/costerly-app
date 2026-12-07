from __future__ import annotations

OCR_PROFILE_BASIC = "basic"
OCR_PROFILE_EVIDENCE = "evidence"
OCR_PROFILE_VIEW = "view_literals"
OCR_PROFILES = {
    OCR_PROFILE_BASIC,
    OCR_PROFILE_EVIDENCE,
    OCR_PROFILE_VIEW,
}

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
        # Native OCR blocks contain both content and page-pixel bbox.  They are
        # the coordinate contract consumed by Fusion.  A custom per-item bbox
        # annotation caused P04/P08 provider timeouts on HSL and is excluded.
        "confidence_scores_granularity": "block",
    }
    if profile == OCR_PROFILE_VIEW:
        payload["extract_header"] = False
        payload["extract_footer"] = False
        instruction = (
            "Transcribe readable printed notes, labels and individual dimension values "
            "from this drawing image, including inside its outlines. Preserve the original "
            "script, punctuation and printed units. Omit illegible marks. Do not translate, "
            "infer values or complete illegible text. Use one entry per label, note line "
            "or dimension mark, in reading order."
        )
        bbox = {key: {"type": "integer"} for key in ("x1", "y1", "x2", "y2")}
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
                            "type": "object", "properties": bbox, "required": list(bbox),
                            "description": (
                                "Box enclosing only these glyphs. Coordinates from 0 to 1000 "
                                "relative to this extracted image, with origin at upper left."
                            ),
                        },
                    },
                    "required": ["text", "category", "bbox_1000"],
                }}},
                "required": ["literal_items"],
            }},
        }
    return payload
