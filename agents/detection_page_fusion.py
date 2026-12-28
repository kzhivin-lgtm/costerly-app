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

from agents.detection_coordinates import PixelMap
from use_cases.cycle_facts.units import DEPTH_UNITS, normalize_measurement_text

KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_GROUPED = re.compile(r"(?:\d+|\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+)")
# A number makes a candidate. The resolver, not a spelling filter, assigns its role.
def numeric(text):
    return any(c.isnumeric() for c in text)


def _metric_unit(token):
    """Only the unit suffix can be case/quote folded. An inch mark must survive."""
    token = unicodedata.normalize('NFKC', token).casefold()
    if re.fullmatch(r'[mм]{2}', token):
        return "mm"
    if re.fullmatch(r'[מס]\s*["״׳“”]?\s*מ', token):
        token = normalize_measurement_text(token)
    if token in DEPTH_UNITS:
        return {1:"mm", 10:"cm", 1000:"m"}[DEPTH_UNITS[token]]
    if re.fullmatch(r"millimet(?:er|re)s?|миллиметр(?:а|ов|ы)?|מילימטר(?:ים)?", token):
        return "mm"
    return None


def _mixed_fraction(text):
    # Keep the space before a proper fraction. 3 1/2 and 31/2 differ.
    match = re.fullmatch(r'(\d+)[ \u00a0\u2009\u202f]+(\d{1,5})/(\d{1,5})[ \t]*(["″]?)', text)
    if match and 0 < int(match[2]) < int(match[3]):
        return f"{match[1]} {match[2]}/{match[3]}" + ("″" if match[4] else "")
    return None


def _measure_key(text):
    # Accept literal groups of three within one line. Decimal and sign are significant.
    clean = re.sub(r"[\u200e\u200f\u061c]", "", text).strip()
    match = re.fullmatch(
        r"([~∼≈±+−\-≤≥ØΦø⌀Rr]?)[ \t\u00a0\u2009\u202f]*"
        r"(\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+|\d+)([.,٫]\d+)?"
        r"[ \u00a0\u2009\u202f]*([^\d\n]*)", clean)
    if not match:
        return _mixed_fraction(clean)
    sign, integer, fraction, suffix = match.groups()
    unit = _metric_unit(suffix) if suffix else ""
    if unit is None:
        return None
    qualifier = "≈" if sign in {"~","∼"} else sign
    if fraction and len(fraction)!=4:
        fraction="."+fraction[1:]
    return qualifier + number(integer) + (fraction or "") + unit


def measurement(text):
    """Eligibility, independent of the eventual meaning of a measurement."""
    if not isinstance(text,str) or not numeric(text):
        return False
    if _measure_key(text):
        return True
    clean = unicodedata.normalize("NFKC",text).casefold().strip()
    clean = re.sub(r'\b(?:dia|diam|diameter|radius|диаметр|радиус)\.?\s*(?=\d)', '', clean)
    clean = re.sub(r'(?<=\d)\s*(?:mm|cm|м[м]?|см|m|מ["״]?מ|ס["״]?מ|מטר|in|ft)\b','',clean)
    return bool(re.fullmatch(r'[≈~∼±+−\-≤≥<>øφ⌀r]?\s*\d(?:[\d\s,.\u066b\u066c\u2044/“”"\x27′″’°%xх×*±+−…–—\-]*[\d%″°\x27"′])?',clean))


def reading_key(text):
    if not numeric(text) or re.fullmatch(r"[^\W\d_]+\s*[-‐‑]\s*\d+", text.strip()):
        from agents.detection_observations import text_key
        return text_key(text)
    # Never let fallback whitespace removal turn adjacent values into a number.
    return _measure_key(text) or re.sub(r"(?<!\d)\s+|\s+(?!\d)", "", " ".join(text.split()))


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
                        row.update(rectangle(PixelMap(src, size).box(b)))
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
            or _mixed_fraction(f"{x} {y}")
            or re.fullmatch(r"\d+/\d+", x) and y == '"'
            or numeric(x) and _metric_unit(y)
            or numeric(x) and re.fullmatch(r"(?i)(?:in|ft|pcs|[′″%]|[×хx±.,/–-]\d*)",y)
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


