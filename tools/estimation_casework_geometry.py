"""Match labelled axonometric casework assemblies to orthographic shell boundaries."""

from collections import defaultdict
from copy import deepcopy
from itertools import combinations
import re
from use_cases.cycle_facts.units import DEPTH_UNITS as _DEPTH_UNITS, LENGTH as _LENGTH

from tools.estimation_orthographic_geometry import overlap
from tools.probe_cb_block_boundaries import connected_views, envelope, rectangular


def only(values):
    return values[0] if len(values) == 1 else None


def axis_pixels(view, reading):
    size = view["width" if reading["axis"] == "x" else "height"]
    return tuple(value * size / 1000 for value in reading["bounds"])


def isotropic_scale(view, printed):
    anchors = printed[view["view_id"]]
    if not anchors:
        return None
    source = max(anchors, key=lambda row: row["value_mm"])
    low, high = axis_pixels(view, source)
    scale = source["value_mm"] / (high - low)
    consistent = [
        row for row in anchors
        if abs(scale * (axis_pixels(view, row)[1] - axis_pixels(view, row)[0]) / row["value_mm"] - 1) <= .035
    ]
    return (scale, source) if len(consistent) >= max(1, .7 * len(anchors)) else None


def measure(view, axis, ends, names, ids, printed, span, bind_dimension):
    boundary = span(view, axis, ends, *names, ids)
    value = bind_dimension(boundary, printed)
    if value["value_mm"] is not None:
        return value
    anchors = printed[view["view_id"]]
    if any(row["axis"] == axis and all(abs(a - b) <= 3 for a, b in zip(row["bounds"], boundary["bounds_1000"]))
           for row in anchors):
        return value
    calibration = isotropic_scale(view, printed)
    if not calibration:
        return value
    scale, source = calibration
    return {**boundary, "method": "scaled_projection", "value_mm": round(scale * (ends[1] - ends[0]) / 5) * 5,
            "sources": [source]}


def align_views(views, projections, source_vid, observations):
    connected = connected_views(source_vid, observations)
    return {role: [view for vid, view in views.items() if vid in connected and projections[vid] == role]
            for role in ("Front elevation", "Side view", "Section", "Top view")}


def printed_bays(view, printed):
    """Bind horizontal labels to a pair of tall shell edges in the same elevation."""
    tall = [face for face in view["candidates"] if face["bbox"][3] - face["bbox"][1] >= .35 * view["height"]
            and face["bbox"][2] - face["bbox"][0] <= .025 * view["width"]]
    result = []
    for source in printed[view["view_id"]]:
        if source["axis"] != "x":
            continue
        left, right = axis_pixels(view, source)
        if right - left < .12 * view["width"]:
            continue
        sides = []
        for edge in (left, right):
            picks = sorted((abs(x - edge), face["id"], x, face)
                           for face in tall for x in face["bbox"][::2] if abs(x - edge) <= .005 * view["width"])
            if not picks:
                break
            sides.append(picks[0])
        if len(sides) != 2:
            continue
        _, _, low, first = sides[0]
        _, _, high, last = sides[1]
        a, b = first["bbox"], last["bbox"]
        if abs(a[1] - b[1]) <= 2 and abs(a[3] - b[3]) <= 2:
            result.append({"bbox": (low, min(a[1], b[1]), high, max(a[3], b[3])),
                           "ids": [first["id"], last["id"]], "source": source})
    return sorted(result, key=lambda row: row["bbox"][0])


def matched_plan_bays(plan, bays, printed):
    calibration = isotropic_scale(plan, printed)
    if not calibration:
        return None
    scale, _ = calibration
    candidates = [c for c in plan["candidates"] if rectangular(c) and
                  c["bbox"][2] - c["bbox"][0] > 1.6 * (c["bbox"][3] - c["bbox"][1])]
    matches = []
    for faces in combinations(sorted(candidates, key=lambda row: row["bbox"][0]), len(bays)):
        if any(abs(a["bbox"][1] - b["bbox"][1]) > 2 or abs(a["bbox"][3] - b["bbox"][3]) > 2
               for a, b in zip(faces, faces[1:])):
            continue
        if all(abs((face["bbox"][2] - face["bbox"][0]) * scale / bay["source"]["value_mm"] - 1) <= .06
               for face, bay in zip(faces, bays)):
            matches.append(faces)
    return only(matches)


def lower_band(view, top, horizontal):
    """Use the repeated shell faces directly below the known tier boundary."""
    left, right = horizontal
    eligible = [face for face in view["candidates"] if rectangular(face)
                and abs(face["bbox"][1] - top) <= 2
                and face["bbox"][3] - top > .06 * view["height"]
                and overlap((left, right), face["bbox"][::2]) >= .6 * (face["bbox"][2] - face["bbox"][0])]
    groups = defaultdict(list)
    for face in eligible:
        groups[round(face["bbox"][3] / 2) * 2].append(face)
    fits = [faces for faces in groups.values() if len(faces) >= 2 and
            sum(overlap((left, right), face["bbox"][::2]) for face in faces) >= .85 * (right - left)]
    return only(fits)


