"""Recognize tightly spaced dimensions only against measured physical intervals."""

from itertools import pairwise
from statistics import median

import numpy as np

from agents.detection_page_fusion import center, rectangle, valid


def _spans(mask):
    changes = np.diff(np.pad(mask.astype(np.int8), 1))
    return list(
        zip(
            np.flatnonzero(changes == 1).tolist(),
            np.flatnonzero(changes == -1).tolist(),
        )
    )


def _cluster(points, eps):
    groups = []
    for x in sorted(points):
        if not groups or x - groups[-1][0] > eps:
            groups.append([])
        groups[-1].append(x)
    return [median(g) for g in groups]


def _stations(ink, band, h):
    """Intersect marks with the dimension line without assuming a slash direction."""
    i, j = band
    d = max(1, round(0.08 * h))
    if i < d or j + d > len(ink):
        return []
    above, below = [], []
    for row, runs in ((i - d, above), (j + d - 1, below)):
        runs.extend((l + r) / 2 for l, r in _spans(ink[row]) if r - l <= 0.65 * h)
    # Slashes and perpendicular extension lines cross the rail. Opposite
    # edges of dots, arrowheads and closed ends straddle the same axis.
    pairs = []
    for a in above:
        if below:
            b = min(below, key=lambda b: abs(a - b))
            if abs(a - b) <= 2 * d + (j - i) + 1:
                pairs.append((a + b) / 2)
    return _cluster(pairs, max(1.5, 0.09 * h))


def _rails(gray, origin, box, segments):
    x0, y0 = origin
    l, t, r, b = box
    h = b - t
    level = np.percentile(gray, 85)
    ink = gray < level - 20
    lo, hi = max(0, int(l - x0)), min(gray.shape[1], int(r - x0))
    if hi <= lo:
        return
    tracks = []
    for band in _spans(ink[:, lo:hi].mean(axis=1) >= 0.82):
        if band[1] - band[0] > max(3, 0.22 * h):
            continue
        y = sum(band) / 2
        ticks = _stations(ink, band, h)
        y += y0
        row = min(int(y - y0), len(ink) - 1)
        for left, right in _spans(ink[row]):
            if left <= lo + 2 and right >= hi - 2:
                tracks.append(
                    [y, [x + x0 for x in ticks if left - 2 <= x <= right + 2]]
                )
    # In vector PDFs separate baseline paths can delimit an interval
    # even when there is no explicit end symbol.
    eps = max(1.5, 0.09 * h)
    for a, y, c, z in segments:
        if abs(y - z) > eps or abs(a - c) < 2 or not y0 <= y <= y0 + len(gray):
            continue
        if max(a, c) < x0 or min(a, c) > x0 + gray.shape[1]:
            continue
        track = next((q for q in tracks if abs(q[0] - y) <= eps), None)
        if track is None:
            track = [y, []]
            tracks.append(track)
        track[1].extend((a, c))
    for y, ends in tracks:
        ends = _cluster(ends, eps)
        if len(ends) >= 2:
            yield y, ends


