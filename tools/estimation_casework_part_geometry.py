"""Measure verified part rows on the orthographic projection of a casework block."""

from collections import defaultdict

import pymupdf

from tools.estimation_block_geometry import bind_dimension, span
from tools.estimation_casework_geometry import axis_pixels, measure
from tools.probe_cb_block_boundaries import envelope, rectangular
from use_cases.estimation_cb_geometry_parts import derived, equal_drawer_run, geometry_dimension, plinth_runs


def _bounds(reading, view, axis):
    size = view["width" if axis == "x" else "height"]
    return [value * size / 1000 for value in reading["bounds_1000"]]


def _rows(view, box):
    left, top, right, bottom = box
    rows = []
    for contour in sorted(view["candidates"], key=lambda c: c["bbox"][1]):
        a, b, c, d = contour["bbox"]
        if (left - 5 <= a < c <= right + 5 and top - 2 <= b < d <= bottom + 2
                and c - a >= .10 * (right - left) and rectangular(contour)):
            row = next((group for group in rows if abs(b - group[0]["bbox"][1]) <= 1.25
                        and abs(d - group[0]["bbox"][3]) <= 1.25), None)
            if row is None:
                rows.append([contour])
            else:
                row.append(contour)
    return [sorted(row, key=lambda c: c["bbox"][0]) for row in rows]


def _full_row(row, count, box):
    left, _, right, _ = box
    tolerance = max(6, .045 * (right - left))
    return (len(row) == count and abs(row[0]["bbox"][0] - left) <= tolerance
            and abs(row[-1]["bbox"][2] - right) <= tolerance
            and all(abs(a["bbox"][2] - b["bbox"][0]) <= 4 for a, b in zip(row, row[1:])))


def _equal_bay_width(view, width, row, bounds):
    """Derive a nominal width from a dimensioned opening and its equal bays."""
    if (len(row) < 2 or width.get("method") != "printed_dimension"
            or width.get("view_id") != view["view_id"] or width.get("axis") != "x"
            or not _full_row(row, len(row), bounds)):
        return None
    spans = [contour["bbox"][2] - contour["bbox"][0] for contour in row]
    if max(spans) > 1.06 * min(spans):
        return None
    source = {**width, "contour_ids": [*width.get("contour_ids", ()), *(c["id"] for c in row)]}
    return derived("construction_assumption", [geometry_dimension(source)], lambda mm: mm / len(row),
                   reason="Equal visible bays divide the printed width of this opening.")


def _shallow_drawer_row(rows):
    """Find one shallow operating band between a thin cap and a taller panel."""
    bands = []
    for cap, drawers, lower in zip(rows, rows[1:], rows[2:]):
        a, b, c = (row[0]["bbox"] for row in (cap, drawers, lower))
        height = b[3] - b[1]
        if (abs(a[3] - b[1]) <= 3 and abs(b[3] - c[1]) <= 3
                and a[3] - a[1] < .65 * height and c[3] - c[1] > 2 * height):
            bands.append(drawers)
    return _one(bands)


def _one(rows):
    return rows[0] if len(rows) == 1 else None


def _rectangle_sizes(view, contour, printed):
    a, b, c, d = contour["bbox"]
    return tuple(geometry_dimension(measure(view, axis, ends, names, [contour["id"]], printed, span, bind_dimension))
                 for axis, ends, names in (
                     ("x", (a, c), ("part left edge", "part right edge")),
                     ("y", (b, d), ("part upper edge", "part lower edge")),
                 ))


def casework_plinth_spans(readings, views, printed):
    """Find visible base bands at the bottom edge of measured cabinet bodies."""
    bodies = defaultdict(list)
    for dimensions in readings.values():
        height = dimensions.get("height", {})
        vid = height.get("view_id")
        if (vid not in views or not height.get("bounds_1000")
                or height.get("to") not in {"body bottom above plinth", "body bottom above shared plinth", "lower cabinet edge"}):
            continue
        ids = set(height.get("contour_ids", ()))
        view = views[vid]
        boxes = [c["bbox"] for c in view["candidates"] if c["id"] in ids]
        if boxes:
            left, _, right, _ = envelope(boxes)
            top, bottom = _bounds(height, view, "y")
            bodies[vid].append((left, top, right, bottom))
    appearances = []
    for vid, boxes in bodies.items():
        view = views[vid]
        left, _, right, _ = envelope(boxes)
        tolerance = .12 * (right - left)
        for contour in view["candidates"]:
            a, b, c, d = contour["bbox"]
            if (a < left - tolerance or c > right + tolerance or not rectangular(contour)
                    or not 2 <= d - b <= .25 * (c - a)):
                continue
            if any(min(abs(b - bottom), abs(d - bottom)) <= 2
                   and d - b <= .12 * (bottom - top)
                   and min(c, hi) - max(a, lo) >= .15 * min(c - a, hi - lo)
                   for lo, top, hi, bottom in boxes):
                appearances.append({"view_id": vid, "bbox": contour["bbox"], "contour_id": contour["id"]})
    return [row for row in plinth_runs({"appearances": appearances}, views, printed)
            if row["dimensions"]["length"]["mm"] is not None]