def return_elevation(view, printed):
    """Find a tall return with a printed overall and lower-tier floor datum."""
    y_dims = [row for row in printed[view["view_id"]] if row["axis"] == "y"]
    if len(y_dims) < 2:
        return None
    overall = max(y_dims, key=lambda row: row["value_mm"])
    top, floor = axis_pixels(view, overall)
    trims = [c for c in view["candidates"] if abs(c["bbox"][1] - top) <= 2 and
             c["bbox"][2] - c["bbox"][0] >= .35 * view["width"] and
             c["bbox"][3] - c["bbox"][1] <= .03 * view["height"]]
    rim = only(trims)
    if rim is None:
        return None
    x0, y0, x1, _ = rim["bbox"]
    choices = []
    for source in y_dims:
        tier, datum = axis_pixels(view, source)
        if not (abs(datum - floor) <= 2 and .12 <= source["value_mm"] / overall["value_mm"] <= .45):
            continue
        shell = [c for c in view["candidates"] if abs(c["bbox"][1] - y0) <= 2
                 and abs(c["bbox"][3] - tier) <= 2 and c["bbox"][2] - c["bbox"][0] < .025 * view["width"]
                 and (abs(c["bbox"][2] - x0) <= 2 or abs(c["bbox"][0] - x1) <= 2)]
        if len(shell) != 2:
            continue
        edges = envelope([rim["bbox"], *(c["bbox"] for c in shell)])
        row = lower_band(view, tier, edges[::2])
        if row:
            bottom = max(c["bbox"][3] for c in row)
            plinth = only([c for c in view["candidates"] if abs(c["bbox"][1] - bottom) <= 2
                           and abs(c["bbox"][3] - floor) <= 2 and
                           overlap(edges[::2], c["bbox"][::2]) >= .85 * (edges[2] - edges[0])])
            if plinth:
                choices.append((edges, tier, plinth["bbox"][3], [rim["id"], *(c["id"] for c in shell)],
                                row, plinth["id"], overall, source))
    return only(choices)


def compare_tier_height(measurement, overall, installed):
    if measurement["value_mm"] is None:
        return measurement
    height = overall["value_mm"] - installed["value_mm"]
    if abs(measurement["value_mm"] - height) > max(10, .025 * height):
        return measurement
    return {**measurement, "value_mm": height, "method": "shared_floor_difference",
            "sources": [overall, installed], "projection_check_mm": measurement["value_mm"]}


def corner_casework(roles, candidates, printed, measure_one, axono_box, *, require_return_match=False):
    displays = sorted(roles["drawer_and_pull_out_bay"], key=lambda block: axono_box(block)[0])
    mirrors = roles["mirror_upright"]
    lower = sorted(roles["assumed_lower_frame_split"], key=lambda block: axono_box(block)[0])
    returns = sorted(roles["return_door_band"], key=lambda block: axono_box(block)[1])
    if len(displays) < 2 or len(mirrors) != 1 or len(returns) != 2:
        return {}
    mirror, = mirrors
    centers = [sum(axono_box(row)[::2]) / 2 for row in displays]
    mirror_center = sum(axono_box(mirror)[::2]) / 2
    insert_at = only([i for i, (left, right) in enumerate(zip(centers, centers[1:]), 1)
                      if left < mirror_center < right])
    a, b = (axono_box(block)[::2] for block in returns)
    if insert_at is None or overlap(a, b) < .8 * max(a[1] - a[0], b[1] - b[0]):
        return {}
    front = only(candidates["Front elevation"])
    side = only(candidates["Side view"])
    plan = only(candidates["Top view"])
    if not all((front, side, plan)):
        return {}
    bays = printed_bays(front, printed)
    if len(bays) != len(displays) or any(a["bbox"][2] >= b["bbox"][0] for a, b in zip(bays, bays[1:])):
        return {}
    plan_bays = matched_plan_bays(plan, bays, printed)
    if not plan_bays:
        return {}
    lower_row = lower_band(front, bays[0]["bbox"][3], (bays[0]["bbox"][0], bays[-1]["bbox"][2]))
    if not lower_row:
        return {}
    return_bounds = return_elevation(side, printed)
    if return_bounds is None:
        return {}
    edges, tier, floor, return_ids, return_row, plinth_id, overall, installed = return_bounds
    x0, y0, x1, _ = edges
    scale = isotropic_scale(plan, printed)
    return_scale = isotropic_scale(side, printed)
    if not scale or not return_scale:
        return {}
    plan_return = only([c for c in plan["candidates"] if rectangular(c) and
                        c["bbox"][3] - c["bbox"][1] > 2.5 * (c["bbox"][2] - c["bbox"][0]) and
                        c["bbox"][0] >= plan_bays[-1]["bbox"][2] - 5 and
                        abs((c["bbox"][3] - c["bbox"][1]) * scale[0] /
                            ((x1 - x0) * return_scale[0]) - 1) <= .06])
    if require_return_match and plan_return is None:
        return {}
    left_plan, right_plan = plan_bays[insert_at - 1:insert_at + 1]
    bridge = only([c for c in plan["candidates"] if rectangular(c)
                   and abs(c["bbox"][0] - left_plan["bbox"][2]) <= 5
                   and abs(c["bbox"][2] - right_plan["bbox"][0]) <= 5
                   and abs(c["bbox"][3] - left_plan["bbox"][3]) <= 2
                   and c["bbox"][1] > left_plan["bbox"][1]])
    results = {}
    for block, face, footprint in zip(displays, bays, plan_bays):
        a, t, b, e = face["bbox"]
        ids = face["ids"]
        results[block["id"]] = {
            "width": measure_one(front, "x", (a, b), ("outer left bay side", "outer right bay side"), ids),
            "height": compare_tier_height(measure_one(front, "y", (t, e), ("top of display", "display to lower tier seam"), ids),
                                          overall, installed),
            "depth": measure_one(plan, "y", footprint["bbox"][1::2], ("rear edge", "outer face"), [footprint["id"]]),
        }
    left_bay, right_bay = bays[insert_at - 1:insert_at + 1]
    left, right = left_bay["bbox"][2], right_bay["bbox"][0]
    ids = [left_bay["ids"][1], right_bay["ids"][0]]
    values = {
        "width": measure_one(front, "x", (left, right), ("left edge of centre bay", "right edge of centre bay"), ids),
        "height": compare_tier_height(measure_one(front, "y", bays[0]["bbox"][1::2],
                         ("top of centre bay", "centre bay to lower tier seam"), ids), overall, installed),
    }
    if bridge:
        values["depth"] = measure_one(plan, "y", bridge["bbox"][1::2], ("rear of centre bridge", "face of centre bridge"),
                                      [bridge["id"]])
    results[mirror["id"]] = values

    # Match each lower shell to the upper bays by relative overlap on the
    # common axonometric projection. Their plan depth is not inherited.
    upper = [*displays[:insert_at], mirror, *displays[insert_at:]]
    footprints = [*(b["bbox"][::2] for b in bays[:insert_at]), (left, right),
                  *(b["bbox"][::2] for b in bays[insert_at:])]
    matched = []
    for low in lower:
        coverages = [overlap(axono_box(low)[::2], axono_box(high)[::2]) for high in upper]
        best = max(coverages)
        matched.append([index for index, length in enumerate(coverages) if best and length >= .2 * best])
    if all(indexes and indexes == list(range(indexes[0], indexes[-1] + 1)) for indexes in matched) and (
            [index for indexes in matched for index in indexes] == list(range(len(upper)))):
        lower_limits = [(footprints[indexes[0]][0], footprints[indexes[-1]][1]) for indexes in matched]
        for block, limits in zip(lower, lower_limits):
            members = [c for c in lower_row if overlap(limits, c["bbox"][::2]) >= .6 * (c["bbox"][2] - c["bbox"][0])]
            if not members:
                continue
            shell = envelope(c["bbox"] for c in members)
            ids = [c["id"] for c in members]
            results[block["id"]] = {
                "width": {**measure_one(front, "x", limits, ("outer lower run edge", "assumed split or outer edge"), ids),
                          "ownership_basis": "Planner split projected using aligned upper and lower bays"},
                "height": measure_one(front, "y", shell[1::2], ("upper tier seam", "body bottom above shared plinth"), ids),
            }

    if plan_return:
        top_block, low_block = returns
        upper_result = {
            "width": measure_one(side, "x", (x0, x1), ("first return side", "opposite return side"), return_ids),
            "depth": measure_one(plan, "x", plan_return["bbox"][::2], ("rear return edge", "outer return edge"),
                                 [plan_return["id"]]),
            "height": compare_tier_height(measure_one(side, "y", (y0, tier), ("return upper edge", "tier seam"),
                                                    return_ids), overall, installed),
        }
        if upper_result["width"]["value_mm"] is not None:
            plan_width = measure_one(plan, "y", plan_return["bbox"][1::2], ("near end of return", "far end of return"),
                                     [plan_return["id"]])
            upper_result["width"]["plan_crosscheck"] = plan_width
        shell = envelope(c["bbox"] for c in return_row)
        ids = [c["id"] for c in return_row]
        results[top_block["id"]] = upper_result
        results[low_block["id"]] = {
            "width": measure_one(side, "x", (x0, x1), ("first return side", "opposite return side"), return_ids + ids),
            "height": measure_one(side, "y", shell[1::2], ("tier seam", "body bottom above shared plinth"), ids),
            "installed_height": measure_one(side, "y", (tier, floor), ("tier seam", "floor"), [*ids, plinth_id]),
        }
    return results