def _matches(box, text, rails, totals):
    l, t, r, b = box
    mid = (t + b) / 2
    h = b - t
    for y, marks in rails:
        if len(marks) < 3 or not 0.25 * h <= abs(y - mid) <= 1.5 * h:
            continue
        for x, cy, total in totals:
            if (cy - y) * (y - mid) <= 0 or abs(cy - y) > 2 * h:
                continue
            for outer, ends in rails:
                if (outer - cy) * (cy - y) <= 0 or abs(outer - cy) > 1.6 * h:
                    continue
                for start, end in pairwise(ends):
                    if not start < x < end or abs(x - (start + end) / 2) > h:
                        continue
                    if start > l + 0.4 * h or end < r - 0.4 * h:
                        continue
                    ticks = [
                        v for v in marks if start - 0.14 * h <= v <= end + 0.14 * h
                    ]
                    if (
                        len(ticks) < 3
                        or abs(ticks[0] - start) > 0.14 * h
                        or abs(ticks[-1] - end) > 0.14 * h
                    ):
                        continue
                    step = (end - start) / total
                    if step < 1:
                        continue
                    values = [round((v - u) / step) for u, v in pairwise(ticks)]
                    if min(values) < 1 or sum(values) != total:
                        continue
                    if any(
                        abs(v - u - length * step) > min(1.6, 0.48 * step)
                        for (u, v), length in zip(pairwise(ticks), values)
                    ):
                        continue
                    # Never create numbers from scale. The printed digits must
                    # reproduce exactly one consecutive series of intervals.
                    for i, u in enumerate(ticks[:-2]):
                        if abs(u - l) > 0.45 * h:
                            continue
                        for j in range(i + 2, len(ticks)):
                            if (
                                abs(ticks[j] - r) > 0.45 * h
                                or "".join(map(str, values[i:j])) != text
                            ):
                                continue
                            yield (
                                tuple(
                                    (
                                        str(values[k]),
                                        round(ticks[k]),
                                        round(ticks[k + 1]),
                                    )
                                    for k in range(i, j)
                                ),
                                total,
                            )


def chain_split(image, page_size, rows, marks, vectors):
    """Require a corroborated total, aligned endpoints and unambiguous printed digits."""
    solutions = {}
    for row in rows:
        digits = "".join(row["text"].split())
        pos = valid(row.get("bbox"))
        if not pos or not digits.isdecimal() or not 2 <= len(digits) <= 16:
            continue
        vertical = (pos[3] - pos[1]) > (pos[2] - pos[0])

        def orient(a, b, c, d, vertical=vertical):
            return (b, a, d, c) if vertical else (a, b, c, d)

        box = orient(*pos)
        l, t, r, b = box
        h = b - t
        if h < 5:
            continue
        totals = []
        for mark in marks:
            q = valid(mark.get("bbox"))
            val = str(mark.get("text", "")).strip()
            if (
                not q
                or mark.get("method") != "agreement"
                or not val.isdecimal()
                or len(val) > 7
                or int(val) < 2
            ):
                continue
            x, y = center(orient(*q))
            if (
                abs(x - (l + r) / 2) < 13 * h
                and 0.55 * h <= abs(y - (t + b) / 2) <= 3 * h
            ):
                totals.append((x, y, int(val)))
        if not totals:
            continue
        width, height = page_size[::-1] if vertical else page_size
        crop = (
            max(0, int(l - 25 * h)),
            max(0, int(t - 5 * h)),
            min(width, int(r + 25 * h)),
            min(height, int(b + 5 * h)),
        )
        rect = orient(*crop)
        bounds = [
            round(v * image.size[i % 2] / page_size[i % 2]) for i, v in enumerate(rect)
        ]
        if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            continue
        tile = image.crop(bounds).convert("L")
        if image.size != page_size:
            tile = tile.resize((rect[2] - rect[0], rect[3] - rect[1]))
        gray = np.asarray(tile)
        rails = list(
            _rails(
                gray.T if vertical else gray,
                crop[:2],
                box,
                (orient(*v) for v in vectors),
            )
        )
        for spans, total in _matches(box, digits, rails, totals):
            pieces = [
                dict(
                    text=text,
                    bbox=rectangle(orient(a, t, c, b)),
                    source="dimension_chain",
                    page_number=row["page_number"],
                    coordinate_basis="page_pixels",
                )
                for text, a, c in spans
            ]
            solutions[(vertical, spans, total)] = (pieces, total)
    return next(iter(solutions.values())) if len(solutions) == 1 else None


