"""Compile a preliminary cut list from locked Block Geometry and native evidence."""

from collections import defaultdict
from math import isfinite
import re
from statistics import median

from use_cases.estimation_structural_bom import _hinges_per_facade, _slide_depth_mm


VERSION = "CB Parts Geometry V1.5"
from use_cases.estimation_node_contract import STANDARD_CASEWORK_BASES as CASEWORK_BASES
CASEWORK_FRONT_PARTS = {"hinged_door": "door_front", "lift_up": "lift_up_front", "drawer": "drawer_front", "fixed_panel":"fixed_panel"}
VISIBLE_GRAIN_ROLES = {
    "seat_cover", "drawer_front", "door_front", "lift_up_front", "fixed_panel", "frame_cap", "frame_side",
    "frame_backing", "vertical_rib", "tabletop", "tabletop_underlayer", "carcass_side",
}
VENEERED_MDF = "veneered_mdf"
SOLID_WOOD = "solid_wood"
_VENEER_PANEL_LAYUP = {"finished_mm": 40, "layer_mm": 20, "layer_count": 2}
_SOLID_WOOD_NOTE = re.compile(
    r"\bsolid[ -]+(?:(?:European|American|white|red)[ -]+)?(?:wood|timber|oak|ash|beech|maple|walnut|pine|birch)\b|"
    r"\bмассив(?:а|е|ом|у)?\b|"
    r"\b(?:oak|ash|beech|maple|walnut|pine|birch)(?:[ -]+(?:wood|timber))?[ -]+(?:boards?|planks?|lumber)\b|"
    r"\b(?:дубов|ясенев|буков|кленов|орехов|соснов|березов|берёзов)\w*\s+доск\w*\b|"
    r"\bдоск\w*\s+(?:из\s+)?(?:дуба|ясеня|бука|кл[её]на|ореха|сосны|бер[её]зы)\b|"
    r"עץ מלא|עץ גושני|בוצ[׳']?ר|בוצר|\bbutcher[ -]+block\b", re.IGNORECASE,
)
_NON_SOLID_QUALIFIER = re.compile(
    r"\b(?:not|imitation|effect|look|style|optional|veneer\w*|mdf|hpl|plywood|"
    r"or|either|имитац\w*|не|или|шпон\w*|мдф|фанер\w*)\b|"
    r"\bпод\s+(?:массив|дуб|ясень|бук|орех|сосн|дерев)\w*|פורניר|דמוי", re.IGNORECASE,
)
_FRAME_SURFACES = {"frame_cap", "frame_side", "vertical_rib"}
_NEARBY_THICKNESS_MM = 4
_MAX_DRAWER_FRONT_STOCK_MM = 30
_PROVISIONAL_STOCK = "Provisional sheet stock thickness."
_CARCASS_STOCK_MM = 17
_FINISH_SUBJECTS = {
    "panel": _FRAME_SURFACES,
    "slat panel": _FRAME_SURFACES,
    "slatted panel": _FRAME_SURFACES,
    "base carcass": {"seat_cover"},
    "drawer base": {"seat_cover"},
    "bench": {"seat_cover"},
    "bench seat": {"seat_cover"},
    "seat": {"seat_cover"},
    "seat cover": {"seat_cover"},
    "carcass sides": {"carcass_side"},
    "exposed carcass sides": {"carcass_side"},
    "frame backing": {"frame_backing"},
    "backing panel": {"frame_backing"},
    "tabletop": {"tabletop"},
    "tabletop underlayer": {"tabletop_underlayer"},
    "drawer fronts": {"drawer_front"},
    "door fronts": {"door_front"},
}
_OBSERVED_GRAIN = re.compile(r"\b(?:wood[ -]grain|timber[ -]grain|visible grain|veneered|veneer)\b")
_UNCONFIRMED_FINISH = re.compile(r"\b(?:no|not|unknown|unconfirmed|unclear|possible|likely|appears|imitation|effect)\b")
_OTHER_STOCK = re.compile(r"\b(?:plywood|melamine|laminate|solid wood|solid timber|particleboard|chipboard|ldsp|hpl)\b")


def _characteristic_finish_roles(line):
    if not isinstance(line, str):
        return set()
    observation = re.split(r"[—;]|\b(?:contrasting|likely|possibly|probably)\b", line.casefold(), maxsplit=1)[0]
    if (not _OBSERVED_GRAIN.search(observation) or _UNCONFIRMED_FINISH.search(observation)
            or _OTHER_STOCK.search(observation)):
        return set()
    lead = re.match(r"(?:(?:visible|warm|cool|brown|light|dark|natural|toned|medium)[ -]+)*"
                    r"(?:timber|wood)[ -]grain(?: finish)?(?: visible)? on (.+)", observation)
    trail = re.match(r"(.+?)\s+(?:finished in|clad in|show(?:s)?|with)\s+.*", observation)
    subjects = lead or trail
    if not subjects:
        return set()
    return {role for subject in re.split(r",|\band\b", subjects[1])
            for role in _FINISH_SUBJECTS.get(subject.strip(" .").removeprefix("the "), ())}


def _close_thickness(first, second):
    return abs(first - second) <= min(_NEARBY_THICKNESS_MM, .12 * max(first, second))


def is_explicit_solid_wood_note(text):
    from use_cases.solid_wood import purchased_solid_panel

    return bool(not _NON_SOLID_QUALIFIER.search(text)
                and (_SOLID_WOOD_NOTE.search(text) or purchased_solid_panel(text)))


def visible_grain_evidence(understanding):
    """Keep the exact Island or characteristic that supports each finish."""
    refs = defaultdict(set)
    groups = defaultdict(set)
    choices = defaultdict(set)
    solid_notes = defaultdict(dict)
    surfaces = defaultdict(list)
    for surface in understanding.get("finish_surfaces", ()):
        surfaces[surface["role"]].append(surface)
    role_cues = (
        item for item in understanding.get("wood_grain", ())
        if all(row["finish"] == "unclear" for row in surfaces.get(item["role"], ()))
    )
    for item in (*_surface_finish_cues(surfaces), *role_cues):
        role = item["role"]
        refs[role].add(item["view_id"])
        choices[role].add(item.get("material", VENEERED_MDF))
        if note := item.get("solid_wood_note"):
            solid_notes[role][note["ref"]] = note["text"]
        if group := item.get("finish_group"):
            groups[role].add(group)
    for index, line in enumerate(understanding.get("characteristics", ()), 1):
        roles = _characteristic_finish_roles(line)
        roles = {role for role in roles if role not in surfaces or role in refs
                 or all(row["finish"] == "unclear" for row in surfaces[role])}
        linked = {group for role in roles for group in groups[role]}
        if not roles or len(linked) > 1 or any(SOLID_WOOD in choices[role] for role in roles):
            continue
        ref = f"understanding:characteristic:{index}"
        for role in sorted(roles):
            if role not in refs or not groups[role]:
                refs[role].add(ref)
                if not choices[role]:
                    choices[role].add(VENEERED_MDF)
        for role in sorted(roles):
            if not groups[role]:
                groups[role].update(linked or {ref})
    return {
        role: {
            "surface": "wood_grain", "refs": sorted(evidence), "material": next(iter(choices[role])),
            **({"surfaces": surfaces[role]} if role in surfaces else {}),
            **({"finish_group": next(iter(groups[role]))} if len(groups[role]) == 1 else {}),
            **({"material_note": {"basis": "ocr_material_note", "mm": None,
                                 "refs": list(solid_notes[role]), "source_text": list(solid_notes[role].values())}}
               if solid_notes[role] else {}),
        }
        for role, evidence in refs.items() if len(choices[role]) == 1
        and (SOLID_WOOD not in choices[role] or solid_notes[role])
    }


def _surface_finish_cues(surfaces):
    for rows in surfaces.values():
        finishes = {row["finish"] for row in rows}
        groups = {row["finish_group"] for row in rows if row["finish_group"]}
        if finishes == {"solid_wood"}:
            for row in rows:
                yield {**row, "material": SOLID_WOOD}
        elif finishes == {"wood_grain"} and len(groups) <= 1:
            for row in rows:
                yield {**row, "material": VENEERED_MDF}