def casework_closure_spans(item, readings, views, printed):
    """Corroborate a leader-bound detached rectangular closure in elevation."""
    shapes = [ref["outline_px"] for ref in item["source_refs"] if ref.get("outline_px")]
    if len(shapes) != 1 or len(shapes[0]) != 4:
        return None
    left, top, right, bottom = envelope((x, y, x, y) for x, y in shapes[0])
    if bottom - top <= 0:
        return None
    ratio = (right - left) / (bottom - top)
    by_view = defaultdict(list)
    for values in readings.values():
        width, height = values.get("width", {}), values.get("height", {})
        vid = height.get("view_id")
        if (vid in views and vid == width.get("view_id") and height.get("bounds_1000")
                and width.get("bounds_1000") and width.get("value_mm") and height.get("value_mm")):
            by_view[vid].append((*_bounds(width, views[vid], "x"), _bounds(height, views[vid], "y")[0]))
    matches = []
    for vid, bounds in by_view.items():
        view = views[vid]
        upper = min(top for _, _, top in bounds)
        for contour in view["candidates"]:
            a, b, c, d = contour["bbox"]
            if (rectangular(contour) and 8 < upper - d <= .3 * view["height"]
                    and .70 * ratio <= (c - a) / (d - b) <= 1.40 * ratio
                    and any(min(c, hi) - max(a, lo) >= .8 * (c - a) for lo, hi, _ in bounds)):
                matches.append((view, contour))
    return _rectangle_sizes(*matches[0], printed) if len(matches) == 1 else None


def _native_lines(pdf, view):
    page = pdf[view["page"] - 1]
    clip = pymupdf.Rect(*(n * (page.rect.width if i % 2 == 0 else page.rect.height)
                         for i, n in enumerate(view["bbox_normalized"])))
    zoom = 1100 / clip.width
    origin = (clip * zoom).irect

    def point(raw):
        p = raw * page.rotation_matrix
        return p.x * zoom - origin.x0, p.y * zoom - origin.y0

    for path in page.get_drawings():
        color = path.get("color")
        if not color or max(color) > .2 or path["type"] != "s":
            continue
        for kind, *points in path["items"]:
            if kind == "l":
                yield path["seqno"], path["width"], tuple(map(point, points))


