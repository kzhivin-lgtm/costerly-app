"""Google Vision document OCR for paired observations on identical input pixels."""

import base64

import httpx


ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"
MODEL = "google-vision-document-text-detection"


def _body(data):
    return {"requests": [{"image": {"content": base64.b64encode(data).decode("ascii")},
                          "features": [{"type":"DOCUMENT_TEXT_DETECTION"}]}]}


def inline_size(data):
    # Base64 has a fixed alphabet. Count the exact httpx JSON envelope once.
    return len(httpx.Request("POST", ENDPOINT, json=_body(b"")).content) + 4*((len(data)+2)//3)


def read_image(data, key, post=httpx.post):
    if not key:
        raise ValueError("missing_google_vision_key")
    from agents.detection_version import DETECTION_13
    if (inline_size(data) if DETECTION_13 else len(data) * 4 // 3 + 1024) > 10_000_000:
        raise ValueError("vision_inline_size_limit")
    response = post(ENDPOINT, headers={"X-Goog-Api-Key": key}, timeout=35,
                    json=_body(data))
    response.raise_for_status()
    row, = response.json()["responses"]
    if error := row.get("error"):
        raise ValueError(f"vision_provider_code_{int(error.get('code', 0))}")
    return row


def words(response):
    """Pixel vertices may omit zero-valued coordinates, but a missing polygon stays unknown."""
    from agents.detection_version import DETECTION_13
    paragraph_number = 0
    for page in response.get("fullTextAnnotation", {}).get("pages", []):
        for block in page.get("blocks", []):
            for paragraph in block.get("paragraphs", []):
                paragraph_number += 1
                for word in paragraph.get("words", []):
                    vertices = word.get("boundingBox", {}).get("vertices", [])
                    polygon = [(v.get("x", 0), v.get("y", 0)) for v in vertices] if len(vertices) == 4 else []
                    yield {"text": "".join(s.get("text", "") for s in word.get("symbols", [])),
                           **({"paragraph": paragraph_number, "reading_size": (page.get("width"), page.get("height"))}
                              if DETECTION_13 and page.get("width") and page.get("height") else {}),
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
                        from agents.detection_version import DETECTION_13
                        if any(c.isalpha() or (DETECTION_13 and c.isnumeric()) for c in reading):
                            polys = [w.get("boundingBox",{}).get("vertices",[]) for w in line]
                            polygon = []
                            if all(len(poly)==4 for poly in polys):
                                xs = [v.get("x",0) for poly in polys for v in poly]
                                ys = [v.get("y",0) for poly in polys for v in poly]
                                polygon = [(min(xs),min(ys)),(max(xs),min(ys)),(max(xs),max(ys)),(min(xs),max(ys))]
                            yield {"text":reading, "polygon":polygon,"confidence":None,
                                   **({"derived_line":True} if DETECTION_13 else {})}
                    line = []


def tiles(data, limit=10_000_000):
    """Split only oversized images. Return every crop and its page pixel window."""
    from io import BytesIO
    from PIL import Image
    with Image.open(BytesIO(data)) as page:
        def split(bounds, encoded):
            if inline_size(encoded) <= limit:
                yield bounds, encoded
                return
            axis = int(bounds[3]-bounds[1] > bounds[2]-bounds[0])
            length = bounds[axis+2]-bounds[axis]
            if length < 2:
                raise ValueError("vision_inline_size_limit")
            mid = bounds[axis] + length//2
            overlap = min(64, length//8)
            left, right = list(bounds), list(bounds)
            left[axis+2], right[axis] = mid+overlap, mid-overlap
            for child in (left, right):
                buf = BytesIO()
                page.crop(child).save(buf, format="PNG")
                yield from split(tuple(child), buf.getvalue())
        yield from split((0,0,*page.size), data)


def read_page(data, key, size):
    """Retain tile receipts even on partial failure. Merge matching words at seams only."""
    from agents.detection_page_fusion import same
    if inline_size(data) <= 10_000_000:
        response = read_image(data,key)
        return response, list(words(response))+list(caption_lines(response)), 1, 0
    receipts, readings, seen = [], [], {}
    failed = 0
    for index, (window, tile) in enumerate(tiles(data)):
        x,y,u,v = window
        receipt = dict(window=window, request_bytes=inline_size(tile))
        receipts.append(receipt)
        try:
            row = read_image(tile,key)
            receipt['response'] = row
        except Exception as exc:
            receipt['error'] = type(exc).__name__
            failed += 1
            continue
        for word in (*words(row), *caption_lines(row)):
            w,h = word.get("reading_size") or (u-x,v-y)
            poly = [(x+px*(u-x)/w,y+py*(v-y)/h) for px,py in word['polygon']]
            if poly:
                xs,ys = zip(*poly)
                b = min(xs),min(ys),max(xs),max(ys)
                prior = seen.setdefault((word['text'],bool(word.get('derived_line'))),[])
                if any(i!=index and same(b,prev) for i,prev in prior):
                    continue
                prior.append((index,b))
            readings.append(dict(word, polygon=poly, reading_size=size, tile=index,
                                 paragraph=(index,word.get('paragraph'))))
    return {'tiles':receipts, 'raster_size':size}, readings, len(receipts), failed
