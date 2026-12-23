"""Aggregate solved per-unit measures. Purchasing owns pack sizes, layout and prices."""
from collections import Counter
from math import ceil
from use_cases.estimation_assembly_bom import ASSEMBLY_BOM_V1
from use_cases.estimation_edge_banding import EDGE_FAMILY, edge_material_requirements, sheet_edge_run
from use_cases.estimation_front_panels import (
    FRONT_PART_ROLES, classify_front_materials, front_choices_by_part, front_material_groups,
)
from use_cases.estimation_node_contract import PART_MATERIAL_ROLES
from use_cases.estimation_stock_types import BOARDS, FITTINGS
from use_cases.material_normalization import WALL_MOUNTING_KIT, WALL_MOUNTING_SERIES

ACCESSORIES = {
    **FITTINGS,
    "sliding_track": ("Sliding door system", "hardware_door_system"),
    "push_latch": ("Push latch", "hardware_lock_latch"),
    "coat_hook": ("Coat hook", "hardware_storage_system"),
    "drawer_kit": ("Drawer kit", "hardware_drawer_system"),
    "pull_out_shelf": ("Pull-out shelf kit", "hardware_storage_system"),
    "led_strip_run": ("LED strip standard output", "hardware_electrical_component"),
    "led_profile_kit": ("LED aluminium U-profile with diffuser", "hardware_electrical_component"),
    "led_driver": ("Constant-voltage LED driver", "hardware_electrical_component"),
}


def profile_cuts(sources):
    """Two-metre diffuser stock. Keep segment counts through order edits."""
    cuts = Counter()
    for source in sources:
        full, rest = divmod(source["measurements"]["length"]["mm"], 2000)
        if full:
            cuts[2000] += int(full)*source["quantity"]
        if rest:
            cuts[rest] += source["quantity"]
    return [dict(length_mm=length, quantity=n) for length, n in sorted(cuts.items())]


