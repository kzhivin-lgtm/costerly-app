"""Orthographic wardrobe adapter. No provider, estimate writes or historical BOM input."""
from collections import Counter, defaultdict
import json

import cv2
import numpy as np
import pymupdf

from use_cases.cycle_facts.raster_casework import interior_layout, _lines
from use_cases.cycle_facts.raster_contours import raster_candidates
from use_cases.estimation_cb_geometry_parts import casework_parts, geometry_dimension, part
from use_cases.estimation_native_casework import recover_raster_shelves
from use_cases.estimation_casework_notes import rail_count
from ..lab import require, digest, snapshot_digest


class UnresolvedBays(ValueError):
    """All drawer identities are verified, but the dividers cannot be placed."""


def _single(rows, reason):
    rows = list(rows)
    require(len(rows) == 1, reason)
    return rows[0]


def _cells(box, candidates):
    x, y, r, b = box
    for candidate in candidates:
        left, top, right, bottom = candidate["bbox"]
        overlap = max(0, min(r, right)-max(x, left)) * max(0, min(b, bottom)-max(y, top))
        # A pull-mark proposal can occupy only the middle of a drawer cell.
        if overlap >= .75 * (r-x)*(b-y) and overlap >= .25 * (right-left)*(bottom-top):
            yield candidate


def _view(g, vid, images):
    blob = images[vid]
    require(digest(blob) == g["evidence"]["images"][vid], "different view image")
    frame = g["views"][vid]["frame"]
    require(not frame["rotate"], "rotated view needs page transform")
    pix = pymupdf.Pixmap(blob)
    require((pix.width, pix.height) == (g["frames"][vid]["width"], g["frames"][vid]["height"]),
            "crop dimensions changed")
    return dict(view_id=vid, width=pix.width, height=pix.height, object_id=g["source"]["item"],
                page=frame["page"], candidates=raster_candidates(pix),
                bbox_normalized=[v/s for v,s in zip(frame["frame"], frame["source_size"]*2)])


