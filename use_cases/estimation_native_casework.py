"""Recover named fittings and visible interior casework from native PDF paths."""

from hashlib import sha256
import re

from use_cases.estimation_cb_geometry_parts import derived, dimension, part
from use_cases.estimation_v9_inventory import apply_source_findings
from use_cases.manufacturing_lexicon import lookup, normalize_hebrew

_INTERNAL_SHELF = re.compile(r"\b(?:מדף פנימי|internal shelf|interior shelf|внутренняя полка)\b", re.I)


def _named_views(inventory, views, matches, *, include_evidence=False):
    observations = [*inventory.get("unassigned_source_findings", ()),
                    *(row for obj in inventory["objects"].values()
                      for row in obj.get("source_review_findings", ()))]
    return {row["source"]["view_id"] for row in observations
            if row["source"].get("view_id") in views and (
                matches(row["source"].get("source_text") or "")
                or include_evidence and row["role"] in {"fixed_open_shelf", "cabinet_shelf"}
                and matches(row["source"].get("evidence") or ""))}


def _native_paths(pdf, view):
    import pymupdf

    page = pdf[view["page"] - 1]
    w, h = page.rect.width, page.rect.height
    a, b, c, d = view["bbox_normalized"]
    frame = pymupdf.Rect(a * w, b * h, c * w, d * h)
    paths = [path for path in page.get_drawings() if frame.contains(path["rect"])]
    return page.rect, frame, paths


def _regular_hook_row(frame, paths):
    circles = [path["rect"] for path in paths
               if .005 * frame.width <= path["rect"].width <= .07 * frame.width
               and .90 <= path["rect"].height / path["rect"].width <= 1.10
               and path["items"] and all(item[0] == "c" for item in path["items"])
               and abs(path["items"][0][1] - path["items"][-1][-1]) <= .05 * path["rect"].width]
    rings = [outer for outer in circles if any(
        .18 <= inner.width / outer.width <= .8 and outer.contains(inner)
        and abs(inner.x0 + inner.x1 - outer.x0 - outer.x1) <= .12 * outer.width
        and abs(inner.y0 + inner.y1 - outer.y0 - outer.y1) <= .12 * outer.height
        for inner in circles)]
    groups = {}
    for ring in rings:
        group = sorted((r for r in rings if .85 <= r.width / ring.width <= 1.15
                        and abs(r.y0 - ring.y0) <= .25 * ring.height), key=lambda r: r.x0)
        gaps = [right.x0 - left.x0 for left, right in zip(group, group[1:])]
        if gaps and min(gaps) > ring.width and max(gaps) <= 1.25 * min(gaps):
            groups[tuple(tuple(r) for r in group)] = group
    return next(iter(groups.values())) if len(groups) == 1 else ()


def recover_named_coat_hooks(inventory, views, pdf):
    """Require a literal hook note plus one uniquely identified row of drawn symbols."""
    additions = []
    named = _named_views(inventory, views,
                         lambda text: any(term["id"] == "hardware.coat_hook" for term in lookup(text)))
    by_object = {}
    for vid in sorted(named):
        view = views[vid]
        page, frame, paths = _native_paths(pdf, view)
        if row := _regular_hook_row(frame, paths):
            by_object.setdefault(view["object_id"], []).append((vid, page, row))
    for oid, rows in by_object.items():
        if len(rows) != 1 or any(item["role"] == "coat_hook" for item in inventory["objects"][oid]["items"]):
            continue
        vid, page, rings = rows[0]
        for r in rings:
            additions.append({"role": "coat_hook", "scope": "block_member", "stage": "native_clothing_hardware",
                "source": {"page": views[vid]["page"], "view_id": vid,
                           "bbox_normalized": [r.x0 / page.width, r.y0 / page.height,
                                               r.x1 / page.width, r.y1 / page.height],
                           "evidence": "Individual native symbol in a row identified by the coat-hook callout."}})
    if additions:
        apply_source_findings(inventory, views.values(), additions)


def _panel_rectangles(frame, paths):
    boxes = set()
    for path in paths:
        if len(path["items"]) != 1:
            continue
        command, geometry, *_ = path["items"][0]
        b = path["rect"]
        if command == "qu":
            corners = {(round(x, 2), round(y, 2)) for x in (b.x0, b.x1) for y in (b.y0, b.y1)}
            if {(round(p.x, 2), round(p.y, 2)) for p in geometry} != corners:
                continue
        elif command != "re":
            continue
        if b.width >= .007 * frame.width and b.height >= .003 * frame.height:
            boxes.add(tuple(b))
    return sorted(boxes)


