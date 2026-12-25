"""One local verification pass. Geometric observations are signals, not decisions."""

from collections import defaultdict
from copy import deepcopy
from itertools import combinations
import re

from agents.detection_page_fusion import center, inside, union, measurement, rectangle
from agents.island_inventory import area, intersection, iou, role, validate

FIELD = re.compile(
    r"(?i)\b(?:client|project|architect|designer|revision|sheet|scale|date|заказчик|дизайнер|лист|проект|масштаб|дата|подпись|לקוח|תאריך|פרויקט|גיליון|אדריכל)\b"
)
DUPLICATE_IOU = 0.80
REASONS = frozenset("missing merged split duplicate clipped classification association".split())


def pixels(image, size):
    import cv2
    import numpy as np

    gray = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError("invalid page image")
    w, h = size
    if gray.shape != (h, w):
        gray = cv2.resize(gray, (w, h))
    return cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]


def sample(ink, b):
    l, t, r, d = b
    return ink[max(0, t) : d, max(0, l) : r]


def gutter(ink, a, b):
    """A white gutter must separate two substantial regions, along either axis."""
    for k in (0, 1):
        left, right = sorted((a, b), key=lambda x: x[k])
        if left[k + 2] + 3 >= right[k]:
            continue
        lo, hi = max(a[1 - k], b[1 - k]), min(a[3 - k], b[3 - k])
        if hi - lo < 8:
            continue
        rect = (left[2], lo, right[0], hi) if k == 0 else (lo, left[3], hi, right[1])
        strip = sample(ink, rect)
        if strip.size and (strip.mean(axis=k) < 2).sum() >= 2:
            return True
    return False


def continuing(segments, a, b):
    """Look for actual strokes crossing both interiors, not touching rectangles."""

    def hits(s, rect):
        import cv2

        x, y, u, v = rect
        if u - x < 9 or v - y < 9:
            return False
        return cv2.clipLine((x + 3, y + 3, u - x - 6, v - y - 6), tuple(s[:2]), tuple(s[2:]))[0]

    return sum(1 for s in segments if hits(s, a) and hits(s, b)) >= 2


def linework(ink):
    import cv2

    lines = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(ink)[0]
    if lines is None:
        return []
    return [
        [round(float(v)) for v in row]
        for row in lines.reshape((-1, 4))
        if max(abs(row[2] - row[0]), abs(row[3] - row[1])) >= 18
    ]


def unresolved_labels(ink, page, views):
    """Two transverse ticks plus a long dimension stroke with no text between them."""
    import cv2

    result = []
    for s in page["vectors"]:
        x, y, u, v = s
        if min(abs(u - x), abs(y - v)) > 2 or max(abs(x - u), abs(y - v)) < 35:
            continue
        if not any(
            inside(((x + u) / 2, (y + v) / 2), r["bbox"])
            and r["t"] not in ("title_block", "text_notes", "specification_table")
            for r in views
        ):
            continue
        ends = [set(), set()]
        for j, (a, b, c, d) in enumerate(page["vectors"]):
            if max(abs(c - a), abs(d - b)) > 24 or min(abs(c - a), abs(d - b)) < 3:
                continue
            for k, (px, py) in enumerate(((x, y), (u, v))):
                if min(max(abs(px - a), abs(py - b)), max(abs(px - c), abs(py - d))) < 4:
                    ends[k].add(j)
        if not all(ends):
            continue
        w, h = page["size"]
        pad = max(12, round(min(w, h) * 0.013))
        box = (
            max(0, min(x, u) - pad),
            max(0, min(y, v) - pad),
            min(w, max(x, u) + pad),
            min(h, max(y, v) + pad),
        )
        if any(r["box"] and intersection(box, r["box"]) for r in page["ev"]):
            continue
        crop = sample(ink, box)
        if crop.size:
            stats = cv2.connectedComponentsWithStats(crop)[2][1:]
            if sum(3 <= min(a, b) and 6 <= max(a, b) <= pad * 2 for _, _, a, b, _ in stats) >= 2:
                result.append(dict(page_number=page["p"], bbox=rectangle(box)))
    return result


