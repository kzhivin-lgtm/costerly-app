"""Google Vision document OCR for paired observations on identical input pixels."""

import base64

import httpx


ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"
MODEL = "google-vision-document-text-detection"


def read_image(data, key, post=httpx.post):
    if not key:
        raise ValueError("missing_google_vision_key")
    if len(data) * 4 // 3 + 1024 > 10_000_000:
        raise ValueError("vision_inline_size_limit")
    response = post(ENDPOINT, headers={"X-Goog-Api-Key": key}, timeout=35,
                    json={"requests": [{"image": {"content": base64.b64encode(data).decode("ascii")},
                                        "features": [{"type": "DOCUMENT_TEXT_DETECTION"}]}]})
    response.raise_for_status()
    row, = response.json()["responses"]
    if error := row.get("error"):
        raise ValueError(f"vision_provider_code_{int(error.get('code', 0))}")
    return row


def words(response):
    """Pixel vertices may omit zero-valued coordinates, but a missing polygon stays unknown."""
    for page in response.get("fullTextAnnotation", {}).get("pages", []):
        for block in page.get("blocks", []):
            for paragraph in block.get("paragraphs", []):
                for word in paragraph.get("words", []):
                    vertices = word.get("boundingBox", {}).get("vertices", [])
                    polygon = [(v.get("x", 0), v.get("y", 0)) for v in vertices] if len(vertices) == 4 else []
                    yield {"text": "".join(s.get("text", "") for s in word.get("symbols", [])),
                           "polygon": polygon, "confidence": word.get("confidence")}
