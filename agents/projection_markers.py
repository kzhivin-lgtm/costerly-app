"""7.1. Keep projection arrows and reference bubbles out of dimension votes."""

from collections import defaultdict
from math import dist
import re

from agents.detection_page_fusion import center, valid


def enclosures(paths, transform):
    """Find complete circles and triangular paths, including separately stroked edges."""
    shapes = set()
    neighbors = defaultdict(set)

    def bounds(points):
        xs, ys = zip(*(transform(pt) for pt in points))
        return min(xs), min(ys), max(xs), max(ys)

    for path in paths:
        items = path["items"]
        if 3 <= len(items) <= 5 and all(op[0] == "c" for op in items):
            if path.get("closePath") or (
                len(items[0]) > 1 and items[0][1] == items[-1][-1]
            ):
                x, y, r, b = path["rect"]
                w, h = r - x, b - y
                if min(w, h) > 0 and max(w, h) < 1.2 * min(w, h):
                    shapes.add(("circle", bounds(((x, y), (r, b)))))
            continue
        for op in items:
            if op[0] == "l" and op[1] != op[2]:
                neighbors[op[1]].add(op[2])
                neighbors[op[2]].add(op[1])
        if (
            len(items) == 2
            and path.get("closePath")
            and items[0][0] == items[1][0] == "l"
            and items[0][2] == items[1][1]
        ):
            x, y = items[0][1], items[1][2]
            if x != y:
                neighbors[x].add(y)
                neighbors[y].add(x)

    for a, peers in neighbors.items():
        if len(peers) < 2:
            continue
        for b in peers:
            if b <= a or len(neighbors[b]) < 2:
                continue
            for c in peers & neighbors[b]:
                if c <= b:
                    continue
                x, y, z = sorted([dist(a, b), dist(b, c), dist(a, c)])
                # Exclude long, thin dimension tips and scalene hatching.
                if x >= z / 2 and min(y - x, z - y) <= 0.08 * z:
                    shapes.add(("triangle", bounds((a, b, c))))
    return tuple(sorted(shapes))


def projection_markers(rows, pages, sizes, anchors):
    """A nearby number alone cannot attest a projection."""
    from agents.detection_projections import FRONT

    captions = defaultdict(set)
    candidates = defaultdict(list)
    for row in rows:
        page = row["page_number"]
        if page not in pages or row.get("coordinate_basis") == "unlocalized":
            continue
        sid, text = row["fact_id"], row["text"].strip()
        box = valid(row.get("bbox"))
        if not box:
            continue
        match = FRONT.fullmatch(text)
        if match:
            captions[page].add(match[1].casefold())
        elif FRONT.fullmatch(text + " A"):
            captions.setdefault(page, set())
        if (
            row.get("dimension_chain")
            or anchors.get(sid)
            or not re.fullmatch(r"[^\W_]{1,4}", text)
        ):
            continue
        x, y = center(box)
        candidates[page].append(
            (sid, text.casefold(), x, y, max(box[2] - box[0], box[3] - box[1]))
        )

    confirmed = {}
    siblings = {}
    styles = set()
    for page, labels in captions.items():
        geo = pages[page]
        shapes = getattr(geo, "symbols", ())
        if not shapes or not candidates[page]:
            continue
        w, h = sizes[page]
        sx, sy = w / geo.width, h / geo.height
        # Index by center and size. Coordinates remain in the displayed sheet frame.
        bins = defaultdict(list)
        for kind, (x, y, r, b) in shapes:
            box = tuple(round(v, 1) for v in (x * sx, y * sy, r * sx, b * sy))
            left, top, right, bottom = box
            length = max(right - left, bottom - top)
            if length <= 0:
                continue
            level = int(length).bit_length()
            step = 1 << level
            cx, cy = center(box)
            bins[level, int(cx // step), int(cy // step)].append((kind, box))
        for sid, token, x, y, height in candidates[page]:
            matches = set()
            for level in range(
                int(height).bit_length(), int(height * 7).bit_length() + 1
            ):
                step = 1 << level
                cx, cy = int(x // step), int(y // step)
                for i in range(cx - 1, cx + 2):
                    for j in range(cy - 1, cy + 2):
                        for kind, a in bins.get((level, i, j), ()):
                            short, long = sorted((a[2] - a[0], a[3] - a[1]))
                            if (
                                height <= short
                                and long <= 7 * height
                                and a[0] - height / 2 <= x <= a[2] + height / 2
                                and a[1] - height / 2 <= y <= a[3] + height / 2
                            ):
                                matches.add((kind, a))
            if len(matches) != 1:
                continue
            ((kind, box),) = matches
            short, long = sorted((box[2] - box[0], box[3] - box[1]))
            style = kind, round(short / long, 1)
            if token in labels:
                confirmed[sid] = (kind, box)
                styles.add(style)
            elif (
                kind == "triangle"
                and token.isdecimal()
                and box[0] <= x <= box[2]
                and box[1] <= y <= box[3]
            ):
                siblings[sid] = (style, box)
    # Repeated numbered arrows can be excluded from size votes. A strong
    # comparison still needs two separate local captions.
    confirmed.update(
        {
            sid: (style[0], box)
            for sid, (style, box) in siblings.items()
            if style in styles
        }
    )
    return confirmed