def inspect_sheet(sheet, page, frames, image, *, check_only=False):
    missing = validate(sheet, page, frames, correction=check_only)
    cards = sheet["islands"]
    ev = {r["id"]: r for r in page["ev"]}
    candidates = {k: v["box"] for k, v in page["cr"].items()}
    ink = pixels(image, page["size"])
    segments = page["vectors"] + linework(ink)
    signals = []
    repairs = []

    def issue(reason, b, indices=(), refs=()):
        assert reason in REASONS
        signals.append((reason, tuple(b), set(indices), set(refs)))

    for ref in missing:
        issue("missing", candidates[ref], refs=[ref])
    for row in sheet["excluded"]:
        ref = row["cr"]
        b = candidates[ref]
        tile = sample(ink, b)
        if (
            tile.size
            and 0.02 < tile.mean() / 255 < 0.98
            and not any(intersection(v["core_bbox"], b) > 0.7 * area(b) for v in cards)
        ):
            issue("missing", b, refs=[ref])
    fields = [r["box"] for r in ev.values() if r["box"] and FIELD.search(r["text"])]
    outside = [
        b for b in fields if not any(inside(center(b), v["bbox"]) for v in cards if v["t"] == "title_block")
    ]
    if len(outside) >= 3:
        cluster = union(outside)
        if (
            sum(
                intersection(cluster, (min(x, u), min(y, v), max(x, u) + 1, max(y, v) + 1)) > 0
                for x, y, u, v in page["vectors"]
            )
            >= 3
        ):
            issue("missing", cluster)
    linked = defaultdict(list)
    for i, card in enumerate(cards):
        b, c = card["bbox"], card["core_bbox"]
        for r in card["ev"]:
            linked[r].append(i)
        if (
            card["t"] == "title_block"
            and not card.get("kv")
            and not any(inside(center(x), b) for x in fields)
            and outside
        ):
            issue("classification", b, [i])
        if role(card) == "Product View" and sum(inside(center(x), c) for x in fields) >= 3:
            issue("classification", b, [i])
        if parent := card.get("detail_parent"):
            if parent["p"] == sheet["p"]:
                owners = [
                    j
                    for j, u in enumerate(cards)
                    if j != i and intersection(parent["area"], u["core_bbox"]) == area(parent["area"])
                ]
                if len(owners) > 1:
                    issue("association", parent["area"], [i, *owners])
        if intersection(c, b) < area(c):
            outer = union([c, b])
            if intersection(c, b) and not any(
                j != i and intersection(v["core_bbox"], outer) > intersection(v["core_bbox"], b)
                for j, v in enumerate(cards)
            ):
                repairs.append(dict(index=i, before=b, after=outer))
                card["bbox"] = b = list(outer)
            else:
                issue("clipped", outer, [i])
        assigned = [candidates[x] for x in card["cr"] if area(candidates[x]) >= area(c) * 0.12]
        for left, right in combinations(assigned, 2):
            if (
                not intersection(left, right)
                and gutter(ink, left, right)
                and all(
                    any(r["box"] and inside(center(r["box"]), q) for r in ev.values())
                    for q in (left, right)
                )
            ):
                issue("merged", b, [i])
                break
        for q in assigned:
            if not 0.5 <= intersection(q, c) / max(1, area(q)) < 0.98 or area(q) > 2 * area(c):
                continue
            if any(
                inside(s[:2], c)
                and not inside(s[2:], b)
                and inside(s[2:], q)
                or inside(s[2:], c)
                and not inside(s[:2], b)
                and inside(s[:2], q)
                for s in segments
            ):
                issue("clipped", union([b, q]), [i])
    for r in ev.values():
        q = r["box"]
        if not q:
            continue
        indices = linked[r["id"]]
        if len(indices) > 1 and measurement(r["text"]):
            issue("association", q, indices)
        if len(indices) == 1:
            i = indices[0]
            b = cards[i]["bbox"]
            if intersection(b, q) < area(q):
                grown = union([b, q])
                if area(grown) <= 1.2 * area(b) and not any(
                    j != i and intersection(q, v["core_bbox"]) for j, v in enumerate(cards)
                ):
                    repairs.append(dict(index=i, before=b, after=grown))
                    cards[i]["bbox"] = list(grown)
                else:
                    issue("association", q, [i])
        if indices or not measurement(r["text"]) or any(inside(center(q), c["bbox"]) for c in cards):
            continue
        margin = max(q[2] - q[0], q[3] - q[1])
        close = [
            i
            for i, v in enumerate(cards)
            if intersection(
                q,
                [
                    v["bbox"][0] - margin,
                    v["bbox"][1] - margin,
                    v["bbox"][2] + margin,
                    v["bbox"][3] + margin,
                ],
            )
        ]
        # The endpoints of a dimension line can both lie outside its label.
        import cv2

        x, y, u, v = map(round, q)
        if close and any(
            cv2.clipLine((x, y, u - x + 1, v - y + 1), tuple(s[:2]), tuple(s[2:]))[0] for s in segments
        ):
            issue("association" if len(close) > 1 else "clipped", q, close)
    for (i, u), (j, v) in combinations(enumerate(cards), 2):
        a, b = u["core_bbox"], v["core_bbox"]
        if iou(a, b) >= DUPLICATE_IOU and (
            set(u["ev"]) & set(v["ev"]) or set(u["cr"]) & set(v["cr"]) or iou(a, b) > 0.97
        ):
            issue("duplicate", union([a, b]), [i, j])
        elif (
            role(u) == role(v) == "Product View"
            and not intersection(a, b)
            and not (u["ev"] and v["ev"])
            and not gutter(ink, a, b)
            and continuing(segments, a, b)
        ):
            issue("split", union([a, b]), [i, j])
    return signals, repairs, unresolved_labels(ink, page, cards)


