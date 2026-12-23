"""One physical bill per product, before order multiplication and purchasing."""
from collections import defaultdict
from use_cases.estimation_node_contract import issue_part_references


def hinge_count(height):
    return 2 if height <= 900 else 3 if height <= 1600 else 4 if height <= 2400 else 5


def issue(geometry, doc):
    blocks, links, gaps = geometry["blocks"], geometry["links"], geometry["gaps"]
    counts = {k: dict(v) for k, v in geometry["counts"].items()}
    parts, panels = [], defaultdict(list)
    shoe_kits = {m["ref"] for m in doc["members"] if "shoe_shelf_kit" in m["features"]}
    for cut in geometry["cuts"]:
        role, ref, block = cut["role"], cut["ref"], cut["block"]
        stock, shape = cut["material"], cut["shape"]
        panel = cut["unit"] == "panel"
        values = {"length": shape.get("length_mm")}
        if panel:
            values.update(width=shape.get("width_mm"), thickness=stock.thickness)
        missing = [key for key, value in values.items() if not value] if panel or cut["unit"] == "m" else []
        dims = {key: dict(mm=round(value, 5), refs=cut["refs"],
                         basis="inventory" if value in cut["stated"].values() else "construction_assumption")
                for key, value in values.items() if value}
        quantity = cut["count"]
        if "leaf_height" in cut:
            quantity *= hinge_count(cut["leaf_height"])
        if role == "hinge":
            group = counts.setdefault(block, {})
            group["hinge"] = group.get("hinge", 0) + quantity
        p = dict(element_id=ref, owner_id=block, block_id=block, role=role, name=role,
                 quantity=quantity, dimensions=dims, unit=cut["unit"], stock=stock.material,
                 material_hint=stock.finish, material_origin=stock.basis, substrate=stock.base,
                 owner_source_refs=cut["refs"], quantity_pending=False, missing_dimensions=missing,
                 status="review_required" if missing else "represented", geometry=shape)
        if panel:
            panels[block].append(p)
            p["finished_area_m2"] = shape.get("area_m2")
            if stock.surface:
                p["stock_surface"] = stock.surface
            if cut["layers"] > 1:
                p["sheet_layup"] = dict(finished_mm=stock.thickness, layer_count=cut["layers"],
                                        layer_mm=stock.thickness / cut["layers"])
        if stock.species:
            p["stone_type"] = stock.species
        if role == "mounting_kit":
            p["wall_mount"] = True
        if role == "pull_out_shelf" and ref in shoe_kits and cut["unit"] == "set":
            p["model_series"] = "pull-out shoe shelf kit"
        if cut.get("includes"):
            p["includes"] = cut["includes"]
        parts.append(p)
    issue_part_references(parts)
    for p in parts:
        p["instance_ref"] = p["part_id"]
        link = links[p["element_id"]]
        link["part_ids"].append(p["part_id"])
        if link["status"] != "pending":
            link["status"] = "pending" if p["missing_dimensions"] else "represented"

    for link in links.values():
        if link["status"] == "shared_back":
            link["part_ids"] = [p["part_id"] for p in panels[link["block_id"]] if p["role"] == "carcass_back"]

    units = []
    for b in blocks:
        rows = panels[b["id"]]
        if not rows:
            continue
        dims = {a: v["mm"] for a, v in b["envelope"].items()}
        if len(rows) == 1 and not all(dims.values()):
            dims = flat_size(rows[0])
        units.append(dict(id=b["id"], kind="block", quantity=b["quantity"], dimensions_mm=dims,
                          basis="physical_inventory", source_refs=b["source_refs"]))
    for p in panels["unit"]:
        units.append(dict(id=p["part_id"], kind="part", quantity=p["quantity"], dimensions_mm=flat_size(p),
                          source_refs=p["owner_source_refs"], basis="physical_inventory"))
    interfaces = []
    packed = {u["id"] for u in units}
    for joint in doc["links"]:
        if joint["relation"] in {"joins", "hinged_to"}:
            pair = [links.get(joint[k], {}).get("block_id") for k in ("ref", "target")]
            if len(set(pair)) == 2 and set(pair) <= packed:
                interfaces.append(dict(unit_ids=pair, quantity=joint["qty"] or 1,
                                       source_refs=[joint["ref"], joint["target"]]))
    joined = {key for joint in interfaces for key in joint["unit_ids"]}
    known = len(units) <= 1 or not blocks or joined == packed
    return dict(parts=parts, blocks=blocks, assembly_counts=counts,
                packing_units=units, element_links=links, inventory_issues=gaps,
                preparation_evidence=dict(interfaces=interfaces, status="ready" if known else "pending"),
                composition_check=dict(complete=not gaps, gaps=gaps),
                status="gaps_found" if gaps else "complete")


def flat_size(part):
    return {key: part["dimensions"].get(axis, {}).get("mm")
            for key, axis in zip(("width", "height", "depth"), ("length", "width", "thickness"))}