def _normalize_thicknesses(compatible):
    """Retain vector measurements when adopting a common nominal thickness."""
    anchors = [d for d in compatible if d["basis"] == "printed_dimension"]
    remaining = []
    for thickness in (d for d in compatible if d["basis"] == "scaled_projection"):
        close_anchors = [d for d in anchors if _close_thickness(d["mm"], thickness["mm"])]
        values = {d["mm"] for d in close_anchors}
        if not values:
            remaining.append(thickness)
        elif len(values) == 1:
            observed_mm = thickness["mm"]
            thickness.update(derived("construction_assumption", [thickness, *close_anchors],
                                     lambda _, mm, *rest: mm,
                                     reason="Use the nearby printed nominal thickness for compatible visible sheets."))
            thickness["projected_mm"] = observed_mm
    remaining.sort(key=lambda d: d["mm"])
    while remaining:
        same_stock = [d for d in remaining if _close_thickness(d["mm"], remaining[0]["mm"])]
        remaining = remaining[len(same_stock):]
        if len({d["mm"] for d in same_stock}) < 2:
            continue
        middle = median(d["mm"] for d in same_stock)
        nominal = min((d["mm"] for d in same_stock), key=lambda mm: abs(mm - middle))
        common = derived("construction_assumption", same_stock, lambda *sizes: nominal,
                         reason="Use one nominal thickness for nearby projections of compatible visible sheets.")
        for thickness in same_stock:
            thickness.update(common, projected_mm=thickness["mm"])


def finish_visible_parts(result, understanding, *, grain=None, surface_links=None):
    if grain is None:
        grain = visible_grain_evidence(understanding)
    compatible = defaultdict(list)
    veneer_groups = defaultdict(list)
    observed = defaultdict(list)
    for surface in understanding.get("finish_surfaces", ()):
        observed[surface["role"]].append(surface)
    surface_links = surface_links or {}
    for scope in [*result["blocks"], *result["shared_parts"]]:
        owner_id = scope.get("block_id") or scope["id"]
        for row in scope["parts"]:
            role = row["role"]
            surfaces = observed.get(role, ())
            matched = _part_finish_surfaces(row, surfaces)
            if matched:
                row["finish_surfaces"] = matched
            if matched and len(matched) < len(surfaces):
                evidence = visible_grain_evidence({"finish_surfaces": matched}).get(role, {})
            elif surfaces and not matched and any(item["finish"] != "unclear" for item in surfaces):
                evidence = {}
            else:
                evidence = surface_links.get((owner_id, role)) or grain.get(role, {})
            finish_group = evidence.get("finish_group")
            if evidence:
                row["visual_stock"] = {key: evidence[key] for key in ("surface", "refs", "material")}
                if reason := evidence.get("reason"):
                    row["visual_stock"]["reason"] = reason
                if finish_group:
                    row["visual_stock"]["finish_group"] = finish_group
                if note := evidence.get("material_note"):
                    row["material_note"] = note
            # Parts in a construction can share a provisional stock dictionary.
            # Thickness normalization must stay local to a compatible part.
            if "thickness" in row["dimensions"]:
                row["dimensions"]["thickness"] = dict(row["dimensions"]["thickness"])
            thickness = row["dimensions"].get("thickness", {})
            if role not in VISIBLE_GRAIN_ROLES or thickness.get("mm") is None:
                continue
            if finish_group and evidence["material"] == VENEERED_MDF:
                veneer_groups[finish_group].append(row)
            if finish_group and role in _FRAME_SURFACES | {"seat_cover"}:
                key = (evidence["material"], finish_group, "visible_structure")
            else:
                # With an unknown finish, keep the comparison within the same
                # role and assembly. A common finish lets matching roles span blocks.
                key = ((evidence["material"], finish_group, role) if finish_group
                       else (owner_id, role))
            compatible[key].append(thickness)
    for thicknesses in compatible.values():
        _normalize_thicknesses(thicknesses)
    for rows in veneer_groups.values():
        _reuse_veneer_stock_for_drawer_fronts(rows)


def _part_finish_surfaces(part_row, surfaces):
    """Use a finished contour match when available. Keep conflicting views separate."""
    ref = part_row.get("instance_ref")
    refs = ({ref} if ref else {ref for axis in part_row.get("dimensions", {}).values()
                              for ref in axis.get("refs", ())})
    if matches := [row for row in surfaces if row.get("contour_ref") in refs]:
        return matches
    same_view = ref and surfaces and all(row.get("contour_ref", "").startswith(ref.rsplit(":", 1)[0] + ":")
                                         for row in surfaces)
    if same_view:
        return []
    return list(surfaces)


def _corroborated_carcass_side_finish(understanding, cue):
    """A crop description alone cannot identify a broad raster side rectangle."""
    if not cue:
        return False
    if any(surface.get("contour_ref") for surface in cue.get("surfaces", ())):
        return True
    return any("carcass_side" in _characteristic_finish_roles(line)
               for line in understanding.get("characteristics", ()))


def _blocks_share_finish_boundary(upper, lower):
    for frame in upper["appearances"]:
        for base in lower["appearances"]:
            if frame["view_id"] != base["view_id"]:
                continue
            left, _, right, bottom = frame["bbox"]
            base_left, top, base_right, base_bottom = base["bbox"]
            smaller_span = min(right - left, base_right - base_left)
            overlap = min(right, base_right) - max(left, base_left)
            if (smaller_span > 0 and overlap >= .9 * smaller_span
                    and abs(bottom - top) <= .2 * (base_bottom - top)):
                return frame["view_id"]
    return None


def _matching_finish(*cues):
    group = cues[0].get("finish_group")
    return bool(group) and all(cue.get("finish_group") == group and cue.get("material") == VENEERED_MDF
                               for cue in cues)


def _structural_finish_links(blocks, understanding, grain):
    """Use matching decor on adjacent visible parts to fill gaps in surface recognition."""
    observed = defaultdict(list)
    for cue in understanding.get("finish_surfaces", ()):
        observed[cue["role"]].append(cue)
    frames = [block for block in blocks if block["basis"] == "matched_framed_panel"]
    drawer_frames = [block for block in blocks if block["basis"] == "shared_drawer_frame"]
    if not observed or len(frames) != 1:
        return {}
    frame, = frames

    def same_visible_decor(*roles):
        cues = [grain.get(role, {}) for role in roles]
        if not _matching_finish(*cues):
            return None
        if not set.intersection(*(set(cue["refs"]) for cue in cues)):
            return None
        return {**cues[0], "refs": sorted({ref for cue in cues for ref in cue["refs"]})}

    def allows_inference(role):
        return role not in grain and all(cue["finish"] == "unclear" for cue in observed[role])

    links = {}
    if allows_inference("frame_side") and (finish := same_visible_decor("frame_cap", "vertical_rib")):
        links[frame["id"], "frame_side"] = {
            **finish, "reason": "The connected visible rails and ribs share the frame decor.",
        }
    if allows_inference("seat_cover") and (finish := same_visible_decor("frame_cap", "vertical_rib", "drawer_front")):
        adjoining = [(block, ref) for block in drawer_frames
                     if (ref := _blocks_share_finish_boundary(frame, block))]
        if len(adjoining) == 1:
            (base, ref), = adjoining
            links[base["id"], "seat_cover"] = {
                **finish, "refs": sorted(set(finish["refs"]) | {ref}),
                "reason": "The shared cover meets the frame in elevation and both have matching adjacent exposed decor.",
            }
    return links


def apply_sheet_layups(parts):
    """Attach the estimating recipe after explicit material callouts have been applied."""
    for obj in parts["objects"].values():
        for scope in [*obj["blocks"], *obj["shared_parts"]]:
            for row in scope["parts"]:
                thickness = row["dimensions"].get("thickness", {})
                if (row["role"] in _FRAME_SURFACES | {"seat_cover"}
                        and row.get("visual_stock", {}).get("material") == VENEERED_MDF
                        and not row.get("material_note") and thickness.get("basis") != "ocr_material_note"
                        and thickness.get("mm") == _VENEER_PANEL_LAYUP["finished_mm"]):
                    row["sheet_layup"] = {**_VENEER_PANEL_LAYUP, "basis": "construction_assumption",
                                         "reason": "Budget two full MDF layers for the finished veneered panel."}


