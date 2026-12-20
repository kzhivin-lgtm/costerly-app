"""Local handoff from registered 9.1 fields to the 8.11 inventory and Parts Check."""
from collections import Counter, defaultdict
from copy import deepcopy
from math import isfinite

from use_cases.estimation_object_inventory import reconcile_object_inventory
from use_cases.estimation_v9_inventory import check_parts
from use_cases.estimation_requirements import apply_source_requirements
from use_cases.estimation_preparation_evidence import attach_preparation_evidence
from ..lab import require, snapshot_digest
from . import geometry, parts, wardrobe


def replay_input(g, company_id):
    """Scenario identity only. This row cannot represent a saved estimate or confer access."""
    source = g["source"]
    obj = dict(object_id=source["item"], object_name=g["product"].get("name"),
               quantity=g["product"]["quantity"])
    ref = dict(company_id=company_id, run_id=source["run"], source_sha256=source["document"])
    payload = dict(company_id=company_id, run_id=source["run"], object=obj,
                   evidence=dict(cycle_facts_ref=ref, package=source["package"]))
    return dict(input_id="replay-"+snapshot_digest([source,payload]), input_payload=payload,
                local_replay=True)


def _identity(g, row):
    payload = row["input_payload"]
    ref = payload["evidence"]["cycle_facts_ref"]
    item, source = payload["object"], g["source"]
    require(row["input_id"] and ref["company_id"] == payload["company_id"]
            and ref["source_sha256"] == source["document"]
            and ref["run_id"] == source["run"] == payload["run_id"]
            and item["object_id"] == source["item"] and item["quantity"] == g["product"]["quantity"],
            "foreign Parts Check input")
    require(isinstance(item["quantity"],(int,float)) and not isinstance(item["quantity"],bool)
            and isfinite(item["quantity"]) and item["quantity"] > 0,
            "invalid quantity")
    if row.get("local_replay"):
        require(row == replay_input(g,payload["company_id"]), "modified replay input")


def _front_role(field, part):
    if field["role"] == "door" and field.get("motion") == "pivot":
        return "pivot_door"
    if field["role"] == "door":
        # A registration with unknown opening can have a separate explicit working assumption.
        return {"door_front":"hinged_door","lift_up_front":"lift_up"}.get(part, "unresolved_front")
    return {"door_cladding":"fixed_panel","open_shelf":"fixed_open_shelf"}.get(
        field["role"],field["role"])