def _upright_mirror_sizes(block, readings, face, views, printed, pdf):
    width, height = readings["width"], readings["height"]
    plan, section = views[width["view_id"]], views[height["view_id"]]
    if (pdf is None or width["axis"] != "y" or not height.get("value_mm")
            or readings.get("depth", {}).get("from") != "rear face of mounting panel"):
        return None
    source = views[face["view_id"]]
    shell = [row["bbox"] for row in source["candidates"]
             if row["id"] in block["appearances"][face["view_id"]] and row["id"] != face["candidate_id"]]
    if not shell or not face.get("bbox_px"):
        return None
    a, b, c, d = face["bbox_px"]
    # A partially visible mounting face is not a reliable scale reference.
    # The plan and section still have independent dimension evidence.
    left, top, right, bottom = envelope(shell)
    height_ratio = (d - b) / (bottom - top) if top <= b < d <= bottom else None
    width_ratio = (c - a) / (right - left) if height_ratio is not None and right - left >= c - a else None

    panel, = (row for row in plan["candidates"] if row["id"] == width["contour_ids"][0])
    plan_matches = []
    for ident, _, (a, b) in _native_lines(pdf, plan):
        if abs(a[0] - b[0]) > 1 or min(abs(a[0] - edge) for edge in panel["bbox"][::2]) > 4:
            continue
        bounds = sorted((a[1], b[1]))
        if bounds[0] < 0 or bounds[1] > plan["height"] or bounds[1] <= panel["bbox"][3] + 3:
            continue
        if bounds[1] - bounds[0] < .25 * (panel["bbox"][3] - panel["bbox"][1]):
            continue
        boundary = span(plan, "y", bounds, "first end of mirror edge", "last end of mirror edge",
                        [f"pdf-path-{ident}"])
        reading = bind_dimension(boundary, printed)
        if (reading["value_mm"] and reading["value_mm"] < width["value_mm"]
                and (width_ratio is None or abs(reading["value_mm"] / width["value_mm"] - width_ratio) <= .08)):
            plan_matches.append(reading)
    mirror_width = _one(plan_matches)
    if not mirror_width:
        return None

    top, bottom = _bounds(height, section, "y")
    shell_ids = set(height["contour_ids"])
    left, _, right, _ = envelope(c["bbox"] for c in section["candidates"] if c["id"] in shell_ids)
    dimensions = [r for r in printed[section["view_id"]] if r["axis"] == "y"]
    section_matches = []
    for contour in section["candidates"]:
        a, b, c, d = contour["bbox"]
        if not (rectangular(contour) and top < b < d < bottom
                and min(abs(c - left), abs(a - right)) <= 2):
            continue
        pair = [_one([r for r in dimensions if abs(r["bounds"][0] * section["height"] / 1000 - end) <= 2])
                for end in (b, d)]
        if all(pair) and abs(pair[0]["bounds"][1] - pair[1]["bounds"][1]) <= 1:
            size = pair[0]["value_mm"] - pair[1]["value_mm"]
            if (0 < size < height["value_mm"]
                    and (height_ratio is None or abs(size / height["value_mm"] - height_ratio) <= .08)):
                boundary = span(section, "y", (b, d), "top of mirror", "bottom of mirror", [contour["id"]])
                section_matches.append({**boundary, "value_mm": size, "method": "shared_floor_difference",
                                        "sources": pair})
    mirror_height = _one(section_matches)
    if mirror_height:
        return geometry_dimension(mirror_width), geometry_dimension(mirror_height)
    return None


def casework_lighting_span(item, readings, views, printed, pdf):
    """Size a drawn straight lighting route inside its verified plan footprint."""
    depth = readings.get("depth", {})
    vid = depth.get("view_id")
    if vid not in views or len(depth.get("contour_ids", ())) != 1:
        return None
    view = views[vid]
    contour = next((c for c in view["candidates"] if c["id"] == depth["contour_ids"][0]), None)
    if not contour or not rectangular(contour):
        return None
    left, top, right, bottom = contour["bbox"]
    refs = {ref["annotation_id"]: ref for ref in item["source_refs"] if ref["view_id"] == vid and ref.get("tips")}
    if len(refs) != 1:
        return None
    ref, = refs.values()
    tips = [(x, y) for tip in ref["tips"] for x, y in [tip["xy_px"]]
            if left + 2 < x < right - 2 and top + 2 < y < bottom - 2]
    if len(tips) < 2:
        return None
    axis = int(bottom - top > right - left)
    cross = 1 - axis
    along = [p[axis] for p in tips]
    parallel = [p[cross] for p in tips]
    if max(parallel) - min(parallel) > 8 or max(along) - min(along) < 10:
        return None
    at = sum(parallel) / len(parallel)
    extent = contour["bbox"][axis::2]
    paths = defaultdict(list)
    for ident, weight, (a, b) in _native_lines(pdf, view):
        low, high = sorted((a[axis], b[axis]))
        if (extent[0] - 2 <= low < high <= extent[1] + 2 and high - low >= 2
                and abs(a[cross] - b[cross]) <= 1.5 and abs((a[cross] + b[cross]) / 2 - at) <= 5):
            paths[(round(weight, 3), round((a[cross] + b[cross]) / 6) * 3)].append((low, high, ident))
    matches = []
    for segments in paths.values():
        first = min(row[0] for row in segments)
        last = max(row[1] for row in segments)
        if (first <= min(along) and last >= max(along)
                and all(any(a - 5 <= x <= b + 5 for a, b, _ in segments) for x in along)):
            matches.append((first, last, segments))
    match = _one(matches)
    if not match:
        return None
    first, last, segments = match
    measured = geometry_dimension(measure(view, "xy"[axis], (first, last),
                                  ("first visible lighting endpoint", "last visible lighting endpoint"),
                                  [contour["id"]], printed, span, bind_dimension))
    if measured["mm"]:
        return {**measured, "basis": "lighting_route_projection",
                "refs": [*measured["refs"], f'{vid}:{ref["annotation_id"]}',
                         *(f'{vid}:pdf-path-{i}' for i in sorted({row[2] for row in segments}))],
                "reason": "Span of the straight route. Verify strip breaks and wiring at installation."}
    return None


