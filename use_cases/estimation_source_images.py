"""Shared PDF image utilities. No item selection or supply decisions."""
import base64
from collections import defaultdict
from io import BytesIO
import math
import re

from PIL import Image, ImageDraw, ImageFont

CONTACT = re.compile(r'@|www\.|https?://|05\d[- ]?\d{7}|(?<!\d)\+?\d(?:[- ().]*\d){8,}(?!\d)', re.I)
REFERENCE = re.compile(r'^(?:legend|מקרא|условные обозначения|экспликация|project|проект|פרויקט|'
                       r'drawn by|архитектор|architect|אדריכל|address|адрес|כתובת|client|заказчик|לקוח)\b', re.I)


def measurement_zooms(pack):
    for media in pack["media"]:
        with Image.open(BytesIO(base64.b64decode(media["png"], validate=True))) as image:
            w, h = image.size
            groups = defaultdict(list)
            for _, views, _, _, box, _ in pack["evidence"]["readings"]:
                if media["view"] not in views:
                    continue
                x, y, r, b = [n * size / 1000 for n, size in zip(box, (w, h, w, h))]
                pad = 225 if b - y > 1.3 * (r - x) else 135
                groups[int((x + r) * math.ceil(w / 600) / (2 * w))].append(
                    (x - 200, y - pad, r + 200, b + pad))
            for _, group in sorted(groups.items()):
                xs, ys, rs, bs = zip(*group)
                crop = (max(0, math.floor(min(xs))), max(0, math.floor(min(ys))),
                        min(w, math.ceil(max(rs))), min(h, math.ceil(max(bs))))
                detail = image.crop(crop)
                scale = min(2, 1500 / max(detail.size), math.sqrt(1400000 / math.prod(detail.size)))
                buf = BytesIO()
                detail.resize(tuple(max(1, round(s * scale)) for s in detail.size),
                              Image.Resampling.LANCZOS).save(buf, "PNG")
                frame = [round(v * 1000 / size) for v, size in zip(crop, (w, h, w, h))]
                yield media["view"], frame, base64.b64encode(buf.getvalue()).decode()


def overlay_box(box, frame, region, view):
    if not box or not frame:
        return
    x,y,r,b = [n / frame[k] for n,k in zip(box, ("width","height")*2)]
    for _ in range(region.get("rotate",0)//90):
        x,y,r,b = y,1-r,b,1-x
    if 0 <= x < r <= 1.01 and 0 <= y < b <= 1.01:
        return [min(1,n)*view[k] for n,k in zip((x,y,r,b),("width","height")*2)]


def contour_map(image, candidates):
    annotated = image.convert("RGB")
    draw = ImageDraw.Draw(annotated)
    font = ImageFont.load_default(size=14)
    labels = []
    visible = {}
    for face in sorted(candidates, key=lambda row: row["area"]):
        left, top, right, bottom = face["bbox"]
        width, height = right - left, bottom - top
        if width < 12 or height < 8 or face["area"] < .25 * width * height:
            continue
        ident = face["id"]
        text_width = round(draw.textlength(ident, font=font)) + 4
        for fraction in (.5, .25, .75):
            x = round(left + fraction * width - text_width / 2)
            y = round((top + bottom) / 2 - 8)
            box = (x, y, x + text_width, y + 16)
            if any(box[0] < b[2] and box[2] > b[0] and box[1] < b[3] and box[3] > b[1]
                   for b, _ in labels):
                continue
            labels.append((box, ident))
            visible[ident] = face["bbox"]
            points = [tuple(p) for p in face["polygon"]]
            draw.line(points + points[:1], fill="#85c8d8", width=1)
            break
    for box, ident in labels:
        draw.rectangle(box, fill="#e4f5f7", outline="#12778b")
        draw.text((box[0] + 2, box[1]), ident, font=font, fill="#083c47")
    buffer = BytesIO()
    annotated.save(buffer, format="PNG")
    return buffer.getvalue(), visible
