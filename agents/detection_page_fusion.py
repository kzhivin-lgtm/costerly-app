"""Detection 13. Compare independent observations in physical page pixels.

Source rows stay available. A working region belongs to a single printed
occurrence. A PDF graphic can describe a location but cannot vote for a value.
"""
from collections import Counter, defaultdict
from io import BytesIO
from math import ceil, floor, isfinite
import os
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageOps

KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_GROUPED = re.compile(r"(?:\d+|\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+)")
# A number makes a candidate. The resolver, not a spelling filter, assigns its role.
def numeric(text):
    return any(c.isnumeric() for c in text)


def reading_key(text):
    return number(text) or ("".join(text.split()) if numeric(text) else " ".join(text.split()).casefold())


def number(text):
    return "".join(str(unicodedata.decimal(c)) for c in text if c.isdecimal()) if _GROUPED.fullmatch(text) else None


def valid(box):
    if not isinstance(box, dict):
        return None
    b = tuple(box.get(k) for k in KEYS)
    if all(type(v) in (int, float) and isfinite(v) for v in b) and b[0] < b[2] and b[1] < b[3]:
        return b
    return None


def rectangle(b):
    return dict(zip(KEYS, b, strict=True))


def center(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def inside(point, b):
    return b[0] <= point[0] <= b[2] and b[1] <= point[1] <= b[3]


def same(a, b):
    """Do not absorb a word into a paragraph or a nearby dimension chain."""
    if not a or not b:
        return False
    if not inside(center(a), b) or not inside(center(b), a):
        return False
    return all(max(a[i+2]-a[i], b[i+2]-b[i]) <= 3*min(a[i+2]-a[i], b[i+2]-b[i]) for i in (0, 1))


def union(boxes):
    x, y, u, v = zip(*boxes, strict=True)
    return min(x), min(y), max(u), max(v)


def align_mistral_pages(pages, sizes):
    """Transform the normalized copy. Keep untouched receipts in raw_response."""
    for page in pages:
        size = sizes.get(page["page_number"])
        dims = page.get("dimensions") or {}
        src = dims.get("width"), dims.get("height")
        if not size or size == src:
            continue
        page["source_dimensions"] = dict(dims)
        page["dimensions"] = dict(dims, width=size[0], height=size[1])
        for kind in ("images", "blocks", "tables"):
            for row in page.get(kind) or []:
                b = valid(row)
                if b:
                    row["source_bbox"] = rectangle(b)
                    if all(isinstance(v, (int, float)) and v > 0 for v in src):
                        row.update(rectangle(tuple(round(x*size[i%2]/src[i%2]) for i,x in enumerate(b))))
                    else:
                        for k in KEYS:
                            row.pop(k, None)


def _turn(row):
    angle = row.get("direction_degrees")
    if angle is not None and abs(angle-round(angle/90)*90) < 12:
        return round(angle/90)*90 % 360
    return None


def _join(a,b):
    if (a.get("derived_line") or b.get("derived_line") or
            a.get("paragraph") != b.get("paragraph") or a.get("tile") != b.get("tile")
            or a.get("source_image_id") != b.get("source_image_id")
            or a.get("cell_id") != b.get("cell_id")):
        return False
    x,y = a["text"].strip(),b["text"].strip()
    # Explicit symbols/units and grouped thousands may join. Two ordinary dimensions stay separate.
    if not (re.fullmatch(r"\d{1,3}",x) and re.fullmatch(r"\d{3}",y)
            or re.fullmatch(r"[-−~∼≈±+≤≥RrØΦø⌀×хx.,/]",x) and numeric(y)
            or numeric(x) and re.fullmatch(r"(?i)(?:mm|cm|m|мм|см|м|in|ft|pcs|[′″%]|[×хx±.,/–-]\d*)",y)
            or numeric(x) and x[-1:] in "×xх±.,/–-" and numeric(y)):
        return False
    left,right = valid(a.get("bbox")),valid(b.get("bbox"))
    turn = _turn(a)
    if not left or not right or turn != _turn(b):
        return False
    if turn is None:
        turn = 0
    if turn>=180:
        left,right = right,left
    i = int(turn % 180 == 90)
    j = 1-i
    extent = min(left[j+2]-left[j], right[j+2]-right[j])
    gap = right[i]-left[i+2]
    return (min(left[j+2], right[j+2])-max(left[j], right[j]) >= .6*extent
            and -.1*extent <= gap <= .85*extent)


def _groups(words):
    for i, first in enumerate(words):
        group = [first]
        while i+len(group)<len(words) and _join(group[-1], words[i+len(group)]):
            group.append(words[i+len(group)])
        if len(group)>1:
            members = [r['reading_id'] for r in group]
            yield dict(first,text=' '.join(r['text'] for r in group),members=members,
                       reading_id='+'.join(members),
                       bbox=rectangle(union([valid(r['bbox']) for r in group])))


def _read_crop(image, box, turns):
    """Stop at the first independently directed local reading."""
    from agents import detection_coordinate_ocr as rapid
    directory = Path(os.getenv("DETECTION_COORDINATE_OCR_MODEL_DIR", "/opt/costerly-models/detection-ocr"))
    if not all((directory / rapid._model_name(t)).is_file() for t in rapid._MODELS):
        return {}
    x,y,u,v = box
    pad = max(2,round(.10*min(u-x,v-y)))
    crop = image.crop((max(0,floor(x)-pad),max(0,floor(y)-pad),
                       min(image.width,ceil(u)+pad),min(image.height,ceil(v)+pad)))
    for turn in turns:
        result = rapid._engine(directory)(crop.rotate(turn,expand=True),use_det=False,use_cls=False,use_rec=True)
        if result.txts and result.scores[0]>=.70:
            return {turn:reading_key(result.txts[0])}
    return {}


def _clusters(rows):
    """Index by physical location, never by the answer we want to see."""
    buckets = defaultdict(list)
    clusters = []
    for row in rows:
        box = valid(row.get("bbox"))
        if not box:
            continue
        x,y = center(box)
        cell = int(x//64), int(y//64)
        matches = [g for i in range(cell[0]-1, cell[0]+2) for j in range(cell[1]-1,cell[1]+2)
                   for g in buckets.get((i,j), ()) if same(g[0]["box"], box)]
        # Ambiguous spatial matches cannot consume a second occurrence.
        if len(matches) == 1:
            group = matches[0]
        else:
            group = []
            buckets[cell].append(group)
            clusters.append(group)
        group.append(dict(row, box=box, key=reading_key(row["text"])))
    return clusters


def _choose(group):
    support = defaultdict(set)
    for r in group:
        if r["lane"] != "rapid" or (r.get("confidence") or 0) >= .7:
            support[r["key"]].add(r["lane"])
    approved = [value for value, lanes in support.items() if len(lanes) >= 2]
    return approved[0] if len(approved) == 1 else None


def _confirmed(group, chosen, turn, method, gray):
    supporters = [r for r in group if r["key"] == chosen]
    # A generated Mistral image annotation is a weak positional observation.
    guides = [r for r in supporters if r["lane"] != "mistral"] or supporters
    b = union([r["box"] for r in guides])
    from agents.detection_working_box import working_box
    digits = number(supporters[0]["text"])
    fitted = working_box(gray,b,len(digits) if digits else 0,turn)
    b,pad = fitted["box"],fitted["pad"]
    return {"text": supporters[0]["text"], "bbox": rectangle(b) if b else None, "method": method,
            "box_method":fitted.get("method","unlocated"),"page_limited":fitted.get("page_limited",False),
            "direction_degrees": turn, "padding_px": pad,
            "support": [r["reading_id"] for r in supporters],
            "alternatives": [r["reading_id"] for r in group if r["key"] != chosen]}


def _resolve_direction(accepted, disputed, literals, image, gray):
    """A drawing inventory can break a final tie only with a direction witness."""
    parents = {r["source_image_id"]:valid(r.get("source_image_bbox")) for r in literals if r.get("source_image_id")}
    for name, region in parents.items():
        if not region:
            continue
        def owner(b):
            return [k for k,rect in parents.items() if rect and inside(center(b),rect)] == [name]
        pending = [g for g in disputed if owner(g[0]["box"])]
        if len(pending) != 1:
            continue
        group = pending[0]
        inventory = Counter(number(r["text"]) for r in literals
                            if r.get("source_image_id")==name and number(r["text"]))
        nearby = [m for m in accepted if number(m["text"]) and m["bbox"] and owner(valid(m["bbox"]))]
        known = Counter(number(m["text"]) for m in nearby)
        remaining = inventory-known
        if known-inventory or sum(remaining.values()) != 1:
            continue
        value = next(iter(remaining))
        choices = {r["key"] for r in group if r["lane"] in {"google","rapid"}}
        if len(choices) != 2 or choices & set(inventory) != {value}:
            continue
        turns = {r["direction_degrees"] for r in nearby if r["direction_degrees"] is not None
                 and r["direction_degrees"]%180 == 90 and r["method"]=="agreement"}
        b = next((r["box"] for r in group if r["key"] == value),None)
        if not b or len(turns) != 1 or b[3]-b[1] <= b[2]-b[0]:
            continue
        turn = next(iter(turns))
        if _read_crop(image,b,[turn]).get(turn) == value:
            mark = _confirmed(group,value,turn,"drawing_and_direction",gray)
            mark["source_image_id"] = name
            accepted.append(mark)


def compare_page(page, image_bytes, size, evidence, google, rapid):
    """Merge one page. Keep raw readings linked to the working boxes; never double-vote."""
    import numpy as np
    with Image.open(BytesIO(image_bytes)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    if image.size != tuple(size):
        raise ValueError("Page frame differs from OCR raster")
    gray = np.asarray(image.convert("L"))
    original = {}
    def sources(lane, items):
        result = []
        for index, row in enumerate(items):
            if row.get("page_number") != page or not str(row.get("text","")).strip():
                continue
            ref = row.get("reading_id") or f"p{page}:{lane[0]}{index}"
            original[ref] = row
            result.append(dict(row, lane=lane, reading_id=ref))
        return result

    blocks = evidence.get("text_blocks", ())
    native = sources("native", [a for a in blocks if a.get("source") == "native_pdf_text"])
    mistral = sources("mistral", list(evidence.get("literal_items", ())) +
                      [a for a in blocks if a.get("source") == "mistral_ocr"])
    g = sources("google",google)
    r = sources("rapid",rapid)
    # RapidOCR's general text is archived separately. Only numeric observations
    # are candidates in this lane. Captions retain their constituent word IDs.
    composites = [row for source in (native,g,r,mistral) for row in _groups(source)]
    for row in composites:
        original[row["reading_id"]] = row
    combined = g + [row for row in composites if row["lane"]=="google"]
    groups = _clusters(native + [a for a in g if not a.get("derived_line")]
                       + [a for a in r if numeric(a["text"])] + mistral + composites)
    accepted, disputed, rereads = [], [], []
    for group in groups:
        value = _choose(group)
        anchors = [a for a in group if a["lane"] == "native"]
        voters = [a for a in group if a["lane"] in {"native","google","rapid"}]
        if len(anchors) > 1:
            continue
        # Hidden/stale text must not overrule contradictory visual evidence.
        if anchors and value and anchors[0]["key"] != value:
            # Inverted glyphs can fool every optical reader together. Re-read the pixels
            # with the PDF baseline. A hidden span alone must never win.
            value = None
        if value and not anchors and value in {"06","09","60","90"}:
            # Agreement cannot resolve a half turn. Require independent parallel context.
            disputed.append(group)
            continue
        if value:
            supporters = [a for a in group if a["key"] == value]
            direction = next((_turn(a) for a in supporters if _turn(a) is not None),None)
            accepted.append(_confirmed(group,value,direction,"agreement",gray))
            continue
        numeric_rows = [a for a in voters if numeric(a["text"])]
        if not numeric_rows:
            continue
        strong = [a for a in numeric_rows if a["lane"]!="rapid" or (a.get("confidence") or 0)>=.7]
        if {a["lane"] for a in strong} == {"google","rapid"} and len({a["key"] for a in strong}) > 1:
            disputed.append(group)
            continue
        seed = next((a for a in strong if a["lane"] in {"native","google"}),None)
        if not seed:
            continue
        direction = _turn(seed)
        if direction is None or len({a["key"] for a in strong if a["lane"]=="native"}) > 1:
            continue
        if not direction and len({a["key"] for a in strong})<=1:
            continue
        directions = [direction]
        reads = _read_crop(image,seed["box"],directions)
        rereads.append({"id":seed["reading_id"], "values":reads})
        matching = [angle for angle,val in reads.items() if val == seed["key"]]
        if len(matching)==1:
            accepted.append(_confirmed(group,seed["key"],matching[0],"local_reread",gray))
    # Second pass uses only independently corroborated parallel neighbors in this drawing.
    regions = {r.get("source_image_id"):valid(r.get("source_image_bbox")) for r in mistral}
    for group in list(disputed):
        b = group[0]["box"]
        reg = [z for z in regions.values() if z and inside(center(b),z)]
        if len(reg)!=1:
            continue
        axis = 90 if b[3]-b[1]>b[2]-b[0] else 0
        turns = {m["direction_degrees"] for m in accepted if m["method"]=="agreement"
                 and m["direction_degrees"] is not None and m["direction_degrees"]%180==axis
                 and m["bbox"] and numeric(m["text"]) and inside(center(valid(m["bbox"])),reg[0])}
        if len(turns)!=1:
            continue
        turn = next(iter(turns))
        reads = _read_crop(image,b,[turn])
        rereads.append({"id":group[0]["reading_id"],"values":reads})
        key = reads.get(turn)
        if key and key in {row["key"] for row in group}:
            accepted.append(_confirmed(group,key,turn,"local_direction",gray))
            disputed.remove(group)
    _resolve_direction(accepted, disputed, mistral, image, gray)

    # Only an unambiguous value within the same drawing may supply a distant
    # corroborating Mistral reference. Never assign repeated labels by proximity.
    by_ref = {ref:m for m in accepted for ref in m["support"]}
    parent_groups = defaultdict(list)
    for m in mistral:
        if m.get("source_image_id") and number(m["text"]):
            parent_groups[(m["source_image_id"], number(m["text"]))].append(m)
    marks_by_value = defaultdict(list)
    for mark in accepted:
        if number(mark["text"]):
            marks_by_value[number(mark["text"])].append(mark)
    for (_,value), rows in parent_groups.items():
        region = valid(rows[0].get("source_image_bbox"))
        if not region or len(rows) != 1:
            continue
        ref = rows[0]["reading_id"]
        matches = [m for m in marks_by_value[value] if m["bbox"] and inside(center(valid(m["bbox"])),region)]
        if ref not in by_ref and len(matches) == 1 and len(matches[0]["support"]) >= 2:
            matches[0].setdefault("drawing_support",[]).append(ref)
            by_ref[ref] = matches[0]

    # Commit to the working index only after the whole comparison succeeded.
    raw_google = [dict(row) for row in g]
    rapid_labels = {a["reading_id"]:a for a in evidence.get("numeric_labels",()) if a.get("reading_id")}
    for index,mark in enumerate(accepted,1):
        mark["id"] = f"p{page}:mark{index}"
    for ref, mark in by_ref.items():
        row = original[ref]
        if ref in rapid_labels:
            row = rapid_labels[ref]
        elif row.get("source") not in {"native_pdf_text","mistral_ocr"}:
            continue
        row["source_bbox"] = row.get("bbox")
        row["bbox"] = mark["bbox"]
        row["occurrence_id"] = mark["id"]
        if row.get("coordinate_basis") == "unlocalized":
            row["coordinate_basis"] = "corroborated_page_pixels"
    # Link the unchanged evidence rows by ID even if a location is unknown.
    for ref, row in original.items():
        row["reading_id"] = ref
    alternatives = {ref for mark in accepted for ref in mark["alternatives"]}
    projected = []
    for word in combined:
        ref = word["reading_id"]
        if ref in alternatives:
            continue
        if ref in by_ref:
            mark = by_ref[ref]
            word = dict(word, bbox=mark["bbox"], occurrence_id=mark["id"])
            if any(original[k].get("source")=="native_pdf_text" for k in mark["support"]):
                continue
        projected.append({k:v for k,v in word.items() if k!="lane"})
    result = {"page_number":page,"size":list(size),"coordinate_basis":"page_pixels",
              "source_counts":{"native":len(native),"google":len(g),"rapid":len(r),"mistral":len(mistral)},
              "google":raw_google, "groups":composites,
              "marks":accepted, "rereads":rereads,
              "unresolved":[[r["reading_id"] for r in group] for group in groups
                            if (len({r["key"] for r in group})>1 or group in disputed)
                            and not any(r["reading_id"] in by_ref for r in group)]}
    return projected, result
