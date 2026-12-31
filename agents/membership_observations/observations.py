"""Source-local comparison of measured panel sequences and decorative symbols."""

import re
from collections import Counter, defaultdict
from itertools import pairwise

import cv2
import numpy as np

from .joint import PX, registers, unique
from .recover import printed


def schedule(rows, mark):
    # Structured OCR can use Hebrew headers in right-to-left order.
    out = []
    for r in rows:
        cells = [
            re.findall(r"<td>([^<]*)</td>", tr)
            for tr in re.findall(r"<tr>(.*?)</tr>", r["text"])
        ]
        if not cells or not {"פרט", "כמות", "פריט"} <= set(cells[0]):
            continue
        data = [
            dict(zip(cells[0], row, strict=True))
            for row in cells[1:]
            if len(row) == len(cells[0])
        ]
        owners = [d["פריט"] for d in data if d["פריט"].strip()]
        if (
            len(owners) != 1
            or printed(owners[0]) != mark
            or len(data) != len(cells) - 1
        ):
            continue
        icons = {"△": "T", "○": "O", "□": "R"}
        counts = {
            icons[d["פרט"]]: int(d["כמות"])
            for d in data
            if d["פרט"] in icons and d["כמות"].isdigit()
        }
        if len(counts) == len(data) >= 2 and min(counts.values()) > 0:
            out.append((counts, r["fact_id"]))
    return unique(out)


def drawn_strip(paths, box, expected):
    x0, y0, x1, y1 = [x / PX for x in box]
    cols = defaultdict(list)
    for q in paths:
        x, y, r, b = q["rect"]
        if not (x0 <= x < r <= x1 and y0 <= y < b <= y1):
            continue
        v = q["items"]
        if (
            len(v) == 1
            and v[0][0] == "qu"
            and len(cv2.convexHull(np.float32(np.asarray(v[0][1]).reshape(-1, 2)))) == 3
        ):
            name = "T"
        elif (
            len(v) == 4
            and all(i[0] == "c" for i in v)
            and abs(r - x - b + y) < 0.1 * (r - x)
        ):
            name = "O"
        elif (
            len(v) in (4, 5)
            and all(
                i[0] == "l" and (i[1][0] == i[2][0] or i[1][1] == i[2][1]) for i in v
            )
            and v[0][1] == v[-1][2]
        ):
            name = "R"
        else:
            continue
        cols[round((x + r) / 2), q.get("color"), q.get("width")].append(
            (y, name, q["seqno"])
        )
    return unique(
        [sorted(xs) for xs in cols.values() if Counter(x[1] for x in xs) == expected]
    )


def strip_image(img, signature):
    # Order, type and count must all agree. The glyphs are small isolated
    # objects on the jamb. Measure occupancy in the local bounding rectangle.
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    stats = cv2.connectedComponentsWithStats((gray < 88).astype(np.uint8))[2][1:]
    comps = []
    for x, y, w, h, n in stats.tolist():
        if h < 6 or not 0.4 <= w / h <= 1.25 or h > min(gray.shape) * 0.08:
            continue
        icon = (
            "R"
            if w / h < 0.73 and n / (w * h) > 0.7
            else "T"
            if n / (w * h) < 0.69
            else "O"
        )
        comps.append((x + w / 2, y + h / 2, h, icon))
    if len(comps) > 1500:
        return
    for x, y, h, _ in comps:
        col = sorted(
            [
                (cy, i)
                for cx, cy, t, i in comps
                if abs(cx - x) < h * 0.55 and 0.75 * h <= t <= h * 1.28
            ]
        )
        if "".join(i for cy, i in col) == signature:
            return [x, col[0][0], col[-1][0]]
    return None


def measured_panels(measures):
    by = defaultdict(list)
    for width, key, x, y, t in registers(measures, 0):
        by[round(t)].append((x, y, width, key))
    matches = []
    for row in by.values():
        row.sort()
        for i in range(len(row) - 4):
            run = row[i : i + 5]
            a, f, b, g, c = [v[2] for v in run]
            if (
                a == c
                and a > b > max(f, g) > 0
                and f == g
                and all(abs(l[1] - r[0]) < 2 for l, r in pairwise(run))
            ):
                matches.append(([a, f, b, g, c], [v[3] for v in run]))
    return unique(matches)


