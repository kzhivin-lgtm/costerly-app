"""Use page-local PDF strokes to check a clipped view or an external dimension rail."""

from collections import defaultdict
from itertools import pairwise

from agents.detection_dimensions import _scale, orient
from agents.detection_page_fusion import center, inside, measurement, union
from agents.island_inventory import PRODUCT, area, intersection, locate

_ELEVATIONS = {"front_elevation", "rear_elevation", "side_elevation", "top_view", "bottom_view", "section"}


def native_linework(sheet, page, outlines):
    """Skip only the second line detector when every view has substantial native edges."""
    from agents.island_layout import layout_gaps

    cards = sheet["islands"]
    if not page["vectors"] or layout_gaps(sheet, outlines):
        return False
    if any(v["t"] in {"unknown", "photograph", "render", "material_sample"} for v in cards):
        return False
    drawings = [v for v in cards if v["t"] in PRODUCT | {"section", "diagram", "architectural_plan", "floor_plan"}]
    if not drawings:
        return False
    # A scan can be unassigned, even on a sheet with a native frame.
    images = []
    for reg in page["cr"].values():
        if not reg.get("sources"):
            return False
        if any(kind == "pdf" for kind, _ in reg["sources"]):
            if not reg.get("margin_asset"):
                return False
            images.append(reg["box"])
    for view in drawings:
        box = view["core_bbox"]
        if any(intersection(box, image) for image in images):
            return False
        x, y, u, v = box
        top, bottom, left, right = v, y, u, x
        for l, t, r, b in page["vectors"]:
            if not inside(((l+r)/2, (t+b)/2), box):
                continue
            if abs(l-r) >= .2*(u-x) and abs(t-b) <= 2:
                top, bottom = min(top, (t+b)/2), max(bottom, (t+b)/2)
            if abs(t-b) >= .2*(v-y) and abs(l-r) <= 2:
                left, right = min(left, (l+r)/2), max(right, (l+r)/2)
            if bottom-top >= .2*(v-y) and right-left >= .2*(u-x):
                break
        else:
            return False
    return True


def _extent(core, region, vectors, vertical):
    """A clipped fragment can retain its width even when most of its height is absent."""
    x, y, u, b = orient(core, vertical)
    l, t, r, d = orient(region, vertical)
    if u-x < .7*(r-l) or 2*(b-y) >= d-t:
        return None
    slack = max(1, .03*(u-x))
    rails, links = set(), set()
    for line in vectors:
        a, c, e, g = orient(line, vertical)
        if c == g and t <= c <= d:
            left, right = sorted((a, e))
            if abs(left-x) <= slack and abs(right-u) <= slack:
                rails.add((left, c, right))
        elif a == e and x <= a <= u and min(c, g) <= b and max(c, g) >= y:
            links.add((a, min(c, g), max(c, g)))
    near = {z for _, z, _ in rails if y <= z <= b}
    far = {z for _, z, _ in rails if z < y or z > b}
    if len(near) < 2 or len(far) < 2:
        return None
    lo, hi = min(far | near), max(far | near)
    if hi-lo <= 2*(b-y) or hi-lo < .65*(d-t):
        return None
    # Repeated borders alone could belong to separate aligned views.
    joins = {a for a, c, g in links if min(g, hi)-max(c, lo) >= .5*(hi-lo)}
    bounds = (min(a for a, _, _ in rails), lo, max(j for _, _, j in rails), hi)
    return list(orient(bounds, vertical)), len(joins) >= 2


