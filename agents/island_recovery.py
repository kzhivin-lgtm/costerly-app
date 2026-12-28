"""Recover a missing view from independent page geometry before a Discovery retry."""

from collections import defaultdict
from copy import deepcopy
from itertools import groupby
from operator import itemgetter
from typing import NamedTuple

from agents.detection_coordinates import edge_slack, near_contains
from agents.detection_page_fusion import center, inside, measurement, union
from agents.island_checks import _duplicate, page_layers
from agents.island_inventory import area, intersection, validate
from agents.island_layout import _paths, layout_gaps, trace_edges


def _orient(box, axis):
    return (box[1], box[0], box[3], box[2]) if axis else tuple(box)


def _occupied(box, cores):
    return any(inside(center(box), other) or inside(center(other), box) for other in cores)


def _seed(gap, region, page, cores, paths):
    """Grow from real paths. Fall back to a unique stack of equal-span edges."""
    available = {b for b in paths if area(b) and inside(center(b), region)
                 and not any(inside(center(b), core) for core in cores)}
    component = {b for b in available if intersection(b, gap)}
    if component:
        available -= component
        pending = list(component)
        while pending and available:
            part = pending.pop()
            joined = {b for b in available if intersection(b, part)}
            available -= joined
            component.update(joined)
            pending.extend(joined)
        return union(component), "paths", len(component)

    options = []
    for axis in (0, 1):
        groups = defaultdict(set)
        for line in page["vectors"]:
            x, y, u, v = _orient(line, axis)
            if y == v and x != u and inside(center(line), region):
                groups[min(x, u), max(x, u)].add(y)
        for (start, end), levels in groups.items():
            box = _orient((start, min(levels), end, max(levels)), axis)
            if len(levels) >= 2 and intersection(gap, box):
                options.append((len(levels), box))
    if options:
        count, box = max(options)
        if sum(n == count for n, _ in options) == 1:
            return box, "aligned", count
    return None, "ambiguous_or_absent", 0


class _Span(NamedTuple):
    level: int
    start: int
    end: int
    value: int
    ref: str
    label: tuple


def _named_spans(page, core, existing, axis):
    """Bind each exterior number to one unambiguous nearest parallel line."""
    left, top, right, bottom = _orient(core, axis)
    labels = []
    for row in page["ev"]:
        box = row["box"]
        text = row["text"].strip()
        if not box or row.get("suspect") or not text.isascii() or not text.isdecimal():
            continue
        label = _orient(box, axis)
        x, y = center(label)
        if not left <= x <= right or top < y < bottom:
            continue
        if any(inside(center(box), b) for b in existing):
            continue
        try:
            value = int(text)
        except ValueError:
            continue
        if value > 0:
            labels.append((label, value, row["id"]))
    if len(labels) < 3:
        return []
    reach = right - left
    lines = set()
    for line in page["vectors"]:
        x, y, u, v = _orient(line, axis)
        start, end = sorted((x, u))
        if y == v and left <= start < end <= right and (
            top - reach <= y <= top or bottom <= y <= bottom + reach
        ):
            lines.add((y, start, end))
    nearest = defaultdict(list)
    for label, value, ref in labels:
        x = center(label)[0]
        height = label[3] - label[1]
        options = sorted(
            (dist, (y, a, b)) for y, a, b in lines if a < x < b
            and (dist := min(abs(y - label[1]), abs(y - label[3]))) <= height
        )
        if not options or len(options) > 1 and options[1][0] - options[0][0] <= edge_slack(height):
            continue
        nearest[options[0][1]].append((value, ref, label))
    return [_Span(*line, *rows[0]) for line, rows in sorted(nearest.items()) if len(rows) == 1]


def _consistent(parts, total):
    """Require continuous intervals, a separate total and a single drawn scale."""
    length = total.end - total.start
    slack = edge_slack(length)
    if len(parts) < 2 or len({p.ref for p in parts}) != len(parts):
        return False
    if abs(parts[0].start - total.start) > slack or abs(parts[-1].end - total.end) > slack:
        return False
    if any(abs(a.end - b.start) > slack for a, b in zip(parts, parts[1:])):
        return False
    return sum(p.value for p in parts) == total.value and all(
        abs((p.end - p.start) * total.value - length * p.value) <= slack * total.value
        for p in parts
    )