def chain_decision(page, region, readings, image, dims, comparison, vectors):
    """Resolve the requested occurrence only, retaining original readings in the receipt."""
    from agents.ocr_conflicts import complete_readings

    if (
        region.get("reason") != "conflicting_readings"
        or region.get("conflict_kind") != "dimension"
    ):
        return None
    result = chain_split(
        image,
        (dims["width"], dims["height"]),
        complete_readings(readings),
        comparison.get("marks", ()),
        vectors,
    )
    if result is None:
        return None
    pieces, total = result
    return dict(
        page_number=page,
        region=region,
        observations=[*readings, *pieces],
        accepted=list(range(len(readings), len(readings) + len(pieces))),
        status="confirmed",
        method="dimension_chain",
        total=total,
    )


def _crossed_label(geometry, run, rail):
    """Short strokes crossing a number off its rail can be another overprinted label."""
    x, y, u, v = geometry.lines.T
    short = np.maximum(abs(x-u), abs(y-v)) < 8
    cx, cy = (x+u)*.5, (y+v)*.5
    px, py = center(run.box)
    l, t, r, b = run.box
    inside = (abs(cx-px) < (r-l)/3) & (abs(cy-py) < (b-t)/3)
    return np.any(short & inside & (abs((cx if run.vertical else cy)-rail) > 4))


def _ordered_span(geometry, run, side, *, local_scale=False):
    """Use the PDF paint order only with two actual ticks on the same rail."""
    from agents.detection_dimensions import orient
    pairs = geometry.ends.get(run.seq)
    if not pairs or len(pairs[side]) != 2 or not geometry.scale:
        return None
    h = run.size
    x, y = center(orient(run.box,run.vertical))
    endpoints = []
    for index, box in pairs[side]:
        a,t,b,d = orient(box,run.vertical)
        if not (.08*h < b-a < .7*h and .08*h < d-t < .7*h and .6 < (b-a)/(d-t) < 1.67):
            return None
        endpoints.append(((a+b)*.5,(t+d)*.5,index))
    (a,u,i),(b,v,j) = sorted(endpoints)
    mid = (u+v)/2
    if abs(u-v) > .5 or abs(mid-y) > h or abs((a+b)/2-x) > .75*h:
        return None
    if local_scale:
        # A scaled detail can have dimension lines extending beyond both ticks.
        if b-a < h or abs((a+b)/2-x) > .1*h or _crossed_label(geometry, run, mid):
            return None
    elif int(run.text) == 0:
        if run.text != "0" or b-a > .2:
            return None
    elif not any(max(abs(a-l),abs(mid-t),abs(b-r)) < .5 for l,t,r in geometry.spans(run)):
        return None
    lines = geometry.lines
    x0,y0,x1,y1 = lines.T if not run.vertical else lines[:,[1,0,3,2]].T
    same_y = (abs(y0-mid) < .5) & (abs(y1-mid) < .5)
    if local_scale and not np.any(same_y & (np.minimum(x0, x1) <= a+.5) & (np.maximum(x0, x1) >= b-.5)):
        return None
    for point in (a,b):
        if not geometry.tick(run.vertical, point, mid, h):
            return None
        if local_scale:
            witness = (abs(x0-point) < .5) & (abs(x1-point) < .5)
            if not np.any(witness & (np.minimum(y0, y1) < mid-h*.25) & (np.maximum(y0, y1) > mid+h*.25)):
                return None
        elif not np.any(same_y & ((abs(x0-point)<.5) | (abs(x1-point)<.5))):
            return None
    return (round(a,3),round(mid,3),round(b,3)),(i,j)


def _marked_chains(geometry, runs, *, local_scale=False):
    """Each end needs its own paint operation, including at a shared position."""
    for side in (0, 1):
        pairs = [_ordered_span(geometry, run, side, local_scale=local_scale) for run in runs]
        if all(pairs) and len({i for _, indices in pairs for i in indices}) == 2*len(runs):
            yield tuple(span for span, _ in pairs)