def _face_height_from_side(front_height, depth, front, views, projections, printed, pdf):
    """Match two height levels whose extension lines reach the same depth span."""
    expected = front_height.get("mm")
    depth_mm = depth.get("value_mm")
    if not expected or not depth_mm or pdf is None:
        return None
    matches = {}
    for vid, labels in printed.items():
        view = views.get(vid)
        if (not view or projections.get(vid) not in {"Side view", "Section"}
                or view.get("object_id") != front.get("object_id")):
            continue
        widths = [row for row in labels if row["axis"] == "x" and abs(row["value_mm"] - depth_mm) <= 2]
        if len(widths) != 1:
            continue
        side_depth, = widths
        left, right = axis_pixels(view, side_depth)
        lines = list(_native_lines(pdf, view))
        levels = []
        for row in labels:
            if row["axis"] != "y" or row.get("across") is None:
                continue
            target, datum = axis_pixels(view, row)
            across = row["across"] * view["width"] / 1000
            if left <= across <= right:
                continue
            witnesses = [ident for ident, _, (p, q) in lines
                         for a, b in ((p, q), (q, p))
                         if max(abs(a[1] - target), abs(b[1] - target)) <= 2
                         and left - 2 <= b[0] <= right + 2 and min(a[0], b[0]) <= across <= max(a[0], b[0])]
            if witnesses:
                levels.append((target, datum, row, witnesses[0]))
        for upper, upper_datum, a, first in levels:
            for lower, lower_datum, b, last in levels:
                separation = a["value_mm"] - b["value_mm"]
                if (upper < lower and abs(upper_datum - lower_datum) <= 2
                        and abs(separation - expected) <= .20 * expected):
                    refs = [a["source_id"], b["source_id"], side_depth["source_id"],
                            f"{vid}:pdf-path-{first}", f"{vid}:pdf-path-{last}", *front_height["refs"]]
                    boundary = span(view, "y", (upper, lower), "face upper level", "face lower level", ())
                    measured = geometry_dimension({**boundary, "value_mm": separation,
                                                   "method": "shared_floor_difference", "sources": [a, b, side_depth]})
                    matches[separation] = {**measured, "refs": refs}
    return _one(list(matches.values()))