def panel_regions(img):
    b, _, r = cv2.split(img.astype(np.float32))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bright = ((gray > 112) & (gray < 252) & (np.abs(r - b) < 12)).astype("uint8")
    mask = cv2.erode(bright, np.ones((3, 3), np.uint8))
    quads = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        if cv2.contourArea(c) < 0.01 * gray.size:
            continue
        q = cv2.approxPolyDP(c, 0.035 * cv2.arcLength(c, True), True)
        if len(q) == 4 and cv2.isContourConvex(q):
            quads.append(q[:, 0].astype(float))
    warm = ((gray < 90) & (r > b + 14)).astype(np.uint8)
    mask = cv2.erode(warm, np.ones((5, 5), np.uint8))
    _, _, stats, centres = cv2.connectedComponentsWithStats(mask)
    doors = [
        p
        for p, s in zip(centres[1:], stats[1:], strict=True)
        if 0.001 * gray.size < s[4] < 0.04 * gray.size and s[4] / (s[2] * s[3]) > 0.3
    ]
    return quads, np.array(doors)


def proportion(spans):
    a, b, c = spans
    return b * (a + b + c) / ((a + b) * (b + c))


def panel_bank(img, template):
    quads, doors = panel_regions(img)
    if len(doors) < 4:
        return
    norm = np.linalg.norm
    # Compare the cross-ratio of the outer edges and divider centres
    # on BOTH rails. Screen widths alone vary under foreshortening.
    a, f, b, g, c = template
    reference = proportion([a + f / 2, b + (f + g) / 2, c + g / 2])
    uncertainty = min(f, g) / (b + (f + g) / 2)

    def opposite(q, side):
        for j in range(4):
            a = np.roll(q, -j, axis=0)
            if norm(side - a[[1, 0]], axis=1).max() < 0.18 * norm(side[0] - side[1]):
                return a

    for i, q in enumerate(quads):
        for orient in (0, 1):
            center = np.roll(q, orient, axis=0)
            (norm(center[1] - center[2]) + norm(center[3] - center[0])) / 2
            edges = [center[:2], center[2:]]
            adjacent = [
                [
                    (j, w)
                    for j, other in enumerate(quads)
                    if j != i and (w := opposite(other, side)) is not None
                ]
                for side in edges
            ]
            for l, left in adjacent[0]:
                for r, right in adjacent[1]:
                    if l == r:
                        continue
                    rails = [
                        [
                            left[2],
                            (left[1] + center[0]) / 2,
                            (right[0] + center[3]) / 2,
                            right[3],
                        ],
                        [
                            left[3],
                            (left[0] + center[1]) / 2,
                            (right[1] + center[2]) / 2,
                            right[2],
                        ],
                    ]
                    if any(
                        norm(t[-1] - t[0])
                        < 0.99 * sum(norm(np.diff(t, axis=0), axis=1))
                        for t in rails
                    ):
                        continue
                    lengths = [norm(np.diff(row, axis=0), axis=1) for row in rails]
                    ratios = [float(proportion(row)) for row in lengths]
                    if any(abs(v - reference) > uncertainty for v in ratios):
                        continue
                    spans = np.mean(lengths, axis=0)
                    # Repeated fronts directly along a bank edge support the
                    # layout. Illustrative door count never changes quantity.
                    direction = (center[2] - center[1]) / norm(center[2] - center[1])
                    normal = np.array([-direction[1], direction[0]])
                    xy = doors - center.mean(0)
                    along = xy @ direction
                    across = xy @ normal
                    height = norm(center[0] - center[1])
                    for sign in (-1, 1):
                        valid_row = (
                            (across * sign > height * 0.40)
                            & (across * sign < height * 1.12)
                            & (abs(along) < spans.sum() * 0.69)
                        )
                        if (
                            int(valid_row.sum()) >= 4
                            and np.ptp(along[valid_row]) > 0.4 * spans.sum()
                        ):
                            return {
                                "reference": reference,
                                "rail_ratios": ratios,
                                "bays_px": spans.round(1).tolist(),
                                "panels": [
                                    quads[z].astype(int).tolist() for z in (l, i, r)
                                ],
                                "cabinet_regions": int(valid_row.sum()),
                            }
    return None


def local_instruction(src, readings, cat, heads, groups, mark):
    # A reference to an example item specifies the design of the local
    # work. It cannot change the owner to the example item.
    p = cat[src]["page_number"]
    if p not in heads or heads[p][0] == mark:
        return
    candidates = {g for t, g in groups.items() if cat[t]["page_number"] == p}
    if len(candidates) != 1:
        return
    rows = readings[src]
    references = [
        r
        for r in rows
        if re.search(
            r"בהתאם\s+לפריט\s+" + re.escape(mark) + r"\s*$", r["text"], re.IGNORECASE
        )
        and re.search(r"מראות.*מסגרת.*עץ.*פורניר", r["text"])
    ]
    codes = {printed(r["text"]) for r in rows if printed(r["text"])}
    if len(references) == 1 and codes == {mark}:
        return (
            min(next(iter(candidates))),
            heads[p][0],
            [references[0]["fact_id"], *heads[p][1:]],
        )