def straight_casework(roles, candidates, printed, measure_one, front_counts):
    banks, mirrors = roles["source_labelled_drawer_bank"], roles["mirror_upright"]
    if len(banks) != 1:
        return {}
    front = only(candidates["Front elevation"])
    plan = only(candidates["Top view"])
    if not front or not plan or not printed[plan["view_id"]]:
        return {}
    rows = defaultdict(list)
    for face in front["candidates"]:
        x0, y0, x1, y1 = face["bbox"]
        if rectangular(face) and x1 - x0 >= .12 * front["width"]:
            rows[(round(y0 / 2), round(y1 / 2))].append(face)
    bank_rows = [faces for faces in rows.values() if len(faces) == front_counts.get("drawer")
                 and envelope(f["bbox"] for f in faces)[2] - envelope(f["bbox"] for f in faces)[0] >= .8 * front["width"]]
    if len(bank_rows) < 2:
        return {}
    faces = [face for group in bank_rows for face in group]
    box = envelope(face["bbox"] for face in faces)
    if any(abs(envelope(face["bbox"] for face in group)[0] - box[0]) > 3 for group in bank_rows):
        return {}
    axes = [r for r in printed[plan["view_id"]] if r["axis"] == "x"]
    longest = max(axes, key=lambda r: r["value_mm"], default=None)
    if longest is None:
        return {}
    a, b = axis_pixels(plan, longest)
    plan_parts = [c for c in plan["candidates"] if a - 3 <= c["bbox"][0] < c["bbox"][2] <= b + 3
                  and c["bbox"][2] - c["bbox"][0] <= b - a + 2]
    footprint = envelope(c["bbox"] for c in plan_parts) if plan_parts else None
    if not footprint or abs(footprint[0] - a) > 3 or abs(footprint[2] - b) > 3:
        return {}
    footprint_width = footprint[2] - footprint[0]
    section_count = front_counts["drawer"]
    rim_rows = [[c for c in plan_parts if abs(c["bbox"][edge] - footprint[edge]) <= 2
                 and c["bbox"][3] - c["bbox"][1] <= .08 * (footprint[3] - footprint[1])
                 and c["bbox"][2] - c["bbox"][0] >= .12 * footprint_width] for edge in (1, 3)]
    if not any(len(row) == section_count and sum(c["bbox"][2] - c["bbox"][0] for c in row) >= .9 * footprint_width
               for row in rim_rows):
        return {}
    ids = [c["id"] for c in plan_parts]
    width = measure_one(plan, "x", footprint[::2], ("left end of drawer bank", "right end of drawer bank"), ids)
    depth = measure_one(plan, "y", footprint[1::2], ("rear bank edge", "front bank edge"), ids)
    # Verify the horizontal bank runs between the same number of sections
    # before transferring the printed plan width into this elevation.
    transfer = {**width, "front_view_id": front["view_id"], "front_bounds_px": box[::2],
                "matched_section_count": len(bank_rows[0])}
    height = measure_one(front, "y", box[1::2], ("top edge of drawer bank", "body bottom above plinth"),
                         [c["id"] for c in faces])
    if height["value_mm"] is None and width["value_mm"]:
        height = {**height, "method": "scaled_from_matching_plan_width",
                  "value_mm": round((box[3] - box[1]) * width["value_mm"] / (box[2] - box[0]) / 5) * 5,
                  "sources": width["sources"], "projection_binding": transfer}
    result = {banks[0]["id"]: {"width": width, "depth": depth, "height": height}}
    if len(mirrors) != 1:
        return result  # Independent mirror count cannot invalidate the bank.
    mirror_dimensions = {}
    # A single thin perpendicular projection beside the drawer bank can
    # establish the mounting panel span, but not the thickness of the assembly.
    bank_depth = footprint[3] - footprint[1]
    mounting = []
    for contour in plan["candidates"]:
        left, near, right, far = contour["bbox"]
        panel_width = far - near
        side_gap = max(footprint[0] - right, left - footprint[2])
        if (rectangular(contour) and panel_width >= 5 * (right - left)
                and 0 <= side_gap <= .02 * footprint_width
                and abs(near - footprint[1]) <= .05 * bank_depth
                and far >= footprint[3] + .5 * bank_depth):
            mounting.append(contour)
    panel = only(mounting)
    if panel:
        mirror_dimensions["width"] = measure_one(
            plan, "y", panel["bbox"][1::2], ("near end of perpendicular mounting panel",
                                             "far end of perpendicular mounting panel"), [panel["id"]])
        panel_depth = measure_one(plan, "x", panel["bbox"][::2], ("rear face of mounting panel",
                                  "front face of mounting panel"), [panel["id"]])
        if (panel_depth["value_mm"] and mirror_dimensions["width"]["value_mm"]
                and panel_depth["value_mm"] <= .1 * mirror_dimensions["width"]["value_mm"]):
            mirror_dimensions["depth"] = panel_depth
    section = only(candidates["Section"] + candidates["Side view"])
    if section:
        y_dims = [row for row in printed[section["view_id"]] if row["axis"] == "y"]
        longest = max(y_dims, key=lambda r: r["value_mm"], default=None)
        if longest:
            top, floor = axis_pixels(section, longest)
            known_width = mirror_dimensions.get("width", {}).get("value_mm")
            scale = longest["value_mm"] / (floor - top)
            upright = only([c for c in section["candidates"] if rectangular(c)
                            and abs(c["bbox"][1] - top) <= 2 and c["bbox"][3] - top >= .6 * (floor - top)
                            and known_width and abs(scale * (c["bbox"][2] - c["bbox"][0]) / known_width - 1) <= .035])
            matching_floor = only([c for c in section["candidates"] if abs(c["bbox"][3] - floor) <= 2])
            if upright and matching_floor:
                mirror_dimensions["installed_height"] = measure_one(
                    section, "y", (upright["bbox"][1], matching_floor["bbox"][3]),
                    ("top of mirror mounting panel", "floor datum"), [upright["id"], matching_floor["id"]])
                foot = only([c for c in section["candidates"] if abs(c["bbox"][1] - upright["bbox"][3]) <= 2
                             and all(abs(a - b) <= 2 for a, b in zip(c["bbox"][::2], upright["bbox"][::2]))
                             and abs(c["bbox"][3] - matching_floor["bbox"][1]) <= 2])
                if foot:
                    mirror_dimensions["height"] = measure_one(
                        section, "y", (upright["bbox"][1], foot["bbox"][3]),
                        ("top of mounting panel", "bottom of mounting panel above the floor"),
                        [upright["id"], foot["id"]])
    if mirror_dimensions:
        result[mirrors[0]["id"]] = mirror_dimensions
    return result


