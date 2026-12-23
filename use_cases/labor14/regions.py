"""Native drawing regions are places to attach measurements, never physical items."""
import base64
from io import BytesIO
from math import dist

from PIL import Image, ImageDraw, ImageFont

from use_cases.cycle_facts.geometry import planar_faces
from use_cases.estimation_source_evidence import encode
from .intervals import EPS, midpoint


def merge(ranges):
    runs = []
    for lo, hi in sorted(map(tuple, ranges)):
        if hi - lo <= EPS:
            continue
        if runs and lo <= runs[-1][1] + EPS:
            runs[-1][1] = max(hi, runs[-1][1])
        else:
            runs.append([lo, hi])
    return runs


def overlap(a, b):
    return max(a[0], b[0]), min(a[1], b[1])


def annotation(a, b, spans):
    mid = midpoint(a, b)
    for s in spans:
        p, q, i = s.start, s.end, s.axis
        if min(dist(p, mid), dist(q, mid)) <= EPS and dist(a, b) <= 12:
            return True
        if max(abs(p[1-i]-a[1-i]), abs(q[1-i]-b[1-i])) <= EPS/2:
            lo, hi = sorted((a[i], b[i]))
            if abs(lo-p[i]) <= EPS and abs(hi-q[i]) <= EPS:
                return True
            if hi-lo <= 4 and min(dist(t, end) for t in (p, q) for end in (a, b)) <= EPS:
                return True
    return False


def rectangles(segments, tolerance):
    from shapely.geometry import Polygon

    cells = set()
    for area, points in planar_faces(segments, tolerance):
        if area <= EPS**2:
            continue
        shape = Polygon(points)
        if not shape.is_valid:
            shape = shape.buffer(0)
        for region in getattr(shape, "geoms", [shape]):
            if region.is_empty:
                continue
            x, y, r, b = region.bounds
            # A rounded or stepped outline must not be turned into its stock blank.
            if min(r-x, b-y) > EPS and region.envelope.area - region.area <= tolerance*region.length/2:
                cells.add(region.bounds)
    return sorted(cells, key=lambda s: (round(s[1], 1), s[0], s[3], s[2]))


def box(axis, span, transverse):
    x, y = (transverse, span) if axis else (span, transverse)
    return x[0], y[0], x[1], y[1]


def opposed(segments, i, span):
    j = 1 - i

    def at(t):
        return merge(sorted((a[j], b[j])) for a, b in segments if max(abs(a[i]-t), abs(b[i]-t)) <= EPS)

    left, right = map(at, span)
    return merge(overlap(a, b) for a in left for b in right)


def gaps(cells, i, span):
    """Only the unoccupied extent between two opposed faces can describe a gap."""
    lo, hi = span
    j = 1-i
    left = merge(r[j::2] for r in cells if abs(r[i+2]-lo) <= EPS)
    right = merge(r[j::2] for r in cells if abs(r[i]-hi) <= EPS)
    occupied = merge(r[j::2] for r in cells if min(r[i+2], hi) - max(r[i], lo) > EPS)
    for start, end in merge(overlap(a, b) for a in left for b in right):
        for low, high in occupied:
            if high <= start or low >= end:
                continue
            if low-start > EPS:
                yield box(i, span, (start, low))
            start = max(start, high)
        if end-start > EPS:
            yield box(i, span, (start, end))


def same(a, b):
    return max(abs(x-y) for x, y in zip(a, b)) <= EPS


def areas(lines, spans, frame):
    segments = sorted({(a, b) for _, a, b in lines if not annotation(a, b, spans)})
    # The existing planar walk splits every crossing and is quadratic even for hatching.
    # Preserve the unmarked drawing and its readings for dense illustrations.
    if len(segments) > 650:
        return
    cells = rectangles(segments, .75*(frame[2]-frame[0])/1100)
    for cell in cells:
        yield cell, "r", (0, 1)
    bands = []
    measured = {(s.axis, (s.start[s.axis], s.end[s.axis])) for s in spans}
    for i, span in sorted(measured):
        if any(same(r[i::2], span) for r in cells):
            continue
        empty = list(gaps(cells, i, span))
        if empty:
            for region in empty:
                yield region, "g", (0, 1)
            continue
        runs = opposed(segments, i, span)
        if runs:
            bands.append((i, span, (runs[0][0], runs[-1][1]), len(runs)))
    for i, span, cross, n in bands:
        # Complete a broken extent only from a unique crossing measurement sharing its edge.
        choices = {other for j, other, support, _ in bands if i != j
                   and min(span[1], support[1]) - max(span[0], support[0]) > EPS
                   and other[0] <= cross[0]+EPS and other[1] >= cross[1]-EPS
                   and any(abs(a-b) <= EPS for a, b in zip(cross, other))}
        matched = len(choices) == 1 and not any(j != i and same(cross, r) for j, r in measured)
        yield box(i, span, choices.pop() if matched else cross), "p", (0, 1) if matched or n == 1 else (i,)


def numbered(png, table):
    """Mark a copy of the already masked crop. Leaders keep displaced labels attached."""
    with Image.open(BytesIO(base64.b64decode(png))) as src:
        scale = max(1, min(3, 1550/max(src.size)))
        w, h = round(src.width*scale), round(src.height*scale)
        image = src.convert("RGB").resize((w, h))
    draw = ImageDraw.Draw(image)
    size = max(12, round(max(w, h)/78))
    font = ImageFont.load_default(size=size)
    marks = []
    for key, x, y, r, b, kind, *_ in table:
        color = {"r": "#065ac2", "p": "#8b369b", "g": "#b44a00"}[kind]
        rect = tuple(round(p*t/1000) for p, t in zip((x, y, r, b), (w, h)*2))
        draw.rectangle(rect, outline=color, width=2 if kind == "p" else 1)
        u, v = midpoint(rect[:2], rect[2:])
        label = str(key)
        dx, dy = round(draw.textlength(label, font=font)/2)+4, size//2+4
        positions = [(0, 0), (0, -1), (0, 1), (-1, 0), (1, 0), (0, -2), (0, 2), (-2, 0), (2, 0)]
        for sx, sy in positions:
            a = min(w-dx, max(dx, round(u + sx*(2*dx+2))))
            c = min(h-dy, max(dy, round(v + sy*(2*dy+2))))
            if all(abs(a-j) >= dx+m or abs(c-k) >= dy+n for j, k, m, n, *_ in marks):
                break
        draw.line((u, v, a, c), fill=color, width=2)
        marks.append((a, c, dx, dy, label, color))
    for a, c, dx, dy, label, color in marks:
        draw.rounded_rectangle((a-dx, c-dy, a+dx, c+dy), radius=4, fill=color)
        draw.text((a, c), label, anchor="mm", font=font, fill="white")
    return encode(image)
