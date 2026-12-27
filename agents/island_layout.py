"""Compare Discovery to marks on the source page, independently of provider boxes."""

from collections import defaultdict
from statistics import median

from agents.detection_coordinates import PixelMap, near_contains
from agents.detection_page_fusion import center, inside, measurement, union
from agents.island_inventory import PRODUCT, area, intersection, role


def _paths(segments, *, closed_only=False):
    """Group vector strokes that share endpoints in the original page frame."""
    neighbors = defaultdict(set)
    for x, y, u, v in segments:
        if (x, y) != (u, v):
            neighbors[x, y].add((u, v))
            neighbors[u, v].add((x, y))
    while neighbors:
        stack = [next(iter(neighbors))]
        points = set()
        open_end = False
        while stack:
            point = stack.pop()
            if point not in points:
                points.add(point)
                adjacent = neighbors.pop(point)
                open_end |= len(adjacent) == 1
                stack.extend(adjacent)
        if len(points) >= 4 and not (closed_only and open_end):
            xs, ys = zip(*points)
            yield min(xs), min(ys), max(xs), max(ys)


def _two_axes(box, numbers, glyph=0):
    """A label can be offset from its dimension line by its own printed extent."""
    x, y, u, v = box
    horizontal = vertical = False
    for l, t, r, b in numbers:
        reach = max(r - l, b - t) + glyph
        if x <= (l + r) / 2 <= u and (0 <= t-v <= reach or 0 <= y-b <= reach):
            horizontal = True
        if y <= (t + b) / 2 <= v and (0 <= l-u <= reach or 0 <= x-r <= reach):
            vertical = True
        if horizontal and vertical:
            return True
    return False


def _isolated(mask, rect, pad):
    """Require a clear perimeter before treating an unlabelled outline as independent."""
    x, y, w, h = rect
    if min(x, y, mask.shape[1]-x-w, mask.shape[0]-y-h) < pad:
        return False
    tile = mask[y-pad:y+h+pad, x-pad:x+w+pad]
    return not (tile[:pad].any() or tile[-pad:].any() or
                tile[:, :pad].any() or tile[:, -pad:].any())