def _face_direction(face):
    """Use the longest continuous, nonvertical edge of a facade leaf."""
    points = face["polygon"]
    edges = [(abs(x1 - x0), (y1 - y0) / (x1 - x0))
             for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]])
             if x1 != x0 and abs(y1 - y0) < abs(x1 - x0)]
    return max(edges, default=(0, None))[1]


def _facade_runs(plan, front, view):
    from statistics import median

    contours = {row["id"]: row for row in view["candidates"]}
    leaves = {row["candidate_id"] for row in front["faces"]
              if row["view_id"] == view["view_id"] and row["role"] in
              {"drawer", "hinged_door", "lift_up", "fixed_panel"}}
    runs = []
    for block in plan["blocks"]:
        faces = [contours[cid] for cid in block["appearances"].get(view["view_id"], ()) if cid in leaves]
        if len(faces) < 2:
            continue
        slopes = [_face_direction(face) for face in faces]
        if None in slopes or max(slopes) - min(slopes) > .06:
            continue
        box = envelope(face["bbox"] for face in faces)
        slope = median(slopes)
        matching = [rows for direction, rows in runs if abs(direction - slope) <= .06]
        if len(matching) > 1:
            return []
        row = (block["id"], box[0], box[2] - box[0])
        if matching:
            matching[0].append(row)
        else:
            runs.append((slope, [row]))
    return [rows for _, rows in runs]