def geometry(g, images, *, block_id=None):
    """Only accept a linked grid and one registered interior. Ambiguities stay explicit."""
    require(snapshot_digest({k:v for k,v in g.items() if k != "sha256"}) == g["sha256"], "changed geometry input")
    if block_id is None:
        bid, assembly = _single(g["blocks"].items(), "requires one assembly")
        fields = g["fields"]
        require(not g["unassigned_fields"], "incomplete wardrobe")
    else:
        bid, assembly = block_id, g["blocks"][block_id]
        fields = {fid:f for fid,f in g["fields"].items() if f["block"] == bid}
        # Raster recovery uses whole views. Do not count a neighbour's shelves or rails.
        owned = {f["evidence"]["view"] for f in fields.values()}
        require(not any(f["evidence"]["view"] in owned for f in g["fields"].values()
                        if f["block"] != bid), "shared wardrobe view")
    require(assembly["family"] == "wardrobe", "incomplete wardrobe")
    root = _single(assembly["roots"], "multiple owners")
    confirmed = [g["dimensions"][k] for k in g["confirmed_bindings"]]
    measures = {}
    for axis in ("width", "height", "depth"):
        d = _single((d for d in confirmed if d["element"] == root and d["role"] == axis), "ambiguous envelope")
        measures[axis] = dict(value_mm=d["mm"], method="source_note_dimension" if
                              any(k.startswith("sheet.") for k in d["refs"]) else "printed_dimension",
                              sources=[dict(source_id=k) for k in d["refs"]])
    views, faces, drawers, columns = {}, [], [], defaultdict(list)
    seen = set()
    exterior = set()
    assumptions = []
    for fid, field in fields.items():
        vid = field["evidence"]["view"]
        if vid not in views:
            require(g["view_roles"][vid] == "Front elevation", "not an elevation")
            views[vid] = _view(g, vid, images)
        box = field["placement"]
        role = field["classification"]["role"]
        require(box and field["block"] == bid, "unplaced field")
        if field["layer"] == "Exterior" and role == "door":
            require(field["classification"]["motion"] in ("unknown", "hinged"), "incompatible opening")
            if field["classification"]["motion"] == "unknown":
                assumptions.append(dict(field=fid, working="hinged_door", basis="working opening, verify fittings"))
            role = "hinged_door"
            exterior.add(vid)
            columns[tuple(box[::2])].append((box[1], fid))
            views[vid]["candidates"].append(dict(id=fid, bbox=box, source="registered_cell"))
        elif field["layer"] == "Interior" and role == "drawer":
            cell = _single(_cells(box, views[vid]["candidates"]), "drawer not bound to one closed cell")
            require((vid, cell["id"]) not in seen, "duplicate physical drawer")
            seen.add((vid,cell["id"]))
            drawers.append(dict(view_id=vid, contour_id=cell["id"], field=fid))
            fid = cell["id"]
        else:
            raise ValueError("unsupported field in wardrobe")
        faces.append(dict(view_id=vid, candidate_id=fid, role=role))
    front = _single(exterior, "ambiguous exterior")
    inside = _single({r["view_id"] for r in drawers}, "ambiguous interior")
    reg = g["views"][inside].get("registration") or {}
    require(inside != front and reg.get("method") == "shared_envelope"
            and {inside, front} <= set(reg["views"]) and reg["owner"] == g["elements"][root]["role"],
            "interior not linked")
    body = assembly["outlines"].get(front,{}).get("box")
    require(body, "incomplete exterior grid")
    block = dict(id=bid, basis="visible_front_band", wardrobe=True, floor_casework=True,
                 appearances=[dict(view_id=front,bbox=body)],
                 positions=[[fid for y,fid in sorted(columns[c])] for c in sorted(columns)],
                 interior_drawers=drawers, wardrobe_labels=[])
    image = cv2.imdecode(np.frombuffer(images[inside], dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    layout = interior_layout(block, views, lambda vid: image if vid == inside else None)
    if layout is None:
        raise UnresolvedBays("interior bay boundaries unresolved")
    block["interior_layout"] = layout
    for d in confirmed:
        if d["role"] not in ("height", "lower_height") or d["mm"] >= measures["height"]["value_mm"]:
            continue
        if d["element"] not in {root, *assembly["members"]}:
            continue
        for ref in d["refs"]:
            r = g["readings"].get(ref)
            if not r or len(r["views"]) != 1 or r["unit"] != "relative_1000":
                continue
            keys = ("top_left_x","top_left_y","bottom_right_x","bottom_right_y")
            block["wardrobe_labels"].append(dict(view_id=r["views"][0], id=ref, original_text=r["literal"],
                value_mm=d["mm"], source_refs=[r["source_id"]], normalized_bbox=dict(zip(keys,[n/1000 for n in r["box"]]))))
    rails = _rails(g, layout, image)
    resolved = dict(geometry_input=g["sha256"], block=block, measures=measures, faces=faces, views=views,
                    assumptions=assumptions, rails=rails)
    return dict(resolved, sha256=snapshot_digest(resolved))


def _rails(g, layout, image):
    """Horizontal bars only inside registered hanging bays. Exclude shelf and case boundaries."""
    findings = []
    seen = set()
    vid = layout["view_id"]
    for zone in g["contents"]["zones"]:
        if (zone["role"] != "hanging_zone" or zone["view"] != vid or zone.get("status") != "located"
                or zone.get("unit") != "relative_1000"):
            continue
        left, right = [value*image.shape[1]/1000 for value in zone["x_span"]]
        width = right-left
        top = layout["bbox_px"][1]
        bars = []
        for x, y, end, bottom in _lines(image, .7*width):
            if not (left < x < end < right and top < y < layout["bbox_px"][3]):
                continue
            if not (.78*width < end-x < .96*width and .012*width <= bottom-y <= .055*width):
                continue
            if abs((x+end)-(left+right)) > .1*width:
                continue
            if any(abs(y-s["bbox_px"][1]) < bottom-y for s in layout["shelves"]):
                continue
            key = (vid,x,y,end,bottom)
            if key not in seen:
                bars.append([x,y,end,bottom])
                seen.add(key)
        if bars:
            findings.append(dict(role="wardrobe_rail", source=dict(view_id=vid, quantity=len(bars),
                          quantity_basis="visible_count", element=zone["element"], bars=bars)))
    return findings


def parts(g, geo):
    require(snapshot_digest({k:v for k,v in geo.items() if k != "sha256"}) == geo["sha256"], "changed geometry")
    require(geo["geometry_input"] == g["sha256"] == snapshot_digest(
        {k:v for k,v in g.items() if k != "sha256"}), "foreign geometry")
    block = geo["block"]
    bid = block["id"]
    oid = g["source"]["item"]
    rows, review = casework_parts(block,geo["measures"],geo["views"],{},geo["faces"])
    result = dict(blocks=[dict(block_id=bid, parts=rows, review=review)], shared_parts=[])
    inventory = dict(objects={oid:dict(items=[dict(id=bid, children=[])])})
    analyze = dict(objects={oid:dict(planner=dict(blocks=[block]))})
    recover_raster_shelves(dict(objects={oid:result}), inventory, analyze, geo["views"])
    rails = rail_count(geo["rails"], ())
    if rails:
        count, refs, _ = rails
        rows.append(dict(part("wardrobe_rail",count,material="Wardrobe rail"),unit="piece",
                         count_refs=refs, quantity_basis="construction_assumption"))
    review.append("Confirm opening type, drawer supply, visible rails and floor support before fabrication.")
    return result, inventory

def _orient_blank(row, door_grain):
    """Door spans are horizontal, vertical. Sheet length is the grain axis, without free rotation."""
    require(door_grain in (None, "vertical", "horizontal"), "invalid door grain")
    if row["role"] != "door_front" or not door_grain:
        return
    dims = row["dimensions"]
    row["face_axes_mm"] = dict(horizontal=dims["length"]["mm"], vertical=dims["width"]["mm"])
    row["blank_length_axis"] = door_grain
    if door_grain == "vertical":
        dims["length"], dims["width"] = dims["width"], dims["length"]


def item_requirements(g):
    """Only explicit item-level specifications apply across casework blocks."""
    requirements = []
    for key, req in g["source_requirements"].items():
        if (req["status"] != "bound" or req["polarity"] != "required"
                or req["selector"] != "item" or not req["refs"]):
            continue
        for kind in ("material","finish"):
            if kind not in req["kinds"]:
                continue
            roles = ["door_front","carcass_side","drawer_front"]
            if kind == "material":
                roles.extend(["carcass_top","carcass_bottom","carcass_back"])
            requirements.append(dict(id=key, kind=kind, scope="all_cabinets", roles=roles, polarity="required",
                quote=req["quote"], value=req["quote"], source_ref=req["refs"][0], quantity=None,
                thickness_mm=None, concepts=[]))
    return requirements


def bind_item_requirements(g,rows):
    requirements = item_requirements(g)
    for row in rows:
        role = row["role"]
        bindings = [r for r in requirements if role in r["roles"]]
        materials = [r for r in bindings if r["kind"] == "material"]
        finishes = [r for r in bindings if r["kind"] == "finish"]
        if materials:
            row["material_note"] = dict(basis="ocr_material_note", source_text=[r["quote"] for r in materials],
                                        refs=[r["source_ref"] for r in materials])
        if finishes:
            row["manufacturing_requirements"] = finishes
        if bindings:
            row["source_requirement_ids"] = [r["id"] for r in bindings]
    return requirements


def parts_check(g, geo, input_row, *, estimate_id, door_grain=None):
    """Project a single supported unit into the existing Parts Check interface."""
    from use_cases.estimation_node_contract import issue_part_references
    payload = input_row["input_payload"]
    item = payload["object"]
    oid = g["source"]["item"]
    require(item["object_id"] == oid and payload["run_id"] == g["source"]["run"]
            and item["quantity"] == g["product"]["quantity"], "different source item")
    ref = payload["evidence"]["cycle_facts_ref"]
    require(ref["company_id"] == payload["company_id"] and ref["run_id"] == payload["run_id"]
            and ref["source_sha256"] == g["source"]["document"], "foreign detection")
    checked, _ = parts(g, geo)
    block = geo["block"]
    bid = block["id"]
    group, = checked["blocks"]
    rows = group["parts"]
    envelope = {axis: geometry_dimension(d) for axis, d in geo["measures"].items()}
    refs = [dict(view_id=a["view_id"], bbox=a["bbox"], page=geo["views"][a["view_id"]]["page"])
            for a in block["appearances"]]
    requirements = bind_item_requirements(g,rows)
    for row in rows:
        _orient_blank(row, door_grain)
        row.update(block_id=bid, owner_id=row.get("inventory_item_id", bid), status="represented",
                   owner_source_refs=refs, missing_dimensions=[axis for axis,d in row["dimensions"].items()
                   if not d.get("mm")], quantity_pending=False)
    require(all(not row["missing_dimensions"] for row in rows), "incomplete dimensions")
    issue_part_references(rows)
    audit = snapshot_digest([g["sha256"],geo,door_grain,input_row["input_id"]])
    assumptions = dict(working=g["assumptions"], openings=geo["assumptions"],
                       door_grain=door_grain, review=group["review"])
    obj = dict(status="gaps_found", parts=rows, source_requirements=requirements,
               front_instance_counts=dict(Counter(face["role"] for face in geo["faces"])),
               inventory_issues=[dict(reason="provisional_casework")], components=[],
               blocks=[dict(id=bid, basis=block["basis"], envelope=envelope, status="represented")],
               preparation_evidence=dict(version="native_block_interfaces_v1", status="ready",
                   source_audit_sha256=audit, interfaces=[], unrepresented_block_ids=[]),
               labor91_assumptions=assumptions)
    return dict(stage="Parts Check", source_audit_sha256=audit, run_id=payload["run_id"],
                estimate_id=estimate_id, input_ids=[input_row["input_id"]], overlay_revision=audit[:32],
                source_pdf_sha256=g["source"]["document"], source_inventory_verified=False,
                source_coverage="gaps_found", objects={oid:obj}, estimation_version="labor9.1")


def quote(stages, images, input_row, *, catalog, settings, monthly, machinery, hourly_rate, door_grain):
    """Local single-item estimate using the existing pricing path. No saved totals or writes."""
    from .geometry_input import build

    g = build(stages)
    geo = geometry(g, images)
    estimate_id = "local-" + snapshot_digest([g["sha256"],door_grain])[:20]
    report = parts_check(g, geo, input_row, estimate_id=estimate_id, door_grain=door_grain)
    priced = price_checked(report, input_row, catalog=catalog, settings=settings, monthly=monthly,
                           machinery=machinery, hourly_rate=hourly_rate)
    return dict(report=report, geometry=geo, inventory=g, plan=priced["plan"], summary=priced["summary"])


def price_checked(report, input_row, *, catalog, settings, monthly, machinery, hourly_rate):
    """Use the document calculation for one checked item as well."""
    oid, = report["objects"]
    priced = price_batch(report, [input_row], catalog=catalog, settings=settings, monthly=monthly,
                         machinery=machinery, hourly_rate=hourly_rate)
    return dict(plan=priced["plan"], facts=priced["facts"][oid], summary=priced["summaries"][oid])


def price_batch(report, input_rows, *, catalog, settings, monthly, machinery, hourly_rate):
    """Plan and lay out the entire batch once. Derive each summary from its settled allocation."""
    from use_cases.estimation_cb_material_demand import calculate_cb_materials
    from use_cases.estimation_labor_v1 import build_sheet_layout

    require(all(row["input_payload"]["company_id"] == catalog["company_id"] for row in input_rows),
            "foreign catalog")
    calc = calculate_cb_materials(parts_report=dict(report, enforce_material_constraints=True),
                                  input_rows=input_rows, catalog_context=catalog,
                                  material_review_order=list(report["objects"]), size_all_sheets=True)
    facts = calc["facts_by_object"]
    plan = calc["material_plan"]
    plan["object_quantities"] = {oid:float(f["quantity"]) for oid,f in facts.items()}
    report["sheet_layout"] = build_sheet_layout(report,plan)
    context = dict(settings=settings, monthly=monthly, plan=plan, machinery=machinery,
                   parts=dict(status="ready", payload=json.dumps(report)), labor_hourly_rate=hourly_rate)
    summaries = {oid:_summary(report, item, context, catalog["company_id"]) for oid,item in facts.items()}
    return dict(plan=plan, facts=facts, summaries=summaries)


def _summary(report, facts, context, company):
    import pandas as pd
    from use_cases.estimation import _full_cost_summary, _material_policy_lines, _material_policy_base_totals

    oid, estimate_id = facts["object_id"], report["estimate_id"]
    plan, settings = context["plan"], context["settings"]
    # Supply the same allocated costs as saved 8.11 material rows. Without
    # these, policy lines stay at zero whenever no coating recipe runs.
    costs = {r["material_requirement_id"]: r["cost_ex_vat"] for r in plan["object_material_costs"]
             if r["object_id"] == oid}
    lines = []
    for i, demand in enumerate(facts["materials"]):
        lines.append(dict(object_id=oid, section="material", source="parts_check",
            item_name=demand["source_name"], unit=demand.get("unit"), line_id=f"{oid}_material_{i+1:04d}",
            group_name="Materials", cost=costs.get(demand["requirement_id"]) or 0,
            raw_agent_json={"facts": demand}))
    primary, coatings = _material_policy_base_totals(pd.DataFrame(lines))
    lines.extend(_material_policy_lines(estimate_id=estimate_id,object_id=oid,company_id=company,
        settings=settings,primary_material_total=primary,coating_material_total=coatings))
    obj = dict(company_id=company,run_id=report["run_id"],estimate_id=estimate_id,
               object_id=oid,quantity=facts["quantity"])
    summary, _ = _full_cost_summary(None,estimate_id=estimate_id,obj=obj,lines=pd.DataFrame(lines),
                                    material_batch=0,context=context,persist=False)
    return summary