def _interior_bays(frame, rectangles):
    candidates = []
    for left, top, right, bottom in rectangles:
        width, height = right - left, bottom - top
        if width < .12 * frame.width or height < .62 * frame.height:
            continue
        shelves = [r for r in rectangles if abs(r[0] - left) <= .008 * width
                   and abs(r[2] - right) <= .008 * width
                   and .025 * height < r[1] - top and .025 * height < bottom - r[3]
                   and r[3] - r[1] <= .035 * height]
        if shelves:
            candidates.append(((left, top, right, bottom), shelves))
    if len(candidates) < 2:
        return ()
    for (first, _), (second, _) in zip(candidates, candidates[1:]):
        gap = second[0] - first[2]
        if not (.004 * frame.width <= gap <= .05 * frame.width
                and abs(first[1] - second[1]) <= .015 * frame.height
                and abs(first[3] - second[3]) <= .015 * frame.height):
            return ()
    return candidates


def _from_view(row, vid):
    binding = row.get("source_component_binding") or {}
    return any(o.get("source", {}).get("view_id") == vid
               for surface in binding.get("surfaces", ()) for o in surface.get("observations", ()))


def recover_interior_casework(parts, inventory, views, pdf):
    """Use drawn aperture edges and full-width shelf plates in an identified interior elevation."""
    named = _named_views(inventory, views, lambda text: _INTERNAL_SHELF.search(normalize_hebrew(text)),
                         include_evidence=True)
    by_object = {}
    for vid in sorted(named):
        view = views[vid]
        page, frame, paths = _native_paths(pdf, view)
        if bays := _interior_bays(frame, _panel_rectangles(frame, paths)):
            by_object.setdefault(view["object_id"], []).append((vid, page, bays))
    for oid, findings in by_object.items():
        obj = parts["objects"][oid]
        cabinets = [block for block in obj["blocks"] if any(p["role"] == "carcass_side" for p in block["parts"])]
        if len(cabinets) != 1 or len(findings) != 1:
            continue
        cabinet, = cabinets
        (vid, page, bays), = findings
        rows = cabinet["parts"]
        dims = {p["role"]: p["dimensions"] for p in rows if p["role"] in {"carcass_top", "carcass_back"}}
        if set(dims) != {"carcass_top", "carcass_back"}:
            continue
        top, back = dims["carcass_top"], dims["carcass_back"]
        width, height, stock = back["length"], back["width"], top["thickness"]
        depth = derived("construction_assumption", [top["width"], back["thickness"]], lambda d, t: d - t,
                        reason="Use the owning cabinet depth inside its back panel.")
        if not all(d.get("mm") for d in (width, height, stock, depth)):
            continue
        shelf_boxes = [box for _, shelves in bays for box in shelves]
        old_shelves = [p for p in rows if p["role"] == "cabinet_shelf"]
        provisional = [scope for scope in obj["shared_parts"] if len(scope["parts"]) == 1
                       and scope["parts"][0]["role"] == "fixed_open_shelf"
                       and (scope["parts"][0].get("source_component_binding") or {}).get("shelf_mounting") == "casework"
                       and _from_view(scope["parts"][0], vid)]
        existing = [*old_shelves, *(scope["parts"][0] for scope in provisional)]
        from use_cases.cycle_facts.registry import dimension_strength
        if any(dimension_strength(d) >= 2 for p in existing for d in p.get("dimensions", {}).values()):
            cabinet.setdefault("geometry_review_candidates", []).append({
                "reason":"native_interior_disagrees_with_source_backed_parts",
                "view_id":vid,"shelf_regions":[list(box) for box in shelf_boxes],
                "protected_inventory_ids":[p.get("inventory_item_id") for p in existing]})
            continue
        if any(not _from_view(p, vid) or p.get("material_note") or p.get("manufacturing_requirements")
               or p.get("source_requirement_ids") for p in existing):
            continue
        items = inventory["objects"][oid]["items"]
        item = next((i for i in items if i["id"] == cabinet["block_id"]), None)
        if item is None:
            continue
        outer_span = bays[-1][0][2] - bays[0][0][0]
        if sum(bay[2] - bay[0] for bay, _ in bays) / outer_span < .90:
            continue
        if provisional or len(old_shelves) != len(shelf_boxes) or any(
                any(not d.get("mm") for d in p["dimensions"].values()) for p in old_shelves):
            prior_ids = {p.get("inventory_item_id") for p in old_shelves}
            scope_ids = {scope["id"] for scope in provisional}
            item["children"][:] = [child for child in item["children"] if child["id"] not in prior_ids]
            obj["shared_parts"][:] = [scope for scope in obj["shared_parts"] if scope["id"] not in scope_ids]
            items[:] = [old for old in items if old["id"] not in scope_ids]
            rows[:] = [row for row in rows if row not in old_shelves]
            for a, b, c, d in shelf_boxes:
                source = _native_source(views[vid], page, (a, b, c, d))
                length = dimension(round((c - a) * width["mm"] / outer_span / 5) * 5, "scaled_projection",
                                   [source["instance_ref"], *width.get("refs", [])])
                _append_panel(item, rows, "cabinet_shelf", length, depth, stock, source)
        if not any(p["role"] in {"carcass_divider", "drawer_bay_divider"} for p in rows):
            for (left, _), (right, _) in zip(bays, bays[1:]):
                source = _native_source(views[vid], page, (left[2], left[1], right[0], left[3]))
                _append_panel(item, rows, "carcass_divider", height, depth, stock, source)