def source_casework_part_geometry(block, readings, faces, views, printed, *, glazed, panel_t=None, pdf=None,
                                 projections=None):
    """Transfer a uniquely matched component row to the existing Front instances."""
    height = readings.get("height", {})
    width = readings.get("width", {})
    vid = height.get("view_id")
    if vid not in views or not height.get("bounds_1000") or not width.get("value_mm"):
        return {}, None
    view = views[vid]
    top, bottom = _bounds(height, view, "y")
    contours = {row["id"]: row for row in view["candidates"]}
    if width.get("view_id") == vid:
        left, right = _bounds(width, view, "x")
    elif block["basis"] == "source_labelled_drawer_bank" and height.get("contour_ids"):
        left, _, right, _ = envelope(contours[cid]["bbox"] for cid in height["contour_ids"])
    elif block["basis"] == "mirror_upright" and width.get("view_id") in views:
        mirrors = [face for face in faces if face["role"] == "mirror"]
        if len(mirrors) == 1 and (sizes := _upright_mirror_sizes(block, readings, mirrors[0], views, printed, pdf)):
            face, = mirrors
            return {f'{face["view_id"]}:{face["candidate_id"]}': sizes}, None
        return {}, None
    else:
        return {}, None
    bounds = left, top, right, bottom
    rows = _rows(view, bounds)
    by_role = defaultdict(list)
    for face in faces:
        by_role[face["role"]].append(face)
    matches = {}

    def dimensions(a, b, c, d, ids):
        return tuple(geometry_dimension(measure(view, axis, ends, names, ids, printed, span, bind_dimension))
                     for axis, ends, names in (
                         ("x", (a, c), ("part left edge", "part right edge")),
                         ("y", (b, d), ("part upper edge", "part lower edge")),
                     ))

    def bind(role, row, *, width_only=False):
        bay_width = _equal_bay_width(view, width, row, bounds) if role in {"drawer", "hinged_door"} else None
        equal_faces, equal_box = (equal_drawer_run(
            view, printed, [contour["id"] for contour in row], geometry_dimension(width), panel_t,
        ) if role == "drawer" and panel_t is not None else (None, None))
        verified_height = None
        if width_only and projections:
            _, estimate = dimensions(*row[0]["bbox"], [row[0]["id"]])
            verified_height = _face_height_from_side(estimate, readings.get("depth", {}),
                                                     view, views, projections, printed, pdf)
        for face, contour in zip(sorted(by_role[role], key=lambda face: face["bbox_px"][0]), row, strict=True):
            sizes = equal_faces or dimensions(*contour["bbox"], [contour["id"]])
            if bay_width and sizes[0]["basis"] in {"scaled_projection", "unresolved", "construction_assumption"}:
                sizes = (bay_width, sizes[1])
            if width_only and sizes[1]["basis"] in {"scaled_projection", "construction_assumption"}:
                # The recovered row establishes a horizontal division. A
                # separately assigned vertical dimension keeps its own evidence.
                sizes = (sizes[0], verified_height or {**sizes[1], "mm": None, "basis": "unresolved"})
            matches[f'{face["view_id"]}:{face["candidate_id"]}'] = (*sizes, equal_box) if equal_box else sizes

    if block["basis"] == "mirror_upright" and len(by_role["mirror"]) == 1:
        face = _one([c for c in contours.values() if rectangular(c)
                     and left < c["bbox"][0] < c["bbox"][2] < right
                     and top < c["bbox"][1] < c["bbox"][3] <= bottom
                     and c["bbox"][2] - c["bbox"][0] >= .7 * (right - left)
                     and c["bbox"][3] - c["bbox"][1] >= .7 * (bottom - top)])
        if face:
            bind("mirror", [face])

    drawers = by_role["drawer"]
    drawer_row = None
    width_only = False
    if drawers and all(face.get("bbox_px") for face in drawers):
        drawer_rows = [row for row in rows if _full_row(row, len(drawers), bounds)]
        if block["basis"] == "source_labelled_drawer_bank":
            drawer_row = _shallow_drawer_row(drawer_rows)
            width_only = len(drawer_rows) != 3
        else:
            drawer_row = _one([row for row in drawer_rows if abs(row[0]["bbox"][3] - bottom) <= 3])
        if drawer_row:
            bind("drawer", drawer_row, width_only=width_only)

    doors = by_role["hinged_door"]
    if doors and all(face.get("bbox_px") for face in doors):
        band_bottom = min(c["bbox"][1] for c in drawer_row) if drawer_row and not width_only else bottom
        candidates = [row for row in rows if abs(row[0]["bbox"][3] - band_bottom) <= 3]
        door_row = _one([row for row in candidates if _full_row(row, len(doors), bounds)])
        if not door_row:
            # A compound contour can hide one end face. Require a unique
            # contiguous bank and corroboration by an enclosing source outline.
            inferred = []
            for row in candidates:
                if len(row) != len(doors) - 1 or len(row) < 2 or abs(row[-1]["bbox"][2] - right) > 6:
                    continue
                a, y, _, end = row[0]["bbox"]
                if (not all(abs(p["bbox"][2] - q["bbox"][0]) <= 4 for p, q in zip(row, row[1:]))
                        or not .85 <= (a - left) / (row[0]["bbox"][2] - a) <= 1.15):
                    continue
                witness = _one([c for c in contours.values() if abs(c["bbox"][0] - left) <= 6
                                and abs(c["bbox"][2] - right) <= 6 and abs(c["bbox"][3] - end) <= 3
                                and c["bbox"][1] <= y])
                if witness:
                    inferred.append([{"id": witness["id"], "bbox": (left, y, a, end)}, *row])
            door_row = _one(inferred)
        if door_row:
            bind("hinged_door", door_row)

    if block["basis"] == "return_door_band" and len(by_role["mirror"]) == 1 and doors:
        mirror, = by_role["mirror"]
        visible = [face["bbox_px"] for face in doors if face["view_id"] == mirror["view_id"] and face.get("bbox_px")]
        if mirror.get("bbox_px") and len(visible) == len(doors):
            first, _, last, _ = envelope(visible)
            a, _, c, _ = mirror["bbox_px"]
            ratio = (c - a) / (last - first)
            matched = _one([row for row in contours.values() if rectangular(row)
                            and left < row["bbox"][0] < row["bbox"][2] < right
                            and top <= row["bbox"][1] <= top + .12 * (bottom - top)
                            and .3 * (bottom - top) <= row["bbox"][3] - row["bbox"][1] <= .85 * (bottom - top)
                            and abs((row["bbox"][2] - row["bbox"][0]) / (right - left) - ratio) <= .05])
            if matched:
                bind("mirror", [matched])

    glass_height = None
    shelves = by_role["pull_out_shelf"]
    shelf_ids = {face["candidate_id"] for face in shelves if face["view_id"] == vid}
    for row in rows:
        if not all(c["id"] in shelf_ids for c in row):
            continue
        if bay_width := _equal_bay_width(view, width, row, bounds):
            for contour in row:
                measured, _ = dimensions(*contour["bbox"], [contour["id"]])
                length = measured if measured["basis"] == "printed_dimension" else bay_width
                matches[f'{vid}:{contour["id"]}'] = (length, geometry_dimension(readings["depth"]))
    if glazed and drawer_row and len(shelves) == 2 * len(drawers):
        glass_rows = []
        shelf_rows = []
        for row in rows:
            row = [c for c in row if c["bbox"][2] - c["bbox"][0] >= .45 * (right - left) / len(drawers)]
            if len(row) != len(drawers) or _full_row(row, len(drawers), bounds):
                continue
            end = row[0]["bbox"][3]
            shelf = _one([other for other in rows if _full_row(other, len(drawers), bounds)
                          and abs(other[0]["bbox"][1] - end) <= 2 and other is not drawer_row])
            if shelf and all(c["bbox"][1] < end - 4 for c in row):
                glass_rows.append(row)
                shelf_rows.append(shelf)
        if len(glass_rows) == 2:
            shelf_widths = [_equal_bay_width(view, width, row, bounds) for row in shelf_rows]
            if all(shelf_widths) and len({w["mm"] for w in shelf_widths}) == 1:
                shelf_width = {**shelf_widths[0], "refs": list(dict.fromkeys(
                    ref for w in shelf_widths for ref in w["refs"]))}
                for face in shelves:
                    matches.setdefault(f'{face["view_id"]}:{face["candidate_id"]}',
                                       (shelf_width, geometry_dimension(readings["depth"])))
            if not width_only:
                measurements = [dimensions(*c["bbox"], [c["id"]])[1] for row in glass_rows for c in row]
                values = [size["mm"] for size in measurements]
                if all(values) and max(values) - min(values) <= 5:
                    glass_height = {**measurements[0], "refs": list(dict.fromkeys(
                        ref for size in measurements for ref in size["refs"]))}
    return matches, glass_height