def _bounded_facades(views, printed, plan, measure_one):
    """A facade span must match an independently measured plan footprint."""
    scale = isotropic_scale(plan, printed)
    if not scale:
        return {}
    result = {}
    for view in views:
        matches = []
        for line in printed.get(view["view_id"], ()):
            if line["axis"] != "x":
                continue
            low, high = axis_pixels(view, line)
            tolerance = max(3, .08 * (high - low))
            faces = [row for row in view["candidates"] if rectangular(row)
                     and low - tolerance <= row["bbox"][0] < row["bbox"][2] <= high + tolerance
                     and row["bbox"][3] - row["bbox"][1] >= .07 * view["height"]]
            if len(faces) < 2:
                continue
            x0, y0, x1, y1 = envelope(row["bbox"] for row in faces)
            if max(abs(low - x0), abs(high - x1)) > tolerance:
                continue
            footprint_matches = []
            for footprint in plan["candidates"]:
                if not rectangular(footprint):
                    continue
                bounds = footprint["bbox"]
                for axis in ("x", "y"):
                    size = bounds[2] - bounds[0] if axis == "x" else bounds[3] - bounds[1]
                    short = bounds[3] - bounds[1] if axis == "x" else bounds[2] - bounds[0]
                    if size <= 1.6 * short or abs(size * scale[0] / line["value_mm"] - 1) > .07:
                        continue
                    depth_axis = "y" if axis == "x" else "x"
                    depth = measure_one(plan, depth_axis, bounds[1::2] if axis == "x" else bounds[::2],
                                        ("rear footprint edge", "front footprint edge"), [footprint["id"]])
                    if depth.get("method") == "printed_dimension":
                        footprint_matches.append((footprint, axis, depth))
            if len(footprint_matches) != 1:
                continue
            footprint, axis, depth = footprint_matches[0]
            ids = [face["id"] for face in faces]
            width = measure_one(view, "x", (low, high), ("left cabinet edge", "right cabinet edge"), ids)
            if width.get("value_mm") is None:
                continue
            height = measure_one(view, "y", (y0, y1), ("upper cabinet edge", "lower cabinet edge"), ids)
            matches.append((axis, footprint["id"], low, high, {"width": width, "depth": depth, "height": height}))
        if matches:
            result[view["view_id"]] = matches
    return result


def match_facade_runs(plan, front, axono, elevations, top_views, printed, measure_one):
    """Use drawing direction and independent width agreement to resolve whole sections."""
    from itertools import permutations

    runs = _facade_runs(plan, front, axono)
    matches = []
    if len(runs) < 2:
        return {}
    for top_view in top_views:
        independently_bounded = _bounded_facades(elevations, printed, top_view, measure_one)
        options = [rows for rows in independently_bounded.values()
                   if len({row[0] for row in rows}) == 1 and len({row[1] for row in rows}) == len(rows)
                   and all(a[3] <= b[2] for a, b in zip(sorted(rows, key=lambda row: row[2]),
                                                       sorted(rows, key=lambda row: row[2])[1:]))]
        if len(options) != len(runs) or len({rows[0][0] for rows in options}) != len(options):
            continue
        for order in permutations(options):
            if any(len(run) != len(rows) for run, rows in zip(runs, order)):
                continue
            resolved = {}
            for run, rows in zip(runs, order):
                native = sorted(run, key=lambda item: item[1])
                candidates = sorted(rows, key=lambda item: item[2])
                # Allow mirrored views when unique relative widths establish their order.
                orientations = []
                for oriented in (candidates, list(reversed(candidates))) if len(candidates) > 1 else (candidates,):
                    ratios = [section[2] / row[4]["width"]["value_mm"] for section, row in zip(native, oriented)]
                    if max(ratios) <= 1.28 * min(ratios):
                        orientations.append(oriented)
                if len(orientations) != 1:
                    break
                for section, row in zip(native, orientations[0]):
                    resolved[section[0]] = row[4]
            if len(resolved) == sum(map(len, runs)):
                matches.append(resolved)
    return only(matches) or {}


def resolve_casework_group(plan, front, views, projections, printed, observations, *, span, bind_dimension):
    roles = defaultdict(list)
    for block in plan["blocks"]:
        if isinstance(block["appearances"], dict):
            roles[block["basis"]].append(block)
    recognized = [block for group in roles.values() for block in group]
    source = {vid for block in recognized for vid in block["appearances"]}
    if len(source) != 1:
        return {}
    vid, = source
    if projections[vid] != "Axonometric view":
        return {}
    source_view = views[vid]
    contours = {row["id"]: row for row in source_view["candidates"]}
    candidates = align_views(views, projections, vid, observations)
    owned_projections = {role: [view for key, view in views.items() if projections[key] == role]
                         for role in candidates}

    def axono_box(block):
        return envelope(contours[ident]["bbox"] for ident in block["appearances"][vid])

    def measure_one(view, axis, ends, names, ids):
        return measure(view, axis, ends, names, ids, printed, span, bind_dimension)

    if roles["drawer_and_pull_out_bay"]:
        linked = {frozenset((r["group_id_a"], r["group_id_b"])) for r in observations
                  if r["evidence_type"] == "matching_topology"}
        front_view = only([v for key, v in views.items() if projections[key] == "Front elevation"])
        side_view = only([v for key, v in views.items() if projections[key] == "Side view"])
        result = {}
        if front_view and side_view and frozenset((front_view["view_id"], side_view["view_id"])) in linked:
            candidates["Front elevation"] = [front_view]
            candidates["Side view"] = [side_view]
            result = corner_casework(roles, candidates, printed, measure_one, axono_box)
        if not result:
            # The plan must corroborate both elevations when their semantic edge is absent.
            result = corner_casework(roles, owned_projections, printed, measure_one, axono_box,
                                     require_return_match=True)
    else:
        result = straight_casework(roles, candidates, printed, measure_one, front["instance_counts"])
        if not result:
            # The drawer section count and the matching rim on the plan provide the link.
            result = straight_casework(roles, owned_projections, printed, measure_one, front["instance_counts"])
    # This correspondence is reusable when source-labelled sections do not
    # form one of the established whole-object assembly patterns.
    if not result:
        result = match_facade_runs({"blocks": recognized}, front, source_view,
            [view for key, view in views.items() if projections[key] in {"Front elevation", "Side view", "Rear view"}
             and key in printed],
            [view for view in owned_projections["Top view"] if view["view_id"] in printed],
            printed, measure_one)
    unknown = {"value_mm": None, "method": "unresolved", "reason": "No separately bound physical boundary pair"}
    return {bid: {**dict.fromkeys(("width", "depth", "height"), unknown), **values} for bid, values in result.items()}