def zones(sheet, page, signals):
    """Close scopes over shared candidates. A patch cannot rewrite another zone."""
    groups = []
    for reason, b, indices, refs in signals:
        group = dict(box=b, indices=indices, refs=refs, reasons={reason})
        while True:
            n = len(group["indices"])
            for i, v in enumerate(sheet["islands"]):
                if i in group["indices"] or group["refs"].intersection(v["cr"]):
                    group["indices"].add(i)
                    group["refs"].update(v["cr"])
                    group["box"] = union([group["box"], v["bbox"]])
            match = next(
                (
                    g
                    for g in groups
                    if g["indices"] & group["indices"]
                    or g["refs"] & group["refs"]
                    or intersection(g["box"], group["box"])
                ),
                None,
            )
            if match:
                groups.remove(match)
                group["box"] = union([group["box"], match["box"]])
                for k in ("indices", "refs", "reasons"):
                    group[k].update(match[k])
            elif n == len(group["indices"]):
                break
        groups.append(group)
    for n, g in enumerate(groups, 1):
        indices = sorted(g["indices"])
        scope = {
            "p": page["p"],
            "islands": [sheet["islands"][i] for i in indices],
            "excluded": [x for x in sheet["excluded"] if x["cr"] in g["refs"]],
        }
        yield dict(
            z=f"p{page['p']}z{n}",
            p=page["p"],
            indices=indices,
            box=g["box"],
            cr=sorted(g["refs"]),
            reasons=sorted(g["reasons"]),
            before=deepcopy(scope),
        )


def apply_checks(sheet, page, frames, targets, answers):
    approved = {t["z"]: t for t in targets}
    if sorted(approved) != sorted(r["z"] for r in answers):
        raise ValueError("verification must cover each zone exactly once")
    dropped, refs, add, exceptions = set(), set(), [], []
    for answer in answers:
        target = approved[answer["z"]]
        if not answer["why"].strip():
            raise ValueError("no visual reason")
        if answer["action"] == "no_mistake":
            if "patch" in answer:
                raise ValueError("unexpected change")
            continue
        if answer["action"] != "correction" or "patch" not in answer:
            raise ValueError("missing correction")
        patch = answer["patch"]
        local = dict(page, cr={k: page["cr"][k] for k in target["cr"]})
        validate(patch, local, frames, correction=True)
        for v in patch["islands"]:
            if not intersection(target["box"], v["core_bbox"]):
                raise ValueError("out of scope correction")
            for j, neighbor in enumerate(sheet["islands"]):
                if (
                    j not in target["indices"]
                    and iou(neighbor["core_bbox"], v["core_bbox"]) >= DUPLICATE_IOU
                ):
                    raise ValueError("correction takes a neighboring island")
            if any(iou(other["core_bbox"], v["core_bbox"]) >= DUPLICATE_IOU for other in add):
                raise ValueError("correction duplicates another zone")
        if not patch["islands"] and not patch["excluded"] and target["indices"]:
            raise ValueError("empty correction discards existing evidence")
        dropped.update(target["indices"])
        refs.update(target["cr"])
        add.extend(patch["islands"])
        exceptions.extend(patch["excluded"])
    out = dict(
        p=sheet["p"],
        islands=[c for i, c in enumerate(sheet["islands"]) if i not in dropped] + add,
        excluded=[r for r in sheet["excluded"] if r["cr"] not in refs] + exceptions,
    )
    return out