def _mounting_section(width, views, projections, printed):
    """Find the body behind a standing glass panel without measuring to the floor."""
    from tools.estimation_casework_geometry import axis_pixels, isotropic_scale

    matches = []
    for vid, view in views.items():
        if projections[vid] not in {"Side view", "Section"} or not printed.get(vid):
            continue
        longest = max((row for row in printed[vid] if row["axis"] == "y"),
                      key=lambda row: row["value_mm"], default=None)
        if not longest or not (scale := isotropic_scale(view, printed)):
            continue
        top, floor = axis_pixels(view, longest)
        upright = [row for row in view["candidates"] if rectangular(row)
                   and abs(row["bbox"][1] - top) <= 2
                   and abs((row["bbox"][2] - row["bbox"][0]) * scale[0] / width["value_mm"] - 1) <= .04]
        for panel in upright:
            x0, y0, x1, y1 = panel["bbox"]
            footer = _one([row for row in view["candidates"] if rectangular(row)
                           and abs(row["bbox"][1] - y1) <= 2 and 0 <= floor - row["bbox"][3] <= .04 * (floor - top)
                           and max(abs(row["bbox"][0] - x0), abs(row["bbox"][2] - x1)) <= 2])
            if footer:
                values = measure(view, "y", (y0, footer["bbox"][3]), ("mounting top", "mounting bottom"),
                                 [panel["id"], footer["id"]], printed, span, bind_dimension)
                if values["value_mm"]:
                    matches.append(values)
    return _one(matches)


