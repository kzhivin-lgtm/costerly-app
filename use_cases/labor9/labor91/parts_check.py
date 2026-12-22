"""Local handoff from registered 9.1 fields to the 8.11 inventory and Parts Check."""
from collections import Counter, defaultdict
from copy import deepcopy
from math import isfinite
import re

from use_cases.estimation_object_inventory import reconcile_object_inventory
from use_cases.estimation_v9_inventory import check_parts
from use_cases.estimation_requirements import apply_source_requirements
from use_cases.estimation_preparation_evidence import attach_preparation_evidence
from ..lab import require, snapshot_digest
from ..source_requirements import RAIL_CLAIM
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
                claim = g["fields"][fid]["evidence"].get("claim")
                if claim in g["elements"] and g["elements"][claim]["scope"] in ("make","review"):
                    linked[claim].add(primary["part_id"])
                for member in f.get("end_members",()):
                    linked[member].add(primary["part_id"])
                view, cid = primary["instance_ref"].split(":",1)
                require(view == vid, "mixed view")
            role = _front_role(f,link.get("role"))
            faces.append(dict(view_id=vid,candidate_id=cid,role=role))
            require(fid not in fields, "duplicate field")
            fields[fid] = dict(link, block_id=bid, element=f["owner"], view=vid, role=role)
            if "quantity" in f:
                fields[fid]["quantity"] = f["quantity"]
            if f.get("section"):
                fields[fid]["section"] = f["section"]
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
                parent = g["elements"].get(r["element_id"],{}).get("parent")
                if parent in z.get("section_widths",{}):
                    linked[parent].add(pid)
            if r.get("construction_basis"):
                issues.append(dict(reason="component_assumption",item_id=bid,part_id=pid,
                                   basis=r["construction_basis"]))
            if r.get("feature_alias"):
                linked[r["feature_alias"]].add(pid)
            if r.get("field_id"):
                field = fields[r["field_id"]]
                if field["element"]:
                    linked[field["element"]].add(pid)
                if field.get("section"):
                    linked[field["section"]].add(pid)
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
        claims = [fid for fid,f in g["fields"].items() if f["evidence"].get("claim")==eid]
        if claims:
            elements[eid]["field_ids"] = claims
        proposal = e.get("proposal") or {}
        if proposal:
            elements[eid]["proposed_scope"] = proposal["scope"]
            elements[eid]["proposed_parent"] = proposal.get("parent")
        if not ids and (e["scope"]=="review" or (proposal.get("typed") and e["scope"]=="make")) and proposal.get("scope")=="make":
            parent=proposal.get("parent")
            source_views={g["observations"][k]["view"] for k in e.get("source_observations",())}
            if parent in g["elements"] and source_views and not e.get("possible_same_as"):
                role=proposal.get("kind","")
                if (role=="rail" if proposal.get("typed") else RAIL_CLAIM.fullmatch(role)):
                    matches=[c for c in g.get("front_components",()) if c["role"]=="rail"
                             and c["owner"]==parent and c["view"] in source_views]
                    rails=[p for b in obj["blocks"] if parent in b["roots"] for p in b["parts"]
                           if p["role"]=="wardrobe_rail"]
                    peers=[k for k,x in g["elements"].items() if x.get("parent")==parent and
                           (x.get("proposal") or {}).get("kind")=="rail" and x["scope"]=="make"]
                    if len(matches)==len(rails)==1 and (not proposal.get("typed") or peers==[eid]):
                        elements[eid].update(status="linked",part_ids=[rails[0]["part_id"]])
                        continue
            kind = proposal.get("kind","")
            if re.fullmatch(r"(?:(?:interior|internal|open|empty) )?(?:zone|compartment|opening|clearance)",kind,re.I):
                elements[eid].update(status="boundary",reason="spatial_zone")
                continue
            # A collective hardware claim can refer to an existing fitting
            # schedule. Never infer a purchase from the name alone.
            if (not proposal.get("typed") and len(obj["blocks"])==1 and not e.get("possible_same_as")
                    and re.search(r"\bhinges?\b|петл[ияи]|ציר",proposal.get("name",""),re.I)
                    and re.fullmatch(r"hardware|hinges?|fittings?",kind,re.I)):
                matches = [p["part_id"] for p in obj["blocks"][0]["parts"] if p["role"]=="hinge"]
                if matches:
                    elements[eid].update(status="linked",part_ids=matches)
                    continue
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


