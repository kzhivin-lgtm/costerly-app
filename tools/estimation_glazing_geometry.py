"""Find a raised glass return connected to the same shelf front in an oblique PDF view."""

from collections import defaultdict
from math import dist
from statistics import median

from tools.estimation_casework_part_geometry import _native_lines


def _return_evidence(contour, lines):
    x0, _, x1, _ = contour["bbox"]
    span = x1 - x0
    if span <= 0:
        return None
    tolerance = max(4, min(9, span * .065))
    polygon = contour["polygon"]
    ends = [min((point for point in polygon if abs(point[0] - x) <= 3), key=lambda point: point[1])
            for x in (x0, x1)]
    separation = ends[1][0] - ends[0][0]
    if separation <= 0:
        return None
    slope = (ends[1][1] - ends[0][1]) / separation

    def edge(start, end, width):
        return next((ident for ident, weight, (a, b) in lines if weight >= .75 * width and (
            (dist(a, start) <= tolerance and dist(b, end) <= tolerance)
            or (dist(b, start) <= tolerance and dist(a, end) <= tolerance))), None)

    candidates = []
    for ident, width, (a, b) in lines:
        for base, back in ((a, b), (b, a)):
            if not any(abs(x - base[0]) <= 1.45 * tolerance and abs(y - base[1]) <= 1.45 * tolerance for x, y in ends):
                continue
            dx, dy = back[0] - base[0], back[1] - base[1]
            if not .12 * span <= abs(dx) <= .85 * span or not .11 <= abs(dy / dx - slope) <= .9:
                continue
            for riser, weight, (p, q) in lines:
                bottom, top = sorted((p, q), key=lambda point: point[1], reverse=True)
                rise = bottom[1] - top[1]
                if (weight < .75 * width or dist(bottom, base) > tolerance
                        or abs(top[0] - bottom[0]) > tolerance * .35 or not .075 * span <= rise <= .4 * span):
                    continue
                front_top = (base[0], base[1] - rise)
                rear_top = (back[0], back[1] - rise)
                upper = edge(front_top, rear_top, width)
                rear = edge(back, rear_top, width)
                if upper is None or rear is None:
                    continue
                across = next((sid for sid, weight, (p, q) in lines if weight >= .75 * width
                    and min(abs(p[0] - front_top[0]), abs(q[0] - front_top[0])) <= tolerance
                    and min(max(p[0], q[0]), x1) - max(min(p[0], q[0]), x0) >= .52 * span
                    and all(abs(y - front_top[1] - slope * (x - front_top[0])) <= tolerance for x, y in (p, q))), None)
                if across is not None:
                    candidates.append((rise, [ident, riser, upper, rear, across]))
    if not candidates:
        return None
    typical_rise = median(candidate[0] for candidate in candidates)
    rise, strokes = min(candidates, key=lambda candidate: abs(candidate[0] - typical_rise))
    return {"return_height_px": round(rise, 2), "shelf_span_px": round(span, 2), "stroke_ids": strokes}


def glazing_return_evidence(pdf, views, projections, targets):
    """Local proof uses geometry and owner IDs. Repeated callouts may corroborate an occluded slot."""
    lines_by_view = {}
    groups = defaultdict(list)
    evidence = {}
    for key, target in targets.items():
        vid = target["view_id"]
        if not target["bbox_px"] or projections.get(vid) not in {"Axonometric view", "Perspective view"}:
            continue
        view = views[vid]
        cid = target["instance_ref"].removeprefix(f"{vid}:")
        contour = next((c for c in view["candidates"] if c["id"] == cid), None)
        if not contour:
            continue
        if vid not in lines_by_view:
            lines_by_view[vid] = list(_native_lines(pdf, view))
        x0, y0, x1, y1 = contour["bbox"]
        margin = .85 * (x1 - x0)
        nearby = [(sid, width, (a, b)) for sid, width, (a, b) in lines_by_view[vid]
                  if any(x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin for x, y in (a, b))]
        if proof := _return_evidence(contour, nearby):
            evidence[key] = {**proof, "view_id": vid, "basis": "native_raised_return"}
        for source in target["sources"]:
            if source.get("annotation_id") and len(source.get("tips", ())) > 1:
                groups[(target["object_id"], target["block_id"], vid, source["annotation_id"])].append(key)
    for (_, _, vid, annotation), keys in groups.items():
        local = [key for key in keys if key in evidence and evidence[key]["basis"] == "native_raised_return"]
        missing = [key for key in keys if key not in evidence]
        if len(local) < 3 or len(missing) != 1:
            continue
        rises = [evidence[key]["return_height_px"] for key in local]
        if max(rises) - min(rises) <= .2 * median(rises):
            evidence[missing[0]] = {"view_id": vid, "basis": "comparable_returns_same_glazing_callout",
                                    "annotation_id": annotation, "corroborating_targets": local}
    return evidence


def reconcile_glazing_construction(targets, reviewed, geometry):
    """Resolve demonstrable depth before choosing a provisional physical recipe."""
    results = {}
    for key in targets:
        row = reviewed.get(key, {"form": "unresolved"})
        proof = geometry.get(key)
        if proof and row["form"] != "box":
            results[key] = {
                "form": "box", "planes": ["front", "back", "left", "right"], "view_ids": [proof["view_id"]],
                "basis": "preliminary_open_rim_on_support",
                "evidence": "A raised depth return rises above the independently identified shelf support. "
                            "Estimate the glazed perimeter as an open rim, with the shelf as the base.",
                "geometry": proof, "review_observation": row,
            }
        else:
            results[key] = {**row, **({"geometry": proof} if proof else {})}
    return results
