"""Measure supported cases on linked elevations without turning shelf levels into overall heights."""
from collections import defaultdict
from io import BytesIO
from statistics import median

import numpy as np
from PIL import Image

from use_cases.labor9.assumptions import Book
from .witnesses import near


def _legs(sheet, left, right, full_height):
    """Two independent uprights must stop together at the bearing surface."""
    tolerance = max(3, .04 * (right-left))
    def side(x):
        return [(y, b) for u, y, b in sheet["ticks"]
                if abs(u-x) <= tolerance and .65*full_height <= b-y < full_height]
    pairs = [(y, b) for y, b in side(left) for t, d in side(right)
             if abs(y-t) <= 2 and abs(b-d) <= 2]
    if not pairs or max(y for y, _ in pairs)-min(y for y, _ in pairs) > 2:
        return None
    # Inner rails can end at a shelf. Follow the longest matched side pair
    # from the same top, then require a closed supporting strip below it.
    return min(y for y, _ in pairs), max(b for _, b in pairs)


def _foot(ink, left, right, bearing, floor):
    """A continuous thin band closed at both ends, including across any gap."""
    height, width = ink.shape
    a, b = round(left), round(right)
    start, end = round(bearing), round(floor)
    if not (0 <= a < b <= width and 0 <= start < end <= height+2 and end-start >= 5):
        return
    def stroke(line):
        rows = ink[max(0, line-2):line+3, a:b]
        return len(rows) and rows.mean(axis=1).max() >= .93
    if not stroke(start) or not stroke(end):
        return
    # Exclude coincident printed dimension baselines by requiring two
    # vertical returns enclosing a mostly unmarked interior.
    inner = ink[start+2:end-1]
    if not len(inner):
        return
    columns = np.flatnonzero(inner.mean(axis=0) >= .85)
    pad = max(4, .12*(b-a))
    def edge(pos):
        group = columns[np.abs(columns-pos) <= pad]
        if not len(group):
            return
        # Wider strokes occupy adjacent pixels.
        runs = np.split(group, np.flatnonzero(np.diff(group)>1)+1)
        return min((float(r.mean()) for r in runs), key=lambda x: abs(x-pos))
    x, z = edge(left), edge(right)
    if x is None or z is None or z-x < .85*(right-left):
        return
    if inner[:,round(x)+1:round(z)].mean() > .1:
        return
    return x, z


def _runs(p, sheets, measured):
    """Identify each physical run once by roots shared with a single plan."""
    cases = {}
    for block in measured["blocks"].values():
        if block["family"] != "display_cabinet" or len(block["roots"]) != 1:
            continue
        eid, = block["roots"]
        root = p["elements"][eid]
        role = root["role"]
        if root["scope"] != "make" or not role or role in cases:
            return []
        cases[role] = eid
    if len(cases) < 2:
        return []
    plans, elevations = defaultdict(dict), defaultdict(dict)
    for row in p["spatial"].get("projection_intervals", []):
        view = row["view"]
        if view not in sheets or not sheets[view]["scale"] or row.get("unit") != "package_pixels":
            continue
        projection = p["views"][view]["projection"]
        for interval in row["intervals"]:
            role = interval["zone"]
            if role not in cases:
                continue
            if projection == "Top view":
                width = p["dimensions"].get(role+".width", {})
                if (role in plans[view] or not width.get("mm") or
                        not near(interval["end"]-interval["start"], width["mm"]*sheets[view]["scale"])):
                    return []
                plans[view][role] = row["axis"]
            elif projection in ("Front elevation", "Side view") and row["axis"] == "x":
                if role in elevations[view]:
                    return []
                elevations[view][role] = interval
    matching = [axes for axes in plans.values() if set(axes)==set(cases)]
    if len(matching)!=1 or set(matching[0].values())!={"x","y"} or len(elevations)!=2:
        return []
    seen = set()
    runs = []
    for v, slots in elevations.items():
        if seen.intersection(slots) or len({matching[0][role] for role in slots}) != 1:
            return []
        seen.update(slots)
        for role, slot in slots.items():
            width = p["dimensions"].get(role+".width", {})
            if (width.get("status") != "confirmed" or width.get("element") != cases[role]
                    or not near(slot["end"]-slot["start"], width["mm"]*sheets[v]["scale"])):
                return []
        ordered = sorted(slots, key=lambda role: slots[role]["start"])
        if any(slots[i]["end"] > slots[j]["start"] for i,j in zip(ordered, ordered[1:])):
            return []
        levels = {band["upper_mm"] for band in p["spatial"].get("vertical_bands", [])
                  if band.get("view") == v and set(slots) <= set(band.get("members", []))
                  and band.get("status") == "relative_from_common_datum"}
        runs.append((v, ordered, slots, levels))
    if seen != set(cases) or len(runs[0][3] & runs[1][3]) < 2:
        return []
    return runs