def _detail_path(geometry, runs, readings):
    """Confirm printed numbers at a different scale without changing the page scale."""
    from agents.detection_page_fusion import inside
    from agents.ocr_conflicts import provider

    if len(runs) < 2 or any(r.text.startswith("0") or len(r.text) > 6 for r in runs):
        return None
    digits = "".join(r.text for r in runs)
    if not any(
        provider(row) in {"google", "mistral", "rapid"}
        and "".join(row["text"].split()) == digits
        and (box := valid(row.get("bbox"))) and all(inside(center(r.box), box) for r in runs)
        for row in readings
    ):
        return None
    results = set()
    for spans in _marked_chains(geometry, runs, local_scale=True):
        if any(abs(a[2]-b[0]) > .45 or abs(a[1]-b[1]) > .45 for a, b in pairwise(spans)):
            continue
        scales = [(b-a)/int(r.text) for (a, _, b), r in zip(spans, runs, strict=True)]
        if max(scales) <= 1.018*min(scales) and all(abs(s-geometry.scale) > .018*geometry.scale for s in scales):
            results.add(spans)
    return next(iter(results)) if len(results) == 1 else None


def _ordered_path(geometry, runs, readings, region):
    import re
    if len(runs) < 2:
        return None
    sequences = {r.seq for r in runs}
    if not any(ref in region["refs"] and {r.seq for r in bundle} == sequences
               for ref,bundle in geometry.native):
        return None
    positive = "".join(r.text for r in runs if r.text != "0")
    if not positive or not any(
        row.get("source") != "native_pdf_text" and re.sub(r"\s+", "", row["text"]) == positive
        for row in readings
    ):
        return None
    results = set()
    for spans in _marked_chains(geometry, runs):
        if any(a[2] > b[0]+.25 or abs(a[1]-b[1]) > .5 for a,b in pairwise(spans)):
            continue
        if any(r.text == "0" and not any(
            other.text != "0" and min(abs(span[0]-pos[0]),abs(span[0]-pos[2])) < .2
            for other,pos in zip(runs,spans)) for r,span in zip(runs,spans)):
            continue
        results.add(spans)
    return next(iter(results)) if len(results) == 1 else None


def vector_decision(page, region, readings, geometry, comparison):
    """After primary reconciliation, attempt a physical proof before paying for a crop."""
    from itertools import product
    from math import prod
    from agents.detection_dimensions import orient
    if (region.get("reason") != "conflicting_readings" or region.get("conflict_kind") != "dimension"
            or not geometry.scale or len(readings) < 2):
        return None
    runs = []
    for run in geometry.nearby(region["bbox"]):
        l,t,r,b = orient(region["bbox"],run.vertical)
        x,y = center(orient(run.box,run.vertical))
        if l-1 <= x <= r+1 and t-.55*run.size <= y <= b+.55*run.size:
            runs.append(run)
    if not runs or len({g.turn for g in runs}) != 1 or not all(g.ink for g in runs):
        return None
    runs.sort(key=lambda z:center(orient(z.box,z.vertical))[0])
    choices = [geometry.spans(g) for g in runs]
    path = None
    if all(choices) and prod(map(len,choices)) <= 200:
        paths = [points for points in product(*choices) if all(
            abs(a[2]-b[0]) <= .45 and abs(a[1]-b[1]) <= .45 for a,b in pairwise(points)
        )]
        if len(paths) == 1 and not any(_crossed_label(geometry,g,q[1]) for g,q in zip(runs,paths[0])):
            path = paths[0]
    if not path:
        path = _ordered_path(geometry,runs,readings,region)
    if not path and not any(choices):
        path = _detail_path(geometry, runs, readings)
    if not path:
        return None
    pieces = [dict(text=g.text,bbox=rectangle(g.pixels),source="dimension_chain",
                   page_number=page,coordinate_basis="page_pixels",pdf_run=g.seq)
              for g in runs if g.text != "0"]
    if not pieces:
        return None
    return dict(page_number=page,region=region, observations=[*readings,*pieces],
                accepted=list(range(len(readings),len(readings)+len(pieces))),
                method="dimension_chain",basis="pdf_intervals",status="confirmed",
                intervals=[dict(pdf_run=r.seq, text=r.text, span=list(s)) for r,s in zip(runs,path)])