def _reuse_veneer_stock_for_drawer_fronts(rows):
    """Outside-applied drawer fronts can reuse compatible face stock without changing the box."""
    existing = [panel["dimensions"]["thickness"] for panel in rows if not _provisional_drawer_front(panel)]
    for row in rows:
        if not _provisional_drawer_front(row):
            continue
        thickness = row["dimensions"]["thickness"]
        if any(other["mm"] == thickness["mm"] for other in existing):
            continue
        target = _existing_sheet(existing, minimum=thickness["mm"], maximum=_MAX_DRAWER_FRONT_STOCK_MM)
        if target:
            row["dimensions"]["thickness"] = derived(
                "construction_assumption", [thickness, target], lambda _, mm: mm,
                reason="Reuse compatible veneered stock already required for this finish.",
            )


def _existing_sheet(choices, *, minimum, maximum):
    return min((other for other in choices if other.get("reason") != _PROVISIONAL_STOCK
                and minimum < other["mm"] <= maximum), key=lambda other: other["mm"], default=None)


def _provisional_drawer_front(row):
    return (row["role"] == "drawer_front" and not row.get("material_note")
            and row["dimensions"]["thickness"].get("reason") == _PROVISIONAL_STOCK)


def dimension(mm, basis, refs=()):
    if mm is None or not isfinite(mm) or mm <= 0:
        return {"mm": None, "basis": "unresolved", "refs": list(refs)}
    return {"mm": round(mm), "basis": basis, "refs": list(refs)}


def geometry_dimension(measurement):
    refs = [source["source_id"] for source in measurement.get("sources", [])]
    refs.extend(f'{measurement["view_id"]}:{cid}' for cid in measurement.get("contour_ids", []))
    value = dimension(measurement.get("value_mm"), measurement["method"], refs)
    return {**value, **{key: measurement[key] for key in
            ("reason", "policy", "owner", "unresolved_source", "dimension_proof") if key in measurement}}


def derived(basis, inputs, formula, *, reason):
    refs = dict.fromkeys(ref for item in inputs for ref in item["refs"])
    values = [item["mm"] for item in inputs]
    result = dimension(formula(*values) if None not in values else None, basis, refs)
    return {**result, "reason": reason}


STANDARD_BACKING_THICKNESS_MM = 5


def stock(mm):
    return {**dimension(mm, "construction_assumption"), "reason": _PROVISIONAL_STOCK}


def part(role, quantity=1, *, material, **dimensions):
    return {"role": role, "quantity": quantity, "material_hint": material, "dimensions": dimensions}


def interval(box, axis):
    index = 0 if axis == "x" else 1
    return box[index], box[index + 2]


def contours(view):
    return {row["id"]: row["bbox"] for row in view["candidates"]}


def projected(view, printed, axis, bounds, ids):
    """Measure along one orthographic axis using a covering printed span."""
    length = view["width" if axis == "x" else "height"]
    low, high = (value * 1000 / length for value in bounds)
    refs = [f'{view["view_id"]}:{cid}' for cid in ids]
    anchors = [row for row in printed.get(view["view_id"], []) if row["axis"] == axis
               and row["bounds"][0] - 3 <= low < high <= row["bounds"][1] + 3]
    if not anchors:
        from use_cases.estimation_geometry_scale import corroborated_scale
        calibration = corroborated_scale(view, printed)
        if calibration:
            scale, source = calibration
            return dimension((bounds[1]-bounds[0])*scale, "scaled_projection", [*refs, source["source_id"]])
        return dimension(None, "unresolved", refs)
    anchor = min(anchors, key=lambda row: row["bounds"][1] - row["bounds"][0])
    first, last = anchor["bounds"]
    return dimension((high - low) * anchor["value_mm"] / (last - first),
                     "scaled_projection", [*refs, anchor["source_id"]])


def box_dimension(view, printed, axis, contour_id):
    return projected(view, printed, axis, interval(contours(view)[contour_id], axis), [contour_id])


def direct_span(view, printed, axis, bounds, ids):
    from tools.estimation_block_geometry import EDGE_TOLERANCE

    size = view["width" if axis == "x" else "height"]
    low, high = (value * 1000 / size for value in bounds)
    matches = [row for row in printed.get(view["view_id"], ()) if row["axis"] == axis
               and abs(row["bounds"][0] - low) <= EDGE_TOLERANCE
               and abs(row["bounds"][1] - high) <= EDGE_TOLERANCE]
    if not matches:
        return None
    refs = [f'{view["view_id"]}:{cid}' for cid in ids] + [row["source_id"] for row in matches]
    if len({row["value_mm"] for row in matches}) != 1:
        return {**dimension(None, "unresolved", refs), "reason": "Conflicting printed dimensions."}
    return dimension(matches[0]["value_mm"], "printed_dimension", refs)


def face_dimension(view, printed, axis, cid):
    bounds = interval(contours(view)[cid], axis)
    return direct_span(view, printed, axis, bounds, [cid]) or projected(view, printed, axis, bounds, [cid])


def equivalent_drawer_faces(view, printed, ids):
    """Equalize an unlabeled, regular horizontal run while preserving total face span."""
    if len(ids) < 2:
        return None
    boxes = contours(view)
    ordered = sorted((boxes[cid] for cid in ids), key=lambda box: box[0])
    if any(not 0 <= b[0] - a[2] <= .15 * min(a[2] - a[0], b[2] - b[0])
           for a, b in zip(ordered, ordered[1:])):
        return None
    widths, heights = ([face_dimension(view, printed, axis, cid) for cid in ids] for axis in "xy")
    for axis, values in zip("xy", (widths, heights), strict=True):
        sizes = [value["mm"] for value in values]
        if (None in sizes or any(value["basis"] == "printed_dimension" for value in values)
                or max(sizes) - min(sizes) > .06 * median(sizes)):
            return None
        if axis == "y" and max(boxes[cid][1] for cid in ids) - min(boxes[cid][1] for cid in ids) > .06 * min(
            boxes[cid][3] - boxes[cid][1] for cid in ids
        ):
            return None
    return tuple(derived("construction_assumption", values, lambda *sizes: sum(sizes) / len(sizes),
                         reason="Equal, visually similar drawers share the measured horizontal run.")
                 for values in (widths, heights))


def drawer_box_parts(box_width, face_height, slide_length, *, instance_ref):
    drawer_t, bottom_t = stock(17), stock(STANDARD_BACKING_THICKNESS_MM)
    box_height = derived("construction_assumption", [face_height], lambda h: h - 40,
                         reason="Allow 40 mm total clearance behind the visible drawer face.")
    end_width = derived("construction_assumption", [box_width, drawer_t], lambda w, t: w - 2 * t,
                        reason="Drawer box ends fit between the sides.")
    return [{**row, "instance_ref": instance_ref} for row in (
        part("drawer_box_side", 2, material="drawer box sheet stock", length=slide_length,
             width=box_height, thickness=drawer_t),
        part("drawer_box_end", 2, material="drawer box sheet stock", length=end_width,
             width=box_height, thickness=drawer_t),
        part("drawer_box_bottom", material="backing sheet stock", length=slide_length,
             width=box_width, thickness=bottom_t),
    )]


def equal_drawer_run(view, printed, ids, width, sheet, *, side_sheet=None):
    if width["basis"] != "printed_dimension":
        return None, None
    faces = equivalent_drawer_faces(view, printed, ids)
    if not faces:
        return None, None
    box_width = derived(
        "construction_assumption", [width, side_sheet or sheet, sheet],
        lambda w, side_t, divider_t: (w - 2 * side_t - (len(ids) - 1) * divider_t) / len(ids) - 26,
        reason="Equal bays share the printed frame width after sides, dividers and slide clearance.",
    )
    return (faces, box_width) if box_width["mm"] is not None else (None, None)