_CABINET_DEPTH = re.compile(
    r"\b(?:(?:wardrobe|closet|cabinet|carcass)\s+(?:(?:overall|external|total)\s+)?depth"
    r"|depth\s+of\s+(?:the\s+)?(?:wardrobe|closet|cabinet|carcass)"
    r"|עומק\s+(?:(?:חיצוני|כולל)\s+של\s+)?(?:גוף\s+)?ה?ארו(?:ן|נות)"
    r"|глубина\s+(?:шкаф\w*|корпус\w*))\b", re.I,
)


def cabinet_specification_depth(requirements, pages):
    """Bind an explicit text depth to one cabinet on an unambiguous source page."""
    from use_cases.manufacturing_lexicon import lookup

    candidates = []
    for requirement in requirements:
        if requirement["kind"] != "dimension" or requirement["polarity"] != "required":
            continue
        quote, ref = requirement["quote"], requirement["source_ref"]
        page = re.search(r":p(\d+):", ref)
        if not page or int(page[1]) not in pages:
            continue
        normalized = re.sub(r"['\"׳״]", "", quote)
        measure = only(list(_LENGTH.finditer(normalized)))
        if measure is None or len(re.findall(r"\d+(?:[.,]\d+)?", normalized)) != 1:
            continue
        if not _CABINET_DEPTH.search(re.sub(r"[:=]", " ", normalized[:measure.start()])):
            continue
        if re.search(r"\b(?:maximum|minimum|up to|at least|не более|не менее|עד)\b|[<>≤≥]", normalized, re.I):
            continue
        value = float(measure["value"].replace(",", ".")) * _DEPTH_UNITS[measure["unit"].casefold()]
        if not 0 < value <= 10000:
            continue
        concepts = {row["id"] for row in lookup(quote)}
        faces = "part.door" in concepts or bool(re.search(r"\b(?:fronts?|facades?|фасад\w*|двер\w*)\b", quote, re.I))
        includes_fronts = faces and ("qualifier.including" in concepts or bool(
            re.search(r"\b(?:incl\.?|with|включая|вместе с)\b", quote, re.I)))
        candidates.append((value, includes_fronts, ref, quote))
    if not candidates or len({(value, included) for value, included, _, _ in candidates}) != 1:
        return None
    value, included, _, _ = candidates[0]
    return {"value_mm": value, "method": "source_note_dimension", "includes_fronts": included,
            "sources": [{"source_id": ref, "label": quote} for _, _, ref, quote in candidates]}


def _front_carcass_bounds(view, appearance):
    """Look for bands directly bordering the locked facade envelope."""
    left, top, right, bottom = appearance["bbox"]
    width, height = right - left, bottom - top
    upper = []
    sides = [[], []]
    for contour in view["candidates"]:
        if not rectangular(contour):
            continue
        x0, y0, x1, y1 = contour["bbox"]
        if (abs(y1 - top) <= 3 and 0 < y1 - y0 <= .09 * height
                and abs(x0 - left) <= 3 and abs(x1 - right) <= 3):
            upper.append((y0, contour["id"]))
        if y0 <= top + 3 and y1 >= bottom - 3 and 0 < x1 - x0 <= .06 * width:
            if abs(x1 - left) <= 3:
                sides[0].append((x0, contour["id"]))
            if abs(x0 - right) <= 3:
                sides[1].append((x1, contour["id"]))
    left_border, right_border = map(only, sides)
    top_border = only(upper)
    return ((left_border[0] if left_border else left, top_border[0] if top_border else top,
             right_border[0] if right_border else right, bottom),
            [border[1] for border in (left_border, top_border, right_border) if border])


