"""Source-linked assembly outlines kept separate from material ownership."""

from collections import defaultdict
from copy import deepcopy


def complete_native_assemblies(plan, view, *, additions, plinth_ids, front_ids):
    """Extend fixed assemblies with exclusive source contours from one view."""
    result = deepcopy(plan)
    vid = view["view_id"]
    native = {row["id"]: row["polygon"] for row in view["candidates"]}
    blocks = {row["id"]: row for row in result["blocks"]}
    if additions.keys() != blocks.keys():
        raise ValueError("Block Locator must preserve all block IDs")
    claimed = defaultdict(set)
    for bid, block in blocks.items():
        for ident in block["appearances"][vid] + block.get("supporting_contours", []):
            claimed[ident].add(bid)
    reserved = {ident for row in result["object_parts"] if row["role"] == "plinth"
                and row.get("source_view_id") == vid for ident in row["contour_ids"]}
    if not (set(plinth_ids) | reserved | {ident for ids in additions.values() for ident in ids}) <= native.keys():
        raise ValueError("unknown native source contour")
    issues = []
    for ident in plinth_ids:
        if ident in front_ids:
            issues.append({"contour_id": ident, "reason": "plinth proposal conflicts with an operating or mirrored face"})
        else:
            reserved.add(ident)
    conflicting_reserved = reserved & front_ids
    issues.extend({"contour_id":cid, "reason":"existing plinth conflicts with a typed Front target"}
                  for cid in sorted(conflicting_reserved))
    reserved.difference_update(front_ids)
    for item in list(result["object_parts"]):
        if item["role"] == "plinth" and item.get("source_view_id") == vid:
            item["contour_ids"] = [cid for cid in item["contour_ids"] if cid not in front_ids]
            if not item["contour_ids"]:
                result["object_parts"].remove(item)
    for ident in reserved:
        claimed.pop(ident, None)
    for ident, owners in claimed.items():
        if len(owners) != 1:
            raise ValueError(f"existing native contour has multiple owners: {ident}")
    pending = defaultdict(set)
    for bid, items in additions.items():
        for ident in items:
            if ident in reserved or (ident in claimed and bid not in claimed[ident]):
                issues.append({"contour_id": ident, "block_id": bid, "reason": "contour already has a different owner"})
            else:
                pending[ident].add(bid)
    for ident, owners in pending.items():
        if len(owners) == 1:
            claimed[ident].update(owners)
        else:
            issues.append({"contour_id": ident, "block_ids": sorted(owners), "reason": "competing block claims"})
    for bid, block in blocks.items():
        contour_ids = sorted(ident for ident, owners in claimed.items() if bid in owners)
        block["appearances"][vid] = contour_ids
        if "members" in block:
            block["members"] = contour_ids
        block.setdefault("structural_contours", {})[vid] = [ident for ident in contour_ids if ident not in front_ids]
        if "supporting_contours" in block:
            block["supporting_contours"] = [ident for ident in block["supporting_contours"] if ident not in reserved]
        block.setdefault("envelopes", {})[vid] = {"basis": "native_assembly_members", "contour_ids": contour_ids,
                                                   "polygons_px": [native[ident] for ident in contour_ids]}
    if reserved:
        plinth = next((part for part in result["object_parts"] if part["role"] == "plinth"), None)
        if plinth is None:
            plinth = {"id": "plinth-kit", "role": "plinth", "quantity": 1, "unit": "set"}
            result["object_parts"].append(plinth)
        plinth.update(source_view_id=vid, contour_ids=sorted(reserved))
    result["locator_issues"] = issues
    return result


def link_supported_worktop(plan):
    """Record one projected owner for the top while keeping its part identity."""
    supports = {row["id"] for row in plan["blocks"] if row["basis"] == "independently_supported_extension"}
    for part in plan["object_parts"]:
        if part["role"] != "worktop":
            continue
        linked = supports.intersection(part.get("attached_block_ids", []))
        if len(linked) == 1:
            part["envelope_block_id"] = next(iter(linked))
    return plan


def bind_raster_supported_envelope(plan, reading, packet):
    """Use source region pixels for a mounted top and its visible vertical legs."""
    selected = reading["supported_assembly"]
    bid = selected["id"]
    part, = [row for row in plan["object_parts"] if row.get("envelope_block_id") == bid]
    regions = {row["id"]: row for row in packet["regions"]}
    top = regions[selected["top_region_id"]]
    top_ids, leg_ids = [top["id"]], []
    for ident in selected["leg_region_ids"]:
        left, upper, right, lower = regions[ident]["bbox"]
        if lower - upper >= 2 * (right - left):
            leg_ids.append(ident)
        elif min(right, top["bbox"][2]) - max(left, top["bbox"][0]) >= .7 * (right - left) and (
                lower > top["bbox"][3] and lower - top["bbox"][3] <= .12 * (top["bbox"][3] - top["bbox"][1])):
            top_ids.append(ident)
    if not leg_ids:
        raise ValueError("no vertical support bound to the projected assembly")
    return {"block_id": bid, "part_id": part["id"], "basis": "visible raster regions",
            "view_id": reading["view_id"], "top_region_ids": list(dict.fromkeys(top_ids)),
            "support_region_ids": list(dict.fromkeys(leg_ids)), "frame_size_px": packet["size"]}