def _located_finishes(g,obj,notes):
    """Resolve existing selectors against physical groups before material selection."""
    from ..concepts import OPEN_SHELF
    from use_cases.estimation_cb_material_demand import _VENEER
    scopes = [*obj["blocks"],*obj["shared_parts"]]
    fixed = [p for b in scopes for p in b["parts"] if p["role"]=="fixed_panel"]
    for req in notes:
        if req["kind"]=="finish" and req["scope"]=="all_matching_parts" and "door_front" in req["roles"]:
            if any(p["role"]=="unresolved_front" for b in scopes for p in b["parts"]):
                req["roles"] = [*req["roles"],"unresolved_front"]
            if fixed and all(p.get("panel_box") for p in fixed):
                req["roles"].append("fixed_panel")
    finishes = [(k,r) for k,r in g["source_requirements"].items()
                if r["selector"]=="shelf" and "finish" in r["kinds"]]
    from ..source_requirements import SHELF
    if not finishes:
        return
    # The same clause can also occur in a multiline specification. Keep the
    # literal clause, never import a neighbouring finish or vote away a conflict.
    clauses = []
    for key,req in finishes:
        lines = [s for s in req["quote"].splitlines() if re.search(SHELF,s,re.I)]
        if (len(lines)!=1 or not req["refs"] or req["polarity"]!="required" or req.get("element_ids")
                or req["status"] not in ("review","selector") or set(req.get("reasons",()))-{"ambiguous_owner"}
                or not _VENEER.search(lines[0]) or not re.search(
                    r"торцев|сбоку|открыт|\b(?:open|end|side)\b|פתוח|צדדי",lines[0],re.I)):
            return
        text = re.sub(r"\([^()]*\b(?:сбоку|side)\b[^()]*\)","",lines[0],flags=re.I)
        finish = re.split(SHELF,text,flags=re.I)[-1].strip(" -\u2013\u2014:,.").casefold()
        clauses.append((key,req,lines[0],finish))
    if len(clauses)>1 and (not clauses[0][3] or len({x[3] for x in clauses})!=1):
        return
    key,req,line,_ = min(clauses,key=lambda c:len(c[1]["quote"]))
    views = {v for _,v,_,t in g["evidence"]["labels"] if re.search(OPEN_SHELF,t,re.I)}
    views.update(c["view"] for c in g.get("front_components",()) if c.get("basis")=="shelf_bank"
                 and c.get("source_role",c["role"])=="open_shelf")
    owners = [(b,rows) for b in scopes if (rows:=[p for p in b["parts"] if p["role"]=="cabinet_shelf"])
              and any(p.get("view_id") in views for p in rows)]
    if len(owners)!=1:
        return
    b,rows = owners[0]
    if (len({p.get("view_id") for p in rows})!=1 or any(p.get("material_note") for p in rows)
            or any(p.get("visual_stock",{}).get("surface") not in (None,"wood_grain") for p in rows)):
        return
    refs = list(dict.fromkeys(k for _,source,_,_ in clauses for k in source["refs"]))
    notes.append(dict(id=key,kind="finish",scope="all_matching_parts",scope_ids=[b.get("block_id") or b["id"]],
                      roles=["cabinet_shelf"],polarity="required",quote=line,value=line,
                      source_ref=req["refs"][0],source_refs=refs,quantity=None,
                      thickness_mm=None,concepts=req["terms"]))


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
    veneer=parts.assembly_veneer(g)
    if veneer:
        key,req=veneer
        scopes=[b["block_id"] for b in obj["blocks"] if req["element_ids"][0] in b["roots"]]
        if scopes:
            notes.append(dict(id=key,kind="finish",scope="all_matching_parts",scope_ids=scopes,
                roles=typed["carcass"],polarity="required",quote=req["quote"],value=req["quote"],
                source_ref=req["refs"][0],source_refs=req["refs"],quantity=None,
                thickness_mm=None,concepts=req["terms"]))
    for key,req in g["source_requirements"].items():
        selector = req["selector"]
        role = {"carcass":"carcass","fronts":"facade"}.get(selector)
        if req["status"]=="selector" and req["quote"] in stock.get(role,{}).get("source_text",()):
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
    # Retain scoped manufacturing instructions on existing parts only. A generic
    # reference to hardware, lighting or a decor must not create more units.
    annotations = {
        "cabinet_interior":("finish",["cabinet_shelf","carcass_side","carcass_top","carcass_bottom","carcass_back"]),
        "internal_shelves":("quantity",["cabinet_shelf"]),
        "cabinet_depth":("dimension",["carcass_side"]),
        "shelf":("operation",["fixed_open_shelf"]),
        "hinge":("hardware",["hinge"]),
        "lighting":("operation",["led_strip_run"]),
    }
    for key,req in g["source_requirements"].items():
        selector = req["selector"]
        if (selector not in annotations or not req["refs"] or req["polarity"]!="required"
                or req["status"] not in ("bound","selector") or any(r["id"]==key for r in notes)):
            continue
        kind,roles = annotations[selector]
        if kind not in req["kinds"] and not (kind=="finish" and "decor" in req["kinds"]):
            continue
        owners = [b.get("block_id") or b.get("id") for b in [*obj["blocks"],*obj["shared_parts"]]
                  if req["status"]=="selector" or set(b["roots"]).intersection(req["element_ids"])]
        if not owners:
            continue
        if selector=="shelf":
            candidates = [p for b in [*obj["blocks"],*obj["shared_parts"]]
                          if (b.get("block_id") or b.get("id")) in owners
                          for p in b["parts"] if p["role"] in roles]
            if len(candidates)!=1 or candidates[0].get("quantity")!=1:
                continue
        # Quantity belongs to Geometry. Do not regenerate an existing shelf.
        notes.append(dict(id=key,kind=kind,scope="all_matching_parts",scope_ids=owners,
                          roles=roles,polarity="required",quote=req["quote"],value=req["quote"],
                          source_ref=req["refs"][0],source_refs=req["refs"],quantity=None,
                          thickness_mm=None,concepts=req["terms"]))
    _located_finishes(g,obj,notes)
    analyze["understanding"] = {oid:dict(source_requirements=notes)}
    apply_source_requirements(compiled,analyze)
    from ..production import attach
    obj["production_check"] = attach(g,obj)
    for i in obj["production_check"]["pending"]:
        analyze["understanding_issues"][oid].append(dict(reason="production_binding_pending",observation=i))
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
        if links and req["selector"]=="shelf" and "operation" in req["kinds"]:
            analyze["understanding_issues"][oid].append(dict(reason="operation_cost_review",
                                                            source_ref=key,role=req["selector"]))
        if not links and req["status"] in ("selector","bound") and req["polarity"]!="excluded":
            analyze["understanding_issues"][oid].append(dict(reason="source_specification_review",
                                                            source_ref=key,role=req["selector"]))
    return review