def link_words(rows):
    """Bind a line to its own source words, including older saved receipts."""
    words = [r for r in rows if not r.get("derived_line") and not r.get("members")]
    indexed = {(r.get("tile"), r["word_number"]): r for r in words if r.get("word_number")}
    starts = defaultdict(list)
    for i, row in enumerate(words):
        starts[(row.get("tile"), row["text"])].append(i)
    for line in rows:
        if not line.get("derived_line") or not (box := valid(line.get("bbox"))):
            continue
        tile, tokens = line.get("tile"), line["text"].split()
        if len(tokens) < 2:
            continue
        if line.get("word_numbers"):
            runs = [[indexed.get((tile, n)) for n in line["word_numbers"]]]
        else:
            runs = (words[i:i+len(tokens)] for i in starts[(tile, tokens[0])])
        for run in runs:
            if any(not r or r.get("tile") != tile or not valid(r.get("bbox")) for r in run):
                continue
            if " ".join(" ".join(r["text"] for r in run).split()) != " ".join(tokens):
                continue
            if union([valid(r["bbox"]) for r in run]) == box:
                line["word_refs"] = [r["reading_id"] for r in run]
                break


def _whole_codes(google, other, rapid):
    """Use a complete printed code only with an independent reading at the same location."""
    from agents.detection_observations import text_key

    def code(row):
        key = text_key(row["text"])
        return key if re.fullmatch(r"[^\W\d_]+-\d+", key) else None

    def colocated(a, b):
        if not same(a, b):
            return False
        overlap = (min(a[2], b[2])-max(a[0], b[0])) * (min(a[3], b[3])-max(a[1], b[1]))
        return overlap > .9 * min((x[2]-x[0])*(x[3]-x[1]) for x in (a, b))

    alternatives = [(code(r), valid(r.get("bbox"))) for r in other if code(r)]
    for line in google:
        if not line.get("word_refs") or not (key := code(line)):
            continue
        box = valid(line.get("bbox"))
        if {v for v, b in alternatives if colocated(box, b)} != {key}:
            continue
        if any(inside(center(b), box) for r in rapid if (b := valid(r.get("bbox")))):
            continue
        yield dict(line, members=line["word_refs"])