def drawer_frame_parts(block, measurements, views, printed, front, *, stock_notes=None, reuse_face_stock=False):
    appearance, = block["appearances"]
    view = views[appearance["view_id"]]
    ids = appearance["drawer_faces"]
    accepted = {row.get("candidate_id") for row in front if row["view_id"] == view["view_id"]
                and row["role"] == "drawer"}
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= accepted:
        raise ValueError("Drawer frame requires unique accepted drawer faces on its source elevation")
    boxes = contours(view)
    ids = sorted(ids, key=lambda cid: boxes[cid][0])
    if any(boxes[a][2] > boxes[b][0] for a, b in zip(ids, ids[1:])):
        raise ValueError("Drawer faces must form a non-overlapping horizontal row")
    seat_id = appearance["edges"]["top"]
    side = views[measurements["depth"]["view_id"]]
    case_id = measurements["depth"]["contour_ids"][-1]
    depth = box_dimension(side, printed, "x", case_id)
    height = box_dimension(side, printed, "y", case_id)
    width = geometry_dimension(measurements["carcass_width"])
    seat_t = face_dimension(view, printed, "y", seat_id)
    carcass = "carcass sheet stock"
    visible = "visible panel stock, substrate and finish to verify"
    back = "backing sheet stock"
    stock_notes = stock_notes or {}
    carcass_t = stock_notes.get("carcass") or stock(_CARCASS_STOCK_MM)
    backing_t = stock_notes.get("backing") or stock(STANDARD_BACKING_THICKNESS_MM)
    face_t = stock_notes.get("facade") or stock(20)
    side_t = carcass_t
    if (reuse_face_stock and carcass_t["basis"] == face_t["basis"] == "construction_assumption"
            and carcass_t.get("reason") == face_t.get("reason") == _PROVISIONAL_STOCK
            and abs(carcass_t["mm"] - face_t["mm"]) <= _NEARBY_THICKNESS_MM):
        side_t = {**face_t, "reason": "Use the matching face stock for exposed sides of the drawer frame."}
    inside_w = derived("construction_assumption", [width, side_t], lambda w, t: w - 2 * t,
                       reason="Bottom and back fit between the carcass sides.")
    divider_h = derived("construction_assumption", [height, carcass_t], lambda h, t: h - t,
                        reason="Dividers sit between the bottom and the seat.")
    parts = [
        part("seat_cover", material=visible, length=geometry_dimension(measurements["width"]),
             width=geometry_dimension(measurements["depth"]), thickness=seat_t),
        part("carcass_side", 2, material=carcass, length=height, width=depth, thickness=side_t),
        part("carcass_bottom", material=carcass, length=inside_w, width=depth, thickness=carcass_t),
        part("carcass_back", material=back, length=inside_w, width=divider_h, thickness=backing_t),
    ]
    if len(ids) > 1:
        divider_depth = derived("construction_assumption", [depth, backing_t], lambda d, t: d - t,
                                reason="Dividers stop against the carcass back.")
        parts.append(part("drawer_bay_divider", len(ids) - 1, material=carcass,
                          length=divider_h, width=divider_depth, thickness=carcass_t))
    slide_length = derived("construction_assumption", [depth], _slide_depth_mm,
                           reason="Cabinet depth minus 100 mm, rounded down to a 100 mm step.")
    left, right = interval(appearance["bbox"], "x")
    edges = [left, *((boxes[a][2] + boxes[b][0]) / 2 for a, b in zip(ids, ids[1:])), right]
    equal_faces, shared_box_width = equal_drawer_run(view, printed, ids, width, carcass_t, side_sheet=side_t)
    for index, cid in enumerate(ids):
        if equal_faces:
            face_width, face_height = equal_faces
            box_width = shared_box_width
        else:
            face_width = face_dimension(view, printed, "x", cid)
            face_height = face_dimension(view, printed, "y", cid)
            bay_width = projected(view, printed, "x", edges[index:index + 2], [appearance["frame"], cid])
            exterior_walls = int(index == 0) + int(index == len(ids) - 1)
            box_width = derived("construction_assumption", [bay_width, side_t, carcass_t],
                                lambda w, side, divider_t: w - exterior_walls * side
                                - (2 - exterior_walls) * divider_t / 2 - 26,
                                reason="Bay between assumed dividers and sides, less 13 mm slide clearance per side.")
        ref = f'{view["view_id"]}:{cid}'
        parts.append({**part("drawer_front", material=visible, length=face_width, width=face_height,
                             thickness=face_t), "instance_ref": ref})
        parts.extend(drawer_box_parts(box_width, face_height, slide_length, instance_ref=ref))
    parts.append({**part("drawer_slide", 2 * len(ids), material="drawer slide hardware", length=slide_length),
                  "unit": "piece"})
    return parts, ["Drawer internals, divider count, slide clearances and joint layout are provisional."]


def framed_panel_parts(block, measurements, views, printed, projections, *, shared_stock=None,
                       matching_side_finish=False):
    appearance = next(row for row in block["appearances"] if row["view_id"] == measurements["width"]["view_id"])
    view = views[appearance["view_id"]]
    width, depth, height = (geometry_dimension(measurements[key]) for key in ("width", "depth", "height"))
    facing = "visible panel stock, substrate and finish to verify"
    shared_stock = shared_stock or {}
    cap_t = shared_stock.get("frame_cap") or stock(20)
    backing_t = shared_stock.get("frame_backing") or stock(20)
    boxes = contours(view)
    cells = sorted(appearance["top_cell_ids"], key=lambda cid: boxes[cid][0])
    frame = appearance["frame"]
    sides = [(boxes[frame][0], boxes[cells[0]][0]), (boxes[cells[-1]][2], boxes[frame][2])]
    side_thicknesses = []
    for bounds, cid in zip(sides, (cells[0], cells[-1]), strict=True):
        exact = direct_span(view, printed, "x", bounds, [frame, cid])
        projection = projected(view, printed, "x", bounds, [frame, cid])
        side_thicknesses.append(exact or (projection if projection["mm"] is not None else stock(20)))
    if matching_side_finish:
        _normalize_thicknesses([value for value in side_thicknesses if value["mm"] is not None])
    inner_w = derived("construction_assumption", [width, *side_thicknesses], lambda w, a, b: w - a - b,
                      reason="Caps and backing fit between the two outer cheeks.")
    inner_h = derived("construction_assumption", [height, cap_t], lambda h, t: h - 2 * t,
                      reason="Ribs and backing fit between the caps.")
    parts = (
        [part("frame_side", 2, material=facing, length=height, width=depth, thickness=side_thicknesses[0])]
        if side_thicknesses[0] == side_thicknesses[1]
        else [part("frame_side", material=facing, length=height, width=depth, thickness=t) for t in side_thicknesses]
    )
    parts += [
        part("frame_cap", 2, material=facing, length=inner_w, width=depth, thickness=cap_t),
        part("frame_backing", material=facing, length=inner_h, width=inner_w, thickness=backing_t),
    ]
    faces = {projections[row["view_id"]] for row in block["appearances"]}
    matched_geometry = (len(block["appearances"]) == 2
                        and all(row.get("opening_contours") for row in block["appearances"]))
    if not matched_geometry and not {"Front elevation", "Rear view"} <= faces:
        raise ValueError("Symmetric frame assumption requires matching front and rear projections")
    rib_depth = derived("construction_assumption", [depth, backing_t], lambda d, t: (d - t) / 2,
                        reason="Two matching faces around one assumed central backing sheet.")
    ribs = defaultdict(list)
    for left, right in zip(cells, cells[1:]):
        bounds = (boxes[left][2], boxes[right][0])
        gap = direct_span(view, printed, "x", bounds, [left, right]) or projected(
            view, printed, "x", bounds, [left, right],
        )
        ribs[gap["mm"], gap["basis"]].append(gap)
    for (mm, basis), gaps in ribs.items():
        refs = dict.fromkeys(ref for gap in gaps for ref in gap["refs"])
        parts.append(part("vertical_rib", 2 * len(gaps), material=facing,
                          length=inner_h, width=rib_depth, thickness=dimension(mm, basis, refs)))
    return parts, ["The visible dividers are measured as projected gaps between bays. The cut list assumes a symmetric frame with a central backing; verify rib profiles, joints and backing before fabrication."]