def page_outlines(page, image):
    """Find independent evidence for a second look, never create an island here."""
    import cv2
    import numpy as np

    gray = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError("invalid page image")
    h, w = gray.shape
    width, height = page["size"]
    to_page = PixelMap((w, h), page["size"])
    labels = [tuple(r["box"]) for r in page["ev"] if r["box"]]
    numbers = {tuple(r["box"]) for r in page["ev"] if r["box"] and measurement(r["text"])}
    short = min(width, height)
    # The short side of a printed label estimates the text height in either orientation.
    glyph = median(min(u-x, v-y) for x, y, u, v in labels) if labels else short / 100
    glyph = max(short / 250, min(glyph, short / 35))
    found = {}

    def usable(b):
        x, y, u, v = b
        return (0 <= x < u <= width and 0 <= y < v <= height
                and min(u-x, v-y) >= 2 * glyph
                and u-x < width * .85 and v-y < height * .85)

    def add(b, why):
        # A text panel is reviewed as context. A row of dimensions inside
        # an existing envelope is not on its own evidence of another view.
        if any(near_contains(q, b) for q in labels):
            return
        enclosed = [q for q in labels if inside(center(q), b)]
        if why != "dense_image" and any(
            q not in numbers and max((q[2]-q[0]) / (b[2]-b[0]), (q[3]-q[1]) / (b[3]-b[1])) >= .75
            for q in enclosed
        ):
            return
        if len(enclosed) > 1 and all(q in numbers for q in enclosed):
            why = "dimension_band"
        found.setdefault(tuple(b), why)

    for b in _paths(page.get("vectors", ())):
        if usable(b) and _two_axes(b, numbers):
            add(b, "measured_path")

    # Work at the supplied raster size, including on scans with no PDF geometry.
    paper = int(np.percentile(gray[::8, ::8], 90))
    mask = cv2.threshold(gray, max(0, paper - 18), 255, cv2.THRESH_BINARY_INV)[1]
    pad = max(1, round(glyph * min(w / width, h / height) / 2))
    # Opening suppresses fine linework and leaves dense depictions such as photos.
    k = max(3, min(w, h) // 100) | 1
    dense = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    for pixels, mode in ((mask, cv2.RETR_LIST), (dense, cv2.RETR_EXTERNAL)):
        for contour in cv2.findContours(pixels, mode, cv2.CHAIN_APPROX_SIMPLE)[0]:
            rect = cv2.boundingRect(contour)
            x, y, dx, dy = rect
            if min(dx, dy) < 3 or cv2.contourArea(contour) < dx * dy * .35:
                continue
            b = to_page.box((x, y, x+dx, y+dy))
            if not usable(b):
                continue
            if pixels is dense:
                if min(dx, dy) >= 3*k and gray[y:y+dy, x:x+dx].std() > 12:
                    add(b, "dense_image")
            elif _two_axes(b, numbers):
                add(b, "measured_outline")
            elif min(dx, dy) >= 5*k and _isolated(mask, rect, pad):
                add(b, "separate_outline")

    # Inner contours, e.g. the edges of a thick stroke, should not vote twice.
    result = []
    for box in sorted(found, key=lambda b: (-area(b), b)):
        if any(inside(center(box), r["box"]) for r in result):
            continue
        result.append(dict(box=box, basis=found[box]))
    return result


def _strip_panel(box, core, ink, cards, labels):
    """An existing title must belong to a ruled strip, not the page frame."""
    import numpy as np

    x, y, u, b = box
    height, width = ink.shape
    if not inside(center(core), box):
        return False
    if b-y >= .8*height and u-x < width/3 and min(x, width-u) <= u-x:
        strip = ink[y:b, x:u]
    elif u-x >= .8*width and b-y < height/3 and min(y, height-b) <= b-y:
        strip = ink[y:b, x:u].T
    else:
        return False
    if any(v["t"] in PRODUCT or v["t"] in {"section", "render", "photograph"}
           for v in cards if inside(center(v["core_bbox"]), box)):
        return False
    if not any(inside(center(q), box) and not inside(center(q), core) for q in labels):
        return False
    # Two borders and at least one separate divider across the narrow axis.
    rules = np.flatnonzero(np.count_nonzero(strip, axis=1) >= .75 * strip.shape[1])
    return np.count_nonzero(np.diff(rules) > 1) >= 2


def _dimensioned(box, numbers, glyph):
    if _two_axes(box, numbers, glyph):
        return True
    # Narrow plans can have a chain of measurements along one axis.
    along = 0 if box[2]-box[0] >= box[3]-box[1] else 1
    across = 1-along
    return sum(inside(center(q), box) for q in numbers) >= 2 and any(
        box[along] <= center(q)[along] <= box[along+2]
        and (0 <= box[across]-q[across+2] <= 3*glyph or 0 <= q[across]-box[across+2] <= 3*glyph)
        for q in numbers
    )


def _tight_core(core, bounds, numbers, glyph):
    # Require one dominant outline. Retain detached parts and sparse paths
    # such as door swings even when they lie outside a closed rectangle.
    local = [(b, fill) for b, fill in bounds if inside(center(b), core)
             and intersection(b, core) < area(core)]
    box = next((b for b, fill in local if fill >= .30), None)
    if not box or intersection(box, core) != area(box) or not inside(center(core), box):
        return core
    if not _dimensioned(box, numbers, glyph):
        return core
    for b, fill in local:
        if intersection(b, box) == area(b) or min(b[2]-b[0], b[3]-b[1]) <= 3*glyph:
            continue
        if fill >= .30 or not any(inside(center(q), b) for q in numbers):
            return core
    x, y, u, b = box
    margin = max(2, round(glyph/6))
    return [max(core[0], x-margin), max(core[1], y-margin),
            min(core[2], u+margin), min(core[3], b+margin)]


def _separate_panels(core, bounds, numbers, glyph, ink):
    """Two independently dimensioned panels separated by paper warrant a merged check."""
    from itertools import combinations

    panels = [b for b, fill in bounds if fill >= .30 and area(b) >= area(core) / 5
              and intersection(b, core) == area(b) and any(inside(center(q), b) for q in numbers)]
    for a, b in combinations(panels, 2):
        for k in (0, 1):
            left, right = sorted((a, b), key=lambda box: box[k])
            gap = right[k] - left[k+2]
            start, end = max(a[1-k], b[1-k]), min(a[3-k], b[3-k])
            if gap < glyph or end-start < .70 * (core[3-k]-core[1-k]):
                continue
            strip = (ink if k == 0 else ink.T)[start:end, left[k+2]:right[k]]
            if (~strip.any(axis=0)).sum() >= glyph:
                return True
    return False


def trace_edges(cards, page, gray, merged=None, note_frames=None):
    """Tighten a measured core or follow the full ruled panel. Never shrink the envelope."""
    import cv2

    labels = [q["box"] for q in page["ev"] if q["box"]]
    if not labels or (not cards and note_frames is None):
        return []
    numbers = [q["box"] for q in page["ev"] if q["box"] and measurement(q["text"])]
    glyph = max(3, median(min(u-x, v-y) for x, y, u, v in labels))
    # The OCR foreground mask can lose pale extension lines.
    ink = cv2.threshold(gray, 237, 255, cv2.THRESH_BINARY_INV)[1]
    bounds = {}
    for path in cv2.findContours(ink, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(path)
        if min(w, h) >= 2 * glyph:
            b = (x, y, x+w, y+h)
            bounds[b] = max(bounds.get(b, 0), cv2.contourArea(path) / (w*h))
    ordered = sorted(bounds.items(), key=lambda pair: (-area(pair[0]), pair[0]))
    fixes = []
    for index, v in enumerate(cards):
        core = v["core_bbox"]
        if v["t"] == "title_block":
            panel = next((box for box, fill in ordered if fill > .9
                          and _strip_panel(box, core, ink, cards, labels)), None)
            if not panel:
                continue
            new = list(union([panel, core]))
        elif v["t"] in PRODUCT or v["t"] == "section":
            local = [q for q in numbers if inside(center(q), core)]
            if len(local) < 2:
                continue
            if merged is not None and _separate_panels(core, ordered, local, glyph, ink):
                merged.add(index)
                continue
            new = _tight_core(core, ordered, local, glyph)
        else:
            continue
        if list(core) != new:
            fixes.append(dict(index=index, reason="printed_border", before=core, after=new))
            v["core_bbox"] = new
            v["bbox"] = list(union((v["bbox"], new)))
    if note_frames is not None:
        # Reuse the contours already traced for geometry, including on scanned pages.
        free = [r["box"] for r in page["ev"] if r["box"]
                and any(ch.isalpha() for ch in r["text"]) and not measurement(r["text"])
                and not any(inside(center(r["box"]), c["bbox"]) for c in cards)]
        if free:
            for box, fill in ordered:
                if (fill >= .9 and not any(intersection(box, c["bbox"]) for c in cards)
                        and not any(inside(center(box), prev) for prev in note_frames)
                        and any(intersection(box, q) == area(q) for q in free)):
                    note_frames.append(box)
    return fixes


def _fits(box, core):
    return inside(center(box), core) and inside(center(core), box)


def layout_gaps(sheet, outlines):
    """A broad box spanning separated views must not pass as several distinct cores."""
    missing = []
    for row in outlines:
        b = tuple(row["box"])
        if row["basis"] == "dimension_band" and any(
            inside(center(b), c["bbox"]) for c in sheet["islands"]
        ):
            continue
        enclosing = [c["core_bbox"] for c in sheet["islands"]
                     if inside(center(b), c["core_bbox"])]
        if not enclosing:
            missing.append(b)
        elif row["basis"] in {"separate_outline", "dense_image"} and all(
            not inside(center(core), b) and any(
                other["basis"] == row["basis"] and not intersection(other["box"], b)
                and inside(center(other["box"]), core) for other in outlines
            ) for core in enclosing
        ):
            missing.append(b)
    return missing


def _restore_clipped(trial, proposal, outlines, page, audit):
    """Use the rest of an existing retry only for unique, better supported drawing cores."""
    from copy import deepcopy
    from agents.island_checks import _text_only
    from agents.island_envelopes import covered

    cards = trial["islands"]
    labels = [r["box"] for r in page["ev"] if r.get("box")]
    missing = [q for q in labels if not covered(q, cards)]
    if not missing:
        return set()
    anchors = [r["box"] for r in outlines if r["basis"] != "dimension_band"]
    anchors.extend(r["box"] for r in page.get("cr", {}).values()
                   if not (_text_only(r) or r.get("margin_asset") or r.get("embedded_in")))

    def agrees(a, b):
        return intersection(a, b) >= .95 * max(area(a), area(b))

    claims = defaultdict(list)
    drawings = PRODUCT | {"section"}
    for j, v in enumerate(proposal["islands"]):
        core, box = v["core_bbox"], v["bbox"]
        if v["t"] not in drawings or not area(core) or intersection(core, box) != area(core):
            continue
        owners = [i for i, u in enumerate(cards) if inside(center(u["core_bbox"]), core)]
        if len(owners) != 1:
            continue
        i = owners[0]
        old = cards[i]
        prev = old["core_bbox"]
        if old["t"] not in drawings or area(core) <= area(prev):
            continue
        if any(agrees(prev, a) for a in anchors):
            continue
        # A large graphic can contain several views. Protect independent marks,
        # neighbouring drawings and every previously covered part of a label.
        if any(k != i and inside(center(core), u["core_bbox"]) for k, u in enumerate(cards)):
            continue
        if any(inside(center(a), prev) and not inside(center(a), core) for a in anchors):
            continue
        gain = sum(intersection(q, core) == area(q) for q in missing)
        if not gain:
            continue
        # Some source regions include the peripheral dimensions. Keep those
        # labels in BBox without stretching the retry's actual drawing core.
        edges = [q for q in labels if intersection(q, old["bbox"]) > intersection(q, box)]
        if edges or not any(agrees(core, a) for a in anchors):
            envelope = list(union([box, *edges]))
            # A large empty margin alone cannot corroborate a small core.
            supported = union([core, *(q for q in labels if intersection(q, envelope) == area(q))])
            if not any(
                agrees(envelope, a) and agrees(supported, a) and _fits(a, core)
                and intersection(core, a) >= .95 * area(core)
                and all(near_contains(a, q) and intersection(q, old["bbox"]) == area(q)
                        for q in edges)
                for a in anchors
            ):
                continue
            if any(k != i and intersection(envelope, u["core_bbox"]) > intersection(box, u["core_bbox"])
                   for k, u in enumerate(cards)):
                continue
            if any(q not in edges and intersection(q, envelope) > intersection(q, box) for q in labels):
                continue
            v = dict(v, bbox=envelope)
        claims[i].append((j, v, gain))

    restored = set()
    for i, choices in claims.items():
        if len(choices) != 1:
            continue
        j, v, gain = choices[0]
        before = set(layout_gaps(trial, outlines))
        previous = cards[i]
        cards[i] = deepcopy(v)
        if not set(layout_gaps(trial, outlines)) <= before:
            cards[i] = previous
            continue
        audit.append(dict(indices=[j], replaced=i, accepted=True,
                          reason="restored_clipped_view", recovered_readings=gain))
        restored.add(j)
    return restored


def enclose_core(view):
    """Repair rounding in a retry or correction. The raw response remains immutable."""
    b, c = view["bbox"], view["core_bbox"]
    if intersection(b, c) < area(c) and near_contains(b, c):
        return dict(view, bbox=list(union([b, c])))
    return view


def improved_sheet(original, proposal, outlines, page, *, decisions=None):
    """Recover independently supported views. A retry never owns the whole page."""
    from copy import deepcopy
    from agents.island_inventory import graphic_refs

    audit = decisions if decisions is not None else []
    gaps = set(layout_gaps(original, outlines))
    bands = {tuple(row["box"]) for row in outlines if row["basis"] == "dimension_band"}
    if not gaps or original["p"] != proposal["p"]:
        return None
    trial = deepcopy(original)
    proposal = dict(proposal, islands=[enclose_core(v) for v in proposal["islands"]])
    restored = _restore_clipped(trial, proposal, outlines, page, audit)
    if restored:
        gaps = set(layout_gaps(trial, outlines))
    first = trial["islands"]
    # A merged drawing can only be replaced by a complete set of its parts.
    owners = {b: [i for i, c in enumerate(first) if inside(center(b), c["core_bbox"])] for b in gaps}
    groups = defaultdict(list)
    for gap in sorted(gaps):
        hits = owners[gap]
        key = ("split", hits[0]) if len(hits) == 1 else ("gap", gap)
        groups[key].append(gap)

    matches = defaultdict(list)
    for index, card in enumerate(proposal["islands"]):
        if index in restored:
            continue
        core, box = card["core_bbox"], card["bbox"]
        if intersection(core, box) != area(core) or role(card) == "Document Context":
            audit.append(dict(index=index, reason="invalid_core_or_context"))
            continue
        hits = [b for b in gaps if inside(center(b), core)]
        # A dimension strip can belong to the same view as its printed outline.
        if len(hits) > 1 and any(b not in bands for b in hits):
            hits = [b for b in hits if b not in bands]
        if len(hits) != 1:
            audit.append(dict(index=index, reason="unrelated" if not hits else "spans_separate_gaps"))
            continue
        b = hits[0]
        if not near_contains(box, b):
            audit.append(dict(index=index, reason="incomplete_outline"))
            continue
        # Raster boundingRect includes the last ink pixel. A matching
        # inclusive right/bottom edge does not justify moving the envelope.
        interior = (b[0], b[1], b[2]-1, b[3]-1)
        if intersection(box, interior) != area(interior):
            grown = list(union([b, box]))
            if any(intersection(grown, u["core_bbox"]) > intersection(box, u["core_bbox"])
                   and not inside(center(u["core_bbox"]), core) for u in first):
                audit.append(dict(index=index, reason="would_cross_neighbor"))
                continue
            card = dict(card, bbox=grown)
        # A centre inside a broad background or tiny artefact is insufficient.
        if not _fits(b, core) and not any(
            _fits(row["box"], core) and inside(center(b), row["box"])
            for row in page.get("cr", {}).values()
        ):
            audit.append(dict(index=index, reason="unsupported_position"))
            continue
        matches[b].append((index, card))

    labels = [r["box"] for r in page["ev"] if r.get("box")]
    current = gaps
    for (kind, owner), group in groups.items():
        if not current.intersection(group):
            audit.append(dict(outlines=group, reason="covered_by_recovered_view"))
            continue
        row = dict(outlines=group, accepted=False)
        audit.append(row)
        if any(len(matches[b]) != 1 or len(owners[b]) > 1 for b in group):
            row["reason"] = "unmatched_or_ambiguous"
            continue
        additions = [deepcopy(matches[b][0][1]) for b in group]
        row["indices"] = [matches[b][0][0] for b in group]
        removed = []
        if kind == "split":
            if len(group) < 2 or role(first[owner]) == "Document Context":
                row["reason"] = "unconfirmed_split"
                continue
            removed = [first[owner]]
        else:
            # Only extend a displaced view if the old drawing fits inside
            # the proposed core. A nearby unrelated drawing stays untouched.
            core = additions[0]["core_bbox"]
            overlap = [v for v in trial["islands"] if inside(center(v["core_bbox"]), core)]
            if overlap:
                if len(overlap) != 1 or role(overlap[0]) == "Document Context" or not (
                    near_contains(core, overlap[0]["core_bbox"])
                ):
                    row["reason"] = "would_absorb_existing_view"
                    continue
                removed = overlap
                additions[0]["bbox"] = list(union([overlap[0]["bbox"], additions[0]["bbox"]]))
        retained = [v for v in trial["islands"] if all(v is not u for u in removed)]
        if any(_fits(v["core_bbox"], c["core_bbox"]) for v in retained for c in additions):
            row["reason"] = "duplicate_core"
            continue
        candidate = dict(trial, islands=retained + additions)
        if any(any(intersection(v["bbox"], q) == area(q) for v in removed)
               and not any(intersection(v["bbox"], q) == area(q) for v in candidate["islands"])
               for q in labels):
            row["reason"] = "would_lose_reading"
            continue
        remaining = set(layout_gaps(candidate, outlines))
        if not remaining < current or remaining.intersection(group):
            row["reason"] = "no_local_gain"
            continue
        row.update(accepted=True, reason="split" if kind == "split" else "extended" if removed else "added")
        current = remaining
        trial = candidate
    if current == gaps and not restored:
        return None
    if "cr" in page:
        claimed = {ref for v in trial["islands"] for ref in graphic_refs(v, page)}
        trial["excluded"] = [r for r in trial["excluded"] if r["region_id"] not in claimed]
    return trial