_FRONT_ROLES = {"drawer", "pull_out_shelf", "hinged_door", "lift_up", "mirror"}


def typed_front_ownership(plan, view, faces):
    """Keep recognized identity; bind unowned targets only to a unique source plane.

    The source seed band, its edge direction and continuous native side edges
    are independent of a model-grown assembly bbox. Stacked competing owners
    stay unresolved. No price, quantity or filename inference is involved.
    """
    from math import hypot
    from statistics import median

    vid = view["view_id"]
    native = {row["id"]: row for row in view["candidates"]}
    typed = {f["candidate_id"]: f for f in faces if f["view_id"] == vid
             and f.get("candidate_id") in native and f["role"] in _FRONT_ROLES}
    blocks = {b["id"]: b for b in plan["blocks"]}
    locked = defaultdict(set)
    for bid, block in blocks.items():
        for cid in block["appearances"].get(vid, ()):
            if cid in typed:
                locked[cid].add(bid)

    def edges(cid):
        p = native[cid]["polygon"]
        return list(zip(p, p[1:] + p[:1]))

    def slope(cid):
        horizontal = [(abs(b[0]-a[0]), (b[1]-a[1])/(b[0]-a[0]))
                      for a,b in edges(cid) if abs(b[0]-a[0]) > .5*(native[cid]["bbox"][2]-native[cid]["bbox"][0])]
        return max(horizontal)[1] if horizontal else None

    profiles = {}
    for bid, block in blocks.items():
        seeds = [cid for cid, owners in locked.items() if owners == {bid}
                 and typed[cid]["role"] in {"drawer", "hinged_door", "lift_up"}]
        if not seeds:
            continue
        boxes = [native[cid]["bbox"] for cid in seeds]
        slopes = [slope(cid) for cid in seeds if slope(cid) is not None]
        if slopes:
            profiles[bid] = {"span": (min(b[0] for b in boxes), max(b[2] for b in boxes)),
                             "top": min(b[1] for b in boxes), "bottom": max(b[3] for b in boxes),
                             "slope": median(slopes), "seed_ids": seeds}
    result = []
    for cid, face in typed.items():
        proof, candidates = {}, sorted(locked[cid])
        basis = "locked_source_front"
        if not candidates:
            basis = "source_front_plane"
            box = native[cid]["bbox"]; width = box[2]-box[0]; target_slope = slope(cid)
            for bid, profile in profiles.items():
                low, high = profile["span"]
                overlap = max(0, min(high,box[2])-max(low,box[0]))
                if (face["role"] != "pull_out_shelf" or width <= 0 or overlap/width < .95
                        or target_slope is None or abs(target_slope-profile["slope"]) > .10):
                    continue
                # Both native side boundaries must continuously bracket the
                # target and the seed row. A distant panel in the same X band
                # alone cannot establish ownership.
                plane_slope = profile["slope"]
                points = [point for seed in [cid, *profile["seed_ids"]] for point in native[seed]["polygon"]]
                top = min(y-plane_slope*x for x,y in points)
                bottom = max(y-plane_slope*x for x,y in points)
                margin = max(2., .05*(high-low))
                side_proofs = []
                for side in (low, high):
                    witnesses = []
                    for other in native:
                        for a,b in edges(other):
                            dy = abs(b[1]-a[1])
                            if (dy > 0 and abs(b[0]-a[0]) <= .15*dy
                                    and min(a[1]-plane_slope*a[0],b[1]-plane_slope*b[0]) <= top+margin
                                    and max(a[1]-plane_slope*a[0],b[1]-plane_slope*b[0]) >= bottom-margin
                                    and max(abs(a[0]-side),abs(b[0]-side)) <= margin):
                                witnesses.append(other)
                    side_proofs.append(sorted(set(witnesses)))
                if all(side_proofs):
                    candidates.append(bid)
                    proof[bid] = {"seed_ids": profile["seed_ids"], "side_contours": side_proofs,
                                  "frontage_overlap": overlap/width}
        result.append({"instance_ref":vid+":"+cid, "candidate_id":cid, "role":face["role"],
                       "candidate_owner_ids":candidates, "owner_id":candidates[0] if len(candidates)==1 else None,
                       "status":"owned" if len(candidates)==1 else "ownership_conflict" if candidates else "ownership_pending",
                       "basis":basis, "proof":proof})
    return result


def apply_typed_front_ownership(plan, view, dispositions, resolved):
    """Only proved owners may claim typed targets; free-shell guesses cannot."""
    result = deepcopy(resolved)
    protected = {row["candidate_id"] for row in dispositions}
    result["plinth_ids"] = [cid for cid in result["plinth_ids"] if cid not in protected]
    for ids in result["additions"].values():
        ids[:] = [cid for cid in ids if cid not in protected]
    locked = {cid for block in plan["blocks"] for cid in block["appearances"].get(view["view_id"], ())}
    for row in dispositions:
        if row["status"] == "owned" and row["candidate_id"] not in locked:
            result["additions"][row["owner_id"]].append(row["candidate_id"])
    return result
