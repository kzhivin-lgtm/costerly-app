"""Compare Discovery to marks on the source page, independently of provider boxes."""

from collections import defaultdict
from statistics import median

from agents.detection_coordinates import PixelMap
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
        if any(intersection(b, q) == area(b) for q in labels):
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


def _protect_labels(old, new, readings):
    # A tighter core must not truncate an attached caption or dimension.
    initial = b = new["bbox"]
    for q in readings:
        if intersection(q, old["bbox"]) == area(q) and intersection(q, initial):
            b = union((b, q))
    new["bbox"] = list(b)


def improved_sheet(original, proposal, outlines, page):
    """Accept only a strict physical coverage gain. Never edit either raw answer."""
    from copy import deepcopy

    old = set(layout_gaps(original, outlines))
    remaining = set(layout_gaps(proposal, outlines))
    if not remaining < old:
        return None
    # A centred speck is not a recovery. The new envelope must include
    # the outline, allowing for the exclusive last pixel of a raster box.
    for b in old - remaining:
        interior = (b[0], b[1], b[2]-1, b[3]-1)
        if not any(_fits(b, v["core_bbox"]) and intersection(interior, v["bbox"]) == area(interior)
                   for v in proposal["islands"]):
            return None
    trial = deepcopy(proposal)
    after = trial["islands"]
    if any(intersection(v["core_bbox"], v["bbox"]) != area(v["core_bbox"]) for v in after):
        return None

    # Distinct existing depictions and document context need distinct successors.
    # One merged core can be replaced by its independently supported components.
    free = set(range(len(after)))
    labels = [r["box"] for r in page["ev"] if r["box"]]
    for view in sorted(original["islands"], key=lambda v: area(v["core_bbox"])):
        core = view["core_bbox"]
        candidates = [i for i in free if _fits(core, after[i]["core_bbox"])
                      and (role(view) != "Document Context" or view["t"] == after[i]["t"])
                      and not (role(view) == "Product View" and role(after[i]) == "Document Context")]
        if candidates:
            i = min(candidates, key=lambda i: abs(area(after[i]["core_bbox"])-area(core)))
            free.remove(i)
            _protect_labels(view, after[i], labels)
            continue
        split = [q for q in old if inside(center(q), core)]
        if role(view) == "Document Context" or len(split) < 2:
            return None
        if any(not any(_fits(q, c["core_bbox"]) for c in after) for q in split):
            return None

    # Preserve a complete local label if the corresponding core became
    # tighter. A former merged view cannot donate labels across a split.
    for q in labels:
        if any(intersection(v["bbox"], q) == area(q) for v in after):
            continue
        previous = [v for v in original["islands"] if intersection(v["bbox"], q) == area(q)]
        if not previous:
            continue
        successors = [v for v in after if any(_fits(v["core_bbox"], u["core_bbox"]) for u in previous)]
        if len(successors) != 1:
            return None
        successors[0]["bbox"] = list(union((successors[0]["bbox"], q)))
    return trial