def _chains(page, core, existing):
    for axis in (0, 1):
        _, top, _, bottom = _orient(core, axis)
        spans = _named_spans(page, core, existing, axis)
        for total in spans:
            h, a, b = total[:3]
            if max(top - h, h - bottom) > b - a:
                continue
            slack = edge_slack(b - a)
            interior = (s for s in spans if (h < s.level <= top or bottom <= s.level < h)
                        and a - slack <= s.start < s.end <= b + slack and s.ref != total.ref)
            for _, row in groupby(interior, itemgetter(0)):
                parts = list(row)
                if _consistent(parts, total):
                    edge = union([(a, h, b, h), total.label, *(p.label for p in parts)])
                    yield dict(axis=axis, refs=[p.ref for p in parts] + [total.ref],
                               edge=_orient(edge, axis))


def _notes(page, frames, envelope, core):
    """Preserve independent framed instructions that the larger BBox would hide."""
    extra = []
    for box in frames:
        if not intersection(box, envelope):
            continue
        if not near_contains(envelope, box) or intersection(box, core):
            return None
        text = [r["text"] for r in page["ev"] if r["box"] and inside(center(r["box"]), box)]
        if any(map(measurement, text)) or sum(any(c.isalpha() for c in s) for s in text) < 2:
            return None
        if any(intersection(box, v["bbox"]) for v in extra):
            return None
        extra.append(dict(t="text_notes", bbox=list(box), core_bbox=list(box)))
    return extra


def recover_sheet(page, sheet, layout, image):
    """Return a validated additive proposal or leave the entire page for existing recovery."""
    gaps = layout["initial_gaps"]
    if not gaps or not page.get("vectors"):
        return None
    log = layout["local_recovery"] = dict(applied=False, proposals=[])

    def defer(reason):
        log["reason"] = reason
        return None

    anchors = {}
    existing = [v["core_bbox"] for v in sheet["islands"]]
    excluded = {v["region_id"] for v in sheet["excluded"]}
    bands = {tuple(o["box"]) for o in layout["outlines"] if o["basis"] == "dimension_band"}
    for gap in gaps:
        matches = [key for key, region in page["cr"].items()
                   if inside(center(gap), region["box"])
                   and not (region.get("embedded_in") or region.get("margin_asset"))
                   and any(s[0] != "fusion_text_cluster" for s in region.get("sources", ()))]
        if len(matches) != 1 or matches[0] in anchors:
            return defer("ambiguous_region")
        key = matches[0]
        region = page["cr"][key]["box"]
        if key in excluded or tuple(gap) in bands or _occupied(region, existing):
            return defer("excluded_or_occupied")
        if not near_contains(region, gap):
            return defer("partial_region")
        anchors[key] = (gap, region)

    paths = list(_paths(page["vectors"]))
    trial = deepcopy(sheet)
    frames = None
    used = set()
    for key, (gap, region) in anchors.items():
        core, basis, support = _seed(gap, region, page, existing, paths)
        if not core or support < 2 or not near_contains(core, gap) or not near_contains(region, core):
            return defer("insufficient_shape")
        if _occupied(core, existing):
            return defer("overlapping_core")
        chains = list(_chains(page, core, existing))
        refs = {ref for chain in chains for ref in chain["refs"]}
        if not chains or refs & used:
            return defer("unconfirmed_chain")
        used.update(refs)
        envelope = union([region, core, *(chain["edge"] for chain in chains)])
        if any(intersection(envelope, b) > intersection(region, b) for b in existing):
            return defer("extension_into_neighbor")
        if frames is None:
            gray, _ = page_layers(image, page["size"])
            frames = []
            trace_edges(deepcopy(sheet["islands"]), page, gray, note_frames=frames)
        notes = _notes(page, frames, envelope, core)
        if notes is None:
            return defer("ambiguous_frame")
        view = dict(t="unknown", bbox=list(envelope), core_bbox=list(core))
        for card in [view, *notes]:
            if any(_duplicate(card, prior) for prior in trial["islands"]):
                return defer("duplicate")
            trial["islands"].append(card)
            existing.append(card["core_bbox"])
        log["proposals"].append(dict(region=key, basis=basis, support=support,
                                     core=core, bbox=envelope, chains=chains,
                                     notes=[v["bbox"] for v in notes]))
    if layout_gaps(trial, layout["outlines"]):
        return defer("remaining_gap")
    try:
        validate(trial, page)
    except ValueError:
        return defer("invalid_geometry")
    log["applied"] = True
    return trial
