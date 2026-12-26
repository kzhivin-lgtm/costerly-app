"""Resolve page-pixel envelopes from the drawing and local page geometry."""

import re
from collections import defaultdict

from agents.detection_page_fusion import center, inside, measurement, union
from agents.island_inventory import PRODUCT, area, intersection, locate
from agents.island_layout import _paths, trace_edges


def _strip(ink, box):
    x, y, u, v = map(round, box)
    return ink[y:v, x:u]


def _drawing_core(ink, box, labels, captions=()):
    """Peel an outer dimension band only across a visible break at a drawing edge.

    Scan inwards from each side. A labelled margin, a sparse gutter, and a
    substantial stroke after the gutter are all required. Do not jump across
    a stroke to a second gap, e.g. above a detached shelf.
    """
    import numpy as np

    result = list(box)
    for edge in (3, 1, 0, 2):
        axis = edge % 2
        sign = 1 if edge < 2 else -1

        def depth(q, sign=sign, axis=axis, edge=edge):
            return sign * (center(q)[axis] - result[edge])

        # Remove a standalone caption band first. Its letters can mask the
        # white separator next to a perpendicular dimension line.
        for q in captions:
            thickness = q[axis + 2] - q[axis]
            if not inside(center(q), result) or depth(q) > thickness:
                continue
            tile = _strip(ink, result)
            if q[3 - axis] - q[1 - axis] < tile.shape[axis] / 2:
                continue
            start = max(0, int(depth(q) - thickness / 2))
            end = int(depth(q) + thickness / 2)
            counts = np.count_nonzero(tile, axis=axis)[::sign]
            if counts[:start].any() or not counts[start:end].any():
                continue
            lines = np.flatnonzero(counts[end:] > 0)
            if len(lines) and 3 <= lines[0] <= thickness:
                result[edge] += sign * (end + int(lines[0]) - 2)
        near = [
            q
            for q in labels
            if inside(center(q), result)
            and q[axis + 2] - q[axis] <= q[3 - axis] - q[1 - axis]
            and depth(q) <= 1.5 * (q[axis + 2] - q[axis])
        ]
        if not near:
            continue
        tile = _strip(ink, result)
        span = tile.shape[axis]
        counts = np.count_nonzero(tile, axis=axis)[::sign]
        if span < 10 or not counts.size:
            continue
        # A few crossing leader pixels do not make a gutter a solid line.
        blank = counts <= span * 0.015
        starts = (
            np.flatnonzero(
                (counts[3:] >= span * 0.15) & blank[:-3] & blank[1:-2] & blank[2:-1]
            )
            + 3
        )
        # The printed number itself can have a solid stroke and a blank outer
        # margin. Only consider a boundary inward of the linked label.
        starts = starts[starts > min(depth(q) for q in near)]
        if not len(starts):
            continue
        d = int(starts[0])
        if not any(0 < d - depth(q) <= 3 * (q[axis + 2] - q[axis]) for q in near):
            continue
        removed = int(counts[:d].sum())
        if not removed or removed >= counts[d:].sum() or removed > span * d * 0.20:
            continue
        result[edge] += sign * (d - 2)
    return result