def register(p, sheets, measured, images):
    # A separately registered base already owns this decision.
    if (any(e["role"] == "plinth" for e in p["elements"].values())
            or "plinth.height" in p["dimensions"] or "plinth.height" in p["assumptions"]):
        return
    runs = _runs(p, sheets, measured)
    if not runs:
        return
    dims = p["dimensions"]
    anchors = []
    for v, roles, _, _ in runs:
        for role in roles:
            key = role+".height"
            if (key in p["assumptions"] or role+".base_height" in p["assumptions"]
                    or role+".base_height" in dims):
                return
            if key not in dims:
                continue
            d = dims[key]
            if (d["status"] != "confirmed" or d["origin"] != "explicit"
                    or d["element"] != dims[role+".width"]["element"]):
                return
            spans = [s for s in sheets[v]["spans"] if s["axis"] == 1 and s["mid"] in d["refs"]
                     and s["mm"] == d["mm"]]
            if not spans or any(max(t)-min(t)>2 for t in
                                ([s["lo"] for s in spans], [s["hi"] for s in spans])):
                return
            anchors.append((v, key, spans[0]))
    if len({s["mm"] for _, _, s in anchors}) != 1:
        return
    overall = anchors[0][2]["mm"]
    bases = []
    for v, roles, slots, levels in runs:
        sheet = sheets[v]
        scale = sheet["scale"]
        if max(levels) > overall:
            return
        walls = [_legs(sheet, slots[r]["start"], slots[r]["end"], overall*scale) for r in roles]
        if not all(walls) or any(max(t)-min(t)>2 for t in zip(*walls)):
            return
        top, bearing = map(median, zip(*walls))
        floor = top + overall*scale
        if any(abs(s["lo"]-top)>2 or abs(s["hi"]-floor)>2 for view,_,s in anchors if view==v):
            return
        with Image.open(BytesIO(images[v])) as im:
            ink = np.asarray(im.convert("L")) < 178
        ends = _foot(ink, slots[roles[0]]["start"], slots[roles[-1]]["end"], bearing, floor)
        if not ends:
            return
        bases.append(dict(view=v, roles=roles, ends=list(ends), top=top, bearing=bearing, floor=floor,
                          length=round((ends[1]-ends[0])/scale), rise=(floor-bearing)/scale))
    heights = [b["rise"] for b in bases]
    if not near(min(heights), max(heights), .12):
        return
    base_height = round(median(heights)/5)*5
    if not 0 < base_height < overall/4:
        return
    sources = ["dimensions/"+key for _,key,_ in anchors]
    sources += ["dimensions/"+role+".width" for b in bases for role in b["roles"]]
    sources += ["views/"+b["view"] for b in bases]
    book = Book(p)
    for base in bases:
        for i, role in enumerate(base["roles"]):
            if role+".height" not in dims:
                book.add(role+".height", overall, "aligned_outer_edges_and_common_levels",
                         sources, unit="mm", stages=("geometry",), detail=base)
            book.add(role+".base_height", base_height, "continuous_recessed_base",
                     sources, unit="mm", stages=("geometry",),
                     detail=dict(base, issue_run=(i==0)))
    p["assumptions"].update(book.rows)
