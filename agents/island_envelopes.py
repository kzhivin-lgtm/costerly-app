"""Grow outer island envelopes in canonical page pixels. Never move the drawing core."""

import re
from statistics import median

from agents.detection_page_fusion import center, inside, measurement, union
from agents.island_inventory import PRODUCT, area, intersection, locate
from agents.island_vector_edges import rail_box

GAP = 40  # pixels in the 200 dpi page frame, not the model image
_SCALE = re.compile(r"\s*(?:1\s*:\s*\d+|\d+\s*:\s*1)\s*")
_REPEAT = re.compile(r"(?:^|\s)(\S+)(?:\s+\1){3}(?:\s|$)")
_DRAWINGS = PRODUCT | {"section", "diagram", "floor_plan", "architectural_plan", "unknown"}


def thickness(q):
    return min(q[2] - q[0], q[3] - q[1])


def covered(q, cards):
    return any(intersection(q, v["bbox"]) == area(q) for v in cards)


def _distance(a, b, k):
    return max(0, a[k] - b[k + 2], b[k] - a[k + 2])


def _eligible(v, caption=False):
    return "reference" not in v.get("mods", ()) and (
        v["t"] in _DRAWINGS or caption and v["t"] in {"render", "photograph", "specification_table"}
    )


def _crosses(b, new, protected):
    return any(intersection(new, q) > intersection(b, q) for q in protected)


def _visible(ink, q):
    if ink is None:
        return True
    x, y, u, v = q
    return ink[y:v, x:u].any()


def labels_for_geometry(page):
    """Keep suspect readings in OCR. A huge box around a few digits is not a spatial anchor."""
    rows = [r for r in page["ev"] if r["box"] and r["text"].strip()]
    unit = median(thickness(r["box"]) for r in rows) if rows else 1
    usable, suspect = [], []
    for row in rows:
        q, text = row["box"], row["text"].strip()
        if _REPEAT.search(text) or (thickness(q) > 5 * unit and measurement(text) and len(text.split()) <= 2):
            suspect.append(row)
        else:
            usable.append(row)
    return usable, suspect, unit


def _touches(ink, b, q, k):
    """Measure white space between printed marks, not between padded OCR rectangles."""
    if _distance(b, q, k) > GAP:
        return False
    if ink is None or intersection(b, q):
        return True
    import numpy as np

    # Search the shared strip of the side, never a diagonal of the outer box.
    a = 1 - k
    lo, hi = max(b[a], q[a] - GAP), min(b[a + 2], q[a + 2] + GAP)
    strip = ink[lo:hi, :] if k == 0 else ink[:, lo:hi].T
    l, r = (b, q) if b[k + 2] <= q[k] else (q, b)
    origin = max(l[k], l[k + 2] - GAP - 1)
    marks = np.flatnonzero(strip[:, origin : min(r[k + 2], r[k] + GAP + 1)].any(axis=0)) + origin
    left, right = marks[marks < l[k + 2]], marks[marks >= r[k]]
    return bool(left.size and right.size and right[0] - left[-1] - 1 <= GAP)


def _band(q, anchor, h):
    """One compact caption and scale, in either reading orientation."""
    return any(
        abs(center(q)[a] - center(anchor)[a]) <= 3.5 * h and _distance(q, anchor, 1 - a) <= 9 * h
        for a in (0, 1)
    )


