"""Resolve Block envelopes against orthographic PDF boundaries and Detection OCR."""

import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

import pymupdf
from use_cases.cycle_facts.geometry import EDGE_TOLERANCE, arrow_tips, path_spans, tick_spans, printed_spans, calibrated_source_spans

from tools.estimation_casework_geometry import resolve_casework_group, supplement_casework_geometry
from tools.estimation_native_islands import NATIVE_CROP_EDGE_MARGIN_PX
from tools.estimation_orthographic_geometry import resolve_orthographic_group
from tools.probe_cb_block_boundaries import rectangular


ELEVATIONS = {"Front elevation", "Rear view", "Side view"}
AUDIT_FILE = "estimation-offline-all-islands-evidence.json"










def validated_view_spans(view, spans):
    """A mistaken OCR digit cannot overrule a corroborated orthographic scale.

    Retain the original source reading in the audit. Never rewrite its digits or
    infer a replacement caption. A conflicting anchor is omitted only when at
    least three independent spans across both axes establish one physical scale.
    """
    from use_cases.estimation_geometry_scale import corroborated_scale
    unique = {(row["axis"], tuple(row["bounds"]), row["value_mm"]) for row in spans}
    calibration = corroborated_scale(view, {view["view_id"]: spans})
    if len(unique) < 3 or {row["axis"] for row in spans} != {"x", "y"} or not calibration:
        return spans, []
    scale, witness = calibration
    kept, rejected = [], []
    for row in spans:
        pixels = (row["bounds"][1] - row["bounds"][0]) * view["width" if row["axis"] == "x" else "height"] / 1000
        if pixels > 0 and abs(row["value_mm"] / pixels / scale - 1) < .045:
            kept.append(row)
        else:
            rejected.append({**row, "reason": "source_dimension_conflicts_with_corroborated_view_scale",
                             "scale_witness": witness["source_id"]})
    return kept, rejected


def close(first, second):
    return abs(first - second) <= EDGE_TOLERANCE


def normalized(view, axis, coordinates):
    size = view["width" if axis == "x" else "height"]
    return [round(value * 1000 / size, 3) for value in coordinates]


def span(view, axis, coordinates, first, last, contours):
    size = view["width" if axis == "x" else "height"]
    start, end = coordinates
    # Native vector extraction retains the narrow margin of the rounded crop.
    # Bring those endpoints into the visible frame before matching dimensions.
    margin = view.get("edge_margin_px", {}).get(axis, NATIVE_CROP_EDGE_MARGIN_PX)
    if not -margin <= start < end <= size + margin:
        raise ValueError("boundary pair must lie in its source Island")
    low, high = normalized(view, axis, (max(0, start), min(size, end)))
    if not 0 <= low < high <= 1000:
        raise ValueError("boundary pair must lie in its source Island")
    return {"view_id": view["view_id"], "page": view["page"], "axis": axis, "bounds_1000": [low, high],
            "from": first, "to": last, "contour_ids": list(dict.fromkeys(contours))}


def project_value(bounds, source):
    a, b = source["bounds"]
    return (bounds[1] - bounds[0]) * source["value_mm"] / (b - a)


def bind_dimension(boundary, printed, *, allow_estimate=False):
    """Verify both endpoints before adopting a printed value."""
    low, high = boundary["bounds_1000"]
    same_axis = [row for row in printed[boundary["view_id"]] if row["axis"] == boundary["axis"]]
    exact = [row for row in same_axis if close(low, row["bounds"][0]) and close(high, row["bounds"][1])]
    if len({row["value_mm"] for row in exact}) == 1:
        source = min(exact, key=lambda row: abs(low - row["bounds"][0]) + abs(high - row["bounds"][1]))
        return {**boundary, "value_mm": source["value_mm"], "method": "printed_dimension", "sources": [source]}
    if not exact and allow_estimate:
        anchors = [row for row in same_axis if row["bounds"][0] <= low + EDGE_TOLERANCE
                   and high <= row["bounds"][1] + EDGE_TOLERANCE]
        if anchors:
            source = min(anchors, key=lambda row: row["bounds"][1] - row["bounds"][0])
            return {**boundary, "value_mm": round(project_value([low, high], source)), "method": "scaled_projection",
                    "sources": [source]}
    return {**boundary, "value_mm": None, "method": "unresolved", "sources": []}


def by_id(view):
    return {row["id"]: row for row in view["candidates"]}