def _locate_labels(labels, peers, gray):
    """Repair only unique, ink-backed occurrences inside the original drawing."""
    from agents.detection_working_box import working_box
    indexed = defaultdict(list)
    for peer in peers:
        if valid(peer.get("bbox")):
            indexed[reading_key(peer["text"])].append(peer)
    counts = Counter((r.get("source_image_id"), reading_key(r["text"])) for r in labels)
    for row in labels:
        if valid(row.get("bbox")) or "source_bbox_px" not in row:
            continue
        parent = valid(row.get("source_image_bbox"))
        key = reading_key(row["text"])
        if not parent or counts[(row.get("source_image_id"), key)] != 1:
            continue
        matches = [r for r in indexed[key] if inside(center(valid(r["bbox"])), parent)]
        if not matches:
            continue
        boxes = [valid(r["bbox"]) for r in matches]
        if not all(same(boxes[0], b) for b in boxes):
            continue
        box = union(boxes)
        x, y, u, v = map(round, box)
        if not (gray[max(0,y):v, max(0,x):u] < 235).any():
            continue
        fitted = working_box(gray, box, len(number(row["text"]) or ""), _turn(matches[0]))
        if fitted["box"]:
            row.update(bbox=rectangle(fitted["box"]), coordinate_basis="corroborated_page_pixels",
                       position_refs=[r["reading_id"] for r in matches])
            yield row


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
    from agents.detection_observations import comparable
    buckets = defaultdict(list)
    clusters = []
    for row in rows:
        box = valid(row.get("bbox"))
        if not box:
            continue
        x,y = center(box)
        cell = int(x//64), int(y//64)
        matches = [g for i in range(cell[0]-1, cell[0]+2) for j in range(cell[1]-1,cell[1]+2)
                   for g in buckets.get((i,j), ()) if same(g[0]["box"], box) and comparable(g[0],row)]
        # Ambiguous spatial matches cannot consume a second occurrence.
        if len(matches) == 1:
            group = matches[0]
        else:
            group = []
            buckets[cell].append(group)
            clusters.append(group)
        group.append(dict(row, box=box, key=reading_key(row["text"])))
    return clusters


def _fraction_space(gray, seed, turn, reading):
    """A tight crop can drop the space after the whole number in a native mixed fraction.

    Require the same digits, slash and unit. Verify one inter-word gap at the
    exact digit boundary in reading order. An ambiguous crop stays unresolved.
    """
    if seed["lane"] != "native" or not _mixed_fraction(seed["text"]):
        return False
    if reading != seed["key"].replace(" ", "") or turn % 90:
        return False
    import numpy as np
    x,y,u,v = seed["box"]
    crop = gray[max(0,floor(y)):ceil(v),max(0,floor(x)):ceil(u)]
    if not crop.size:
        return False
    ink = (np.rot90(crop,int(turn//90)) < 128).any(axis=0)
    edges = np.flatnonzero(np.diff(np.r_[False,ink,False]))
    widths = edges[1::2] - edges[::2]
    gaps = edges[2::2] - edges[1:-1:2]
    pos = seed["key"].index(" ") - 1
    if len(gaps) < pos+2:
        return False
    return gaps[pos] >= max(widths[pos],widths[pos+1],2*np.delete(gaps,pos).max())


def _qualifiers(groups):
    """Pair a displaced single signed annotation only with one local reading.

    A crop of the digits cannot refute a sign outside that crop. The sign itself
    must be clear in two lanes. Never borrow it from a second nearby occurrence.
    """
    candidates = defaultdict(list)
    for group in groups:
        for r in group:
            if (r["lane"] == "rapid" and (r.get("confidence") or 0) >= .7
                    and r["key"].startswith("≈") and _measure_key(r["text"])
                    and any(g["lane"] == "google" and g["key"] == r["key"][1:] for g in group)):
                candidates[r["key"]].append((r["box"], group))
    pairs = defaultdict(list)
    for single in groups:
        if len(single) != 1 or single[0]["lane"] != "mistral":
            continue
        m = single[0]
        region = valid(m.get("source_image_bbox"))
        if not region:
            continue
        matches = [g for b,g in candidates.get(m["key"], ())
                   if inside(center(b), region) and inside(center(m["box"]), b)]
        if len(matches) == 1 and not any(x["lane"] == "mistral" for x in matches[0]):
            pairs[id(matches[0])].append((matches[0],single))
    for witnesses in pairs.values():
        if len(witnesses) == 1:
            group,single = witnesses[0]
            group.append(single.pop())
    return [g for g in groups if g]


def _note_support(composites, blocks):
    """Corroborate a split measurement with one literal match in a containing note.

    A paragraph supplies no new box. Reject repeated values and bare digit sequences.
    """
    labels = defaultdict(list)
    for row in composites:
        key = _measure_key(row["text"])
        if key and key.endswith("m") and re.search(r"\d \d{3}\b",row["text"]):
            labels[key].append(row)
    support = defaultdict(list)
    if not labels:
        return support
    for block in blocks:
        b = valid(block.get("bbox"))
        if not b:
            continue
        tokens = Counter(_measure_key(m[0]) for m in re.finditer(
            r'(?<![\w.,])(?:[≈∼~±−+-][ \u00a0\u2009\u202f]*)?\d+(?:[ \u00a0\u2009\u202f]\d{3})*[ \u00a0\u2009\u202f]*[^\W\d_]+(?!\w)',
            block["text"]))
        for key in labels.keys() & tokens.keys():
            if tokens[key] != 1:
                continue
            nearby = [row for row in labels[key] if row["lane"] != block["lane"]
                      and inside(center(valid(row["bbox"])), b)]
            if len(nearby) == 1:
                support[nearby[0]["reading_id"]].append(block["reading_id"])
    return support


def _covered_lines(google, marks):
    """Suppress a duplicate Google line or the pieces of a rejected reading.

    Never turn a separator into a digit, vote with a derived line, or match by
    the value alone. Require an exact run of tokens and the same page rectangle.
    """
    agreed = {ref for m in marks if m["method"] == "agreement" for ref in m["support"]}
    rejected = {ref:m for m in marks if m["method"] == "agreement" and _measure_key(m["text"])
                for ref in m["alternatives"]}
    if not rejected:
        return set()
    words = [w for w in google if not w.get("derived_line")]
    starts = defaultdict(list)
    for i,row in enumerate(words):
        starts[row["text"]].append(i)
    covered = set()
    for line in google:
        if not line.get("derived_line") or any(c.isalpha() for c in line["text"]):
            continue
        tokens = line["text"].split()
        box = valid(line.get("bbox"))
        if len(tokens) < 2 or not box:
            continue
        for i in starts.get(tokens[0], ()):
            run = words[i:i+len(tokens)]
            if [w["text"] for w in run] != tokens:
                continue
            ids = [w["reading_id"] for w in run]
            targets = [rejected[k] for k in ids if k in rejected]
            if len(targets) != 1 or agreed.intersection(ids):
                continue
            mark = targets[0]
            if not same(box, valid(mark.get("bbox"))) or re.findall(r"\d",line["text"]) != re.findall(r"\d",mark["text"]):
                continue
            if any(w.get("tile") != line.get("tile") or not valid(w.get("bbox")) for w in run):
                continue
            if len({w.get("paragraph") for w in run}) != 1 or union([valid(w["bbox"]) for w in run]) != box:
                continue
            extras = [k for k in ids + [line["reading_id"]] if k not in mark["alternatives"]]
            # A derived copy of the winning value is redundant, not a vote
            # against that value. Retire its ID without blocking the occurrence.
            mark["alternatives"].extend(k for k in extras if k != line["reading_id"]
                                        or reading_key(line["text"]) != reading_key(mark["text"]))
            covered.update(extras)
            break
    return covered


def _choose(group):
    support = defaultdict(set)
    for r in group:
        if r["lane"] != "rapid" or (r.get("confidence") or 0) >= .7:
            support[r["key"]].add(r["lane"])
    # Two generated joins of adjacent dimensions are not an independent full reading.
    grouped = {r["key"] for r in group if r.get("members") and re.search(r"\d \d{3}\b",r["text"])}
    whole = {r["key"] for r in group if not r.get("members")
             and (r["lane"] != "rapid" or (r.get("confidence") or 0) >= .7)}
    approved = [value for value, lanes in support.items() if len(lanes) >= 2
                and (value not in grouped or value in whole)]
    return approved[0] if len(approved) == 1 else None


def _confirmed(group, chosen, turn, method, gray, geometry=None):
    supporters = [r for r in group if r["key"] == chosen]
    # A generated Mistral image annotation is a weak positional observation.
    guides = [r for r in supporters if r["lane"] != "mistral"] or supporters
    b = union([r["box"] for r in guides])
    from agents.detection_working_box import working_box
    digits = number(supporters[0]["text"])
    fitted = working_box(gray,b,len(digits) if digits else 0,turn)
    b,pad = fitted["box"],fitted["pad"]
    if geometry is not None and digits:
        b = geometry.trim(supporters, turn, b)
    return {"text": supporters[0]["text"], "bbox": rectangle(b) if b else None, "method": method,
            "box_method":fitted.get("method","unlocated"),"page_limited":fitted.get("page_limited",False),
            "direction_degrees": turn, "padding_px": pad,
            "support": [r["reading_id"] for r in supporters],
            "alternatives": [r["reading_id"] for r in group if r["key"] != chosen]}


def _resolve_direction(accepted, disputed, literals, read, gray):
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
        if read(b, [turn]).get(turn) == value:
            mark = _confirmed(group,value,turn,"drawing_and_direction",gray)
            mark["source_image_id"] = name
            accepted.append(mark)


def compare_page(page, image_bytes, size, evidence, google, rapid, *, geometry=None):
    """Merge one page. Keep raw readings linked to the working boxes; never double-vote."""
    import numpy as np
    with Image.open(BytesIO(image_bytes)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    if image.size != tuple(size):
        # Replays can carry a smaller copy of the same page. Readings are
        # already projected, so align only the pixel grid used for local checks.
        image = image.resize(tuple(size), Image.Resampling.LANCZOS)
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
    r = sources("rapid", [row for row in rapid if measurement(row.get("text"))])
    # RapidOCR's general text is archived separately. Only numeric observations
    # are candidates in this lane. Captions retain their constituent word IDs.
    link_words(g)
    located = list(_locate_labels(mistral, native + g + r, gray))
    codes = list(_whole_codes(g, native + mistral, r))
    splits, tags = {}, {}
    if geometry is not None:
        tags = {c["reading_id"]: c for c in geometry.codes(
            g, native + mistral, r, {c["reading_id"] for c in codes})}
        codes.extend(tags.values())
    code_parts = {ref for c in codes for ref in c["members"]}
    composites = [row for source in (native,g,r,mistral) for row in _groups(source)
                  if not code_parts.intersection(row["members"])]
    if geometry is not None:
        geometry.bind(native)
        vetted = []
        for row in composites:
            if geometry.split(row):
                geometry.audit["vetoed"].append(row["reading_id"])
            else:
                vetted.append(row)
        native, g, r, mistral = (geometry.expand(rows, original, splits) for rows in (native,g,r,mistral))
        composites = vetted
        for row in composites:
            row["members"] = [k for ref in row["members"] for k in splits.get(ref,(ref,))]
        for line in g:
            if line.get("word_refs"):
                line["word_refs"] = [k for ref in line["word_refs"] for k in splits.get(ref,(ref,))]
    tokens = [row for row in g if row["reading_id"] not in code_parts]
    for row in composites:
        original[row["reading_id"]] = row
    combined = g + [row for row in composites if row["lane"]=="google"]
    groups = _clusters(native + codes + [a for a in tokens if not a.get("derived_line")]
                       + r + mistral + [a for a in composites if a["lane"]!="rapid" or measurement(a["text"])])
    groups = _qualifiers(groups)
    if geometry is not None:
        groups = geometry.preserve_partitions(groups)
    cache = {}
    def read(box, turns):
        key = tuple(box), tuple(turns)
        if key not in cache:
            cache[key] = _read_crop(image, box, turns)
        elif geometry is not None:
            geometry.audit["local_reused"] += 1
        return cache[key]
    notes = _note_support(composites, native + [m for m in mistral if not m.get("source_image_id")])
    # A crop containing only the tail will confirm that tail, even when it is
    # not a separate measurement. It cannot settle the grouping question.
    fragments = {part for row in composites if re.search(r"\d \d{3}\b", row["text"])
                 and _measure_key(row["text"]) for part in row["members"]}
    accepted, disputed, rereads = [], [], []
    for group in groups:
        value = _choose(group)
        if not value and geometry is not None and len(group) == 1:
            row = group[0]
            method = geometry.corroborate(row)
            if method:
                accepted.append(_confirmed(group, row["key"], _turn(row), method, gray, geometry))
                continue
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
            accepted.append(_confirmed(group,value,direction,"agreement",gray,geometry))
            continue
        corroborated = [a for a in group if notes.get(a["reading_id"])]
        if len(corroborated) == 1 and not anchors and len({a["lane"] for a in group}) == 1:
            row = corroborated[0]
            mark = _confirmed(group, row["key"], _turn(row), "note_agreement", gray, geometry)
            mark["drawing_support"] = notes[row["reading_id"]]
            accepted.append(mark)
            continue
        numeric_rows = [a for a in voters if numeric(a["text"])]
        if not numeric_rows:
            continue
        strong = [a for a in numeric_rows if a["lane"]!="rapid" or (a.get("confidence") or 0)>=.7]
        if (len({a["key"] for a in group}) > 1 and len({a["lane"] for a in group}) > 1
                and not any(a.get("members") or a["reading_id"] in fragments for a in group)
                and all(measurement(a["text"]) and a["key"] not in {"06","09","60","90"} for a in group)):
            # A local numeric read can corroborate a different provider only.
            # Never repeat a Rapid vote or guess the orientation of a vertical mark.
            directed = [a for a in strong if a["lane"] != "rapid" and _turn(a) is not None]
            turns = {_turn(a) for a in directed}
            if len(turns) == 1:
                seed = directed[0]
                turn = _turn(seed)
                x,y,u,v = seed["box"]
                vertical = (turn % 180 == 90)
                if vertical == (v-y > u-x):
                    reads = read(seed["box"], [turn])
                    rereads.append({"id":seed["reading_id"], "values":reads})
                    key = reads.get(turn)
                    if (key and any(a["lane"] != "rapid" and a["key"] == key for a in group)
                            and all(a["key"] == key for a in anchors)
                            and all(a["key"] == key for a in strong if a["lane"] == "rapid")):
                        accepted.append(_confirmed(group,key,turn,"local_reread",gray,geometry))
                        continue
                    disputed.append(group)
                    continue
        if {a["lane"] for a in strong} == {"google","rapid"} and len({a["key"] for a in strong}) > 1:
            disputed.append(group)
            continue
        seed = next((a for a in strong if a["lane"] in {"native","google"}),None)
        if not seed or seed["reading_id"] in fragments:
            continue
        direction = _turn(seed)
        if direction is None or len({a["key"] for a in strong if a["lane"]=="native"}) > 1:
            continue
        if not direction and len({a["key"] for a in strong})<=1:
            continue
        directions = [direction]
        reads = read(seed["box"], directions)
        rereads.append({"id":seed["reading_id"], "values":reads})
        matching = [angle for angle,val in reads.items() if val == seed["key"]]
        if len(matching)==1:
            accepted.append(_confirmed(group,seed["key"],matching[0],"local_reread",gray,geometry))
        elif _fraction_space(gray,seed,direction,reads.get(direction)):
            accepted.append(_confirmed(group,seed["key"],direction,"local_spacing",gray,geometry))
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
        reads = read(b, [turn])
        rereads.append({"id":group[0]["reading_id"],"values":reads})
        key = reads.get(turn)
        if key and key in {row["key"] for row in group}:
            accepted.append(_confirmed(group,key,turn,"local_direction",gray,geometry))
            disputed.remove(group)
    _resolve_direction(accepted, disputed, mistral, read, gray)

    # Retire only constituent IDs of an independently confirmed measurement.
    # Keep the original OCR and group membership for inspection.
    confirmed = {ref for m in accepted if m["method"] in ("agreement","note_agreement")
                 for ref in m["support"]}
    parts = {part for row in composites if row["reading_id"] in confirmed
             and _measure_key(row["text"]) for part in row["members"]}
    parts.update(row["reading_id"] for row in composites if set(row["members"]) <= parts
                 and row["reading_id"] not in confirmed)
    parts.update(code_parts)
    parts.update(_covered_lines(g,accepted))
    accepted = [m for m in accepted if not set(m["support"]) <= parts]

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
    for row in native:
        if row.get("span_bbox"):
            original[row["reading_id"]].update(span_bbox=row["span_bbox"],bbox=row["bbox"])
    for repaired in located:
        row = original[repaired["reading_id"]]
        row.update(bbox=repaired["bbox"], position_refs=repaired["position_refs"],
                   coordinate_basis=repaired["coordinate_basis"])
    for ref, row in original.items():
        row["reading_id"] = ref
    if splits:
        for collection in ("text_blocks", "literal_items", "numeric_labels"):
            entries = evidence.get(collection)
            if entries:
                entries[:] = [piece for row in entries for piece in (
                    [original[k] for k in splits[row["reading_id"]]]
                    if row.get("reading_id") in splits else [row])]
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
    alternatives = {ref for mark in accepted for ref in mark["alternatives"]}
    unsettled = [group for group in groups if (len({r["key"] for r in group})>1 or group in disputed)
                 and not any(r["reading_id"] in by_ref for r in group)
                 and not all(r["reading_id"] in parts for r in group)
                 # An inferred join cannot conflict with its own fragments.
                 and not any(row.get("members") and all(r is row or r["reading_id"] in row["members"]
                                                        for r in group) for row in group)]
    disputed_refs = {r["reading_id"] for group in unsettled for r in group}
    hidden_lines = {
        w["reading_id"] for w in g if w.get("word_refs") and w["reading_id"] not in confirmed
        and (set(w["word_refs"]) & (alternatives | parts | disputed_refs)
             or all(numeric(original[k]["text"]) for k in w["word_refs"]))
    }
    projected = []
    full = {(original[ref]["text"],valid(original[ref]["bbox"])) for ref in confirmed if original[ref].get("members")}
    for word in combined:
        ref = word["reading_id"]
        if ref in tags and ref in confirmed:
            word = tags[ref]
        if word.get("derived_line") and (word["text"],valid(word.get("bbox"))) in full:
            continue
        if ref in alternatives or ref in parts or ref in hidden_lines:
            continue
        if (word.get("members") and ref not in confirmed
                and (re.search(r"\d \d{3}\b", word["text"]) or _mixed_fraction(word["text"]))):
            # Without a second reading this is still a grouping hypothesis.
            continue
        if ref in by_ref:
            mark = by_ref[ref]
            word = dict(word, bbox=mark["bbox"], occurrence_id=mark["id"])
            if any(original[k].get("source")=="native_pdf_text" for k in mark["support"]):
                continue
        projected.append({k:v for k,v in word.items() if k!="lane"})
    result = {"page_number":page,"size":list(size),"coordinate_basis":"page_pixels",
              "source_counts":{"native":len(native),"google":len(g),"rapid":len(r),"mistral":len(mistral)},
              "google":raw_google, "groups":composites, "suppressed_lines":sorted(hidden_lines),
              "marks":accepted, "rereads":rereads,
              "direction_conflicts":[[r["reading_id"] for r in g] for g in unsettled
                                     if g in disputed and len({r["key"] for r in g})==1],
              "unresolved":[[r["reading_id"] for r in g] for g in unsettled]}
    result["local_model_calls"] = len(cache)
    if geometry is not None:
        result["vector_ocr"] = geometry.audit
    return projected, result