def build(g, resolved, bill, input_row, *, front=None):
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
        if g.get("assembly"):
            row["assembly_id"] = g["assembly"]["id"]
        if row.get("field_id") in fields:
            row["field_status"] = fields[row["field_id"]]["status"]
    mounts = {b["block_id"]:b["wall_mount"] for b in obj["blocks"] if b.get("wall_mount")}
    for block in result["blocks"]:
        if block["id"] in mounts:
            block["wall_mount"] = mounts[block["id"]]
    result.update(production_check=obj["production_check"],
                  element_links=elements,field_links=fields,requirement_links=requirements,
                  labor91_assumptions=dict(working=bill["assumptions"],door_grain=bill["door_grain"],
                      openings=[a for b in obj["blocks"] for a in b["opening_assumptions"]],
                      review=[s for b in obj["blocks"] for s in b["review"]]),
                  incoming_requirements=g["source_requirements"],surface_regions=bill["surface_regions"],
                  labor91_review=bill["review"])
    if instances := resolved.get("feature_instances"):
        result["feature_instances"] = deepcopy(instances)
    from .expectations import expected
    result["expected_components"] = expected(g,resolved)
    if front is not None and "independent" in front:
        from .front_resolution import audit as audit_front
        result["labor95_front"] = audit_front(front,result,g.get("front_components",()))
        for obs in result["labor95_front"]["observations"]:
            # One physical field can cover a grouped Understanding claim. Keep
            # the actual part IDs. A parent alone is not component coverage.
            if obs.get("element") in elements and obs.get("part_ids"):
                link = elements[obs["element"]]
                link.update(status="linked",part_ids=sorted(set(link["part_ids"]+obs["part_ids"])))
    result["composition_check"] = composition_check(result)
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
        if element["scope"] != "make" and element.get("proposed_scope") not in ("make","uncertain"):
            continue
        if element["part_ids"]:
            states = {trace.get(pid,{}).get("status","missing_part") for pid in element["part_ids"]}
            element["price_states"] = sorted(states)
            element["unpriced_parts"] = [pid for pid in element["part_ids"]
                                         if trace.get(pid,{}).get("status","missing_part") not in ("allocated","assumed_price")]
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