def unique(items):
    return items[0] if len(items) == 1 else None


def horizontal_edges(contour):
    points = contour["polygon"]
    return [(min(a[0], b[0]), (a[1] + b[1]) / 2, max(a[0], b[0]))
            for a, b in zip(points, points[1:] + points[:1])
            if abs(a[1] - b[1]) <= 1 and abs(a[0] - b[0]) > 2]


def common_floor_difference(frame, floor_span, printed, installed):
    """Cross-check the lower block's installed top against the shared floor datum."""
    candidates = [row for row in printed[frame["view_id"]] if row["axis"] == "y"
                  and close(row["bounds"][0], frame["bounds_1000"][0])
                  and close(row["bounds"][1], floor_span["bounds_1000"][1])]
    if len({row["value_mm"] for row in candidates}) != 1 or installed["method"] != "printed_dimension":
        return bind_dimension(frame, printed, allow_estimate=True)
    overall = candidates[0]
    value = overall["value_mm"] - installed["value_mm"]
    projection = project_value(frame["bounds_1000"], overall)
    if value <= 0 or abs(projection - value) > max(10, .02 * value):
        return bind_dimension(frame, printed, allow_estimate=True)
    return {**frame, "value_mm": value, "method": "shared_floor_difference",
            "sources": [overall, *installed["sources"]], "subtract_mm": installed["value_mm"],
            "installed_top_boundary": installed, "projection_check_mm": round(projection)}


def linked_side(views, block, parts):
    """Identify the physical plate, its side profile and the legs from Locator."""
    extension = block.get("supported_top")
    if not extension:
        return None
    vid = extension["view_id"]
    view = views[vid]
    contours = by_id(view)
    attached = contours[extension["attached_side"]]
    _, panel_top, right, panel_bottom = attached["bbox"]
    top_ids = extension["top"]["contour_ids"]
    top_box = extension["top"]["bbox"]
    supports = extension["supports"]
    floor = max(row["bbox"][3] for row in supports)

    # The side of a covered base can be a separate native contour below a
    # continuous upright side profile. A narrower floor rail is the plinth.
    candidates = [row for row in view["candidates"] if row != attached and rectangular(row)
                  and abs(row["bbox"][1] - panel_bottom) <= 2
                  and abs(row["bbox"][2] - right) <= 2 and row["bbox"][3] < floor - 2]
    carcass = unique(candidates)
    if carcass is None:
        return None
    base = carcass["bbox"]
    plinth = unique([row for row in view["candidates"] if rectangular(row)
                    and abs(row["bbox"][1] - base[3]) <= 2 and abs(row["bbox"][3] - floor) <= 2
                    and base[0] < row["bbox"][0] < row["bbox"][2] < base[2]])
    if plinth is None or not any(row["role"] == "plinth" and block["id"] in row.get("attached_block_ids", [])
                                for row in parts):
        return None

    # The physical seating ledge may be joined to the upright in one PDF path.
    # Find the shoulder over the carcass, separated from the tall silhouette.
    ledge = unique([edge for edge in horizontal_edges(attached)
                    if edge[0] <= base[0] + 2 and edge[2] > base[0] + 2
                    and 1 < base[1] - edge[1] < .08 * (base[2] - base[0])])
    upper = unique([edge for edge in horizontal_edges(attached) if abs(edge[1] - panel_top) <= 1])
    if ledge is None or upper is None or abs(upper[2] - right) > 2:
        return None
    return view, attached, carcass, plinth, ledge, upper, top_ids, top_box, supports, floor