def supplement_casework_geometry(plan, views, projections, printed, readings, *, requirements, shared_pages,
                                 halo_inventory, read_halo, span, bind_dimension):
    """Supplement a single locked cabinet while keeping proved measurements."""
    from use_cases.estimation_cb_geometry_parts import CASEWORK_BASES
    from use_cases.estimation_geometry_scale import corroborated_scale

    cabinet = only([block for block in plan["blocks"] if block["basis"] in CASEWORK_BASES])
    if not cabinet or cabinet["basis"] == "assumed_width_split":
        return
    appearance = only(cabinet["appearances"])
    if not appearance:
        return
    vid = appearance["view_id"]
    view = views[vid]
    current = readings.get(cabinet["id"], {})
    updated = {}
    if (current.get("depth", {}).get("value_mm") is None
            and (depth := cabinet_specification_depth(requirements, {v["page"] for v in views.values()} - shared_pages))):
        updated["depth"] = depth
    if (len(plan["blocks"]) == 1 and projections[vid] == "Front elevation"
            and not any(projections[key] in {"Top view", "Side view", "Axonometric view"} for key in views)
            and any(current.get(axis, {}).get("value_mm") is None for axis in ("width", "height"))):
        labels = halo_inventory.get(vid, ())
        if labels:
            spans = printed[vid]
            used_ids = {row["source_id"] for row in spans}
            printed[vid] = [*spans, *(row for row in read_halo(view, labels) if row["source_id"] not in used_ids)]
        values = printed[vid]
        distinct_spans = {(row["axis"], tuple(row["bounds"])) for row in values}
        calibration = corroborated_scale(view, printed) if len(distinct_spans) >= 2 else None
        box, refs = _front_carcass_bounds(view, appearance)
        face_ids = [face for slot in cabinet["positions"] for face in slot]
        for index, (axis, name) in enumerate((("x", "width"), ("y", "height"))):
            if current.get(name, {}).get("value_mm") is not None:
                continue
            ends = box[index::2]
            try:
                boundary = span(view, axis, ends, "first cabinet shell edge", "opposite cabinet shell edge",
                                [*face_ids, *refs])
            except ValueError as exc:
                updated[name] = {"value_mm": None, "method": "unresolved", "reason": str(exc)}
                continue
            value = bind_dimension(boundary, printed)
            if value["value_mm"] is not None:
                updated[name] = value
            elif calibration:
                scale, source = calibration
                updated[name] = {**boundary, "value_mm": round((ends[1] - ends[0]) * scale / 5) * 5,
                                 "method": "scaled_projection", "sources": [source]}
    if updated:
        unknown = {"value_mm": None, "method": "unresolved"}
        readings[cabinet["id"]] = {**dict.fromkeys(("width", "depth", "height"), unknown), **current, **updated}


CRITICAL_GEOMETRY_POLICY = "critical_geometry_v1"
# Preliminary manufacturing norms, never source measurements. Kept together so
# changing a norm cannot make Parts and procurement silently use different sizes.
_PRELIMINARY_CASEWORK_MM = {"depth": 600, "width_per_bay": 600, "height": 760, "tall_height": 2100}


def critical_geometry_instructions():
    """Contextual plausibility directs existing review, never defines source units."""
    return """For each requested axis select the issued node_ref and describe the same assembly
in its orthographic views using projection_bindings with issued view_id and contour_ids.
Keep regions local to that node. Use bbox_px when a native contour is unavailable.
horizontal_axis is your hypothesis about the drawing's x-axis. A return can show width
in a side view. Cross-check it against linked spans, boundaries and dimension chains.
Read ordinary dimension lines by their extension endpoints. A bare numeral needs no
axis word. Keep original values and established units. Review exceptional proportions
in context (review cues, NOT limits). Check for overall dimensions, adjacent parts or
swapped axes before proposing a value. Leave ambiguous bindings open for estimation.
Keep existing supported dimensions and report new evidence only for requested axes.
"""


def critical_geometry_review_reasons(measurements):
    """Broad attention cues for casework, not acceptance ranges or clamps."""
    reasons = {}
    for axis, low, high in (("depth",120,1400),("height",250,3800),("width",200,6000)):
        value = measurements.get(axis, {}).get("value_mm")
        if value and (value < low or value > high):
            reasons[axis] = "Unusual casework proportion: verify object/node meaning, physical axis and source ownership; explicit exceptions are allowed."
    return reasons


def critical_geometry_requests(analyze, geometry):
    """Code selects the nodes/axes whose absence propagates into the cut list."""
    from use_cases.estimation_node_contract import CASEWORK_BASES, critical_axes

    result = []
    for oid, obj in analyze["objects"].items():
        object_geometry = geometry["objects"][oid]
        readings = {b["block_id"]: b for b in object_geometry["blocks"]}
        for block in obj["planner"]["blocks"]:
            if not critical_axes(block) or (block["basis"] == "mirror_upright" and "mirror_faces" in object_geometry):
                continue  # The current geometry contract measures glass separately from the envelope.
            measurements = readings[block["id"]]["measurements"]
            review = critical_geometry_review_reasons(measurements)
            review = {a: msg for a, msg in review.items() if measurements[a].get("method") != "source_note_dimension"}
            for axis, values in readings[block["id"]].get("envelope_conflicts", {}).items():
                review[axis] = f"Conflicting explicit {axis} readings in mm: {values}. Check ownership on this axis."
            missing = [axis for axis in critical_axes(block)
                       if not measurements.get(axis, {}).get("value_mm") or (
                           measurements[axis].get("policy") == CRITICAL_GEOMETRY_POLICY
                           and measurements[axis].get("method") == "construction_assumption"
                           and measurements[axis].get("dimension_proof", {}).get("basis") in {None,"construction_assumption","scaled_projection"})
                       or axis in review]
            if missing:
                from use_cases.estimation_node_contract import node_reference
                result.append({"object_id": oid, "block_id": block["id"], "node_ref":node_reference(oid,block["id"]), "missing_axes": missing,
                               "appearances": block["appearances"], "basis": block["basis"],
                               "object_casework_count": sum(b["basis"] in CASEWORK_BASES | {"shared_drawer_frame"}
                                                            for b in obj["planner"]["blocks"]),
                               "measurements": deepcopy(measurements), "review_reasons": review,
                               "object_context": {key:value for key,value in analyze.get("understanding", {}).get(oid, {}).items()
                                                  if key in {"name","description"}}})
    return result