def _registered_mirror_region(face, source_view, obj, readings, views, printed):
    """Locate the glass between registered bays, or inside one co-facing bay."""
    from tools.estimation_casework_geometry import _facade_runs, _face_direction
    from tools.estimation_orthographic_geometry import overlap

    mirror = next((row for row in source_view["candidates"] if row["id"] == face["candidate_id"]), None)
    if not mirror:
        return None
    left, _, right, _ = mirror["bbox"]
    points = mirror["polygon"]
    directions = [(y1 - y0) / (x1 - x0)
                  for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]])
                  if abs(x1 - x0) >= .6 * (right - left) and abs(y1 - y0) < abs(x1 - x0)]
    if not directions:
        return None
    runs = _facade_runs(obj["planner"], obj["front"], source_view)
    matched = []
    for run in runs:
        registered = []
        for bid, x0, extent in sorted(run, key=lambda row: row[1]):
            block = next(row for row in obj["planner"]["blocks"] if row["id"] == bid)
            ids = set(block["appearances"][source_view["view_id"]])
            leaves = {row["candidate_id"] for row in obj["front"]["faces"]
                      if row["view_id"] == source_view["view_id"]
                      and row["role"] in {"drawer", "hinged_door", "lift_up", "fixed_panel"}}
            if not any((slope := _face_direction(row)) is not None
                       and any(abs(direction - slope) <= .06 for direction in directions)
                       for row in source_view["candidates"] if row["id"] in ids & leaves):
                continue
            width, height = (readings.get(bid, {}).get(axis, {}) for axis in ("width", "height"))
            target = views.get(width.get("view_id"))
            if (not target or width.get("method") != "printed_dimension" or height.get("view_id") != target["view_id"]
                    or not width.get("bounds_1000") or not height.get("bounds_1000")):
                continue
            bounds = _bounds(width, target, "x")
            y0, y1 = _bounds(height, target, "y")
            registered.append((x0, x0 + extent, target, bounds, (y0, y1)))
        for first, second in zip(registered, registered[1:]):
            x0, x1 = first[1], second[0]
            if (first[2] != second[2] or x0 >= x1
                    or overlap((x0, x1), (left, right)) < .8 * (right - left)):
                continue
            a, b = sorted((first[3], second[3]))
            lo, hi = a[1], b[0]
            if hi <= lo:
                continue
            target = first[2]
            for row in target["candidates"]:
                x, y, end, bottom = row["bbox"]
                if (rectangular(row) and max(abs(x - lo), abs(end - hi)) <= .10 * (hi - lo)
                        and first[4][0] - 3 <= y < bottom <= first[4][1] + 3 and bottom - y > end - x):
                    matched.append((target, row))
        for start, end, target, (lo, hi), (top, bottom) in registered:
            if overlap((start, end), (left, right)) < .9 * (right - left):
                continue
            expected_width = (right - left) / (end - start) * (hi - lo)
            for row in target["candidates"]:
                x, y, r, b = row["bbox"]
                if (rectangular(row) and lo < x < r < hi and abs(y - top) <= .035 * (bottom - top)
                        and b - y >= 1.5 * (r - x) and b <= bottom
                        and abs((r - x) / expected_width - 1) <= .14):
                    matched.append((target, row))
    distinct = {(view["view_id"], row["id"]): (view, row) for view, row in matched}
    if len(distinct) != 1:
        return None
    return _rectangle_sizes(*next(iter(distinct.values())), printed)