def _captions(cards, rows, suspect, ink, unit):
    """Look for a scale with a title, or two stacked lines. A bare number is insufficient."""
    words = [
        r
        for r in rows
        if any(ch.isalpha() for ch in r["text"])
        and not measurement(r["text"])
        and thickness(r["box"]) <= 3 * unit
    ]
    scales = [r for r in rows if _SCALE.fullmatch(r["text"])]
    outside = [w for w in words if not covered(w["box"], cards)]
    seeds = [
        s
        for s in scales
        if not covered(s["box"], cards) or any(_band(w["box"], s["box"], unit) for w in outside)
    ]
    used = set()
    for seed in [*seeds, *outside]:
        if seed["id"] in used:
            continue
        b = seed["box"]
        scale = bool(_SCALE.fullmatch(seed["text"]))
        h = max(unit, thickness(b))
        group = [r for r in words if _band(r["box"], b, h)]
        if scale:
            if not group:
                continue
            group += [s for s in scales if _band(s["box"], b, h)]
        else:
            # Two aligned lines sharing an edge. Avoid joining
            # an independent instruction or table merely because it is near.
            group = [
                w
                for w in group
                if any(
                    _distance(w["box"], b, a) == 0
                    and _distance(w["box"], b, 1 - a) <= h
                    and abs(w["box"][a + 2] - b[a + 2]) <= h
                    for a in (0, 1)
                )
            ]
            if not any(not intersection(w["box"], b) for w in group):
                continue
        if not any(not covered(w["box"], cards) for w in group):
            continue
        band = list(union([w["box"] for w in group]))
        if not _visible(ink, band):
            continue
        # Overlaid readings describe the same print. Include their full extent
        # only after independent marks have established the caption.
        labels = [r for r in (*rows, *suspect) if intersection(band, r["box"]) >= 0.45 * area(r["box"])]
        band = list(union([band, *(r["box"] for r in labels)]))
        used.update(r["id"] for r in labels)
        yield band, labels, scale


def clear_gutter(ink, b, left, right, k):
    """Bounds of the widest blank strip between two marks across the whole view."""
    import numpy as np

    left, right = sorted((left, right), key=lambda q: q[k])
    start, stop = left[k + 2], right[k]
    if stop - start <= GAP:
        return None
    x, y, u, v = b
    layer = ink[y:v, :] if k == 0 else ink[:, x:u].T
    marks = np.flatnonzero(layer[:, start:stop].any(axis=0)) + start
    edges = np.r_[start - 1, marks, stop]
    cut = int(np.argmax(np.diff(edges)))
    if edges[cut + 1] - edges[cut] - 1 <= GAP:
        return None
    strip = list(b)
    strip[k], strip[k + 2] = int(edges[cut] + 1), int(edges[cut + 1])
    return strip


def _separate(cards, rows, ink):
    """Trim a duplicated neighbour across a blank gutter only if all readings survive."""
    if ink is None:
        return []
    fixes = []
    for i, c in enumerate(cards):
        if not _eligible(c):
            continue
        b, core = c["bbox"], c["core_bbox"]
        for j, other in enumerate(cards):
            t = other["core_bbox"]
            if i == j or not _eligible(other) or intersection(t, core) or intersection(t, b) != area(t):
                continue
            for k in (0, 1):
                gutter = clear_gutter(ink, b, core, t, k)
                if not gutter:
                    continue
                new = list(b)
                edge = k + 2 if core[k] < t[k] else k
                new[edge] = gutter[(edge + 2) % 4]
                removed = list(b)
                removed[(edge + 2) % 4] = new[edge]
                x, y, u, v = removed
                tile = ink[y:v, x:u].copy()
                partner = other["bbox"]
                if any(
                    intersection(b, r["box"]) > intersection(new, r["box"])
                    and intersection(partner, r["box"]) != area(r["box"])
                    for r in rows
                ):
                    continue
                l, a, r, d = partner
                tile[max(0, a - y) : max(0, d - y), max(0, l - x) : max(0, r - x)] = 0
                if tile.any():
                    continue
                fixes.append(dict(index=i, reason="duplicate_margin", before=b, after=new))
                c["bbox"] = b = new
                break
    return fixes


def finish_split(views, old, gutter, axis, rows):
    """Partition one known envelope only across the confirmed full-width paper gap."""
    if len(views) != 2:
        return
    middle = center(gutter)[axis]
    for view in views:
        core, b = view["core_bbox"], view["bbox"]
        low = core[axis + 2] <= middle
        edge = axis + 2 if low else axis
        part = old.copy()
        part[edge] = gutter[(edge + 2) % 4]
        # Never let a repeated copy of the combined envelope own both sides.
        rect = list(union([b, part]))
        rect[edge] = max(part[edge], core[edge]) if low else min(part[edge], core[edge])
        own = [
            r["box"]
            for r in rows
            if r["box"]
            and intersection(r["box"], old) == area(r["box"])
            and (center(r["box"])[axis] <= middle) == low
        ]
        new = list(union([rect, *own]))
        if new[edge] > middle if low else new[edge] < middle:
            raise ValueError("a reading spans both sides of the split")
        view["bbox"] = new