def _recover_image(cards, i, mask):
    """Follow a filled image through pale edges that disappear in the line mask."""
    import cv2

    core = cards[i]["core_bbox"]
    x, y, u, v = core
    seed = ((x + u) // 2, (y + v) // 2)
    if not mask[seed[1], seed[0]]:
        return core
    # Flood fill uses one byte per pixel, independent of the number of photos.
    n, _, _, (l, t, w, h) = cv2.floodFill(mask, None, seed, 128)
    local = mask[t : t + h, l : l + w]
    local[local == 128] = 255
    bounds = (l, t, l + w, t + h)
    if n < 0.45 * w * h or intersection(bounds, core) < 0.6 * max(
        area(core), area(bounds)
    ):
        return core
    if any(
        j != i
        and intersection(bounds, c["core_bbox"]) > intersection(core, c["core_bbox"])
        for j, c in enumerate(cards)
    ):
        return core
    return list(union([core, bounds]))


def _words(text):
    return re.findall(r"\w+", text.casefold())


def _headings(cards, page, ev, linked, repairs):
    """One heading per scope. Explicit local titles stay with their own views."""
    titles = page.get("titles", set()) | {
        r for r, v in ev.items() if v["text"].startswith("# ")
    }
    new = []
    redundant = set()
    for ref in sorted(titles):
        q = ev[ref]["box"]
        if not q:
            continue
        owners = linked[ref]
        headings = [i for i in owners if cards[i]["t"] == "heading"]
        views = [i for i in owners if cards[i]["t"] != "heading"]
        if any(
            cards[i]["t"] in {"title_block", "text_notes", "specification_table"}
            for i in views
        ):
            continue
        words = _words(ev[ref]["text"])
        repeated = len(words) >= 2 and any(
            v["t"] == "text_notes"
            and any(_words(ev[k]["text"]) == words for k in v["ev"])
            for v in cards
        )
        # A single heading above a row of separately labelled swatches
        # introduces the row. Matching individual captions stay local.
        first = cards[views[0]] if views else None
        row = []
        if not first or first["t"] == "material_sample":
            row = [
                i
                for i, v in enumerate(cards)
                if v["t"] == "material_sample"
                and 0 <= v["core_bbox"][1] - q[3] <= q[3] - q[1]
                and any(
                    k not in titles
                    and ev[k]["box"]
                    and ev[k]["box"][1] >= v["core_bbox"][3]
                    for k in v["ev"]
                )
            ]
            if (
                (views and views[0] not in row)
                or not any(
                    cards[i]["core_bbox"][0] <= center(q)[0] <= cards[i]["core_bbox"][2]
                    for i in row
                )
                or any(k in titles and k != ref for i in row for k in cards[i]["ev"])
            ):
                row = []
        if not views and not repeated and len(row) < 2:
            continue
        if not repeated and len(views) == 1 and len(row) < 2:
            # Do not turn an independent heading into a caption by proximity.
            if not headings or any(
                cards[i]["cr"] or cards[i]["ev"] != [ref] for i in headings
            ):
                continue
            if not intersection(first["bbox"], q):
                continue
            redundant.update(headings)
            repairs.append({"reason": "local_caption", "ref": ref, "index": views[0]})
            continue
        for i in views:
            cards[i]["ev"].remove(ref)
        if not headings:
            new.append(
                {
                    "t": "heading",
                    "ev": [ref],
                    "bbox": list(q),
                    "core_bbox": list(q),
                    "cr": [],
                }
            )
        page.setdefault("heading_scopes", {})[ref] = (
            "page" if repeated else [cards[i] for i in (row if len(row) > 1 else views)]
        )
        if views or not headings:
            repairs.append({"reason": "shared_heading", "ref": ref})
    if redundant:
        cards[:] = [v for i, v in enumerate(cards) if i not in redundant]
    cards.extend(new)


def _justified(q, b, core, others, segments):
    if any(inside(center(q), v) and not inside(center(q), core) for v in others):
        return False
    if any(
        (inside(s[:2], q) and inside(s[2:], core))
        or (inside(s[2:], q) and inside(s[:2], core))
        for s in segments
    ):
        return True
    gap = [max(q[k] - b[k + 2], b[k] - q[k + 2], 0) for k in (0, 1)]
    if all(gap) or max(gap) > 2 * min(q[2] - q[0], q[3] - q[1]):
        return False
    # A distant link must not swallow another view in its path.
    grown = union([b, q])
    return not any(
        inside(center(v), grown) and not inside(center(v), b) for v in others
    )


def _label_extent(row, gray, others):
    """Apply the OCR glyph margin only on sides where the ink reaches the label edge."""
    from agents.detection_working_box import padded

    q = row["box"]
    if not q or "<table" in row["text"].lower():
        return q
    tile = _strip(gray, q)
    if not tile.size:
        return q
    edges = (tile[:, :2], tile[:2, :], tile[:, -2:], tile[-2:, :])
    height = min(q[2] - q[0], q[3] - q[1]) / max(1, len(row["text"].splitlines()))
    margin = padded(q, gray.shape, height)["box"]
    result = list(q)
    for k, edge in enumerate(edges):
        if (edge < 195).any():
            enlarged = result.copy()
            enlarged[k] = margin[k]
            if not any(
                intersection(enlarged, c) > intersection(result, c) for c in others
            ):
                result = enlarged
    return result


def _trim_foreign_margin(ink, card, own, foreign):
    """Only trim spill past the last owned pixel when a clear gutter separates it."""
    import numpy as np

    keep = union([card["core_bbox"], *own])
    b = list(card["bbox"])
    for q in foreign:
        if not intersection(q, b) or inside(center(q), keep):
            continue
        for k in (0, 1, 2, 3):
            sign = 1 if k < 2 else -1
            end = keep[k]
            if (end - center(q)[k % 2]) * sign <= 0:
                continue
            region = b.copy()
            region[(k + 2) % 4] = end
            tile = _strip(ink, region)
            cuts = np.flatnonzero(~tile.any(axis=k % 2)[::sign])
            if (
                cuts.size
                and (end - b[k]) * sign > 0
                and cuts[-1] > (center(q)[k % 2] - b[k]) * sign
            ):
                cut = int(cuts[-1])
                # A different annotation or leader in the margin is protected.
                removed = region.copy()
                removed[(k + 2) % 4] = b[k] + sign * cut
                collateral = _strip(ink, removed).copy()
                x, y, u, v = q
                collateral[
                    max(0, y - removed[1]) : max(0, v - removed[1]),
                    max(0, x - removed[0]) : max(0, u - removed[0]),
                ] = 0
                if collateral.any():
                    continue
                b[k] += sign * cut
                break
    return b


def _edge_labels(cards, page, ev, segments):
    """Repair only a local clipped label, an aligned title or a traced callout."""
    linked = defaultdict(list)
    for i, card in enumerate(cards):
        for ref in card["ev"]:
            linked[ref].append(i)
    for k, r in ev.items():
        q = r["box"]
        if not q or linked[k] or not r["text"].strip():
            continue
        title = k in page.get("titles", ()) or r["text"].startswith("# ")
        if title:
            # A caption spanning views is independent. Growing either box to
            # include it would swallow the other view.
            span = [
                i for i, v in enumerate(cards)
                if v["t"] != "heading"
                and 0 <= v["core_bbox"][1] - q[3] <= 2 * (q[3] - q[1])
                and min(q[2], v["core_bbox"][2]) > max(q[0], v["core_bbox"][0])
            ]
            if len(span) > 1:
                linked[k] = span
                for i in span:
                    cards[i]["ev"].append(k)
                continue
        choices = []
        for i, v in enumerate(cards):
            b, core = v["bbox"], v["core_bbox"]
            if v["t"] in {"heading", "title_block", "text_notes", "specification_table"}:
                continue
            # A clipped reading may have its centre just outside the box.
            overlap = intersection(q, b)
            aligned = q[1] >= b[3] or q[3] <= b[1]
            tight = (
                0 <= b[1] - q[3] <= (q[3] - q[1]) / 2
                and (q[0] <= center(core)[0] <= q[2] or core[0] <= center(q)[0] <= core[2])
            )
            # Include a closely aligned caption above or below any drawing.
            aligned_caption = (
                aligned and any(c.isalpha() for c in r["text"])
                and not measurement(r["text"])
                and core[0] <= center(q)[0] <= core[2]
                and max(b[1]-q[3], q[1]-b[3]) <= 2 * (q[3]-q[1])
            )
            caption = aligned and (tight or title or aligned_caption or v["t"] in {"material_sample", "section"})
            if not overlap and not caption and not measurement(r["text"]):
                continue
            if not caption and measurement(r["text"]):
                # A padded OCR box can graze the wrong neighbour. A line that
                # lies entirely inside the OCR box is not a leader to a view.
                leads = any(
                    (inside(s[:2], q) and inside(s[2:], core) and not inside(s[2:], q))
                    or (inside(s[2:], q) and inside(s[:2], core) and not inside(s[:2], q))
                    for s in segments
                )
                if not leads:
                    continue
            others = [u["core_bbox"] for j, u in enumerate(cards) if i != j]
            if _justified(q, b, core, others, segments):
                choices.append(i)
        if len(choices) == 1 or title and len(choices) > 1:
            for i in choices:
                cards[i]["ev"].append(k)
                linked[k].append(i)
    return linked


def _scale_line(box, label, scale):
    """Both readings project onto the same edge, including rotated captions."""
    return any(
        box[k] <= center(scale)[k] <= box[k+2] and box[k] <= center(label)[k] <= box[k+2]
        and abs(center(label)[1-k]-center(scale)[1-k]) <= 2*(label[3-k]-label[1-k])
        for k in (0, 1)
    )


def finish_dimensions(cards, page, windows, gaps):
    """Complete a dimension chain only in the footprint of a reported conflict."""
    if not windows:
        return []
    labels = [r for r in page["ev"] if r["box"]]
    original = [c["bbox"] for c in cards]
    scales = [r["box"] for r in labels if re.fullmatch(r"\s*\d+\s*:\s*\d+\s*", r["text"])]
    repairs = []
    for i, window in windows.items():
        v = cards[i]
        if "reference" in v.get("mods", ()):
            continue
        if v["t"] not in PRODUCT and v["t"] not in {"section", "diagram", "floor_plan", "architectural_plan"}:
            continue
        other = [b for j, b in enumerate(original) if j != i]
        protected = [c["core_bbox"] for j, c in enumerate(cards) if j != i] + list(gaps)
        pending = []
        for row in labels:
            q = row["box"]
            if not inside(center(q), window) or any(inside(center(q), b) for b in original):
                continue
            if re.search(r"(?:^|\s)(\S+)(?:\s+\1){3}(?:\s|$)", row["text"]):
                continue  # Repeated OCR output cannot justify enlarging a view.
            # A short caption may share a line with the printed scale or sit just above it.
            caption = any(ch.isalpha() for ch in row["text"]) and any(
                inside(center(s), window) and _scale_line(original[i], q, s) for s in scales
            )
            if not (measurement(row["text"]) or q in scales or caption):
                continue
            if not any(_justified(q, b, b, (), ()) for b in other):
                pending.append(q)
        b = original[i]
        while pending:
            adjacent = [q for q in pending if _justified(q, b, b, (), ())]
            if not adjacent:
                break
            new = list(union([b, *adjacent]))
            if any(intersection(new, q) > intersection(b, q) for q in protected):
                break
            # Do not enclose unrelated information while extending to an outer row.
            if any(not inside(center(r["box"]), b) and inside(center(r["box"]), new)
                   and r["box"] not in pending for r in labels):
                break
            pending = [q for q in pending if not inside(center(q), new)]
            b = new
        if b != original[i]:
            v["bbox"] = b
            repairs.append(dict(index=i, reason="dimension_edge", before=original[i], after=b))
    if repairs:
        locate(cards, page)
    return repairs


def _complete_paths(cards, index, paths, labels):
    """Keep an entire closed component inside the core of a recovered view."""
    v = cards[index]
    core = v["core_bbox"]
    found = [
        q for q in paths if area(q) and inside(center(q), core)
        and intersection(q, v["bbox"]) == area(q) and intersection(q, core) < area(q)
        and not any(inside(center(t), q) for t in labels)
    ]
    if not found:
        return []
    grown = list(union([core, *found]))
    # OCR padding can touch a drawing. Use the same centre rule as locate
    # for readings, but never extend the overlap with a neighbouring core.
    if any(inside(center(q), grown) and not inside(center(q), core) for q in labels):
        return []
    if any(intersection(grown, c["core_bbox"]) > intersection(core, c["core_bbox"])
           for j, c in enumerate(cards) if j != index):
        return []
    v["core_bbox"] = grown
    return [dict(index=index, reason="closed_path", before=core, after=grown)]


def finish_additions(cards, page, windows, gaps):
    """A new view may cut through the independent contour that triggered its review."""
    fixes = []
    for i, window in windows.items():
        v = cards[i]
        if v["t"] in {"text_notes", "title_block", "heading", "legend", "specification_table"}:
            continue
        core = v["core_bbox"]
        matches = [g for g in gaps if inside(center(g), window) and inside(center(g), core)
                   and inside(center(core), g) and intersection(core, g) >= .95 * area(core)]
        if len(matches) != 1:
            continue
        outline = matches[0]
        # Only follow a matching outline. A small inset in a larger graphic
        # cannot inherit that graphic merely because their centres coincide.
        if not any(min(core[k+2], outline[k+2]) - max(core[k], outline[k])
                   >= .95 * max(core[k+2]-core[k], outline[k+2]-outline[k]) for k in (0, 1)):
            continue
        grown = list(union([outline, core]))
        if grown != core and not any(
            intersection(grown, c["core_bbox"]) > intersection(core, c["core_bbox"])
            for j, c in enumerate(cards) if j != i
        ):
            v["core_bbox"] = grown
            v["bbox"] = list(union([v["bbox"], grown]))
            fixes.append(dict(index=i, reason="missing_outline", before=core, after=grown))
    fixes.extend(finish_dimensions(cards, page, windows, gaps))
    paths = list(_paths(page.get("vectors", ()), closed_only=True))
    # The reported missing outline can stop before the title. Check the
    # printed scale and caption together, independent of the assigned type.
    labels = [r for r in page["ev"] if r["box"]]
    for i in windows:
        v = cards[i]
        if v["t"] not in PRODUCT and v["t"] not in {"section", "diagram", "unknown", "floor_plan", "architectural_plan"}:
            continue
        if paths:
            fixes.extend(_complete_paths(cards, i, paths, [r["box"] for r in labels]))
        b = v["bbox"]
        others = [c["bbox"] for j, c in enumerate(cards) if j != i]
        for row in labels:
            scale = row["box"]
            if inside(center(scale), b) or not re.fullmatch(r"\s*\d+\s*:\s*\d+\s*", row["text"]):
                continue
            words = [r["box"] for r in labels if any(ch.isalpha() for ch in r["text"])
                     and _scale_line(b, r["box"], scale) and not intersection(r["box"], b)]
            if not words:
                continue
            band = union([scale, *words])
            if not _justified(band, b, b, (), ()) or any(_justified(band, q, q, (), ()) for q in others):
                continue
            grown = list(union([b, band]))
            if any(intersection(grown, q) > intersection(b, q) for q in [*others, *gaps]):
                continue
            v["bbox"] = grown
            fixes.append(dict(index=i, reason="scale_caption", before=b, after=grown))
            break
    return fixes


def protect_edges(cards, gray, input_size):
    """Close a raster cut only where a continuous stroke runs into a short gutter."""
    from math import ceil

    import numpy as np

    repairs = []
    if not input_size:
        return repairs
    for index, card in enumerate(cards):
        core = card["core_bbox"]
        b = card["bbox"]
        grown = list(b)
        for edge in range(4):
            axis = edge % 2
            step = ceil(gray.shape[1 - axis] / input_size[axis])
            if step <= 1:
                continue
            sign = 1 if edge >= 2 else -1
            # Only inspect antialiasing at a common core/envelope edge.
            # This is not a limit on the extent of a caption or a leader.
            if b[edge] != core[edge]:
                continue
            lines = gray.T if axis == 0 else gray
            lo, hi = core[1 - axis], core[3 - axis]
            pos = b[edge] - 1 if sign > 0 else len(lines) - b[edge] - 1
            # Check one input pixel for rounding and one on each side for interpolation.
            band = lines[::sign][pos:pos + 3 * step + 1, lo:hi] < 244
            if len(band) < 2:
                continue
            if band[0].mean() < 0.85 and (band[0] & band[1]).mean() <= 0.15:
                continue
            clear = np.flatnonzero(band[1:].mean(axis=1) <= 0.015)
            if not len(clear):
                continue
            candidate = list(grown)
            candidate[edge] += sign * (1 + int(clear[0]))
            if not any(
                intersection(candidate, other["core_bbox"]) > intersection(b, other["core_bbox"])
                for other in cards if other is not card
            ):
                grown = candidate
        if grown != b:
            repairs.append(dict(index=index, reason="edge_stroke", before=b, after=grown))
            card["bbox"] = grown
            card["core_bbox"] = [grown[k] if grown[k] != b[k] else core[k] for k in range(4)]
    return repairs


def refine(cards, page, ink, segments, gray, *, merged=None, note_frames=None):
    """Derive working references on this page and rebuild them after every repair."""
    locate(cards, page)
    ev = {r["id"]: r for r in page["ev"]}
    linked = _edge_labels(cards, page, ev, segments)
    repairs = []
    _headings(cards, page, ev, linked, repairs)
    linked.clear()
    mask = None
    for i, card in enumerate(cards):
        for ref in card["ev"]:
            linked[ref].append(i)
        if card["t"] in {"render", "photograph", "material_sample"}:
            if mask is None:
                import cv2

                mask = cv2.threshold(gray, 244, 255, cv2.THRESH_BINARY_INV)[1]
            core = card["core_bbox"]
            new = _recover_image(cards, i, mask)
            if new != core:
                repairs.append(
                    {"index": i, "reason": "image_edge", "before": core, "after": new}
                )
                card["core_bbox"] = new
                card["bbox"] = list(union([card["bbox"], new]))
        elif card["t"] in PRODUCT:
            core = card["core_bbox"]
            labels = [
                ev[k]["box"]
                for k in card["ev"]
                if ev[k]["box"] and measurement(ev[k]["text"])
            ]
            captions = [
                ev[k]["box"]
                for k in card["ev"]
                if ev[k]["box"] and any(c.isalpha() for c in ev[k]["text"])
                and not measurement(ev[k]["text"])
            ]
            new = _drawing_core(ink, core, labels, captions)
            if new != core:
                repairs.append(
                    {
                        "index": i,
                        "reason": "dimension_band",
                        "before": core,
                        "after": new,
                    }
                )
                card["core_bbox"] = new
    for i, card in enumerate(cards):
        own = []
        others = [v["core_bbox"] for j, v in enumerate(cards) if j != i]
        for ref in card["ev"]:
            q = ev[ref]["box"]
            if not q or len(linked[ref]) != 1:
                continue
            b = card["bbox"]
            if intersection(b, q) < area(q) and not _justified(
                q, b, card["core_bbox"], others, segments
            ):
                continue
            q = _label_extent(ev[ref], gray, others)
            if intersection(b, q) < area(q):
                grown = list(union([b, q]))
                repairs.append(
                    {
                        "index": i,
                        "reason": "linked_label",
                        "ref": ref,
                        "before": b,
                        "after": grown,
                    }
                )
                card["bbox"] = grown
            # A courtesy margin must not force a cut through a neighbour's
            # lettering. The original linked rectangle is always protected.
            own.append(ev[ref]["box"])
        foreign = [
            ev[k]["box"]
            for k, owners in linked.items()
            if len(owners) == 1
            and i not in owners
            and ev[k]["box"]
            and inside(center(ev[k]["box"]), cards[owners[0]]["bbox"])
        ]
        if len(own) == len(card["ev"]) and intersection(
            card["core_bbox"], card["bbox"]
        ) == area(card["core_bbox"]):
            b = _trim_foreign_margin(ink, card, own, foreign)
            if b != card["bbox"]:
                repairs.append(
                    {
                        "index": i,
                        "reason": "foreign_margin",
                        "before": card["bbox"],
                        "after": b,
                    }
                )
                card["bbox"] = b
    repairs.extend(trace_edges(cards, page, gray, merged, note_frames))
    locate(cards, page)
    return repairs
