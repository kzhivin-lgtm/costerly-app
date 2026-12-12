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


def caption_lines(response):
    """Keep caption text spanning multiple words, including author marks in RTL scripts."""
    for page in response.get("fullTextAnnotation", {}).get("pages", ()):
        for block in page.get("blocks", ()):
            for paragraph in block.get("paragraphs", ()):
                line = []
                words_in_paragraph = paragraph.get("words", ())
                for index, word in enumerate(words_in_paragraph):
                    chars = word.get("symbols", ())
                    if not chars:
                        continue
                    line.append(word)
                    ending = chars[-1].get("property", {}).get("detectedBreak", {}).get("type")
                    if index + 1 < len(words_in_paragraph) and ending not in {"EOL_SURE_SPACE", "LINE_BREAK"}:
                        continue
                    if len(line) > 1:
                        reading = " ".join("".join(c.get("text","") for c in w["symbols"]) for w in line)
                        if any(c.isalpha() for c in reading):
                            polys = [w.get("boundingBox",{}).get("vertices",[]) for w in line]
                            polygon = []
                            if all(len(poly)==4 for poly in polys):
                                xs = [v.get("x",0) for poly in polys for v in poly]
                                ys = [v.get("y",0) for poly in polys for v in poly]
                                polygon = [(min(xs),min(ys)),(max(xs),min(ys)),(max(xs),max(ys)),(min(xs),max(ys))]
                            yield {"text":reading, "polygon":polygon,"confidence":None}
                    line = []