def _caption_choices(cards, band, unit, gaps, scale, scales):
    scores = []
    for i, c in enumerate(cards):
        if not _eligible(c, True):
            continue
        b, core = c["bbox"], c["core_bbox"]
        new = union([b, band])
        protected = list(gaps)
        for j, t in enumerate(cards):
            other = t["core_bbox"]
            if i == j:
                continue
            # A shared view may already overlap a partial view. Only continue
            # an established scale row across that overlap, never into fresh art.
            shared = (
                scale
                and intersection(b, other)
                and not intersection(band, other)
                and any(
                    inside(center(q), other)
                    and inside(center(q), new)
                    and any(
                        band[a] <= center(q)[a] <= band[a + 2]
                        and abs(center(q)[1 - a] - center(band)[1 - a]) > unit * 4
                        for a in (0, 1)
                    )
                    for q in scales
                )
            )
            if not shared:
                protected.append(other)
        if _crosses(b, new, protected):
            continue
        # Prefer a shared extremity or centre, especially in a grid. Distance
        # alone can otherwise attach a caption to the drawing in the next row.
        for k in (0, 1):
            a = 1 - k
            if not (b[a] - unit <= center(band)[a] <= b[a + 2] + unit):
                continue
            if core[k] + unit < center(band)[k] < core[k + 2] - unit and not _distance(b, band, k):
                continue
            gap = _distance(band, b, k)
            if gap > (9 if scale else 5) * unit:
                continue
            alignment = min(
                abs(band[a] - core[a]), abs(band[a + 2] - core[a + 2]), abs(center(band)[a] - center(core)[a])
            )

            # Scale on the second line points away from the view. Compare
            # the relative position across the row, independent of page rotation.
            def position(rect, mark, a=a):
                return (center(mark)[a] - rect[a]) / (rect[a + 2] - rect[a])

            local = [q for q in scales if inside(center(q), band)]
            follows = any(
                (center(q)[k] - center(band)[k]) * (center(band)[k] - center(core)[k]) > 0
                and abs(center(q)[k] - center(band)[k]) >= unit / 2
                for q in local
            )
            peer = follows and any(
                j != i
                and _eligible(v, True)
                and any(
                    band[k] <= center(q)[k] <= band[k + 2]
                    and not inside(center(q), band)
                    and _distance(q, v["bbox"], k) <= 9 * unit
                    and (center(q)[k] - center(v["core_bbox"])[k]) * (center(band)[k] - center(core)[k]) > 0
                    and 0 <= position(v["bbox"], q) <= 1
                    and abs(position(v["bbox"], q) - position(b, band)) <= 0.2
                    for q in scales
                )
                for j, v in enumerate(cards)
            )
            scores.append((gap + min(alignment, 6 * unit) - (8 * unit if peer else 0), i))
    return sorted((min(s for s, j in scores if i == j), i) for i in {j for _, j in scores})


def _nested_dimension(part, whole):
    """A clipped OCR row may repeat a numeric subsequence of a longer label."""
    q, outer = part["box"], whole["box"]
    if q == outer or intersection(q, outer) < .95 * area(q):
        return False
    def tokens(row):
        return re.findall(r"\d+|[^\d\s,;]", row["text"].casefold())
    child, parent = tokens(part), tokens(whole)
    n = len(child)
    return (0 < n < len(parent) and any(t.isdigit() for t in child)
            and any(parent[i:i+n] == child for i in range(len(parent)-n+1)))