def _inventory(g, resolved, obj, audit):
    blocks, faces, items, issues = [], [], [], []
    fields, views = {}, defaultdict(dict)
    linked = defaultdict(set)
    for b in obj["blocks"]:
        bid = b["block_id"]
        z = resolved["blocks"][bid]
        native = z.get("linked_geometry",{})
        rows = b["parts"]
        by_id = {r["part_id"]:r for r in rows}
        require(len(by_id) == len(rows), "duplicate local part")
        appearances = defaultdict(list)
        for fid, f in z["fields"].items():
            link = b["field_links"][fid]
            primary = by_id.get(link.get("part_id"))
            vid, cid = f["view"], fid
            if primary:
                require(primary["field_id"] == fid and primary["block_id"] == bid, "foreign field owner")
                view, cid = primary["instance_ref"].split(":",1)
                require(view == vid, "mixed view")
            role = _front_role(f,link.get("role"))
            faces.append(dict(view_id=vid,candidate_id=cid,role=role))
            require(fid not in fields, "duplicate field")
            fields[fid] = dict(link, block_id=bid, element=f["owner"], view=vid, role=role)
            if link["status"] != "represented":
                issues.append(dict(reason=link.get("reason","provisional_field"), item_id=bid, field=fid))
            appearances[vid].append(cid)
            if primary:
                # Keep registered membership. Never invent a native contact from an approximate box.
                polygon = next((c.get("polygon") for c in native.get("views",{}).get(vid,{}).get("candidates",[])
                                if c["id"] == cid),None)
                views[vid][cid] = dict(id=cid,polygon=polygon or [])
        refs = [dict(view_id=v,bbox=box,page=g["views"][v]["page"]) for v,box in z["outlines"].items()]
        blocks.append(dict(id=bid,basis=native.get("block",{}).get("basis",g["blocks"][bid]["basis"]),
                           appearances=dict(appearances)))
        children = {}
        for r in rows:
            child = r.get("inventory_item_id")
            if child and child != bid:
                children[child] = dict(kind="element",id=child,children=[],source_refs=refs)
        items.append(dict(kind="block",id=bid,children=list(children.values()),source_refs=refs))
        for r in rows:
            require(r["owner_id"] == r.get("inventory_item_id",bid) and r["block_id"] == bid, "part ownership mismatch")
            pid = r["part_id"]
            for root in b["roots"]:
                linked[root].add(pid)
            if r.get("element_id"):
                linked[r["element_id"]].add(pid)
            if r.get("construction_basis"):
                issues.append(dict(reason="component_assumption",item_id=bid,part_id=pid,
                                   basis=r["construction_basis"]))
            if r.get("feature_alias"):
                linked[r["feature_alias"]].add(pid)
            if r.get("field_id"):
                field = fields[r["field_id"]]
                if field["element"]:
                    linked[field["element"]].add(pid)
            if r["role"] == "wardrobe_rail":
                for rail in native.get("rails",[]):
                    linked[rail["source"]["element"]].add(pid)
        issues.extend(dict(item_id=bid,reason=reason) for reason in b["issues"])
    shared = []
    for b in obj["shared_parts"]:
        sid = b["id"]
        shared.append(dict(id=sid,role=b["role"],attached_block_ids=b["attached_block_ids"]))
        items.append(dict(id=sid,kind="element",role=b["role"],children=[],source_refs=[]))
        for row in b["parts"]:
            require(row["owner_id"]==sid and row["block_id"] is None,"foreign shared owner")
            linked[row["element_id"]].add(row["part_id"])
            issues.append(dict(item_id=sid,reason="shared_geometry_assumed"))
    for fid in g["unassigned_fields"]:
        fields[fid] = dict(status="pending",reason="unassigned_field")
        issues.append(dict(field=fid,reason="unassigned_field"))
    require(fields.keys() == g["fields"].keys(), "incomplete field coverage")
    elements = {}
    for eid, e in g["elements"].items():
        ids = sorted(linked[eid])
        status = "linked" if ids else "pending" if e["scope"] == "make" else e["scope"]
        elements[eid] = dict(role=e["role"],scope=e["scope"],status=status,part_ids=ids)
        if not ids and (extra := obj.get("supplementary_scope",{}).get(eid)):
            elements[eid]["supplementary"] = deepcopy(extra)
            if extra["action"] in ("operation","boundary"):
                elements[eid]["status"] = extra["action"]
                if extra["action"]=="boundary":
                    continue
                issues.append(dict(item_id=eid,reason=extra["reason"],role=e["role"]))
                continue
        if status in ("pending","review","uncertain"):
            issues.append(dict(item_id=eid,reason="element_"+status,role=e["role"]))
    oid = g["source"]["item"]
    analyze = dict(source_audit_sha256=audit,understanding_issues={oid:issues},objects={oid:dict(
        planner=dict(blocks=blocks,object_parts=shared),front=dict(faces=faces,instance_counts=dict(Counter(
            face["role"] for face in faces if face["candidate_id"] in views[face["view_id"]]))))})
    inventory = dict(source_audit_sha256=audit,source_coverage="gaps_found",
        sheets=[dict(page=p,review_status="pending_independent_review")
                for p in sorted({v["page"] for v in g["views"].values()})],
        unassigned_source_findings=[],objects={oid:dict(items=items,observations=[],source_review_findings=[])})
    contours = [dict(view_id=k,candidates=list(v.values())) for k,v in views.items()]
    return analyze,inventory,contours,fields,elements