def _component_gaps(item, by_id):
    """Check each registered occurrence, not just totals across the item."""
    gaps = []
    def compare(rows,expected,**source):
        counts = Counter()
        for row in rows:
            qty = row.get("quantity")
            if isinstance(qty,bool) or not isinstance(qty,(float,int)) or not isfinite(qty) or qty<=0:
                gaps.append(dict(source,role=row["role"],reason="unknown_quantity"))
                continue
            counts[row["role"]] += qty
        for role,n in expected.items():
            if counts[role]!=n:
                gaps.append(dict(source,role=role,reason="component_quantity",
                                 expected=n,actual=counts[role]))

    recipes = {"glass_box":{"glass_box_long_wall":2,"glass_box_end_wall":2},
               "mirror":{"mirror_glass":1}, "mirror_light":{"led_strip_run":1},
               "infill":{"closure_exterior_skin":1}}
    for eid,slots in item.get("feature_instances",{}).items():
        linked = set(item["element_links"][eid]["part_ids"])
        expected = {(s["ref"],s["owners"][0] if s["kind"] in ("glass_box","infill")
                     else "shared."+eid):s for s in slots}
        buckets = defaultdict(list)
        for pid,p in by_id.items():
            if p.get("element_id")!=eid:
                if pid in linked:
                    gaps.append(dict(element=eid,part_id=pid,reason="foreign_component"))
                continue
            if pid not in linked:
                gaps.append(dict(element=eid,part_id=pid,reason="unlinked_component"))
            key = (p.get("instance_ref"),p.get("owner_id"))
            if key not in expected:
                # Gross glazing may remain on a different, unregistered bay.
                if not (p["role"]=="glass_panel" and all(key[1] not in s["owners"] for s in slots)):
                    gaps.append(dict(element=eid,part_id=pid,reason="unmatched_instance"))
                continue
            buckets[key].append(p)
        for key,s in expected.items():
            recipe = recipes[s["kind"]].copy()
            if s["kind"]=="mirror" and len(s["owners"])>1:
                recipe["mirror_mounting_panel"] = 1
            compare(buckets[key],recipe,element=eid,instance=key[0])

    fields = item.get("field_links",{})
    # If projection failed, one gross pane must not certify a whole bank
    # of sliding tiers. Keep the allowance but surface the unresolved form.
    shelves = Counter(f.get("block_id") for f in fields.values() if f.get("role")=="pull_out_shelf")
    for p in by_id.values():
        bid = p.get("block_id")
        eid = p.get("element_id")
        if (p["role"]=="glass_panel" and bid and shelves[bid]>1
                and (item.get("element_links",{}).get(eid,{}).get("role") or "").split(".")[0]=="glazing"):
            gaps.append(dict(element=eid,block=bid,reason="unresolved_glazing_form"))
    groups, pooled = defaultdict(list), defaultdict(list)
    for p in by_id.values():
        if p.get("field_id"):
            groups[p["field_id"],p.get("block_id")].append(p)
        elif p["role"]=="drawer_slide" and p.get("block_id"):
            pooled[p["block_id"]].append(p)
    for bid,rows in pooled.items():
        # Some existing recipes issue a single slide pack for the whole bank.
        drawers = sum(f.get("quantity",1) for f in fields.values() if f.get("block_id")==bid and f.get("role")=="drawer")
        compare(rows,{"drawer_slide":2*drawers},block=bid)
    faces = {"hinged_door":"door_front","lift_up":"lift_up_front","fixed_panel":"fixed_panel",
             "fixed_open_shelf":"fixed_open_shelf"}
    for fid,f in fields.items():
        primary = by_id.get(f.get("part_id"))
        if primary and (primary.get("block_id")!=f.get("block_id") or primary.get("field_id",fid)!=fid):
            gaps.append(dict(field=fid,reason="wrong_field_owner"))
        if f.get("role") in faces and primary:
            recipe = {faces[f["role"]]:1}
        elif f.get("role")=="unresolved_front" and f.get("quantity"):
            recipe = {"unresolved_front":f["quantity"]}
        elif f.get("role")=="pull_out_shelf":
            recipe = {"pull_out_shelf":1,"pull_out_shelf_slide":2}
        elif f.get("role")=="drawer":
            n = f.get("quantity",1)
            recipe = {"drawer_front":n,"drawer_box_side":2*n,"drawer_box_end":2*n,
                      "drawer_box_bottom":n,"drawer_slide":0 if f.get("block_id") in pooled else 2*n}
        else:
            continue
        compare(groups[fid,f.get("block_id")],recipe,field=fid)
    # These counts refer to the whole item. A dropped field must not erase
    # the minimum used to verify the handoff from Understanding.
    visible = {"drawers.visible_fields":"drawer","shelving.pull_out.visible_fields":"pull_out_shelf",
               "shelving.open.visible_fields":"fixed_open_shelf"}
    working = item.get("labor91_assumptions",{}).get("working",{})
    for source,role in visible.items():
        value = working.get(source,{})
        if value.get("unit")=="count" and type(value.get("working")) is int:
            actual = sum(f.get("role")==role and f.get("part_id") in by_id for f in fields.values())
            if actual!=value["working"]:
                gaps.append(dict(source=source,role=role,reason="field_quantity",
                                 expected=value["working"],actual=actual))
    return gaps