def source_mirror_geometry(obj, views, projections, printed, readings, pdf):
    """Measure glass separately from carcass or backing, keyed by its source face."""
    from use_cases.estimation_cb_parts_coverage import planner_owners

    result = {}
    owners = planner_owners(obj["planner"])
    for block in obj["planner"]["blocks"]:
        if block["basis"] != "mirror_upright":
            continue
        faces = [row for row in obj["front"]["faces"] if row["role"] == "mirror"
                 and owners.get(f'{row["view_id"]}:{row["candidate_id"]}') == {block["id"]}]
        face = _one(faces)
        if not face:
            continue
        ref = f'{face["view_id"]}:{face["candidate_id"]}'
        values = readings.setdefault(block["id"], {})
        width = values.get("width", {})
        sizes = None
        if width.get("value_mm") and width.get("view_id") and values.get("depth", {}).get("from") == "rear face of mounting panel":
            mounting_height = _mounting_section(width, views, projections, printed)
            if mounting_height and isinstance(block["appearances"], dict):
                sizes = _upright_mirror_sizes(block, {**values, "height": mounting_height}, face, views, printed, pdf)
                if sizes:
                    values["height"] = mounting_height
        if not sizes:
            view = views[face["view_id"]]
            if projections[face["view_id"]] in {"Front elevation", "Rear view", "Side view", "Section"}:
                native = next((row for row in view["candidates"] if row["id"] == face["candidate_id"]), None)
                if native and rectangular(native) and printed.get(face["view_id"]):
                    sizes = _rectangle_sizes(view, native, printed)
            elif projections[face["view_id"]] == "Axonometric view":
                sizes = _registered_mirror_region(face, view, obj, readings, views, printed)
        if sizes and all(axis.get("mm") for axis in sizes):
            result[ref] = sizes
            for axis, dimension in zip(("width", "height"), sizes, strict=True):
                if not values.get(axis, {}).get("value_mm"):
                    values[axis] = {"value_mm": dimension["mm"], "method": "construction_assumption",
                                    "sources": [{"source_id": ref} for ref in dimension.get("refs", ())],
                                    "reason": "Estimate backing from its own independently located glass face."}
    return result


def estimate_owned_face_sizes(block, readings, faces, views, measured):
    """Fill only missing recipe inputs from this node's observed proportions.

    These are explicit preliminary construction estimates, not newly printed
    dimensions. Independently measured face parameters always keep priority.
    """
    from use_cases.estimation_cb_geometry_parts import derived
    from use_cases.estimation_object_inventory import source_appearance_boxes
    result = dict(measured)
    width = geometry_dimension(readings.get("width", {"value_mm":None,"method":"unresolved"}))
    height = geometry_dimension(readings.get("height", {"value_mm":None,"method":"unresolved"}))
    depth = geometry_dimension(readings.get("depth", {"value_mm":None,"method":"unresolved"}))
    for face in faces:
        role = face["role"]
        if role not in {"mirror","drawer","hinged_door","pull_out_shelf"}:
            continue
        vid, cid = face["view_id"], face["candidate_id"]
        ref = f"{vid}:{cid}"
        existing = result.get(ref, ())
        if len(existing)>=2 and all(d.get("mm") for d in existing[:2]):
            continue
        if role == "mirror":
            continue  # A mounting panel or carcass span is not evidence of the glass cut size.
        view = views[vid]
        records = source_appearance_boxes(block, views, object_id=view.get("object_id"))
        own = [row for row in records if row["view_id"]==vid]
        contour = next((c for c in view["candidates"] if c["id"]==cid), None)
        if len(own)!=1 or contour is None:
            continue
        box, face_box = own[0]["bbox"], contour["bbox"]
        w = (face_box[2]-face_box[0])/max(1,box[2]-box[0])
        def vertical_extent(c):
            pts = c["polygon"]
            vertical = [abs(b[1]-a[1]) for a,b in zip(pts,pts[1:]+pts[:1]) if abs(b[0]-a[0])<=2]
            return max(vertical,default=c["bbox"][3]-c["bbox"][1])
        own_ids = own[0].get("contour_ids", ())
        outer = max((vertical_extent(c) for c in view["candidates"] if c["id"] in own_ids),
                    default=box[3]-box[1])
        h = vertical_extent(contour)/max(1,outer)
        face_w = derived("construction_assumption", [width], lambda mm:mm*min(1,w),
                         reason="Estimate this observed face's width proportion within its own assembly.")
        face_h = derived("construction_assumption", [height], lambda mm:mm*min(1,h),
                         reason="Estimate this observed face's vertical proportion within its own assembly.")
        estimates = (face_w,depth if role=="pull_out_shelf" else face_h)
        estimates = tuple(existing[i] if len(existing)>i and existing[i].get("mm") else {
            **d,"basis":"construction_assumption", "reason":d.get("reason") or "Estimate the surface from its owning assembly envelope.",
            "refs":list(dict.fromkeys([*d.get("refs",()),ref]))} for i,d in enumerate(estimates))
        result[ref] = (*estimates, *existing[2:])
    return result