def _specifications(g, compiled, analyze):
    """Bridge bound requirements. A selector without a resolved object is not a global rule."""
    oid = g["source"]["item"]
    obj = compiled["objects"][oid]
    notes = wardrobe.item_requirements(g) + parts.front_requirements(g)
    labels = {label[0]:label[3] for label in g["evidence"]["labels"]}
    for b in obj["blocks"]:
        for row in b["parts"]:
            if row["role"] != "fixed_open_shelf":
                continue
            eid = row.get("element_id")
            owner = g["elements"].get(eid,{})
            if owner.get("parent") in b["roots"] and b["construction"] == "shelving":
                row["shelf_mounting"] = "casework"
                analyze["understanding_issues"][oid].append(dict(
                    item_id=eid,reason="assumed_integral_shelf_support"))
            if owner.get("role") == "steel_shelves":
                thickness = row["dimensions"]["thickness"]
                refs = [key for key in thickness["refs"] if key in labels]
                if refs and thickness.get("owner") == eid:
                    # The resolver binds steel_shelves only to explicit stainless notes.
                    raw = [labels[key] for key in refs]
                    row["material_note"] = dict(basis="ocr_material_note",refs=refs,original_text=raw,
                        source_text=["stainless steel sheet "+text for text in raw],
                        normalization="registered_stainless_sheet")
                    row["expected_material_family"] = "sheet_metal"
    # A named role plus a registered, conflict-free thickness can supersede
    # provisional stock. Never spread an exterior note to every face and side.
    typed = {"carcass":["carcass_side","carcass_top","carcass_bottom","carcass_divider","drawer_bay_divider"],
             "fronts":["door_front","drawer_front","lift_up_front"]}
    stock = parts.registered_stock(g)
    for key,req in g["source_requirements"].items():
        selector = req["selector"]
        role = {"carcass":"carcass","fronts":"facade"}.get(selector)
        if role in stock and req["quote"] in stock[role]["source_text"] and req["status"] == "selector":
            for kind in ("material","finish"):
                if kind in req["kinds"]:
                    notes.append(dict(id=key,kind=kind,scope="all_matching_parts",roles=typed[selector],
                        polarity="required",quote=req["quote"],value=req["quote"],source_ref=req["refs"][0],
                        source_refs=req["refs"],quantity=None,thickness_mm=req["thickness_mm"],concepts=req["terms"]))
        if (req["status"] != "bound" or req["polarity"] != "required" or not req["refs"]
                or req["selector"] not in ("worktop_and_shelf","shelf") or "material" not in req["kinds"]):
            continue
        scopes = [b["block_id"] for b in obj["blocks"] if set(b["roots"]) & set(req["element_ids"])]
        scopes.extend(b["id"] for b in obj["shared_parts"] if set(b["roots"]) & set(req["element_ids"]))
        if scopes:
            notes.append(dict(id=key,kind="material",scope="all_matching_parts",scope_ids=scopes,
                roles=["fixed_open_shelf","tabletop","shared_worktop"],polarity="required",
                quote=req["quote"],value=req["quote"],source_ref=req["refs"][0],
                source_refs=req["refs"],quantity=None,thickness_mm=None,concepts=req["terms"]))
    analyze["understanding"] = {oid:dict(source_requirements=notes)}
    apply_source_requirements(compiled,analyze)
    from use_cases.estimation_cb_geometry_parts import apply_sheet_layups
    apply_sheet_layups(compiled)
    # Keep missing portions of compound requirements visible, even if one target was matched.
    review = {}
    attached = defaultdict(list)
    for b in [*obj["blocks"],*obj["shared_parts"]]:
        for r in b["parts"]:
            for key in r.get("source_requirement_ids",[]):
                attached[key].append(r["part_id"])
    matching = {"internal_shelves":{"cabinet_shelf"}, "cabinet_interior":{"cabinet_shelf","carcass_side",
                "carcass_top","carcass_bottom","carcass_back"}, "door":{"door_front"},
                "shelf":{"fixed_open_shelf"}, "cabinet_depth":{"carcass_side"}}
    for key,req in g["source_requirements"].items():
        targets = []
        if req["status"] == "bound" and req["polarity"] == "required":
            for b in obj["blocks"]:
                if not set(b["roots"]) & set(req["element_ids"]):
                    continue
                for row in b["parts"]:
                    if row["role"] in matching.get(req["selector"],set()):
                        targets.append(row["part_id"])
                        row.setdefault("review_requirement_ids",[]).append(key)
        links = attached[key]
        review[key] = dict(status=req["status"],selector=req["selector"],part_ids=links,
                           review_part_ids=targets,unlinked_elements=[e for e in req["element_ids"]
                           if not any(e in b["roots"] and any(p["part_id"] in links+targets for p in b["parts"])
                                      for b in [*obj["blocks"],*obj["shared_parts"]])])
        if not links and req["status"] in ("selector","bound"):
            analyze["understanding_issues"][oid].append(dict(reason="source_specification_review",
                                                            source_ref=key,role=req["selector"]))
    return review