def complete_views(cards, page, gaps, issue):
    """Repair one isolated measured view, or request one review for its entire extent."""
    repairs = []
    for i, view in enumerate(cards):
        if view["t"] not in _ELEVATIONS or view.get("mods"):
            continue
        core, box = view["core_bbox"], view["bbox"]
        options = []
        for ref in view["cr"]:
            region = page["cr"][ref]
            if region.get("embedded_in") or region.get("margin_asset") or not any(
                kind in ("mistral_graphic_region", "pdf") for kind, _ in (region.get("sources") or ())
            ):
                continue
            q = region["box"]
            if not inside(center(core), q) or area(q) < 2*area(core):
                continue
            for vertical in (False, True):
                extent = _extent(core, q, page["vectors"], vertical)
                if not extent:
                    continue
                new, joined = extent
                labels = {tuple(r["box"]) for r in page["ev"] if r["box"] and not r.get("suspect")
                          and inside(center(r["box"]), new) and not inside(center(r["box"]), box)
                          and measurement(r["text"])}
                if len(labels) < 2:
                    continue
                outer = list(union([box, new, q]))
                if any(intersection(outer, other["core_bbox"]) > intersection(box, other["core_bbox"])
                       for j, other in enumerate(cards) if j != i) or any(intersection(outer, g) for g in gaps):
                    continue
                options.append((new, outer, ref, joined))
        if len(options) == 1 and options[0][3]:
            new, outer, ref, _ = options[0]
            view.update(core_bbox=new, bbox=outer)
            repairs.append(dict(index=i, reason="spanning_strokes", before=core, after=new, ref=ref))
        elif options:
            issue("clipped", union([o[1] for o in options]), [i], [o[2] for o in options])
    if repairs:
        locate(cards, page)
    return repairs


def _overprinted(box, marks):
    """A second reading must nearly contain or lie within a numeral at the same position."""
    return any(intersection(box, q) >= .8*min(area(q), area(box))
               and all(box[t+2]-box[t] <= 2*(q[t+2]-q[t]) for t in (0, 1)) for q in marks)


def _rail_edges(box, rows, vectors, vertical):
    l, t, r, d = orient(box, vertical)
    spans = defaultdict(list)
    for segment in vectors:
        a, level, e, g = orient(segment, vertical)
        x, u = sorted((a, e))
        if level != g or t <= level <= d or x < l or u > r or x == u:
            continue
        for q, value in rows:
            h, y, j, w = orient(q, vertical)
            if (abs(x+u-h-j) <= w-y and (w <= t and level < t or y >= d and level > d)
                    and min(abs(level-y), abs(level-w)) <= w-y):
                spans[level].append((x, u, value, q))
    for level, items in spans.items():
        scale = _scale([((u-x)/v, v) for x, u, v, _ in items])
        if not scale:
            continue
        parts = sorted((x, u, v, q) for x, u, v, q in items
                       if abs(u-x-v*scale) <= .5*scale+.25+.003*(u-x))
        if len({v for _, _, v, _ in parts}) < 3:
            continue
        height = max(min(q[2]-q[0], q[3]-q[1]) for _, _, _, q in parts)
        if any(not 0 <= j[0]-i[1] <= height for i, j in pairwise(parts)):
            continue
        start, end = parts[0][0], parts[-1][1]
        edge = orient((start, level, end, level), vertical)
        chain = [q for q, _ in rows if start-height <= center(orient(q, vertical))[0] <= end+height
                 and abs(center(orient(q, vertical))[1]-level) <= 2*height]
        yield edge, chain


def rail_box(box, adjacent, blockers, vectors):
    """Rescue a stalled edge only with a unique scaled rail and co-located fragments."""
    rows = [(r["box"], int(r["text"])) for r in adjacent if r["text"].isascii()
            and r["text"].isdecimal() and len(r["text"]) <= 6 and int(r["text"])]
    if len({v for _, v in rows}) < 3:
        return None
    free = [r["box"] for r in blockers if not inside(center(r["box"]), box)]
    found = []
    for vertical in (False, True):
        for edge, chain in _rail_edges(box, rows, vectors, vertical):
            new = union([box, edge, *chain])
            affected = [q for q in free if inside(center(q), new)]
            if not all(_overprinted(q, chain) for q in affected):
                continue
            outer = list(union([new, *affected]))
            if not any(intersection(outer, q) > intersection(new, q) for q in free if q not in affected):
                found.append(outer)
    return found[0] if len(found) == 1 else None