def finish_dimensions(cards, page, windows, gaps, *, ink=None, labels=None, reserved=()):
    """Grow eligible sides repeatedly. A new paper gap is measured for every step."""
    if not windows:
        return []
    if labels is None:
        labels = labels_for_geometry(page)[0]
    original = [c["bbox"] for c in cards]
    free = [r for r in labels if not covered(r["box"], cards)]
    numbers = [
        r
        for r in free
        if measurement(r["text"])
        and not _SCALE.fullmatch(r["text"])
        and not any(inside(center(r["box"]), band) for band in reserved)
        and _visible(ink, r["box"])
    ]
    # A duplicate OCR box on blank paper beside its printed number cannot
    # veto an entire edge. Keep it in evidence, never use it to grow a box.
    blockers = [
        r for r in free
        if _visible(ink, r["box"]) or not any(
            r["text"] == n["text"]
            and sum(_distance(r["box"], n["box"], k) for k in (0, 1)) <= thickness(n["box"])
            for n in numbers
        )
    ]
    repairs = []
    for i, window in windows.items():
        if not _eligible(cards[i]):
            continue
        core = cards[i]["core_bbox"]
        protected = [c["core_bbox"] for j, c in enumerate(cards) if i != j] + list(gaps)
        b = original[i]
        pending = [r for r in numbers if not window or inside(center(r["box"]), window)]
        while pending:
            adjacent = []
            for row in pending:
                q = row["box"]
                if not any(
                    core[1 - k] <= center(q)[1 - k] <= core[3 - k] and _touches(ink, b, q, k) for k in (0, 1)
                ):
                    continue
                if any(
                    j != i and _distance(q, t, 0) + _distance(q, t, 1) <= GAP for j, t in enumerate(original)
                ):
                    continue
                adjacent.append(row)
            if not adjacent:
                break
            # Test each requested change independently. A blocked side
            # must not veto a valid chain on another side.
            prior = b
            nearby = {tuple(row["box"]) for row in adjacent}
            for row in sorted(adjacent, key=lambda r: sum(_distance(prior, r["box"], k) for k in (0, 1))):
                q = row["box"]
                new = list(union([b, q]))
                if new == b or _crosses(b, new, protected):
                    continue
                if any(
                    not inside(center(r["box"]), b)
                    and inside(center(r["box"]), new)
                    and tuple(r["box"]) not in nearby
                    and not any(inside(center(r["box"]), band) for band in reserved)
                    and not any(_nested_dimension(r, chain) and
                                intersection(new, chain["box"]) == area(chain["box"])
                                for chain in adjacent)
                    for r in blockers
                ):
                    continue
                b = new
            if prior == b:
                rail = rail_box(b, adjacent, blockers, page.get("vectors", ()))
                if rail and not _crosses(b, rail, protected):
                    b = rail
                break
            pending = [r for r in pending if intersection(b, r["box"]) < area(r["box"])]
        if b != original[i]:
            cards[i]["bbox"] = b
            repairs.append(dict(index=i, reason="dimension_edge", before=original[i], after=b))
    if repairs:
        locate(cards, page)
    return repairs


def grow_envelopes(cards, page, gaps, ink, *, indices=None):
    """Finish dimensions and captions once per sheet, independently of review triggers."""
    rows, suspect, unit = labels_for_geometry(page)
    ids = range(len(cards)) if indices is None else indices
    fixes = _separate(cards, rows, ink) if indices is None else []
    scales = [r["box"] for r in rows if _SCALE.fullmatch(r["text"])]
    captions = list(_captions(cards, rows, suspect, ink, unit))
    fixes += finish_dimensions(
        cards, page, dict.fromkeys(ids), gaps, ink=ink, labels=rows, reserved=[b for b, _, _ in captions]
    )
    pending = []
    for band, group, scale in captions:
        choices = _caption_choices(cards, band, unit, gaps, scale, scales)
        if not choices or covered(band, cards):
            continue
        score, i = choices[0]
        if i not in ids:
            continue
        b = cards[i]["bbox"]
        if len(choices) > 1 and choices[1][0] - score <= unit:
            pending.append((band, [j for _, j in choices], group))
            continue
        new = list(union([b, band]))
        cards[i]["bbox"] = new
        fixes.append(dict(index=i, reason="scale_caption", before=b, after=new))
    if fixes:
        locate(cards, page)
    return fixes, pending, suspect
