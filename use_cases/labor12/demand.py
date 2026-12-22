"""Translate issued Parts into net demand. Catalogue availability never changes membership."""
from math import ceil
from use_cases.estimation_assembly_bom import ASSEMBLY_BOM_V1
from use_cases.estimation_edge_banding import EDGE_FAMILY, edge_material_requirements, sheet_edge_run
from use_cases.estimation_front_panels import (
    FRONT_MATERIALS, FRONT_PART_ROLES, classify_front_materials, front_choices_by_part, front_material_groups,
)
from use_cases.estimation_node_contract import PART_MATERIAL_ROLES
from use_cases.material_normalization import WALL_MOUNTING_KIT, WALL_MOUNTING_SERIES
from . import VERSION
from .inventory import positive

BOARDS = {
    **FRONT_MATERIALS,
    "stone": ("Natural stone slab", "natural_stone_slab", {}),
    "sandwich": ("Sandwich panel", "lightweight_sandwich_panel", {}),
    "engineered_stone": ("Engineered stone", "engineered_stone_slab", {}),
    "solid_wood": ("Solid wood panel", "timber_solid_wood_panel", {}),
    "glass": ("Glass", "glass", {}),
    "mirror": ("Mirror", "mirror", {}),
    "metal": ("Sheet metal", "sheet_metal", {}),
}
FITTINGS = {
    "hinge": ("Standard concealed hinge, 110 degree, full overlay", "hardware_hinge"),
    "gas_lift": ("Gas lift", "hardware_lift_system"),
    "wardrobe_rail": ("Wardrobe rail", "hardware_storage_system"),
    "handle": ("Handle", "hardware_handle"),
    "drawer_slide": ("Drawer slide", "hardware_drawer_slide"),
    "pull_out_shelf_slide": ("Drawer slide", "hardware_drawer_slide"),
    "mounting_kit": ("Mounting kit", "hardware_mounting_part"),
    "light_fixture": ("Light fixture", "hardware_electrical_component"),
    "support_leg": ("Furniture leg", "hardware_leg_caster"),
}


def demand(obj, row, allowed, choices, *, stone_by_area=False):
    payload = row["input_payload"]
    card = payload["object"]
    order = card["quantity"]
    grouped, cuts, edges, net, issues, assumptions = {}, [], [], [], [], []
    for i, gap in enumerate(obj["composition_check"]["gaps"]):
        issues.append(dict(gap,part_id=f"inventory-review-{i+1}"))
    for p in obj["parts"]:
        pid, role = p["part_id"], p["role"]
        stock = choices.get(pid,p["stock"])
        fitting = stock == "hardware"
        purpose = PART_MATERIAL_ROLES.get(role,role if fitting else "visible_sheet")
        unit = "piece" if fitting else None
        if p.get("wall_mount"):
            purpose,unit = "wall_mounting_kit","set"
        dims = p["dimensions"]
        length, width, thickness = [dims.get(a,{}).get("mm") for a in ("length","width","thickness")]
        quantity = ceil(p["quantity"] * order)
        refs = p["owner_source_refs"]
        # Parent multiplicity is already in p.quantity. Coating applies the order separately.
        source = dict(p, scope_id=p["block_id"],scope_quantity=1,quantity=quantity,unit=unit,
                      source_quantity=p["quantity"],measurements=dims,evidence_refs=refs)
        area = length * width * quantity / 1e6 if length and width else None
        line = dict(part_id=pid, element_id=p["element_id"],role=role,stock=stock,
                    finish=p["material_hint"],quantity=quantity,unit=unit or "panel",
                    length_mm=length,width_mm=width,thickness_mm=thickness,
                    area_m2=round(area,9) if area else None)
        net.append(line)
        if fitting:
            name, family = FITTINGS.get(role,(p["material_hint"] or p["name"],None))
            spec = {}
            if p.get("wall_mount"):
                name = WALL_MOUNTING_KIT
                spec = {"model_series": WALL_MOUNTING_SERIES}
        else:
            if stock == "unknown" and not p["material_hint"] and purpose in (
                    "carcass_sheet","internal_sheet"):
                stock = "laminated_plywood"
                line["assumed_stock"] = stock
                assumptions.append("Laminated plywood for unspecified panel stock")
                issues.append(dict(part_id=pid,role=role,reason="Panel stock assumed",part_source=source))
            name,family,base = BOARDS.get(stock,(p["material_hint"] or p["name"],None,{}))
            spec = dict(base)
            if thickness:
                spec["thickness_mm"] = thickness
            if stock == "stone" and stone_by_area:
                # Keep the original species on the cuts. The area variant
                # supplies a common pricing identity in Israel Reference.
                spec["purchase_basis"] = "area_direct"
                if p.get("stone_type"):
                    line["stone_type"] = p["stone_type"]
        reason = None
        if not fitting and not area:
            reason = "Missing cut dimensions"
        elif not family or family not in allowed:
            reason = "Stock or fitting needs a quote"
        if reason:
            line["pending"] = reason
            issues.append(dict(part_id=pid,role=role,reason=reason,part_source=source))
            continue
        finish = "" if pid in choices else p["material_hint"]
        key = (purpose,stock,family,name,thickness,finish,line.get("stone_type"))
        if key not in grouped:
            m = grouped[key] = dict(requirement_id=f"cb-material-{len(grouped)+1:03d}",source_name=name,
                family=family,material_role=purpose,specification=spec,basis="construction_assumption",
                quantity=0 if unit else None,unit=unit,part_sources=[],evidence_refs=[])
            if finish:
                m["finish_group"] = finish
            if p.get("wall_mount"):
                m["identity_hint"] = "mounting kit"
            if role in ("drawer_slide","pull_out_shelf_slide"):
                m["purchase_package_quantity"] = 2
            if (not fitting and thickness and dims["thickness"]["basis"]=="inventory"
                    and spec.get("purchase_basis")!="area_direct"):
                m["constraints"] = {"thickness_mm":thickness}
        m = grouped[key]
        m["part_sources"].append(source)
        m["evidence_refs"] = list(dict.fromkeys([*m["evidence_refs"],*refs]))
        if fitting:
            m["quantity"] += quantity
            continue
        cuts.append(dict(part_id=pid,assembly_id=p["block_id"],component_role=role,
                         material_requirement_id=m["requirement_id"],quantity=quantity,
                         length_mm=length,width_mm=width,rotation_allowed=purpose not in (
                             "visible_sheet","worktop_sheet") and stock!="veneered_mdf",
                         cnc_rotation_allowed=stock in ("mdf","ldsp"),basis="construction_assumption",
                         evidence_refs=refs,assumption_reason="Preliminary cut"))
        if EDGE_FAMILY in allowed:
            edge = sheet_edge_run(role=role,family=family,specifications=spec,length_mm=length,
                                  width_mm=width,thickness_mm=thickness,quantity=quantity)
            if edge:
                edges.append(dict(part_id=pid,**edge))
    return dict(contract_version=ASSEMBLY_BOM_V1,composition_version="cb_parts_material_demand_v1",
                input_id=row["input_id"],object_input_revision=row.get("object_input_revision",1),
                company_id=payload["company_id"],run_id=payload["run_id"],object_id=card["object_id"],
                object_name=card.get("object_name") or card["object_id"],quantity=order,
                status="review_required" if issues else "ready",
                materials=[*grouped.values(),*edge_material_requirements(edges)],parts=cuts,edge_runs=edges,
                review_items=issues,net_demand=net,source_part_count=len(net),
                assumptions=list(dict.fromkeys(assumptions)),
                primary_preview_ref=next((a["storage_ref"] for a in payload["evidence"].get("artifacts",[])
                                          if a.get("storage_ref")),""))