def finalize_critical_geometry(analyze, geometry, *, resolved=(), source_measurements=()):
    """Finalize one node envelope before final Parts, continuing with honest estimates.

    Source/orthographic geometry is authoritative. Corrective readings are accepted
    by the existing source-note binder. Remaining holes use the owning worktop
    proxy, a compatible same-node context or these versioned preliminary norms.
    No estimate is written into the normalized source inventory.
    """
    from use_cases.estimation_node_contract import CASEWORK_BASES, critical_axes

    known_nodes = {(oid, b["id"]) for oid, obj in analyze["objects"].items() for b in obj["planner"]["blocks"]}
    resolved_by_node = {(r["object_id"], r["block_id"]): r["dimensions"] for r in resolved}
    if not resolved_by_node.keys() <= known_nodes:
        raise ValueError("Critical geometry belongs to a foreign node")
    changed = []
    for oid, obj in analyze["objects"].items():
        object_geometry = geometry["objects"][oid]
        readings = {b["block_id"]: b for b in object_geometry["blocks"]}
        for block in obj["planner"]["blocks"]:
            if not critical_axes(block) or (block["basis"] == "mirror_upright" and "mirror_faces" in object_geometry):
                continue  # The current geometry contract measures glass separately from the envelope.
            bid = block["id"]
            sizes = readings[bid]["measurements"]
            notes = {}
            if block["basis"] in CASEWORK_BASES and len(obj["planner"]["blocks"]) == 1:
                from use_cases.estimation_casework_notes import envelope_notes
                known = {axis: reading.get("value_mm") for axis, reading in sizes.items()}
                known.update({axis: d["mm"] for axis, d in resolved_by_node.get((oid, bid), {}).items()
                              if d.get("mm") and not known.get(axis)})
                notes = envelope_notes(analyze.get("understanding", {}).get(oid, {}).get("source_requirements", ()),
                                       known=known)
            if block.get("wardrobe") and len(obj["planner"]["blocks"]) == 1:
                # Only pass measurements from this wardrobe's locked elevations to final Parts.
                linked = {a["view_id"] for a in block["appearances"]}
                if block.get("interior_layout"):
                    linked.add(block["interior_layout"]["view_id"])
                requirements = analyze.get("understanding", {}).get(oid, {}).get("source_requirements", ())
                evidence = {
                    "wardrobe_height_notes": [row for row in requirements if row.get("kind") == "dimension"],
                    "wardrobe_labels": [r for r in source_measurements
                                        if r["object_id"] == oid and r["view_id"] in linked
                                        and set(r["view_ids"]) == {r["view_id"]}
                                        and r["status"] == "unbound" and r["basis"] == "printed_dimension"
                                        and r.get("property") in {"unknown", "height"} and r.get("normalized_bbox")],
                }
                # New tier evidence can require a second Parts pass even with a complete envelope.
                if any(block.get(k, []) != rows for k, rows in evidence.items()):
                    block.update(evidence)
                    changed.append((oid, bid))
            for axis in critical_axes(block):
                prior = sizes.get(axis, {"value_mm": None, "method": "unresolved"})
                accepted = resolved_by_node.get((oid, bid), {}).get(axis)
                if not accepted and not prior.get("value_mm"):
                    accepted = notes.get(axis)
                if prior.get("value_mm"):
                    if not (accepted and prior.get("policy") == CRITICAL_GEOMETRY_POLICY
                            and prior.get("method") == "construction_assumption"):
                        continue
                    from use_cases.cycle_facts.registry import select_dimension
                    from use_cases.estimation_cb_geometry_parts import geometry_dimension
                    selected, conflict = select_dimension(geometry_dimension(prior), accepted)
                    if selected is not accepted:
                        continue
                    if (any(source.get("scale_assumption") for source in prior.get("sources", ()))
                            and abs(accepted["mm"] - prior["value_mm"]) > max(20, .15 * prior["value_mm"])):
                        continue  # A source caption does not overrule a conflicting owned footprint.
                if accepted and accepted.get("mm"):
                    sizes[axis] = {**deepcopy(accepted.get("projection_measurement", {})),
                                   "value_mm": accepted["mm"], "method": accepted["basis"],
                                   "sources": [{"source_id": ref} for ref in accepted.get("refs", ())],
                                   "dimension_proof": deepcopy(accepted),
                                   **{key: accepted[key] for key in ("reason", "policy", "owner") if key in accepted}}
                else:
                    source = sizes.get("depth_proxy", {}) if axis == "depth" else {}
                    proxy = source.get("value_mm")
                    if proxy and proxy > 40:
                        value = min(600, proxy - 20)
                        reason = "Owning worktop footprint less 20 mm clearance, capped at 600 mm."
                        refs = deepcopy(source.get("sources", []))
                    else:
                        bays = max(1, len(block.get("positions", ())))
                        value = (_PRELIMINARY_CASEWORK_MM["width_per_bay"] * bays if axis == "width" else
                                 _PRELIMINARY_CASEWORK_MM["tall_height" if block["basis"] in {"tall_stack_candidate", "mirror_upright"}
                                                          else "height"] if axis == "height" else
                                 _PRELIMINARY_CASEWORK_MM["depth"])
                        reason = (f"Preliminary cabinet {axis} norm" +
                                  (f", {bays} visible bays at 600 mm" if axis == "width" else "") +
                                  ". No uniquely bound source dimension after linked-view review.")
                        refs = []
                    sizes[axis] = {"value_mm": value, "method": "construction_assumption", "sources": refs,
                                   "reason": reason, "policy": CRITICAL_GEOMETRY_POLICY,
                                   "owner": {"object_id": oid, "block_id": bid, "axis": axis},
                                   "unresolved_source": deepcopy(prior)}
                if (oid, bid) not in changed:
                    changed.append((oid, bid))
    return changed