def build(g, resolved, bill, input_row):
    """Retain the original inventory, dispositions and IDs across the handoff."""
    for stage in (g,resolved,bill):
        parts._verify(stage)
    _identity(g,input_row)
    oid = g["source"]["item"]
    require(g["sha256"] == resolved["input"] == bill["source_audit_sha256"]
            and bill["input"] == resolved["sha256"] and set(bill["objects"]) == {oid}, "mixed stages")
    audit = snapshot_digest([bill["sha256"],input_row])
    compiled = deepcopy(bill)
    compiled["source_audit_sha256"] = audit
    obj = compiled["objects"][oid]
    require(Counter(b["block_id"] for b in obj["blocks"]) == Counter(g["blocks"].keys()),
            "incomplete block inventory")
    rows = [r for b in obj["blocks"] for r in b["parts"]]
    rows.extend(r for b in obj["shared_parts"] for r in b["parts"])
    ids = {r["part_id"] for r in rows}
    require(len(ids) == len(rows), "duplicate part")
    analyze,inventory,contours,fields,elements = _inventory(g,resolved,obj,audit)
    requirements = _specifications(g,compiled,analyze)
    report = check_parts(analyze,reconcile_object_inventory(inventory,compiled),compiled)
    attach_preparation_evidence(report,analyze,contours)
    result = report["objects"][oid]
    require(Counter(r["part_id"] for r in result["parts"]) == Counter(ids), "Parts Check changed inventory")
    for row in result["parts"]:
        if row.get("field_id") in fields:
            row["field_status"] = fields[row["field_id"]]["status"]
    result.update(element_links=elements,field_links=fields,requirement_links=requirements,
                  labor91_assumptions=dict(working=bill["assumptions"],door_grain=bill["door_grain"],
                      openings=[a for b in obj["blocks"] for a in b["opening_assumptions"]],
                      review=[s for b in obj["blocks"] for s in b["review"]]),
                  incoming_requirements=g["source_requirements"],surface_regions=bill["surface_regions"],
                  labor91_review=bill["review"])
    report.update(run_id=g["source"]["run"],estimate_id="local-"+audit[:20],
                  input_ids=[input_row["input_id"]],overlay_revision=audit[:32],
                  source_pdf_sha256=g["source"]["document"],estimation_version="labor9.1",
                  local_replay=bool(input_row.get("local_replay")),provider_calls=0)
    return report