def build_facts(report, inputs, catalog, object_ids, panel_choices):
    allowed = set(catalog["families"])
    facts = {}
    stone_by_area = report.get("estimation_version") == VERSION
    for row in inputs:
        payload = row["input_payload"]
        card = payload["object"]
        oid = card["object_id"]
        source = report["item_sources"].get(oid,{})
        if (oid in facts or not (payload["company_id"] == report["company_id"] == catalog["company_id"])
                or payload["run_id"] != report["run_id"] or source.get("input_id") != row["input_id"]
                or not positive(card["quantity"])):
            raise ValueError("Foreign or stale inventory input")
        obj = report["objects"][oid]
        base = demand(obj,row,allowed,{},stone_by_area=stone_by_area)
        choices = (panel_choices or {}).get(oid,{})
        groups = front_material_groups(base["materials"])
        selected = front_choices_by_part(groups,choices)
        effective = demand(obj,row,allowed,selected,stone_by_area=stone_by_area) if selected else base
        item = facts[oid] = classify_front_materials(base,effective,groups,choices)
        assigned = {s["part_id"]:m["requirement_id"] for m in item["materials"] for s in m["part_sources"]}
        for line in item["net_demand"]:
            if "pending" not in line:
                line["requirement_id"] = assigned[line["part_id"]]
    if facts.keys() != (report["objects"].keys() if object_ids is None else set(object_ids)):
        raise ValueError("Incomplete inventory inputs")
    return facts


def presentation(obj, item, missing, fallback):
    """Keep the issued per-unit measurements. Selected stock belongs to purchases."""
    parts = []
    for p in obj["parts"]:
        dims = p["dimensions"]
        estimated = {a:v for a,v in dims.items() if v["basis"]=="construction_assumption"}
        parts.append(dict(part_id=p["part_id"],element_id=p["element_id"],block_id=p["block_id"],
                          component_role=p["role"],quantity=p["quantity"],
                          **{a+"_mm":dims.get(a,{}).get("mm") for a in ("length","width","thickness")},
                          **({"material_class":"front_panels"} if p["role"] in FRONT_PART_ROLES else {}),
                          **({"estimated_dimensions":estimated} if estimated else {}),
                          **({"quantity_basis":"construction_assumption"} if p["quantity_pending"] else {})))
    return dict(source_part_count=len(parts),parts=parts,net_demand=item["net_demand"],
                blocks=[{k:b[k] for k in ("id","name","basis")} for b in obj["blocks"]],
                issues=item["review_items"],unpriced_requirements=missing,has_estimated_costs=fallback,
                has_unresolved_demands=bool(missing or any("pending" in p for p in item["net_demand"])),
                primary_preview_ref=item["primary_preview_ref"],materials=item["materials"])


def whole_order(item, order, ratio):
    """Use per-unit counts from the saved inventory. Never scale cuts by a rounded ratio."""
    counts = {p["part_id"]:p["quantity"]*int(order) for p in item["parts"]}
    net = []
    for row in item["net_demand"]:
        n = counts[row["part_id"]]
        area = (round(row["length_mm"]*row["width_mm"]*n/1e6,9)
                if row["area_m2"] is not None else None)
        net.append(dict(row,quantity=n,area_m2=area))
    materials = []
    for material in item["materials"]:
        sources = [dict(p,quantity=counts[p["part_id"]]) for p in material["part_sources"]]
        amount = material["quantity"]
        if amount is not None:
            amount = (sum(p["quantity"] for p in sources) if material["unit"] in ("piece","set")
                      else amount*float(ratio))
        materials.append(dict(material,part_sources=sources,quantity=amount))
    return dict(net_demand=net,materials=materials)