def composition_check(item):
    """Trace manufacturing scope to physical primaries before checking prices."""
    by_id = {p["part_id"]:p for p in item["parts"]}
    from use_cases.estimation_node_contract import SEMANTIC_PART_ROLES
    from .expectations import gaps as construction_gaps
    from .front_resolution import component_gaps
    gaps = _component_gaps(item,by_id) + list(construction_gaps(item)) + list(component_gaps(item,by_id))
    elements = item.get("element_links",{})
    primaries = {**SEMANTIC_PART_ROLES,
                 "glazing":SEMANTIC_PART_ROLES["glazed_zone"],"infill":SEMANTIC_PART_ROLES["window_closure"],
                 "fronts":{"door_front","drawer_front","lift_up_front","fixed_panel","unresolved_front"},
                 "drawers":{"drawer_front"}}
    for eid,e in elements.items():
        if e.get("status") in ("operation","boundary"):
            continue
        if e["scope"]!="make":
            if (e.get("proposed_scope") in ("make","uncertain")
                    and e["scope"] in ("review","uncertain") and not e["part_ids"]):
                gaps.append(dict(element=eid,role=e.get("role"),reason="unresolved_component"))
            if not e["part_ids"]:
                continue
        missing = sorted(set(e["part_ids"])-by_id.keys())
        if missing:
            gaps.append(dict(element=eid,part_ids=missing,reason="dangling_part_link"))
        matches = [by_id[k] for k in e["part_ids"] if k in by_id]
        absent = [fid for fid in e.get("field_ids",()) if
                  item.get("field_links",{}).get(fid,{}).get("part_id") not in e["part_ids"]]
        if absent:
            gaps.append(dict(element=eid,fields=absent,reason="incomplete_group"))
        role = (e.get("role") or "").split(".")[0]
        if not matches or (role in primaries and not any(p["role"] in primaries[role] for p in matches)):
            gaps.append(dict(element=eid,role=role,reason="no_linked_part"))
    for fid,f in item.get("field_links",{}).items():
        part = by_id.get(f.get("part_id"))
        if not part or part.get("role")=="unresolved_front":
            gaps.append(dict(field=fid,reason="missing_part" if not part else "unknown_front_type"))
    # Counts may overlap (a column can contain several fronts). Compare each
    # lower bound to its own owner, never add those counts to the bill.
    for key,a in item.get("labor91_assumptions",{}).get("working",{}).items():
        family,_,suffix = key.rpartition(".")
        if a.get("unit")!="count" or type(a.get("working")) is not int:
            continue
        if suffix=="visible_drawers" or a.get("basis")=="aligned_closed_drawer_rows":
            roles = {"drawer_front"}
        elif family=="fronts" and suffix in ("columns","count"):
            roles = primaries["fronts"]
        else:
            continue
        owners = [k for k,e in elements.items() if e["role"]==family and e["scope"]=="make"]
        if len(owners)!=1:
            gaps.append(dict(source=key,reason="ambiguous_count_owner"))
            continue
        ids = set(elements[owners[0]]["part_ids"])
        actual = sum(p["quantity"] for k,p in by_id.items() if k in ids and p["role"] in roles)
        if actual<a["working"]:
            gaps.append(dict(source=key,reason="missing_components",minimum=a["working"],actual=actual))
    return dict(complete=bool(by_id) and not gaps,gaps=gaps)


def prepare_item(stages, images, *, company_id, input_row=None, door_grain=None, shelf_section=None):
    g, resolved = geometry.resolve(stages, images)
    if input_row is not None:
        _identity(g,input_row)
    bill = parts.compile_parts(g,resolved,door_grain=door_grain,input_row=input_row,shelf_section=shelf_section)
    if input_row is None:
        input_row = replay_input(g,company_id)
    report = build(g,resolved,bill,input_row,front=stages["front"])
    return resolved, bill, report, input_row


def run(stages, images, *, input_row=None, door_grain=None, **pricing):
    resolved,bill,report,input_row = prepare_item(stages, images, company_id=pricing["catalog"]["company_id"],
                                                 input_row=input_row, door_grain=door_grain)
    priced = wardrobe.price_checked(report,input_row,**pricing)
    trace = coverage(report,priced["facts"],priced["plan"])
    from .cost_audit import reconcile
    trace["cost_audit"] = reconcile(report,priced["facts"],priced["plan"],priced["summary"],trace)
    return dict(geometry=resolved,parts=bill,report=report,coverage=trace,**priced)