def linked_plan(views, projections, printed, side_depth, side_calibration, *, require_attachment=False):
    """Confirm the plan's axes against the visible side footprint."""
    estimated_depth = project_value(side_depth["bounds_1000"], side_calibration)
    matches = []
    for vid, view in views.items():
        if projections[vid] != "Top view":
            continue
        for contour in view["candidates"]:
            if not rectangular(contour):
                continue
            x0, y0, x1, y1 = contour["bbox"]
            for axis in "xy":
                depth_coords, width_coords = ((x0, x1), (y0, y1)) if axis == "x" else ((y0, y1), (x0, x1))
                across = 1 - "xy".index(axis)
                along = 1 - across
                attached = set()
                for neighbor in view["candidates"]:
                    if neighbor["id"] == contour["id"] or not rectangular(neighbor):
                        continue
                    box = neighbor["bbox"]
                    overlap = min(contour["bbox"][across + 2], box[across + 2]) - max(contour["bbox"][across], box[across])
                    if overlap < .8 * (width_coords[1] - width_coords[0]):
                        continue
                    if abs(box[along + 2] - depth_coords[0]) <= 2:
                        attached.add(0)
                    if abs(box[along] - depth_coords[1]) <= 2:
                        attached.add(1)
                depth_edges = ("first tabletop edge", "opposite tabletop edge")
                if attached == {0}:
                    depth_edges = ("attached tabletop edge", "outer tabletop edge")
                elif attached == {1}:
                    depth_edges = ("outer tabletop edge", "attached tabletop edge")
                elif require_attachment:
                    continue
                depth = bind_dimension(span(view, axis, depth_coords, *depth_edges, [contour["id"]]), printed)
                width = bind_dimension(span(view, "y" if axis == "x" else "x", width_coords,
                                            "first lateral tabletop edge", "opposite lateral tabletop edge",
                                            [contour["id"]]), printed)
                if (depth["value_mm"] is not None and width["value_mm"] is not None and
                        abs(depth["value_mm"] - estimated_depth) <= max(10, .02 * estimated_depth)):
                    matches.append((width, depth))
    return unique(matches)


def supported_extension_dimensions(views, projections, printed, bank, extension):
    """Corroborate a supported side extension against the plan and drawer frontage."""
    front = views[bank["view_id"]]
    side = views[extension["view_id"]]
    box = by_id(side)[extension["attached_side"]]["bbox"]
    top = extension["top"]
    floor = max(row["bbox"][3] for row in extension["supports"])
    fw = bind_dimension(span(front, "x", bank["bbox"][::2], "left", "right", [bank["frame"]]), printed)
    side_depth = bind_dimension(span(side, "x", box[::2], "front", "back", [extension["attached_side"]]),
                                printed, allow_estimate=True)
    if not side_depth["sources"]:
        low, high = side_depth["bounds_1000"]
        scales = [row for row in printed[side["view_id"]] if row["axis"] == "x"
                  and row["bounds"][0] <= low + EDGE_TOLERANCE
                  and abs(row["bounds"][1] - high) <= EDGE_TOLERANCE]
        if scales:
            side_depth = {**side_depth, "sources": [max(scales, key=lambda row: row["value_mm"])]}
    top_height = bind_dimension(span(side, "y", (top["bbox"][1], floor), "top", "floor", top["contour_ids"]), printed)
    if (fw["method"] != "printed_dimension" or not side_depth["sources"]
            or top_height["method"] != "printed_dimension"):
        return None
    footprint = span(side, "x", top["bbox"][::2], "attached edge", "outer edge", top["contour_ids"])
    matched = linked_plan(views, projections, printed, footprint, side_depth["sources"][0], require_attachment=True)
    if not matched:
        return None
    width, depth = matched
    # The frontage and plan width must describe the same span, allowing
    # minor inset or overhang between the frame and its cover.
    if abs(width["value_mm"] - fw["value_mm"]) > max(10, .02 * fw["value_mm"]):
        return None
    return {"width": width, "depth": depth, "height": top_height, "host_width": fw}


def source_printed_spans(pdf, views, source_object):
    """Read the same Detection dimensions for a geometry-backed Planner decision."""
    inventory = {row["group_id"]: row["occurrences"] for row in source_object.get("dimension_inventory", ())}
    coordinate = source_object.get("coordinate_dimension_inventory", {})
    result = {}
    for vid, view in views.items():
        page = pdf[view["page"] - 1]
        result[vid] = printed_spans(page, view, inventory.get(vid, []))
        if not result[vid] and coordinate.get(vid):
            result[vid] = printed_spans(page, view, coordinate[vid], fragmented=True)
    return result


