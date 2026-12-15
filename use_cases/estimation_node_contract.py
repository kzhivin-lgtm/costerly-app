"""One vocabulary and code-issued identity at Estimation stage boundaries.

Source observations, construction recipes and purchasable Parts are different
entities. Their relationship is explicit here; human labels never join records.
Legacy basis/Part names stay readable without renaming saved source references.
"""
from collections import Counter

VERSION = "estimation_nodes_v1"
STANDARD_CASEWORK_BASES = frozenset({"visible_front_band", "assumed_width_split", "tall_stack_candidate"})
NATIVE_CASEWORK_BASES = frozenset({"source_labelled_drawer_bank", "drawer_and_pull_out_bay",
    "return_door_band", "assumed_lower_frame_split", "mirror_upright"})
CASEWORK_BASES = STANDARD_CASEWORK_BASES | NATIVE_CASEWORK_BASES | {"shared_drawer_frame"}

# A semantic finding can be represented by a different, explicitly named Part.
SEMANTIC_PART_ROLES = {
    "drawer": frozenset({"drawer_front"}), "hinged_door": frozenset({"door_front"}),
    "lift_up": frozenset({"lift_up_front"}), "support_leg": frozenset({"support_leg"}),
    "mirror": frozenset({"mirror_glass", "mirror"}),
    "pull_out_shelf": frozenset({"pull_out_shelf"}),
    "fixed_open_shelf": frozenset({"fixed_open_shelf", "cabinet_shelf"}),
    "fixed_panel": frozenset({"fixed_panel"}),
    "worktop": frozenset({"shared_worktop", "tabletop"}),
    "lighting": frozenset({"led_strip_run", "light_fixture"}),
    "glazed_zone": frozenset({"glass_panel", "glass_box_lid", "glass_box_bottom", "glass_box_long_wall", "glass_box_end_wall"}),
    "glass_box": frozenset({"glass_box_lid", "glass_box_bottom", "glass_box_long_wall", "glass_box_end_wall"}),
    "window_closure": frozenset({"closure_exterior_skin"}), "coat_hook": frozenset({"coat_hook"}),
}
PART_MATERIAL_ROLES = {
    **dict.fromkeys(("carcass_side", "carcass_top", "carcass_bottom", "drawer_bay_divider", "carcass_divider"), "carcass_sheet"),
    **dict.fromkeys(("carcass_back", "drawer_box_bottom"), "backing_sheet"),
    **dict.fromkeys(("drawer_box_side", "drawer_box_end", "cabinet_shelf", "fixed_open_shelf", "pull_out_shelf", "mirror_mounting_panel"), "internal_sheet"),
    **dict.fromkeys(("drawer_front", "door_front", "lift_up_front", "fixed_panel", "seat_cover", "frame_backing", "frame_cap", "frame_side", "vertical_rib", "plinth_front", "plinth_return", "plinth_visible_run", "closure_exterior_skin"), "visible_sheet"),
    **dict.fromkeys(("tabletop", "shared_worktop"), "worktop_sheet"),
    "tabletop_underlayer": "worktop_substrate", "support_leg": "leg", "light_fixture": "light_fixture",
    "drawer_slide": "drawer_slide", "pull_out_shelf_slide": "pull_out_shelf_slide", "hinge": "hinge", "gas_lift": "gas_lift",
    "mirror_glass": "mirror", "mirror": "mirror", "wardrobe_rail": "wardrobe_rail",
}
LINEAR_PART_ROLES = frozenset({"led_strip_run"})
COUNT_PART_ROLES = frozenset({"drawer_slide", "pull_out_shelf_slide", "hinge", "gas_lift", "push_latch", "coat_hook", "wardrobe_rail", "light_fixture"})


def critical_axes(block):
    """Geometry required by the node, independent of its observation producer."""
    basis = block.get("basis", block.get("role"))
    if basis == "mirror_upright":
        return ("width", "height")
    if basis in CASEWORK_BASES:
        return ("width", "height", "depth")
    return ()


def node_descriptor(ident, role, *, kind):
    axes = critical_axes({"basis": role})
    shape = "assembly_envelope" if axes else "unknown"
    if role == "mirror_upright" or role in {"mirror", "fixed_panel", "fixed_open_shelf", "worktop", "glazed_zone", "glass_box", "window_closure"}:
        shape = "surface"
    elif role == "lighting":
        shape = "linear_or_fixture"
    elif role in {"coat_hook", "support_leg"}:
        shape = "countable"
    return {"node_id": ident, "geometry_kind": shape, "critical_axes": list(axes),
            "node_role": "casework" if role in CASEWORK_BASES - {"mirror_upright"} else role}


def part_reference(row, owner, ordinal, *, object_id=None):
    """Consume issued IDs; adapt old reports once using their original spelling."""
    role = row["role"]
    prefix = f"{owner}:{role}:"
    local = row.get("part_id") or f"{prefix}{ordinal:03d}"
    if not isinstance(local, str) or not local.startswith(prefix) or not local[len(prefix):].isdigit():
        raise ValueError("Part reference has a foreign owner or role")
    return f"{object_id}:{local}" if object_id is not None else local


def issue_part_references(rows):
    """Issue once in Parts Check; later ordering or geometry cannot rename a Part."""
    counters, seen = Counter(), set()
    reserved = [part_reference(row, row["owner_id"], 1) for row in rows if row.get("part_id")]
    if len(reserved) != len(set(reserved)):
        raise ValueError("Duplicate issued Part reference")
    reserved = set(reserved)
    for row in rows:
        owner = row["owner_id"]
        counters[owner] += 1
        if row.get("part_id"):
            ref = part_reference(row, owner, counters[owner])
        else:
            ref = part_reference(row, owner, counters[owner])
            while ref in reserved or ref in seen:
                counters[owner] += 1
                ref = part_reference(row, owner, counters[owner])
        seen.add(ref)
        row["part_id"] = ref
    return rows


def node_reference(object_id, node_id):
    """A single issued selection token for an existing scoped node, not a new ID."""
    return f"{object_id}:{node_id}"


def shelf_targets(source, shelves):
    """Bind distinct callout tips to the directly supporting physical shelves."""
    matches = []
    for tip in source["tips"]:
        x,y = tip["xy_px"]
        candidates = []
        for shelf in shelves:
            left,top,right,bottom = shelf["bbox_px"]
            if left<=x<=right and y<(top+bottom)/2 and top-y<=2*(bottom-top):
                candidates.append((abs(top-y),shelf["candidate_id"]))
        candidates.sort()
        if not candidates or len(candidates)>1 and candidates[0][0]==candidates[1][0]:
            return []
        matches.append(candidates[0][1])
    return matches if len(set(matches))==len(matches) else []