def demand(obj, row, families, edits):
    payload = row["input_payload"]
    card = payload["object"]
    order = card["quantity"]
    groups, cuts, net, edges = {}, [], [], []
    issues = list(obj["inventory_issues"])
    for p in obj["parts"]:
        pid, role, geom = p["part_id"], p["role"], p["geometry"]
        stock = edits.get(pid, p["stock"])
        finish = "" if pid in edits else p["material_hint"]
        panel = p["unit"] == "panel"
        qty = ceil(order*p["quantity"])
        length, width = geom.get("length_mm"), geom.get("width_mm")
        thickness = p["dimensions"].get("thickness", {}).get("mm")
        area = geom.get("area_m2")
        supply = dict(part_id=pid, element_id=p["element_id"], role=role, stock=stock, finish=finish,
                      quantity=qty, unit=p["unit"], length_mm=length, width_mm=width, thickness_mm=thickness,
                      unit_area_m2=area, area_m2=round(area*qty, 9) if area else None)
        net.append(supply)
        layers = p.get("sheet_layup", {})
        factor = layers.get("layer_count", 1)
        if panel:
            name, family, spec = BOARDS.get(stock, (stock, None, {}))
            spec = dict(spec, thickness_mm=layers.get("layer_mm", thickness))
            if p.get("stock_surface") and pid not in edits:
                spec["surface"] = p["stock_surface"]
                name = "MDF Veneered" if stock == "mdf" else name
            if stock == "stone":
                spec["purchase_basis"] = "area_direct"
                supply["stone_type"] = p.get("stone_type", "stone")
            base = p["substrate"]
            if (base in {"plywood", "ldsp", "sandwich"} and pid not in edits
                    and stock in {"veneered_mdf", "acrylic_one_sided", "acrylic_two_sided"}):
                name, family, sub = BOARDS.get(base, (base, None, {}))
                spec = {**sub, "thickness_mm": spec["thickness_mm"], "surface": spec["surface"]}
            purpose = PART_MATERIAL_ROLES.get(role, "visible_sheet")
        else:
            if role in ACCESSORIES:
                name, family = ACCESSORIES[role]
            else:
                # A family alone says nothing about which fitting to buy. Preserve the
                # member's function and keep differently named fittings in separate groups.
                name = (p["element_id"] if role == "hardware" else role).replace("_", " ").strip()
                family = "hardware_furniture_system"
            purpose, spec = role, {}
            if p.get("wall_mount"):
                name, purpose = WALL_MOUNTING_KIT, "wall_mounting_kit"
                spec["model_series"] = WALL_MOUNTING_SERIES
            if role == "coat_hook":
                spec["model_series"] = "coat hook"
            if role == "pull_out_shelf" and p.get("model_series"):
                name = p["model_series"].capitalize()
                spec["model_series"] = p["model_series"]
        source = dict(p, scope_id=p["owner_id"], scope_quantity=1, source_quantity=p["quantity"],
                      quantity=qty, measurements=p["dimensions"], evidence_refs=p["owner_source_refs"])
        if family not in families or not family or p["missing_dimensions"]:
            reason = "Missing cut dimensions" if p["missing_dimensions"] else "Supply needs a quote"
            supply["pending"] = reason
            issues.append(dict(part_id=pid, role=role, reason=reason, part_source=source))
            continue
        key = (family, purpose, name, stock, finish, p["unit"], tuple(sorted(spec.items())), supply.get("stone_type"))
        if key not in groups:
            requirement = dict(requirement_id=f"cb-material-{len(groups)+1:03d}", family=family,
                               source_name=name, material_role=purpose, specification=spec, part_sources=[],
                               basis="construction_assumption", evidence_refs=[],
                               unit=None if panel else p["unit"], quantity=None if panel else 0)
            if finish:
                requirement["finish_group"] = finish
            if role in {"drawer_slide", "pull_out_shelf_slide"}:
                requirement["purchase_package_quantity"] = 2
            if p.get("wall_mount"):
                requirement["identity_hint"] = "mounting kit"
            if not panel and (role not in ACCESSORIES or role.startswith("led_") or role in {
                "hinge", "wardrobe_rail", "pull_out_shelf", "sliding_track", "push_latch", "drawer_kit", "coat_hook"
            }):
                requirement["identity_hint"] = name
                if family in {"hardware_electrical_component", "hardware_storage_system"}:
                    requirement["purchase_variant"] = p.get("model_series") or role.replace("_", " ")
            if panel and stock != "stone":
                requirement["constraints"] = {"thickness_mm": spec["thickness_mm"]}
            groups[key] = requirement
        group = groups[key]
        group["part_sources"].append(source)
        group["evidence_refs"] = list(dict.fromkeys(group["evidence_refs"] + source["evidence_refs"]))
        supply["requirement_id"] = group["requirement_id"]
        if not panel:
            group["quantity"] += qty*(length / 1000 if p["unit"] == "m" else 1)
            continue
        rotate = purpose not in {"visible_sheet", "worktop_sheet"} and stock != "veneered_mdf"
        cuts.append(dict(part_id=pid, assembly_id=p["block_id"], component_role=role,
                         material_requirement_id=group["requirement_id"], quantity=qty*factor,
                         length_mm=length, width_mm=width, rotation_allowed=rotate,
                         cnc_rotation_allowed=stock in {"mdf", "ldsp"}, basis="construction_assumption",
                         evidence_refs=source["evidence_refs"], assumption_reason="Physical cut"))
        # The planner interprets finished_area_m2 as a direct area purchase.
        # Sheet stock needs the blank dimensions and count, even for shaped cuts.
        if spec.get("purchase_basis") == "area_direct":
            cuts[-1]["finished_area_m2"] = area
        if EDGE_FAMILY in families:
            edge = sheet_edge_run(role=role, family=family, specifications=spec, length_mm=length,
                                  width_mm=width, thickness_mm=thickness, quantity=qty)
            if edge:
                if geom.get("holes") or geom.get("form") in {"disk", "ring", "sector", "outline"}:
                    edge["metres"] = round(geom["edge_m"]*qty, 6)
                edges.append(dict(part_id=pid, **edge))
    for group in groups.values():
        if group["material_role"] == "led_profile_kit":
            group["linear_cuts"] = profile_cuts(group["part_sources"])
    return dict(contract_version=ASSEMBLY_BOM_V1, composition_version="cb_parts_material_demand_v1",
                input_id=row["input_id"], object_input_revision=row.get("object_input_revision", 1),
                company_id=payload["company_id"], run_id=payload["run_id"], object_id=card["object_id"],
                object_name=card.get("object_name") or card["object_id"], quantity=order,
                status="review_required" if issues else "ready", source_part_count=len(net),
                materials=[*groups.values(), *edge_material_requirements(edges)], parts=cuts, edge_runs=edges,
                review_items=issues, net_demand=net, assumptions=[],
                primary_preview_ref=next((a["storage_ref"] for a in payload["evidence"].get("artifacts", [])
                                          if a.get("storage_ref")), ""))