def supported_top_parts(block, measurements, views, printed, front, owner):
    top, = owner["appearances"]
    view = views[top["view_id"]]
    width, depth, height = (geometry_dimension(measurements[key]) for key in ("width", "depth", "leg_height"))
    crosscheck = measurements["depth"].get("axis_crosscheck")
    if crosscheck and crosscheck["view_id"] == view["view_id"] and depth["mm"] is not None:
        printed = {**printed, view["view_id"]: [*printed[view["view_id"]], {
            "axis": crosscheck["axis"], "bounds": crosscheck["bounds_1000"],
            "value_mm": depth["mm"], "source_id": depth["refs"][0],
        }]}
    top_ids = measurements["height"]["contour_ids"]
    boxes = contours(view)
    plate_ids = [cid for cid in top_ids if cid in boxes and
                 top["bbox"][1] - 1 <= boxes[cid][1] < boxes[cid][3] <= top["bbox"][3] + 1]
    plate_ids.sort(key=lambda cid: boxes[cid][1])
    if not plate_ids:
        raise ValueError("Supported top lacks an owned section contour")
    parts = []
    for index, cid in enumerate(plate_ids):
        thickness = face_dimension(view, printed, "y", cid)
        layer_depth = depth if index == 0 else box_dimension(view, printed, "x", cid)
        layer_width = width if index == 0 else derived(
            "construction_assumption", [width], lambda w: w,
            reason="Underlayer lateral extent provisionally follows the upper tabletop.")
        parts.append(part("tabletop" if index == 0 else "tabletop_underlayer", material="tabletop stock, finish to verify",
                          length=layer_width, width=layer_depth, thickness=thickness))
    grouped = defaultdict(set)
    for face in front:
        if face["role"] == "support_leg" and any(
                row.get("component") == "support" and row["view_id"] == face["view_id"]
                and row["bbox"] == face["bbox_px"] for row in block["appearances"]):
            grouped[face["view_id"]].add(face["candidate_id"])
    if not grouped or not grouped.get(view["view_id"]):
        raise ValueError("Supported top has no corroborated leg contours")
    count = max(map(len, grouped.values()))
    profiles = [box_dimension(view, printed, "x", cid) for cid in sorted(grouped[view["view_id"]])]
    profile = profiles[0] if len({value["mm"] for value in profiles}) == 1 else dimension(None, "unresolved")
    parts.append({**part("support_leg", count, material="support hardware, section and finish to verify",
                         length=height, section_width=profile),
                  "count_refs": [f"{vid}:{cid}" for vid, ids in grouped.items() for cid in sorted(ids)]})
    return parts, ["The support section width is a projection. Confirm section shape, wall thickness and attachment hardware with the supplier."]


def casework_span(view, printed, axis, bounds, ids):
    local = projected(view, printed, axis, bounds, ids)
    if local["mm"] is not None:
        return local
    size = view["width" if axis == "x" else "height"]
    scales = [(row["value_mm"] * 1000 / (size * (row["bounds"][1] - row["bounds"][0])), row)
              for row in printed.get(view["view_id"], []) if row["axis"] == axis]
    if len(scales) < 2:
        return local
    reference = median(scale for scale, _ in scales)
    if any(abs(scale / reference - 1) >= .045 for scale, _ in scales):
        return local
    scale, anchor = max(scales, key=lambda pair: pair[1]["value_mm"])
    return dimension((bounds[1] - bounds[0]) * scale, "scaled_projection",
                     [*local["refs"], anchor["source_id"]])


def _aligned_drawer_bays(groups, boxes):
    widths = [boxes[c][2]-boxes[c][0] for group in groups for c in group]
    return (len({len(g) for g in groups}) == 1 and min(widths) > 0
            and max(widths) <= 1.06*min(widths))


def _wardrobe_widths(view, printed, boxes, ids, width, body):
    """Split each complete door row separately. Preserve measured leaves and the exact row total."""
    rows = defaultdict(list)
    for cid in ids:
        rows[interval(boxes[cid], "y")].append(cid)
    result = {}
    for row in rows.values():
        row.sort(key=lambda c: boxes[c][0])
        spans = [interval(boxes[c], "x") for c in row]
        for cid, span in zip(row, spans, strict=True):
            direct = direct_span(view, printed, "x", span, [cid])
            if direct:
                result[cid] = direct
        if (not width["mm"] or spans[0][0] != body[0] or spans[-1][1] != body[2]
                or any(a[1] > b[0] for a,b in zip(spans, spans[1:]))):
            continue
        pending = [c for c in row if c not in result]
        known = [result[c] for c in row if c in result]
        if not pending or any(not d["mm"] for d in known):
            continue
        gaps = 5 * (len(row) - 1)
        available = width["mm"] - gaps - sum(d["mm"] for d in known)
        pixels = [boxes[c][2]-boxes[c][0] for c in pending]
        if available < len(pending) or min(pixels) <= 0:
            continue
        equal = max(pixels) <= min(pixels) * 1.06
        weights = [1] * len(pending) if equal else pixels
        total = sum(weights)
        # Round boundaries, not individual widths, so no cumulative rounding error remains.
        used = 0
        for cid, weight in zip(pending, weights, strict=True):
            left = round(available * used / total)
            used += weight
            mm = round(available * used / total) - left
            result[cid] = {
                **dimension(mm, "construction_assumption",
                            [*width["refs"], *(ref for d in known for ref in d["refs"]), f'{view["view_id"]}:{cid}']),
                "reason": ("Equal" if equal else "Proportional") +
                          " wardrobe leaves within the row, allowing 5 mm between adjacent doors.",
            }
    return result