def resolve_supported_group(plan, views, projections, printed):
    """Resolve a supported top and the frame/cover construction that it abuts."""
    blocks = plan["blocks"]
    by_basis = defaultdict(list)
    for block in blocks:
        by_basis[block["basis"]].append(block)
    base = unique(by_basis["shared_drawer_frame"])
    back = unique(by_basis["matched_framed_panel"])
    top = unique(by_basis["independently_supported_extension"])
    if not all((base, back, top)):
        return {}
    parts = plan["object_parts"]
    if not any(row.get("envelope_block_id") == top["id"] and base["id"] in row.get("attached_block_ids", [])
               for row in parts):
        return {}
    side = linked_side(views, base, parts)
    if side is None:
        return {}
    view, attached, case, plinth, ledge, upright, plate_ids, plate, supports, floor = side
    if projections[view["view_id"]] != "Side view":
        return {}
    a, seat_y, _ = ledge
    rear = case["bbox"][2]
    case_floor = case["bbox"][3]
    v = attached["id"]
    height_bound = span(view, "y", (seat_y, floor), "seat upper edge", "floor at plinth bottom", [v, plinth["id"]])
    installed = bind_dimension(height_bound, printed)
    base_height = bind_dimension(span(view, "y", (seat_y, case_floor), "seat upper edge",
                                     "carcass lower edge at plinth top", [v, case["id"], plinth["id"]]),
                                 printed, allow_estimate=True)
    base_depth = bind_dimension(span(view, "x", (a, rear), "seat front edge", "rear edge of carcass",
                                    [v, case["id"]]), printed)
    back_depth = bind_dimension(span(view, "x", (upright[0], upright[2]), "front edge of upright",
                                    "rear edge of upright", [v]), printed)
    top_height = bind_dimension(span(view, "y", (plate[1], floor), "tabletop upper edge", "floor at leg foot",
                                     plate_ids + [row["contour_id"] for row in supports]), printed)
    leg = unique(supports)
    leg_height = None
    if leg:
        leg_height = bind_dimension(span(view, "y", (leg["bbox"][1], leg["bbox"][3]), "underside at support contact",
                                         "floor at leg foot", [leg["contour_id"]]), printed, allow_estimate=True)

    # The top's plane is measured on the plan. An independent side ratio
    # selects the matching plan contour and prevents swapping width and depth.
    top_width = top_depth = {"value_mm": None, "method": "unresolved"}
    if base_depth["method"] == "printed_dimension":
        side_footprint = span(view, "x", (plate[0], plate[2]), "attached tabletop edge", "outer tabletop edge",
                              plate_ids)
        footprint = linked_plan(views, projections, printed, side_footprint, base_depth["sources"][0])
        if footprint:
            top_width, top_depth = footprint
            top_depth = {**top_depth, "axis_crosscheck": side_footprint,
                         "axis_calibration": base_depth["sources"][0]}

    for face in base["appearances"]:
        vid = face["view_id"]
        elevation = views[vid]
        frame = unique([item for item in back["appearances"] if item["view_id"] == vid])
        if frame is None or projections[vid] not in {"Front elevation", "Rear view"}:
            continue
        contours = by_id(elevation)
        cover = contours[face["edges"]["top"]]
        plinth_appearance = unique([item for part in parts if part["role"] == "plinth"
                                   for item in part["appearances"] if item["view_id"] == vid])
        cx0, cy0, cx1, cy1 = cover["bbox"]
        bx0, by0, bx1, by1 = frame["bbox"]
        if (plinth_appearance is None or not rectangular(cover) or abs(cy0 - by1) > 2
                or abs(cy1 - face["bbox"][1]) > 2 or cx1 - cx0 < 8 * (cy1 - cy0)):
            continue
        base_width = bind_dimension(span(elevation, "x", (cx0, cx1), "left seat cover edge",
                                        "right seat cover edge", [cover["id"]]), printed)
        carcass_width = bind_dimension(span(elevation, "x", (face["bbox"][0], face["bbox"][2]),
                                           "left drawer carcass edge", "right drawer carcass edge",
                                           [face["frame"]]), printed)
        back_width = bind_dimension(span(elevation, "x", (bx0, bx1), "left frame edge", "right frame edge",
                                         [frame["frame"]]), printed)
        frame_height = span(elevation, "y", (by0, by1), "upper frame edge", "frame bottom at top of seat",
                            [frame["frame"], cover["id"]])
        overall = span(elevation, "y", (by0, plinth_appearance["bbox"][3]), "upper frame edge",
                       "floor at plinth bottom", [frame["frame"], plinth_appearance["contour_id"]])
        back_height = common_floor_difference(frame_height, overall, printed, installed)
        return {
            base["id"]: {"width": base_width, "depth": base_depth, "height": base_height,
                         "installed_height": installed, "carcass_width": carcass_width},
            back["id"]: {"width": back_width, "depth": back_depth, "height": back_height},
            top["id"]: {"width": top_width, "depth": top_depth, "height": top_height, "leg_height": leg_height},
        }
    return {}