def build_facts(report, inputs, catalog, object_ids=None, panel_choices=None):
    result = {}
    for row in inputs:
        payload = row["input_payload"]
        oid = payload["object"]["object_id"]
        if (payload["company_id"] != report["company_id"] or report["company_id"] != catalog["company_id"]
                or payload["run_id"] != report["run_id"] or oid in result
                or row["input_id"] != report["item_sources"][oid]["input_id"] or payload["object"]["quantity"] <= 0):
            raise ValueError("Stale or foreign calculation inputs")
        obj = report["objects"][oid]
        base = demand(obj, row, catalog["families"], {})
        choices = (panel_choices or {}).get(oid, {})
        groups = front_material_groups(base["materials"])
        edits = front_choices_by_part(groups, choices)
        effective = demand(obj, row, catalog["families"], edits) if edits else base
        item = classify_front_materials(base, effective, groups, choices)
        assigned = {s["part_id"]: g["requirement_id"] for g in item["materials"] if g["family"] != EDGE_FAMILY
                    for s in g["part_sources"]}
        for supply in item["net_demand"]:
            if supply["part_id"] in assigned:
                supply["requirement_id"] = assigned[supply["part_id"]]
        result[oid] = item
    if result.keys() != set(report["objects"] if object_ids is None else object_ids):
        raise ValueError("Incomplete calculation inputs")
    return result


def presentation(obj, item, missing, fallback):
    rows = []
    for p in obj["parts"]:
        dims = p["dimensions"]
        row = dict(part_id=p["part_id"], element_id=p["element_id"], block_id=p["block_id"],
                   component_role=p["role"], quantity=p["quantity"], geometry=p["geometry"],
                   **{a + "_mm": dims.get(a, {}).get("mm") for a in ("length", "width", "thickness")})
        if p["role"] in FRONT_PART_ROLES:
            row["material_class"] = "front_panels"
        if estimated := {k: v for k, v in dims.items() if v["basis"] == "construction_assumption"}:
            row["estimated_dimensions"] = estimated
        rows.append(row)
    return dict(parts=rows, source_part_count=len(rows), net_demand=item["net_demand"], materials=item["materials"],
                blocks=[{k: b[k] for k in ("id", "name", "basis")} for b in obj["blocks"]],
                issues=item["review_items"], unpriced_requirements=missing, has_estimated_costs=fallback,
                has_unresolved_demands=bool(missing or any("pending" in p for p in item["net_demand"])),
                primary_preview_ref=item["primary_preview_ref"])


def whole_order(item, order, ratio):
    counts = {r["part_id"]: r["quantity"]*int(order) for r in item["parts"]}
    net = [dict(r, quantity=counts[r["part_id"]],
                area_m2=round(r["unit_area_m2"]*counts[r["part_id"]], 9) if r["unit_area_m2"] else None)
           for r in item["net_demand"]]
    materials = []
    for group in item["materials"]:
        sources = [dict(s, quantity=counts[s["part_id"]]) for s in group["part_sources"]]
        q = group["quantity"]
        if q is not None:
            q = sum(s["quantity"] for s in sources) if group["unit"] in {"piece", "set"} else q*float(ratio)
        updated = dict(group, part_sources=sources, quantity=q)
        if "linear_cuts" in group:
            updated["linear_cuts"] = profile_cuts(sources)
        materials.append(updated)
    return dict(materials=materials, net_demand=net)