def casework_parts(block, measurements, views, printed, front, *, stock_notes=None, face_sizes=None):
    appearance, = block["appearances"]
    view = views[appearance["view_id"]]
    vid = view["view_id"]
    boxes = contours(view)
    face_rows = {row["candidate_id"]: row for row in front if row["view_id"] == vid and row.get("candidate_id")}
    groups = block["positions"]
    ids = [cid for group in groups for cid in group]
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= face_rows.keys() & boxes.keys():
        raise ValueError("Casework requires unique locked facade contours")

    def size(box, axis, ids):
        return casework_span(view, printed, axis, interval(box, axis), ids)

    width, height, depth = (geometry_dimension(measurements[key]) for key in ("width", "height", "depth"))
    review = ["Cabinet box layout and stock thicknesses are preliminary. Shelf and fitting layouts require evidence."]
    if depth["mm"] is None and "depth_proxy" in measurements:
        proxy = geometry_dimension(measurements["depth_proxy"])
        depth = derived("construction_assumption", [proxy], lambda d: min(600, d - 20),
                        reason="600 mm standard cabinet depth, capped to leave at least 20 mm within the worktop proxy.")
        review.append("Base depth is provisional. Geometry only binds the shared worktop depth, and local return shape may differ.")

    parts = []
    body = appearance["bbox"]
    extensions = [row for row in block.get("fixed_extensions", []) if row["view_id"] == vid]
    if any(row["bbox"][3] > body[3] + 8 for row in extensions):
        height = size(body, "y", ids)
        review.append("Cabinet height comes from the facade band. A lower fixed panel is listed separately.")
    if any(row["bbox"][0] < body[0] - 8 or row["bbox"][2] > body[2] + 8 for row in extensions):
        width = size(body, "x", ids)
        review.append("Cabinet width excludes the separately owned lateral panel.")

    stock_notes = stock_notes or {}
    sheet = stock_notes.get("carcass") or stock(_CARCASS_STOCK_MM)
    back_t = stock_notes.get("backing") or stock(STANDARD_BACKING_THICKNESS_MM)
    face_t = stock_notes.get("facade") or sheet
    if measurements["depth"].get("includes_fronts"):
        depth = derived("construction_assumption", [depth, face_t], lambda overall, face: overall - face,
                        reason="The specified overall depth includes the fronts. Allow their stock thickness.")
    tiers = {}
    wardrobe = block.get("wardrobe") and all(face_rows[cid]["role"] == "hinged_door" for cid in ids)
    door_widths = _wardrobe_widths(view, printed, boxes, ids, width, body) if wardrobe else {}
    if wardrobe and width["mm"] and height["mm"]:
        from use_cases.estimation_casework_notes import door_tiers, wardrobe_tier_labels
        bands = {interval(boxes[cid], "y") for cid in ids}
        if all({interval(boxes[cid], "y") for cid in group} == bands for group in groups):
            tiers = door_tiers(block.get("wardrobe_height_notes", ()), height["mm"], bands,
                               width["mm"], body[2]-body[0], labels=list(wardrobe_tier_labels(block, views, body)))
    if block.get("floor_casework") and not block.get("wall_mount") and (height["mm"] or 0) > 250:
        residual = height["mm"] - sum(t["mm"] for t in tiers.values()) if tiers else None
        plinth = plinth_height()
        if residual is not None:
            plinth = (derived("construction_assumption", [height, *tiers.values()],
                              lambda overall, *levels: overall-sum(levels),
                              reason="Allocate the unused height below the complete door tiers to the plinth.")
                      if residual >= 20 else None)
        if plinth:
            height = derived("construction_assumption", [height, plinth], lambda h,p: h-p,
                             reason="Floor cabinet body above the plinth, within the overall height.")
            parts.append(part("plinth_visible_run", material="plinth sheet stock", length=width,
                              width=plinth, thickness=face_t))
            review.append("Assumed a recessed floor plinth inside the total height. Verify support and clearance.")
    inside_w = derived("construction_assumption", [width, sheet], lambda w, t: w - 2 * t,
                       reason="Horizontal panels and backing fit between the two sides.")
    inside_h = derived("construction_assumption", [height, sheet], lambda h, t: h - 2 * t,
                       reason="Backing and vertical divisions fit between the top and bottom panels.")
    carcass = "carcass sheet stock"
    parts += [part("carcass_side", 2, material=carcass, length=height, width=depth, thickness=sheet),
              part("carcass_top", material=carcass, length=inside_w, width=depth, thickness=sheet),
              part("carcass_bottom", material=carcass, length=inside_w, width=depth, thickness=sheet),
              part("carcass_back", material="backing sheet stock", length=inside_w, width=inside_h, thickness=back_t)]
    for row in extensions:
        cid = row["contour_id"]
        panel = part("fixed_panel", material="visible panel stock, profile to verify",
                     length=size(row["bbox"], "y", [cid]), width=size(row["bbox"], "x", [cid]), thickness=sheet)
        parts.append({**panel, "instance_ref": f"{vid}:{cid}"})

    group_kinds = [{face_rows[cid]["role"] for cid in group} for group in groups]
    section_widths = block.get("section_widths", {})
    equal_faces, equal_box_width = (equal_drawer_run(view, printed, ids, width, sheet)
                                    if not section_widths and all(kinds == {"drawer"} for kinds in group_kinds)
                                    else (None, None))
    layout = block.get("interior_layout")
    # One shared support per bay boundary, not per drawer row. Paired
    # doors alone do not establish an internal division.
    partitions = sum("drawer" in left or "drawer" in right for left, right in zip(group_kinds, group_kinds[1:]))
    if layout:
        partitions = layout["bays"] - 1
    elif equal_faces:
        partitions = len(ids) - 1
    partitions = block.get("section_divisions", partitions)
    opening = None
    if layout or (len(groups) > 1 and all(kinds == {"drawer"} for kinds in group_kinds)
                  and _aligned_drawer_bays(groups, boxes)):
        opening = derived("construction_assumption", [inside_w, sheet],
                          lambda w,t: (w-partitions*t)/(partitions+1),
                          reason="Equal clear openings after both sides and one shared panel per bay boundary.")
    if partitions:
        clear_depth = derived("construction_assumption", [depth, back_t], lambda d, t: d - t,
                              reason="Vertical divisions stop against the backing.")
        parts.append(part("carcass_divider" if layout else "drawer_bay_divider", partitions, material=carcass,
                          length=inside_h, width=clear_depth, thickness=sheet))
    # Interior drawers share the owner's depth and stock. Resolve each face in
    # its own view so identical contour IDs never alias the exterior doors.
    faces = [(view, cid, face_rows[cid]["role"], boxes[cid]) for cid in ids]
    interior = block.get("interior_drawers", ())
    if interior:
        drawers = {(r["view_id"], r["candidate_id"]) for r in front if r["role"] == "drawer"}
        for row in interior:
            source, cid = row["view_id"], row["contour_id"]
            if (source, cid) not in drawers or source == vid or equal_faces:
                raise ValueError("Interior drawer requires a separate, locked drawer face")
            faces.append((views[source], cid, "drawer", contours(views[source])[cid]))
    for face_view, cid, role, box in faces:
        length, face_h = equal_faces or tuple(casework_span(face_view, printed, axis, interval(box, axis), [cid])
                                              for axis in ("x", "y"))
        if wardrobe and role == "hinged_door" and face_view is view:
            length = door_widths.get(cid, length)
            face_h = direct_span(view, printed, "y", interval(box, "y"), [cid]) or tiers.get(interval(box, "y"), face_h)
            if not face_h["mm"] and not face_h.get("reason") and height["mm"] and body[3] > body[1]:
                face_h = derived("scaled_projection", [height], lambda h: h*(box[3]-box[1])/(body[3]-body[1]),
                                 reason="Scale the wardrobe door within the body above the plinth.")
        if role == "drawer" and not equal_faces:
            length = direct_span(face_view, printed, "x", interval(box, "x"), [cid]) or length
            face_h = direct_span(face_view, printed, "y", interval(box, "y"), [cid]) or face_h
            for span in printed.get(face_view["view_id"], ()):
                label = span.get("cell_labels", {}).get(cid)
                if not label:
                    continue
                proof = dimension(span["value_mm"], "printed_dimension",
                                  [f'{face_view["view_id"]}:{cid}', label, span["source_id"]])
                if span["axis"] == "x" and length["basis"] == "scaled_projection":
                    length = proof
                if span["axis"] == "y" and face_h["basis"] == "scaled_projection":
                    face_h = proof
        if role == "drawer" and layout and face_view["view_id"] == layout["view_id"] and cid in layout["drawer_bays"]:
            if not length["mm"]:
                length = derived("construction_assumption", [opening], lambda w: w-4,
                                 reason="Inset drawer front in the measured bay with 2 mm clearance each side.")
            if not face_h["mm"]:
                _, top, _, bottom = layout["bbox_px"]
                # Group only unlabelled, visually equal faces within the same stack.
                pixels = box[3]-box[1]
                peers = [b[3]-b[1] for v,c,kind,b in faces if v is face_view and kind == "drawer"
                         and layout["drawer_bays"].get(c) == layout["drawer_bays"][cid]
                         and abs((b[3]-b[1])-pixels) <= .04*pixels]
                face_h = derived("scaled_projection", [inside_h], lambda h: h*median(peers)/(bottom-top),
                                 reason="Scale equal drawer heights within the linked interior elevation.")
        ref = f"{face_view['view_id']}:{cid}"
        # Registered dimensions from Front can fill missing spans. Never override
        # an observed value or a conflict found by the native geometry path.
        if face_sizes and ref in face_sizes:
            w, h = face_sizes[ref]
            if length["mm"] is None and not length.get("reason"):
                length = w
            if face_h["mm"] is None and not face_h.get("reason"):
                face_h = h
        span = section_widths.get(cid) if role=="drawer" else None
        if span and (not length.get("mm") or length["mm"]>span["mm"]):
            length = span
        face_part = part(CASEWORK_FRONT_PARTS.get(role, "unresolved_front"), material="visible facade stock",
                         length=length, width=face_h, thickness=face_t)
        if role == "drawer" and ref in block.get("drawer_evidence", {}):
            face_part["count_refs"] = [ref, block["drawer_evidence"][ref]]
        parts.append({**face_part, "instance_ref": ref})
        if role == "drawer":
            slide = derived("construction_assumption", [depth], _slide_depth_mm,
                            reason="Cabinet depth minus 100 mm, rounded down to a 100 mm step.")
            bay_box = (derived("construction_assumption", [opening], lambda w: w-26,
                               reason="Clear opening less the existing 26 mm runner allowance.") if opening else None)
            if cid in section_widths:
                # Even a partial run must not divide the whole cabinet by visible drawers.
                bay_box = None
                if span:
                    bay_box = derived("construction_assumption", [span,sheet],lambda w,t:w-2*t-26,
                                      reason="Use the assigned section, less side sheets and slide clearance.")
            drawer_width = equal_box_width or bay_box or derived(
                "construction_assumption", [length, sheet], lambda w, t: w - 2 * t - 26,
                reason="Use facade span as a bay proxy, allowing side panels and slide clearances.",
            )
            parts.extend(drawer_box_parts(drawer_width, face_h, slide, instance_ref=ref))
            parts.append({**part("drawer_slide", 2, material="drawer slide hardware", length=slide),
                          "unit": "piece", "instance_ref": ref})
        elif role == "hinged_door" and face_h["mm"] is not None:
            parts.append({**part("hinge", _hinges_per_facade(face_h["mm"]), material="hinge hardware"),
                          "unit": "piece", "instance_ref": ref})
        elif role == "lift_up":
            parts.append({**part("gas_lift", material="lift-up hardware, load class to verify"),
                          "unit": "set", "instance_ref": ref})
    return parts, review