def coverage(report, facts, plan):
    """Trace identity, quantity and price separately. One purchase may cover many parts."""
    oid = facts["object_id"]
    expected = report.get("item_sources",{}).get(oid)
    require(oid in report["objects"] and facts["run_id"] == report["run_id"]
            and (facts["input_id"] == expected["input_id"] if expected else
                 [facts["input_id"]] == report["input_ids"])
            and plan["parts_check_source"]["source_audit_sha256"] == report["source_audit_sha256"],
            "foreign price plan")
    obj = report["objects"][oid]
    costs = {a["material_requirement_id"]:a["cost_ex_vat"] for a in plan["object_material_costs"]
             if a["object_id"] == oid}
    authorities = defaultdict(set)
    choices = defaultdict(set)
    for line in plan["lines"]:
        for a in line.get("allocations",[]):
            if a["object_id"] == oid:
                authorities[a["material_requirement_id"]].add(line["authority"])
                choices[a["material_requirement_id"]].add(line["display_name"])
    assumptions = {r["material_requirement_id"] for r in plan.get("assumption_fallbacks",[])
                   if r["object_id"] == oid and r.get("assumption_price")}
    by_part = defaultdict(list)
    for material in facts["materials"]:
        key = material["requirement_id"]
        for src in material["part_sources"]:
            pid = src["part_id"]
            suffix = ":" + str(src.get("surface",{}).get("id",""))
            if src.get("surface") and pid.endswith(suffix):
                pid = pid[:-len(suffix)]
            by_part[pid].append(dict(requirement=key,family=material.get("family"),
                price_sources=sorted(authorities[key]), choices=sorted(choices[key]),
                allocated=costs.get(key) is not None,
                assumed=key in assumptions or "assumption" in authorities[key],
                quantity=src.get("source_quantity",src.get("quantity"))))
    from use_cases.estimation_cb_material_demand import _SPECIFIC_PLYWOOD
    stock_review = {}
    trace = {}
    for row in obj["parts"]:
        pid = row["part_id"]
        demands = by_part[pid]
        expected = row.get("expected_material_family")
        families = {d["family"] for d in demands}
        if not demands:
            status = "no_demand"
        elif expected and expected not in families:
            status = "material_conflict"
        elif any(not d["allocated"] for d in demands):
            status = "unallocated"
        elif any(d["assumed"] for d in demands):
            status = "assumed_price"
        else:
            status = "allocated"
        notes = row.get("material_note",{}).get("source_text",[])
        if "plywood" in families and _SPECIFIC_PLYWOOD.search(" ".join(notes)):
            stock_review[pid] = dict(requested=notes, selected=sorted({x for d in demands for x in d["choices"]}))
        trace[pid] = dict(status=status,role=row["role"],quantity=row["quantity"],demands=demands)
    elements = deepcopy(obj.get("element_links",{}))
    for eid, element in elements.items():
        if element["scope"] != "make":
            continue
        if element["part_ids"]:
            states = {trace[pid]["status"] for pid in element["part_ids"]}
            element["price_states"] = sorted(states)
            element["unpriced_parts"] = [pid for pid in element["part_ids"]
                                         if trace[pid]["status"] not in ("allocated","assumed_price")]
            continue
        if element["status"] in ("operation","boundary"):
            continue
        # These matches are diagnostic only and cannot create additional units.
        possible = []
        role = (element["role"] or "").split(".")[0]
        compatible = {"fronts":{"door_front","drawer_front","lift_up_front"},
                      "drawers":{"drawer_front"},"shelves":{"fixed_open_shelf","cabinet_shelf"}}
        scopes = obj["labor91_review"]["feature_links"].get(eid,{}).get("block_refs",())
        for row in obj["parts"]:
            if row["block_id"] in scopes and row["role"] in compatible.get(role,()):
                possible.append(row["part_id"])
        if possible:
            element.update(status="ambiguous",possible_part_ids=possible)
    return dict(parts=trace,elements=elements,stock_review=stock_review,
                pending_fields=[fid for fid,l in obj.get("field_links",{}).items() if l["status"]=="pending"],
                requirements_without_part=[k for k,r in obj.get("requirement_links",{}).items()
                                           if not r["part_ids"] and not r["review_part_ids"]],
                unallocated_requirements=[m["requirement_id"] for m in facts["materials"]
                                          if costs.get(m["requirement_id"]) is None],
                sheet_issues=report["sheet_layout"]["issues"])


def prepare_item(stages, images, *, company_id, input_row=None, door_grain=None):
    g, resolved = geometry.resolve(stages, images)
    if input_row is not None:
        _identity(g,input_row)
    bill = parts.compile_parts(g,resolved,door_grain=door_grain,input_row=input_row)
    if input_row is None:
        input_row = replay_input(g,company_id)
    report = build(g,resolved,bill,input_row)
    return resolved, bill, report, input_row


def run(stages, images, *, input_row=None, door_grain=None, **pricing):
    resolved,bill,report,input_row = prepare_item(stages, images, company_id=pricing["catalog"]["company_id"],
                                                 input_row=input_row, door_grain=door_grain)
    priced = wardrobe.price_checked(report,input_row,**pricing)
    trace = coverage(report,priced["facts"],priced["plan"])
    from .cost_audit import reconcile
    trace["cost_audit"] = reconcile(report,priced["facts"],priced["plan"],priced["summary"],trace)
    return dict(geometry=resolved,parts=bill,report=report,coverage=trace,**priced)
