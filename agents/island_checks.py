"""One local verification pass. Geometric observations are signals, not decisions."""

import re
from collections import defaultdict
from copy import deepcopy
from itertools import combinations

from agents.detection_page_fusion import center, inside, measurement, rectangle, union
from agents.island_inventory import area, intersection, iou, locate, role, validate
from agents.island_geometry import protect_edges, refine

FIELD = re.compile(
    r"(?i)\b(?:client|project|architect|designer|revision|sheet|scale|date|заказчик|дизайнер|лист|проект|масштаб|дата|подпись|לקוח|תאריך|פרויקט|גיליון|אדריכל)\b"
)
DUPLICATE_IOU = 0.97
REASONS = frozenset("missing merged split duplicate clipped classification association".split())


def page_layers(image, size):
    import cv2
    import numpy as np

    gray = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError("invalid page image")
    w, h = size
    if gray.shape != (h, w):
        gray = cv2.resize(gray, (w, h))
    return gray, cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]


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
    ticks = defaultdict(list)
    for a, b, c, d in page["vectors"]:
        if 3 <= min(abs(c-a), abs(d-b)) and max(abs(c-a), abs(d-b)) <= 24:
            for x, y in ((a, b), (c, d)):
                ticks[x // 8, y // 8].append((x, y))

    def tick_at(x, y):
        return any(
            abs(x - a) < 4 and abs(y - b) < 4
            for i in range((x - 3) // 8, (x + 3) // 8 + 1)
            for j in range((y - 3) // 8, (y + 3) // 8 + 1)
            for a, b in ticks.get((i, j), ())
        )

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
        if not (tick_at(x, y) and tick_at(u, v)):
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


def _duplicate(a, b):
    # Shared readings now follow geometry and cannot independently prove a duplicate.
    return a["t"] == b["t"] and iou(a["core_bbox"], b["core_bbox"]) > DUPLICATE_IOU


def _covered_container(candidate, cards, ink, signals=()):
    """None for a simple region, otherwise check the uncovered PDF raster."""
    if not any(kind == "pdf" for kind, _ in candidate.get("sources", ())):
        return None
    b = candidate["box"]
    children = [v["bbox"] for v in cards if inside(center(v["core_bbox"]), b)]
    if len(children) < 2:
        return None
    rest = sample(ink,b).copy()
    for x,y,u,d in children:
        rest[max(0,y-b[1]):max(0,d-b[1]),max(0,x-b[0]):max(0,u-b[0])] = 0
    if not rest.any():
        return True
    import cv2

    # Ignore specks left along raster edges. A connected shape in a gap
    # must still be reviewed even if the model didn't mention the backdrop.
    contours, _ = cv2.findContours(rest, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if min(w, h) < 4:
            continue
        point = (b[0] + x + w / 2, b[1] + y + h / 2)
        if not any(reason in {"association", "clipped"} and inside(point, box)
                   for reason, box, _, _ in signals):
            return False
    return True


def blank_core(gray, card):
    if card["t"] in {"material_sample", "render", "photograph"}:
        return False
    region = sample(gray, card["core_bbox"])
    return bool(region.size and region.min() >= 253)


def _has_oblique_edge(core, segments):
    # A missing depth edge triggers visual review, never a change of type.
    # Short diagonal strokes (hatching, arrows) do not establish visible depth.
    min_span = max(5, min(core[2] - core[0], core[3] - core[1]) * .10)
    return any(
        min(abs(x - u), abs(y - v)) >= min_span
        and inside(((x + u) / 2, (y + v) / 2), core)
        for x, y, u, v in segments
    )


def layout_anchors(page, image):
    """Find substantial, separate graphics that can signal a misplaced page layout.

    Small fragments and words still participate in Discovery and local review.
    A reference is never an island or a mandatory boundary.
    """
    from io import BytesIO
    from PIL import Image
    from agents.detection_coordinates import PixelMap

    w, h = page["size"]
    boxes = {
        ref: r["box"] for ref, r in page["cr"].items()
        if any(k in {"mistral_graphic_region", "pdf"} for k, _ in r["sources"])
        and area(r["box"]) >= w * h * .005
    }
    if len(boxes) < 2:
        return {}
    # A background scan or parent rectangle does not vote against its children.
    candidates = {
        ref: b for ref, b in boxes.items()
        if not any(other != ref and area(c) <= area(b) and
                   intersection(b, c) >= .8 * area(c) for other, c in boxes.items())
    }
    if len(candidates) < 2:
        return {}
    with Image.open(BytesIO(image)) as src:
        gray = src.convert("L")
        transform = PixelMap(page["size"], gray.size)
        result = {}
        for ref, b in candidates.items():
            lo, hi = gray.crop(transform.box(b, enclosing=True)).getextrema()
            if hi - lo >= 32:
                result[ref] = b
        return result


def layout_matches(sheet, anchors):
    """Evaluate locations on this page only, before any verification calls."""
    cores = [v["core_bbox"] for v in sheet["islands"]]
    return {
        ref for ref, box in anchors.items()
        if any(iou(core, box) >= .5 for core in cores)
    }


def improves_layout(original, proposal, anchors):
    """Require a strict coverage gain with no loss of previously located content."""
    old = layout_matches(original, anchors)
    new = layout_matches(proposal, anchors)
    if not old < new:
        return False
    for view in original["islands"]:
        core = view["core_bbox"]
        if any(iou(core, v["core_bbox"]) >= .5 for v in proposal["islands"]):
            continue
        # Preserve independently located information and views outside the
        # candidate inventory. Only the disputed layout can be replaced.
        if (role(view) == "Document Context" or
                any(iou(core, anchors[k]) >= .5 for k in old) or
                not any(intersection(core, b) for b in anchors.values())):
            return False
    return True


def inspect_sheet(sheet, page, frames, image, *, check_only=False, issues=None, input_size=None):
    validate(sheet, page, frames, correction=check_only)
    cards = sheet["islands"]
    ev = {r["id"]: r for r in page["ev"]}
    candidates = {k: v["box"] for k, v in page["cr"].items()}
    gray, ink = page_layers(image, page["size"])
    segments = page["vectors"] + linework(ink)
    signals = []
    repairs = refine(cards, page, ink, segments, gray)

    def issue(reason, b, indices=(), refs=()):
        assert reason in REASONS
        signals.append((reason, tuple(b), set(indices), set(refs)))

    # Do not let a white core keep an unrelated reading or claim a source.
    if gray.min() < 245:
        for i in reversed(range(len(cards))):
            if blank_core(gray, cards[i]):
                repairs.append(dict(index=i, reason="empty_core", before=cards[i]["core_bbox"]))
                cards.pop(i)
    claimed = {k for v in cards for k in v["cr"]}
    disputed = set()
    kept = []
    for row in sheet["excluded"]:
        ref = row["region_id"]
        if ref in claimed:
            if issues is not None:
                issues.append(dict(p=page["p"], cr=ref, reason="covered_and_excluded"))
            disputed.add(ref)
        else:
            kept.append(row)
    sheet["excluded"] = kept
    missing_refs = set(validate(sheet, page, frames))
    for ref in sorted(missing_refs):
        region = page["cr"][ref]
        parent = region.get("embedded_in")
        if parent in missing_refs:
            issue("missing", candidates[parent], refs=[parent, ref])
        elif region.get("margin_asset") and any(v["t"] == "title_block" for v in cards):
            # A detached brand mark is not a second title panel. Keep its
            # source and explicit disposition without inventing a new island.
            sheet["excluded"].append(dict(region_id=ref, why="Repeated PDF margin graphic outside the title panel"))
        else:
            issue("missing", candidates[ref], refs=[ref])
    for row in sheet["excluded"]:
        ref = row["region_id"]
        b = candidates[ref]
        region = page["cr"][ref]
        if (region.get("margin_asset") and any(v["t"] == "title_block" for v in cards)
                or region.get("embedded_in") in missing_refs):
            continue
        tile = sample(ink, b)
        if (
            tile.size
            and 0.02 < tile.mean() / 255 < 0.98
            and not any(intersection(v["core_bbox"], b) > 0.7 * area(b) for v in cards)
            and not _covered_container(page["cr"][ref], cards, ink)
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
                for x, y, u, v in segments
                if (abs(u-x) <= 2 or abs(v-y) <= 2)
                and max(abs(u-x), abs(v-y)) >= .5 * min(cluster[2]-cluster[0], cluster[3]-cluster[1])
            )
            >= 3
        ):
            stamps = [i for i, v in enumerate(cards) if v["t"] == "title_block" and
                      min(cluster[2],v["bbox"][2]) > max(cluster[0],v["bbox"][0])]
            issue("clipped" if len(stamps)==1 else "missing", cluster, stamps if len(stamps)==1 else ())
    linked = defaultdict(list)
    for i, card in enumerate(cards):
        b, c = card["bbox"], card["core_bbox"]
        for r in card["ev"]:
            linked[r].append(i)
        if card["t"] == "unknown" or (
            card["t"] == "technical_3d" and not _has_oblique_edge(c, segments)
        ):
            issue("classification", b, [i])
        if intersection(c, b) < area(c):
            outer = union([c, b])
            if intersection(c, b):
                repairs.append(dict(index=i, before=b, after=outer))
                card["bbox"] = b = list(outer)
            else:
                issue("clipped", outer, [i])
        assigned = [candidates[x] for x in card["cr"]]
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
        if len(indices) > 1 and measurement(r["text"]) and not any(
            intersection(cards[i]["bbox"], q) == area(q) for i in indices
        ):
            issue("association", q, indices)
        if len(indices) == 1:
            i = indices[0]
            b = cards[i]["bbox"]
            if intersection(b, q) < area(q):
                issue("association", q, [i])
        if not indices and not measurement(r["text"]) and any(ch.isalpha() for ch in r["text"]):
            if r["id"] in page.get("titles", ()) or r["text"].startswith("# "):
                if sample(ink, q).any():
                    issue("missing", q)
            continue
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
        # A partial overlap of a number and a view is itself a clipping signal.
        import cv2

        x, y, u, v = map(round, q)
        if close and (
            any(intersection(q, cards[i]["bbox"]) for i in close)
            or any(cv2.clipLine((x, y, u - x + 1, v - y + 1), tuple(s[:2]), tuple(s[2:]))[0]
                   for s in segments)
        ):
            issue("association" if len(close) > 1 else "clipped", q, close)
    for (i, u), (j, v) in combinations(enumerate(cards), 2):
        a, b = u["core_bbox"], v["core_bbox"]
        if _duplicate(u,v):
            issue("duplicate", union([a, b]), [i, j])
        elif (
            role(u) == role(v) == "Product View"
            and not intersection(a, b)
            and not (u["ev"] and v["ev"])
            and not gutter(ink, a, b)
            and continuing(segments, a, b)
        ):
            issue("split", union([a, b]), [i, j])
    # A number already covered by a local conflict must not trigger a second
    # verification of the entire background image.
    for ref in sorted(claimed):
        covered = _covered_container(page["cr"][ref], cards, ink, signals)
        if covered is False or (ref in disputed and covered is None):
            issue("missing", candidates[ref], refs=[ref])
    if not signals:
        repairs.extend(protect_edges(cards, gray, input_size))
    return signals, repairs, unresolved_labels(ink, page, cards)


def zones(sheet, page, signals):
    """Only an explicit signal authorizes editing an island. Candidate IDs are context."""
    groups = []
    for reason, b, indices, refs in signals:
        group = dict(box=b, indices=set(indices), refs=set(refs), reasons={reason})
        for match in list(groups):
            if match["indices"] & group["indices"] or (
                not indices and not match["indices"] and group["refs"] & match["refs"]
            ):
                groups.remove(match)
                group["box"] = union([group["box"], match["box"]])
                for k in ("indices", "refs", "reasons"):
                    group[k].update(match[k])
        groups.append(group)
    for n, g in enumerate(groups, 1):
        indices = sorted(g["indices"])
        for i in indices:
            v = sheet["islands"][i]
            g["refs"].update(v["cr"])
            g["box"] = union([g["box"], v["bbox"]])
        scope = {
            "p": page["p"],
            "islands": [sheet["islands"][i] for i in indices],
            "excluded": [x for x in sheet["excluded"] if x["region_id"] in g["refs"]],
        }
        # A conflicting exclusion may concern a region shared by several valid islands.
        # Supply their locations as read-only context without extending the edit scope.
        context = [
            [v["t"], v["core_bbox"]]
            for v in sheet["islands"]
            if not indices and g["refs"].intersection(v["cr"])
        ]
        yield dict(
            z=f"p{page['p']}z{n}",
            p=page["p"],
            indices=indices,
            box=g["box"],
            cr=sorted(g["refs"]),
            reasons=sorted(g["reasons"]),
            before=deepcopy(scope),
            **({"read_only": context} if context else {}),
        )


def unaccounted_drawing(page, ref, cards):
    """A statement alone cannot dismiss linework with its own printed measurements."""
    region = page["cr"][ref]
    if not any(k in {"mistral_graphic_region", "pdf"} for k, _ in region["sources"]):
        return False
    b = region["box"]
    if any(intersection(v["core_bbox"], b) >= .5 * min(area(b), area(v["core_bbox"])) for v in cards):
        return False
    labels = {
        tuple(r["box"]) for r in page["ev"]
        if r["box"] and inside(center(r["box"]), b) and measurement(r["text"])
    }
    return len(labels) >= 2 and any(
        inside((x, y), b) and inside((u, v), b)
        and max(abs(x-u), abs(y-v)) >= .1 * min(b[2]-b[0], b[3]-b[1])
        for x, y, u, v in page.get("vectors", ())
    )


def checked_patch(answer, target, page, frames, outside):
    before = target["before"]["islands"]
    removed = set()
    for row in answer.get("removed", ()):
        index = row["index"]
        if (
            type(index) is not int
            or not 1 <= index <= len(before)
            or index in removed
            or not row["why"].strip()
        ):
            raise ValueError("invalid removal reason or index")
        removed.add(index)
    patch = deepcopy(answer["patch"])
    local = dict(page, cr={k: page["cr"][k] for k in target["cr"]}, ev=target["evidence"])
    validate(patch, local, frames, correction=True)
    after = patch["islands"]
    locate(after, page)
    retained = [v for i, v in enumerate(before, 1) if i not in removed]
    if len(after) < len(retained):
        raise ValueError("island removed without explanation")
    if after and target.get("raster"):
        from io import BytesIO
        from PIL import Image
        from agents.detection_coordinates import PixelMap
        with Image.open(BytesIO(target["raster"])) as raster:
            transform = PixelMap(page["size"], raster.size)
            gray = raster.convert("L")
            if gray.getextrema()[0] < 245:
                for v in after:
                    if v["t"] in {"material_sample", "render", "photograph"}:
                        continue
                    b = transform.box(v["core_bbox"], enclosing=True)
                    if gray.crop(b).getextrema()[0] >= 253:
                        raise ValueError("empty corrected core")
    if any(unaccounted_drawing(page, row["region_id"], after + outside) for row in patch["excluded"]):
        raise ValueError("correction discards a measured drawing")
    if before and not after and not patch["excluded"]:
        raise ValueError("empty correction discards existing evidence")
    for index in removed:
        old = before[index-1]["core_bbox"]
        if not any(intersection(old, v["core_bbox"]) >= .5 * min(area(old), area(v["core_bbox"]))
                   for v in after + outside) and any(
            unaccounted_drawing(page, ref, after + outside) for ref in before[index-1].get("cr", ())
        ):
            raise ValueError("removal loses a measured drawing")
    for original, replacement in zip(retained, after):
        a, b = original["core_bbox"], replacement["core_bbox"]
        if 2 * intersection(a, b) < min(area(a), area(b)):
            raise ValueError("correction loses original location")
    if {r for v in before for r in v["ev"]} - {r for v in after for r in v["ev"]}:
        raise ValueError("correction loses linked evidence")
    if {r["region_id"] for r in patch["excluded"]} & {r for v in outside for r in v["cr"]}:
        raise ValueError("correction excludes shared candidate")
    for v in after:
        if not intersection(target["box"], v["core_bbox"]):
            raise ValueError("out of scope correction")
        if any(_duplicate(other,v) for other in outside):
            raise ValueError("correction takes a neighboring island")
    return patch


def apply_checks(sheet, page, frames, targets, answers, failures):
    """Apply each validated zone independently. Never infer deletion from an omission."""
    by_zone = {answer["z"]: answer for answer in answers}
    kept = dict(enumerate(sheet["islands"]))
    extra = []
    excluded = {row["region_id"]: row for row in sheet["excluded"]}
    for target in targets:
        answer = by_zone.get(target["z"])
        if answer is None:  # Transport or schema failure was recorded by the caller.
            continue
        try:
            if not answer["why"].strip():
                raise ValueError("no visual reason")
            if answer["action"] == "no_mistake":
                if "missing" in target["reasons"] and any(
                    unaccounted_drawing(page, ref, sheet["islands"]) for ref in target["cr"]
                ):
                    raise ValueError("measured drawing still uncovered")
                if not target["indices"]:
                    for ref in target["cr"]:
                        if not any(ref in v["cr"] for v in sheet["islands"]):
                            excluded.setdefault(ref, dict(region_id=ref, why=answer["why"]))
                continue
            outside = [v for i, v in kept.items() if i not in target["indices"]] + extra
            patch = checked_patch(answer, target, page, frames, outside)
        except ValueError as exc:
            failures.append(dict(p=page["p"], z=target["z"], reason=str(exc)))
            continue
        for i in target["indices"]:
            del kept[i]
        for ref in target["cr"]:
            excluded.pop(ref, None)
        extra.extend(patch["islands"])
        excluded.update((row["region_id"], row) for row in patch["excluded"])
    return dict(p=sheet["p"], islands=[*kept.values(), *extra], excluded=list(excluded.values()))