def plinth_height(explicit=None):
    if explicit is not None:
        return explicit
    return {**dimension(100, "construction_assumption"), "reason": "Standard plinth height when unspecified."}


def plinth_runs(owner, views, printed):
    by_view = defaultdict(list)
    for row in owner["appearances"]:
        by_view[row["view_id"]].append(row)
    parts = []
    for vid, appearances in by_view.items():
        ordered = sorted(appearances, key=lambda row: row["bbox"][0])
        runs = []
        for row in ordered:
            if (runs and abs(runs[-1][-1]["bbox"][2] - row["bbox"][0]) <= 2
                    and max(abs(runs[-1][0]["bbox"][i] - row["bbox"][i]) for i in (1, 3)) <= 2):
                runs[-1].append(row)
            else:
                runs.append([row])
        for run in runs:
            ids = [row["contour_id"] for row in run]
            view = views[vid]
            bounds = run[0]["bbox"][0], run[-1]["bbox"][2]
            length = direct_span(view, printed, "x", bounds, ids) or casework_span(view, printed, "x", bounds, ids)
            height = plinth_height(direct_span(view, printed, "y", interval(run[0]["bbox"], "y"), ids))
            parts.append(part("plinth_visible_run", material="plinth sheet stock",
                              length=length, width=height, thickness=stock(17)))
    return parts


def worktop_spans(blocks, views, printed):
    """Size the shared footprint using lower carcasses bound to one plan contour."""
    footprints = [block["depth_proxy"] for block in blocks.values() if block.get("depth_proxy", {}).get("value_mm")]
    view_ids = {row["view_id"] for row in footprints}
    if len(view_ids) != 1 or {row["axis"] for row in footprints} != {"x", "y"}:
        return dimension(None, "unresolved"), dimension(None, "unresolved")
    shared = set.intersection(*(set(row["contour_ids"]) for row in footprints))
    if len(shared) != 1:
        return dimension(None, "unresolved"), dimension(None, "unresolved")
    view = views[next(iter(view_ids))]
    result = []
    for axis in "xy":
        across = [row for row in footprints if row["axis"] == axis]
        far = [row["projection_binding"]["mapped_frontage_px"][1] for row in footprints
               if row["projection_binding"]["plan_frontage_axis"] == axis]
        size = view["width" if axis == "x" else "height"]
        starts = [row["bounds_1000"][0] * size / 1000 for row in across]
        if not far or max(starts) - min(starts) > 3:
            return dimension(None, "unresolved"), dimension(None, "unresolved")
        ids = list(dict.fromkeys(cid for row in footprints for cid in row["contour_ids"]))
        result.append(casework_span(view, printed, axis, (min(starts), max(far)), ids))
    return tuple(result)


def is_kitchen_name(name):
    return bool(re.search(r"\bkitchen\b|кухн", name or "", re.I))


def shared_part(owner, blocks, views, printed, worktop_outline=None, worktop_cutouts=(), *, kitchen_worktop=False):
    result = {"id": owner["id"], "role": owner["role"], "quantity": owner["quantity"],
              "unit": owner.get("unit", "piece"), "attached_block_ids": owner.get("attached_block_ids", []), "parts": []}
    if owner["role"] == "plinth" and owner.get("appearances"):
        appearances = list(owner["appearances"])
        for block_id in result["attached_block_ids"]:
            installed = blocks.get(block_id, {}).get("installed_height", {})
            vid = installed.get("view_id")
            if (installed.get("to") != "floor at plinth bottom" or vid not in views
                    or any(row["view_id"] == vid for row in appearances)):
                continue
            cid = installed["contour_ids"][-1]
            appearances.append({"view_id": vid, "contour_id": cid, "bbox": contours(views[vid])[cid]})
        result["parts"] = plinth_runs({"appearances": appearances}, views, printed)
        result["review"] = ["Visible runs in one kit. Return pieces require independent source evidence."]
    elif owner["role"] == "worktop":
        length, width = worktop_spans(blocks, views, printed)
        result["parts"] = [part("shared_worktop", material="worktop stock, finish to verify",
                                length=length, width=width, thickness=stock(30))]
        if kitchen_worktop:
            result["parts"][0]["kitchen_worktop"] = True
        if worktop_outline:
            result["parts"][0]["worktop_outline"] = worktop_outline
            result["review"] = ["Worktop material area follows the outside outline. Verify material and seams."]
        else:
            result["review"] = ["Worktop dimensions describe the plan envelope. Verify the outside outline."]
        if worktop_cutouts:
            result["parts"][0]["worktop_cutouts"] = worktop_cutouts
    else:
        result["review"] = ["Shared component construction unresolved."]
    return result