def _native_source(view, page, box):
    a, b, c, d = box
    identity = sha256(repr((view["view_id"], box)).encode()).hexdigest()[:12]
    return {"view_id": view["view_id"], "page": view["page"], "instance_ref": f"native-panel:{identity}",
            "bbox_normalized": [a / page.width, b / page.height, c / page.width, d / page.height]}


def _append_panel(item, rows, role, length, depth, stock, source):
    ident = source["instance_ref"]
    rows.append({**part(role, material="carcass sheet stock", length=length, width=depth, thickness=stock),
                 "instance_ref": ident, "inventory_item_id": ident,
                 "construction_policy": "native_interior_elevation"})
    item["children"].append({"id": ident, "kind": "element", "role": role, "quantity": 1,
                             "source_refs": [source], "children": []})


def recover_raster_shelves(parts, inventory, analyze, views):
    """Replace only provisional shelves of this exact interior. Keep explicit dimensions and quantities."""
    from use_cases.cycle_facts.registry import dimension_strength
    from use_cases.estimation_v9_inventory import page_box

    for oid, obj in parts["objects"].items():
        plan = analyze["objects"][oid]["planner"]
        if len(plan["blocks"]) != 1 or len(obj["blocks"]) != 1:
            continue
        layout = plan["blocks"][0].get("interior_layout")
        if not layout or not layout["shelves"]:
            continue
        vid = layout["view_id"]
        view = views[vid]
        if view["object_id"] != oid:
            continue
        cabinet, = obj["blocks"]
        rows = cabinet["parts"]
        if any(r["role"] in {"cabinet_shelf", "fixed_open_shelf", "pull_out_shelf"} for r in rows):
            continue
        provisional = [s for s in obj["shared_parts"] if s["role"] == "fixed_open_shelf"]
        existing = [p for s in provisional for p in s["parts"]]
        if len(existing) > len(layout["shelves"]) or any(
                p["role"] != "fixed_open_shelf" or not _from_view(p, vid)
                or (p.get("source_component_binding") or {}).get("shelf_mounting") != "casework"
                or p.get("material_note") or p.get("source_requirement_ids") or (p.get("quantity") or 1) > 1
                or any(dimension_strength(d) >= 2 for d in p.get("dimensions", {}).values())
                for p in existing):
            continue
        dims = {p["role"]:p["dimensions"] for p in rows if p["role"] in {"carcass_top", "carcass_divider"}}
        if len(dims) != 2:
            continue
        top = dims["carcass_top"]
        depth = dims["carcass_divider"]["width"]
        stock = top["thickness"]
        bays = layout["bays"]
        width = derived("construction_assumption", [top["length"], stock], lambda w,t: (w-(bays-1)*t)/bays,
                        reason="Shelf between adjacent sides of one equal interior bay.")
        if not all(d.get("mm") for d in (width, depth, stock)):
            continue
        items = inventory["objects"][oid]["items"]
        item = next((i for i in items if i["id"] == cabinet["block_id"]), None)
        if not item:
            continue
        replaced = {s["id"] for s in provisional}
        items[:] = [i for i in items if i["id"] not in replaced]
        obj["shared_parts"][:] = [s for s in obj["shared_parts"] if s["id"] not in replaced]
        for shelf in layout["shelves"]:
            bbox = shelf["bbox_px"]
            ref = f'{vid}:shelf:{shelf["bay"]}:{bbox[1]}'
            source = dict(instance_ref=ref, page=view["page"], view_id=vid,
                          bbox_normalized=page_box(bbox, view, size=(view["width"], view["height"])))
            _append_panel(item, rows, "cabinet_shelf", width, depth, stock, source)
            rows[-1].update(construction_policy="raster_interior_elevation", shelf_mounting="casework")
        cabinet.setdefault("review", []).append("Check the horizontal boards and estimated shelf depth in the interior view.")