def _calibrated_elevation(candidate, projections, printed, readings):
    """Require two printed axes and independent footprint registration per block."""
    if projections.get(candidate) != "Other":
        return False
    if not {"x", "y"} <= {row["axis"] for row in printed.get(candidate, ()) if row.get("value_mm")}:
        return False
    if not readings:
        return False
    for values in readings.values():
        for key, axis in (("width", "x"), ("height", "y")):
            m = values.get(key, {})
            if (m.get("view_id") != candidate or m.get("axis") != axis or not m.get("value_mm")
                    or m.get("method") not in {"printed_dimension", "scaled_projection"}):
                return False
        depth = values.get("depth", {})
        binding = depth.get("projection_binding") or {}
        plan = depth.get("view_id")
        if (projections.get(plan) != "Top view" or not printed.get(plan)
                or binding.get("elevation_view_id") != candidate or not binding.get("anchor_contour_ids")
                or not depth.get("value_mm") or depth.get("method") not in {"printed_dimension", "scaled_projection"}):
            return False
    return True


def run_block_geometry(pdf_path, audit_path, source, analyze, key, *, dimension_reader=None,
                       dimension_unit=None, saved_dimension_inventory=None):
    """Build Block Geometry directly from one Analyze output and its source evidence."""
    audit_bytes = audit_path.read_bytes()
    if sha256(audit_bytes).hexdigest() != analyze["source_audit_sha256"]:
        raise ValueError("Analyze and native geometry must use the same source packet")
    audit = json.loads(audit_bytes)
    if sha256(pdf_path.read_bytes()).hexdigest() != audit["source_sha256"][key]:
        raise ValueError("PDF does not match the source packet")
    detection = source.get("detection_context", source)
    objects = {row["object_id"]: row for row in detection["objects"]}
    results = {}
    local_inventory = {}
    if saved_dimension_inventory:
        if saved_dimension_inventory["source_audit_sha256"] != analyze["source_audit_sha256"]:
            raise ValueError("Saved dimension OCR belongs to a different source packet")
        local_inventory.update(saved_dimension_inventory["local_dimension_inventory"])
    with pymupdf.open(pdf_path) as pdf:
        for oid, obj in analyze["objects"].items():
            views = {row["view_id"]: row for row in audit["documents"][key] if row["object_id"] == oid}
            source_object = objects[oid]
            islands = {row["island_id"]: row for row in source_object["islands"]}
            if views.keys() != islands.keys():
                raise ValueError("Detection and Analyze Island membership differ")
            for vid, view in views.items():
                island = islands[vid]
                frame = island["coordinate_frame_pixels"]
                coords = [island["bbox"][name] / frame[index % 2] for index, name in enumerate(
                    ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y"))]
                if island["page_number"] != view["page"] or any(abs(a - b) > .0003
                        for a, b in zip(coords, view["bbox_normalized"], strict=True)):
                    raise ValueError("Detection and Analyze Island frames differ")
            inventory = {row["group_id"]: row["occurrences"] for row in source_object["dimension_inventory"]}
            candidate_ids = {vid for vid in analyze.get("elevation_candidates", ())
                             if vid in views and analyze["islands"][vid] == "Other"}
            candidate = next(iter(candidate_ids)) if len(candidate_ids) == 1 else None
            measurable = {vid: view for vid, view in views.items()
                          if analyze["islands"][vid] in ELEVATIONS | {"Top view", "Section"}}
            if candidate:
                measurable[candidate] = views[candidate]
            for block in obj["planner"]["blocks"]:
                if block["basis"] == "matched_framed_panel":
                    for appearance in block["appearances"]:
                        if appearance.get("opening_contours"):
                            vid = appearance["view_id"]
                            measurable[vid] = views[vid]
            if dimension_reader:
                from tools.estimation_local_dimension_ocr import read_dimension_labels

                local_inventory.update(read_dimension_labels(
                    pdf, {vid: view for vid, view in measurable.items() if not inventory.get(vid)},
                    dimension_reader, dimension_unit,
                ))
            coordinate_inventory = source_object.get("coordinate_dimension_inventory", {})
            printed = {}
            rejected_anchors = {}
            for vid, view in measurable.items():
                supplemental = local_inventory.get(vid) or coordinate_inventory.get(vid, [])
                if analyze["islands"][vid] == "Section" and not supplemental:
                    continue
                page = pdf[view["page"] - 1]
                printed[vid], rejected_anchors[vid] = calibrated_source_spans(
                    page, view, inventory.get(vid, []), supplemental, validated_view_spans,
                    local=bool(local_inventory.get(vid)))
                if not printed[vid] and any(c.get("source") == "raster_cell" for c in view.get("candidates", ())):
                    from use_cases.cycle_facts.raster_dimensions import raster_spans
                    path = audit_path.parent / "full" / f'{key}-{view["number"]:02}.png'
                    printed[vid], rejected = raster_spans(path, view, inventory.get(vid), validated_view_spans)
                    rejected_anchors[vid].extend(rejected)
            readings = {}
            if candidate and candidate in printed:
                trial = resolve_orthographic_group(
                    obj["planner"], views, {**analyze["islands"], candidate: "Front elevation"},
                    printed, source_object["accepted_observations"], span=span, bind_dimension=bind_dimension,
                    elevations=ELEVATIONS, edge_tolerance=EDGE_TOLERANCE)
                if _calibrated_elevation(candidate, analyze["islands"], printed, trial):
                    readings = trial
                else:
                    printed.pop(candidate)
            if not readings:
                readings = resolve_supported_group(obj["planner"], views, analyze["islands"], printed)
            if not readings:
                readings = resolve_orthographic_group(
                    obj["planner"], views, analyze["islands"], printed, source_object["accepted_observations"],
                    span=span, bind_dimension=bind_dimension, elevations=ELEVATIONS, edge_tolerance=EDGE_TOLERANCE,
                )
            if not readings and any(printed.values()):
                readings = resolve_casework_group(
                    obj["planner"], obj["front"], views, analyze["islands"], printed, source_object["accepted_observations"],
                    span=span, bind_dimension=bind_dimension,
                )
            supplement_casework_geometry(
                obj["planner"], views, analyze["islands"], printed, readings,
                requirements=analyze.get("understanding", {}).get(oid, {}).get("source_requirements", ()),
                shared_pages={island["page_number"] for other_id, other in objects.items() if other_id != oid
                              for island in other["islands"]},
                halo_inventory=source_object.get("coordinate_dimension_halo_inventory", {}),
                read_halo=lambda view, labels: validated_view_spans(view, printed_spans(
                    pdf[view["page"] - 1], view, labels, fragmented=True, dimension_halo=True,
                ))[0],
                span=span, bind_dimension=bind_dimension,
            )
            if any(s.get("notation") == "raster_ticks" for spans in printed.values() for s in spans):
                from use_cases.cycle_facts.raster_casework import outer_measurements
                outer_measurements(obj["planner"], views, printed, readings)
            from tools.estimation_casework_part_geometry import source_mirror_geometry

            mirrors = source_mirror_geometry(obj, views, analyze["islands"], printed, readings, pdf)
            unknown = {"value_mm": None, "method": "unresolved"}
            results[oid] = {"mirror_faces": mirrors, "blocks": [
                {"block_id": block["id"], "basis": block["basis"],
                 "measurements": readings.get(block["id"], dict.fromkeys(("width", "depth", "height"), unknown))}
                for block in obj["planner"]["blocks"]], "printed_dimensions": printed, "dimension_anchor_review": rejected_anchors}
    result = {"stage": "Block Geometry", "analyze_version": analyze["version"], "provider_calls": 0,
              "source_audit_sha256": analyze["source_audit_sha256"], "objects": results}
    if local_inventory:
        result["local_dimension_inventory"] = local_inventory
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pdf", "source", "geometry", "analyze", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--dimension-reader", type=Path, help="Local OCR executable for missing numeric evidence")
    parser.add_argument("--dimension-unit", choices=("mm", "cm"), help="Assumed unit for local OCR only")
    args = parser.parse_args()
    if bool(args.dimension_reader) != bool(args.dimension_unit):
        parser.error("--dimension-reader and --dimension-unit must be supplied together")
    result = run_block_geometry(args.pdf, args.geometry / AUDIT_FILE, json.loads(args.source.read_bytes()),
                                json.loads(args.analyze.read_bytes()), args.key, dimension_reader=args.dimension_reader,
                                dimension_unit=args.dimension_unit)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, ensure_ascii=False)
        output.write("\n")


if __name__ == "__main__":
    main()