def compile_geometry_parts(analyze, geometry, views, *, stock_notes=None):
    """Preserve locked identities and report unsupported construction explicitly."""
    if (geometry["stage"] != "Block Geometry" or analyze["version"] != geometry["analyze_version"]
            or analyze["source_audit_sha256"] != geometry["source_audit_sha256"]
            or analyze["objects"].keys() != geometry["objects"].keys()):
        raise ValueError("Analyze and Block Geometry must describe the same source and objects")
    objects = {}
    for oid, obj in analyze["objects"].items():
        evidence = geometry["objects"][oid]
        printed = evidence["printed_dimensions"]
        planner = obj["planner"]
        readings = {row["block_id"]: row for row in evidence["blocks"]}
        blocks = planner["blocks"]
        understanding = analyze.get("understanding", {}).get(oid, {})
        explicit_stock = (stock_notes or {}).get(oid, {})
        grain = visible_grain_evidence(understanding)
        if "finish_surfaces" in understanding and not _corroborated_carcass_side_finish(
                understanding, grain.get("carcass_side")):
            grain.pop("carcass_side", None)
        surface_links = _structural_finish_links(blocks, understanding, grain)
        visible_side = grain.get("carcass_side", {})
        drawer_face = grain.get("drawer_front", {})
        reuse_face_stock = (sum(block["basis"] == "shared_drawer_frame" for block in blocks) == 1
                            and not obj["front"].get("material_callouts")
                            and _matching_finish(visible_side, drawer_face))
        has_carcass = any(block["basis"] in CASEWORK_BASES | {"shared_drawer_frame"} for block in blocks)
        frame_sheet = {}
        sides = grain.get("frame_side", {})
        matching_side_finish = bool(sides.get("finish_group") and sides.get("material") == VENEERED_MDF)
        if not obj["front"].get("material_callouts"):
            if has_carcass and "carcass" not in explicit_stock:
                # Shared pre-cut thickness requires geometric identification
                # of a visible carcass side. Role-level evidence is enough for
                # a finish estimate on that side, but not for frame dimensions.
                carcass = grain.get("carcass_side", {})
                if "finish_surfaces" not in understanding or any(
                        cue.get("contour_ref") for cue in carcass.get("surfaces", ())):
                    frame_sheet.update(_compatible_frame_stock(grain))
        else:
            matching_side_finish = False
        if (len(readings) != len(evidence["blocks"]) or len(readings) != len(blocks)
                or {row["id"]: row["basis"] for row in blocks} != {bid: row["basis"] for bid, row in readings.items()}):
            raise ValueError(f"{oid} Block Geometry must cover the exact locked Blocks")
        object_views = {view["view_id"]: view for view in views if view["object_id"] == oid}
        front = obj["front"]["faces"]
        owners = defaultdict(list)
        for owner in planner.get("object_parts", []):
            if owner.get("envelope_block_id"):
                owners[owner["envelope_block_id"]].append(owner)
        result = {"blocks": [], "shared_parts": []}
        consumed = set()
        casework_refs = [f'{appearance["view_id"]}:{cid}' for block in blocks
                         if block["basis"] in CASEWORK_BASES for appearance in block["appearances"]
                         for group in block["positions"] for cid in group]
        casework_refs.extend(f'{row["view_id"]}:{row["contour_id"]}' for block in blocks
                             for row in block.get("interior_drawers", ()))
        if len(casework_refs) != len(set(casework_refs)):
            raise ValueError(f"{oid} has multiple Blocks claiming the same facade")
        if casework_refs:
            scope = set(casework_refs) | {f'{appearance["view_id"]}:{cid}' for block in blocks
                                         if block["basis"] == "shared_drawer_frame"
                                         for appearance in block["appearances"] for cid in appearance["drawer_faces"]}
            result["unassigned_fronts"] = [
                {"instance_ref": ref, "role": row["role"], "reason": "No locked casework position owns this observation."}
                for row in front if row["role"] in CASEWORK_FRONT_PARTS.keys() | {"unresolved_front", "pull_out_shelf"}
                and (ref := f'{row["view_id"]}:{row.get("candidate_id")}') not in scope
            ]
        for block in blocks:
            bid = block["id"]
            measurements = readings[bid]["measurements"]
            row = {"block_id": bid, "construction": block["basis"], "envelope": {
                key: geometry_dimension(value) for key, value in measurements.items()}, "parts": []}
            try:
                if block["basis"] == "shared_drawer_frame":
                    row["parts"], row["review"] = drawer_frame_parts(
                        block, measurements, object_views, printed, front, stock_notes=explicit_stock,
                        reuse_face_stock=reuse_face_stock,
                    )
                elif block["basis"] == "matched_framed_panel":
                    side_finish = surface_links.get((bid, "frame_side"), {})
                    shared_stock = frame_sheet.copy()
                    if ("carcass" not in explicit_stock and not obj["front"].get("material_callouts")
                            and not grain.get("frame_backing")
                            and not any(cue["role"] == "frame_backing" for cue in understanding.get("finish_surfaces", ()))
                            and _matching_finish(grain.get("frame_cap", {}), drawer_face)
                            and sum(other["basis"] == "shared_drawer_frame" and bool(
                                _blocks_share_finish_boundary(block, other)
                            ) for other in blocks) == 1):
                        shared_stock.setdefault("frame_backing", {
                            **stock(_CARCASS_STOCK_MM),
                            "reason": "Budget the unmarked central core from the attached carcass's provisional stock.",
                        })
                    row["parts"], row["review"] = framed_panel_parts(
                        block, measurements, object_views, printed, analyze["islands"], shared_stock=shared_stock,
                        matching_side_finish=matching_side_finish or bool(side_finish),
                    )
                elif block["basis"] == "independently_supported_extension":
                    owner, = owners[bid]
                    row["parts"], row["review"] = supported_top_parts(block, measurements, object_views, printed, front, owner)
                    row["object_part_id"] = owner["id"]
                    consumed.add(owner["id"])
                elif block["basis"] in CASEWORK_BASES:
                    row["parts"], row["review"] = casework_parts(
                        block, measurements, object_views, printed, front, stock_notes=explicit_stock,
                    )
                else:
                    row["review"] = ["Construction pattern unresolved."]
            except (KeyError, ValueError, StopIteration, IndexError) as exc:
                row["review"] = [f"Incomplete construction evidence: {exc}"]
            result["blocks"].append(row)
        for owner in planner.get("object_parts", []):
            if owner["id"] in consumed:
                continue
            try:
                row = shared_part(owner, {bid: item["measurements"] for bid, item in readings.items()},
                                  object_views, printed, evidence.get("worktop_outline"),
                                  evidence.get("worktop_cutouts", ()),
                                  kitchen_worktop=is_kitchen_name(understanding.get("name")))
            except (KeyError, IndexError) as exc:
                row = {"id": owner["id"], "role": owner["role"], "parts": [], "review": [f"Incomplete component evidence: {exc}"]}
            result["shared_parts"].append(row)
        finish_visible_parts(result, understanding, grain=grain, surface_links=surface_links)
        objects[oid] = result
    return {"stage": "CB Parts", "version": VERSION, "status": "preliminary_requires_review",
            "source_audit_sha256": analyze["source_audit_sha256"], "provider_calls": 0, "objects": objects}


def _compatible_frame_stock(grain):
    """Use compatible carcass stock before deriving frame clearances and cut sizes."""
    sides = grain.get("carcass_side", {})
    group = sides.get("finish_group")
    if not group or sides.get("material") != VENEERED_MDF:
        return {}
    stock_by_role = {}
    for role in ("frame_cap", "frame_backing"):
        panel = grain.get(role, {})
        if panel.get("finish_group") == group and panel.get("material") == VENEERED_MDF:
            stock_by_role[role] = {
                **dimension(_CARCASS_STOCK_MM, "construction_assumption", dict.fromkeys([*sides["refs"], *panel["refs"]])),
                "reason": "Reuse the compatible veneered carcass stock for framing panels.",
            }
    return stock_by_role


def _known_dimension(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def _estimated_cabinet_shelf_depth(row, owner_parts):
    """Use evidence from the cabinet that physically owns this shelf."""
    if any(row.get(flag) for flag in ("has_freeform_contours", "has_internal_cutouts", "has_pockets")):
        return None
    block_id = row.get("block_id")
    peers = [part for part in owner_parts if part is not row and (
        not block_id or not part.get("block_id") or part["block_id"] == block_id
    )]
    shelf_depths = []
    panel_depths = []
    panel_roles = set()
    for peer in peers:
        depth = peer["dimensions"].get("width", {})
        if not _known_dimension(depth.get("mm")):
            continue
        if peer["role"] == "cabinet_shelf":
            shelf_depths.append(depth)
        elif peer["role"] in {"carcass_top", "carcass_bottom"}:
            panel_depths.append(depth)
            panel_roles.add(peer["role"])
    if shelf_depths:
        candidates = shelf_depths
        reason = "Estimated from matching internal shelves within the same cabinet."
    elif panel_roles == {"carcass_top", "carcass_bottom"}:
        candidates = panel_depths
        reason = "Estimated from the matching top and bottom panel depths of the same cabinet."
    else:
        return None
    if len({candidate["mm"] for candidate in candidates}) != 1:
        return None
    return {"mm": candidates[0]["mm"], "basis": "construction_assumption", "reason": reason,
            "refs": list(dict.fromkeys(ref for candidate in candidates for ref in candidate.get("refs", ())))}


def _estimated_part_dimensions(row, owner_parts, object_parts, envelope):
    """Resolve compatible part estimates before final Parts and for old snapshots."""
    result = dict(row["dimensions"])
    if row["role"] in {"led_strip_run", "drawer_slide", "pull_out_shelf_slide"}:
        return result
    cabinet_shelf = row["role"] == "cabinet_shelf"
    if cabinet_shelf and not _known_dimension(result.get("width", {}).get("mm")):
        if depth := _estimated_cabinet_shelf_depth(row, owner_parts):
            result["width"] = depth
    peer_groups = (owner_parts,)  # Another cabinet can have different dimensions.
    for axis in (("length",) if cabinet_shelf else ("length", "width")):
        if axis not in result or _known_dimension(result[axis].get("mm")):
            continue
        for peers in peer_groups:
            values = [other["dimensions"].get(axis, {}) for other in peers if other["role"] == row["role"]]
            values = [value for value in values if _known_dimension(value.get("mm"))]
            if values and len({value["mm"] for value in values}) == 1:
                result[axis] = {**values[0], "basis": "construction_assumption",
                                "reason": "Estimated from a matching part in the same object."}
                break
        if (not cabinet_shelf and axis == "length" and "width" not in result
                and not _known_dimension(result[axis].get("mm"))):
            span = envelope.get("width", {})
            if _known_dimension(span.get("mm")):
                result[axis] = {**span, "basis": "construction_assumption",
                                "reason": "Estimated one linear run along its owning block."}
    return result



def finalize_part_dimensions(parts):
    """Persist the same accepted dimensions consumed by Materials and Labor."""
    for obj in parts["objects"].values():
        scopes = [*obj["blocks"], *obj["shared_parts"]]
        object_parts = [row for scope in scopes for row in scope["parts"]]
        for scope in scopes:
            for row in scope["parts"]:
                row["dimensions"] = _estimated_part_dimensions(
                    row, scope["parts"], object_parts, scope.get("envelope", {}))
    parts["geometry_finalization"] = "critical_geometry_v1"
