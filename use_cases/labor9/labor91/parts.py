"""Local Geometry -> Parts, using existing construction recipes. No persistence or provider access."""
from collections import Counter, defaultdict
from copy import deepcopy

from use_cases import estimation_cb_geometry_parts as cb
from use_cases import estimation_display_parts as display
from use_cases.estimation_node_contract import issue_part_references
from ..lab import require, snapshot_digest
from . import geometry, wardrobe

SHEET = cb._CARCASS_STOCK_MM
BACK = cb.STANDARD_BACKING_THICKNESS_MM
SURFACE = "visible facade stock"
CARCASS = "carcass sheet stock"


def _sheet(role, length, width, *, thickness=None, material=SURFACE, quantity=1, **extra):
    return dict(cb.part(role,quantity,material=material,length=length,width=width,
                        thickness=thickness or cb.stock(SHEET)),**extra)


def _measurement(d):
    return dict(value_mm=d["mm"],method=d["basis"],sources=[dict(source_id=k) for k in d["refs"]],
                **{k:d[k] for k in ("policy","reason","includes_fronts") if k in d})


def _field_ref(fid, field):
    return field["view"]+":"+fid


def _faces(block):
    rows, sizes = [], {}
    for fid, f in block["fields"].items():
        if f.get("pending"):
            continue
        dims = f["dimensions"]
        if not all(dims.get(a,{}).get("mm") for a in ("width","height")):
            block["issues"].append("missing_face_span:"+fid)
            continue
        ref = _field_ref(fid,f)
        role = f["role"]
        if role == "door":
            role = {"hinged":"hinged_door","lift_up":"lift_up"}.get(f["motion"],"unresolved_front")
        if role == "open_shelf":
            role = "fixed_open_shelf"
        if role == "unresolved_front":
            block["issues"].append("front_type_or_motion:"+fid)
        rows.append(dict(view_id=f["view"],candidate_id=fid,role=role))
        sizes[ref] = (dims["width"],dims["height"])
    return rows,sizes


def assembly_veneer(g):
    """Use a single scoped finish. A caption, pattern or sample isn't a material order."""
    from use_cases.estimation_cb_material_demand import _VENEER
    rows=[(k,r) for k,r in g["source_requirements"].items()
          if r["selector"]=="carcass" and r.get("status")!="hint"
          and set(r["kinds"]) & {"material","finish"}]
    if len(rows)!=1:
        return
    key,r=rows[0]
    if (r["status"]=="bound" and len(r["element_ids"])==1 and r["polarity"]=="required"
            and r["refs"] and not r.get("reasons") and not r.get("thickness_mm")
            and r["kinds"]==["finish"] and _VENEER.search(r["quote"])):
        return key,r


def registered_stock(g):
    """Resolve thickness before deriving clearances, without re-reading drawings."""
    notes = defaultdict(list)
    for r in g["source_requirements"].values():
        role = {"carcass":"carcass","fronts":"facade"}.get(r["selector"])
        if (role and r["status"] == "selector" and r["polarity"] == "required"
                and r.get("thickness_mm") and r["thickness_mm"] > 0 and "material" in r["kinds"]
                and r["refs"] and not r.get("reasons") and not r.get("element_ids")):
            notes[role].append(r)
    stock = {role:dict(mm=rows[0]["thickness_mm"],basis="ocr_material_note",
                      refs=[ref for r in rows for ref in r["refs"]],source_text=[r["quote"] for r in rows])
            for role,rows in notes.items() if len({r["thickness_mm"] for r in rows})==1}
    if not notes.get("carcass") and assembly_veneer(g):
        from use_cases.estimation_cb_material_demand import _VENEER_DEFAULT_MM
        stock["carcass"] = cb.stock(_VENEER_DEFAULT_MM)
    return stock


def _box(env, divisions=0, *, stock=None):
    return display._box(env["width"],env["height"],env["depth"],(stock or {}).get("carcass") or cb.stock(SHEET),
                        CARCASS,cb.stock(BACK),divisions)


def _display_faces(env, faces, sizes, divisions, *, stock=None):
    stock = stock or {}
    rows = []
    display._front_parts(rows,faces,{},width=env["width"],height=env["height"],depth=env["depth"],
                         panel_t=stock.get("carcass") or cb.stock(SHEET),face_t=stock.get("facade") or cb.stock(SHEET),
                         box_material="drawer box sheet stock",
                         face_material=SURFACE,divisions=divisions,glass=None,glass_t=None,
                         source_only=True,face_sizes=sizes)
    return rows


def _labelled_shelves(g,rows,layout,env,labels=None):
    from .composition import _shelf_depth
    side = next(r["dimensions"] for r in rows if r["role"]=="carcass_side")
    depth = _shelf_depth(rows,side["width"])
    clear = env["width"]["mm"]-(len(layout)+1)*side["thickness"]["mm"]
    sources = [b["span"] or b.get("working_span") for b in layout]
    measured = [g["readings"][k]["source_mm"] if k else None for k in sources]
    remaining = clear-sum(x or 0 for x in measured)
    weight = sum(b["ratio"] for b,n in zip(layout,measured) if not n)
    if any(b.get("working_span") for b in layout) and (remaining<0 or remaining>clear*.05):
        sources = [b["span"] for b in layout]
        measured = [g["readings"][k]["source_mm"] if k else None for k in sources]
        remaining = clear-sum(x or 0 for x in measured)
        weight = sum(b["ratio"] for b,n in zip(layout,measured) if not n)
    if remaining < 0 or (weight and not remaining) or (not weight and remaining>clear*.05):
        return
    for bay,value,key in zip(layout,measured,sources):
        refs = env["width"]["refs"] + ([key] if value else [])
        width = cb.dimension(value or remaining*bay["ratio"]/weight,"construction_assumption",refs)
        width["reason"] = "Internal shelf bay, clearances and support to verify."
        for eid in bay["elements"]:
            for ref in bay.get("levels",{}).get(eid,[eid]):
                shelf = _sheet("cabinet_shelf",width,depth,material=CARCASS,element_id=eid,
                               thickness=side["thickness"],count_refs=[ref],shelf_mounting="casework")
                if labels and ref in labels:
                    shelf.update(front_label=ref,front_observation=labels[ref])
                rows.append(shelf)


def _casework(g, block):
    env = block["envelope"]
    if not all(env.get(k,{}).get("mm") for k in ("width","height","depth")):
        block["issues"].append("incomplete_envelope")
        return []
    root, = block["roots"]
    role = g["elements"][root]["role"]
    stock = registered_stock(g)
    if root in g["service_access"]:
        # Access stays open through the back. A surround is not proof of
        # an ordinary cabinet back, supplied electrical equipment or hinges.
        block["issues"].append("service_access_finish_and_cover")
        return [p for p in _box(env,stock=stock) if p["role"] != "carcass_back"]
    detail = g["assumptions"].get(role+".depth",{}).get("details") or {}
    if detail.get("recipe") == "shelved_niche" and not block["fields"]:
        from use_cases.estimation_casework_notes import niche_parts
        rows, notes = niche_parts(env["width"]["mm"],env["height"]["mm"],env["depth"]["mm"],
                                  detail["refs_for_parts"],detail["shelves"])
        block["review"] = notes
        block["issues"].append("assumed_niche_fittings")
        return rows
    faces, sizes = _faces(block)
    fields = block["fields"]
    if block["family"] == "display_cabinet":
        counts = Counter(round(fields[f["candidate_id"]]["box"][1]) for f in faces if f["role"]=="drawer")
        bays = max(counts.values(),default=1)
        block["issues"].append("display_glazing_and_fittings_review")
        base = block.get("base", {})
        shell = dict(env,height=base["body"]) if base else env
        rows = _box(shell,bays-1,stock=stock) + _display_faces(shell,faces,sizes,bays,stock=stock)
        if "length" in base:
            rows.append(_sheet("plinth_visible_run", base["length"], base["rise"],
                               thickness=stock.get("facade"), material="plinth sheet stock",
                               construction_basis="Continuous visible base, counted once across connected bays."))
        return rows
    outer = [f for f in faces if fields[f["candidate_id"]]["layer"] != "Interior"]
    inner = [f for f in faces if fields[f["candidate_id"]]["layer"] == "Interior"]
    # Process each view independently. Issue the shell once per occupied run.
    runs = block.get("runs") or [dict(envelope=env)]
    groups = defaultdict(list)
    for face in outer:
        run = fields[face["candidate_id"]].get("run",0)
        groups[run,face["view_id"]].append(face)
    plinth = [eid for eid,e in g["elements"].items() if e["role"]=="plinth" and e["parent"]==root]
    layout = g["assumptions"].get(role+".shelf_bays",{}).get("details",{}).get("bays",[])
    rows, review, built = [], [], set()
    for run,vid in sorted(groups,key=lambda v:(-len(groups[v]),v)):
        batch_faces = groups[run,vid]
        body = runs[run]["envelope"]
        view = dict(g["frames"][vid],view_id=vid,candidates=[])
        positions = defaultdict(list)
        for face in batch_faces:
            fid = face["candidate_id"]
            box = fields[fid]["box"]
            view["candidates"].append(dict(id=fid,bbox=box))
            positions[tuple(round(x) for x in box[::2])].append((box[1],fid))
        plan = dict(appearances=[dict(view_id=vid,bbox=block["outlines"][vid])],
                    positions=[[fid for _,fid in sorted(positions[x])] for x in sorted(positions)])
        if widths := block.get("section_widths"):
            plan["section_widths"] = {f["candidate_id"]:widths.get(fields[f["candidate_id"]].get("section"))
                                      for f in batch_faces if f["role"]=="drawer"}
            if "section_divisions" in block:
                plan["section_divisions"] = block["section_divisions"]
        if len(plinth)==1 and not block.get("run_plinth"):
            plan["floor_casework"] = True
        if not rows and layout and not block.get("shelf_bays"):
            plan["interior_layout"] = dict(bays=len(layout))
        batch, notes = cb.casework_parts(plan,{k:_measurement(v) for k,v in body.items()},
                                         {vid:view},{},batch_faces,face_sizes=sizes,stock_notes=stock)
        for row in batch:
            if row["role"]=="unresolved_front" and row.get("instance_ref"):
                fid = row["instance_ref"].split(":",1)[1]
                if members := fields[fid].get("end_members"):
                    row["quantity"] = len(members)
                    row["count_refs"] = members
        rows.extend([r for r in batch if r.get("instance_ref")] if run in built else batch)
        built.add(run)
        review.extend(n for n in notes if n not in review)
    for i,run in enumerate(runs):
        if i not in built:
            block["issues"].append("ambiguous_or_missing_front_view")
            rows.extend(_box(run["envelope"],block.get("section_divisions",0),stock=stock))
    if plinth:
        for row in rows:
            if row["role"]=="plinth_visible_run":
                row["element_id"]=plinth[0]
    if groups and layout and not block.get("shelf_bays"):
        inside = g["assumptions"][role+".shelf_bays"]["details"].get("view")
        _labelled_shelves(g,rows,layout,env,block.get("shelf_labels",{}).get(inside))
    for eid,e in g["elements"].items():
        if e.get("parent")==root and (e.get("role") or "").startswith("coat_hook."):
            key = e["role"]+".count"
            if qty := g["working_values"].get(key):
                rows.append(dict(cb.part("coat_hook",qty,material="Coat hook"),element_id=eid,
                                 unit="piece",count_refs=[key],quantity_basis="construction_assumption"))
    block["review"] = review
    if g["working_values"].get(role+".bottom") == "omit":
        rows = [r for r in rows if r["role"] != "carcass_bottom"]
        block["issues"].append("equipment_clearances")
    if inner:
        # An internal drawer behind doors is not an extra external bay.
        for face in inner:
            ref = face["view_id"]+":"+face["candidate_id"]
            width, height = sizes[ref]
            if face["role"] != "drawer":
                block["issues"].append("interior_role:"+ref)
                continue
            field = fields[face["candidate_id"]]
            count = field.get("quantity",1)
            if count>1:
                height = cb.derived("construction_assumption",[height],lambda h:h/count,
                                    reason="Equal tiers within the opening for the specified hidden drawers.")
                block["issues"].append("assumed_internal_drawer_heights:"+ref)
            width = block.get("section_widths",{}).get(field.get("section")) or width
            panel = stock.get("carcass") or cb.stock(SHEET)
            # Deduct both case sides, both drawer sides and slide clearance.
            # The existing drawer recipe also needs 40 mm below the face.
            if width["mm"]<=4*panel["mm"]+26 or height["mm"]<=40:
                block["issues"].append("insufficient_drawer_clearance:"+ref)
                continue
            opening = cb.derived("construction_assumption",[width,panel],
                                 lambda w,t:w-2*t-26,reason="Drawer field less sides and runner clearance.")
            sizes[ref] = (width,height,opening)
            group = _display_faces(runs[field.get("run",0)]["envelope"],[face],sizes,1,stock=stock)
            for row in group:
                row["quantity"] *= count
            rows.extend(group)
    n = g["working_values"].get(role+".shelves")
    if isinstance(n,int) and not isinstance(n,bool) and n>0:
        top = next(r for r in rows if r["role"]=="carcass_top")
        width = top["dimensions"]["length"]
        divs = sum(r["quantity"] for r in rows if r["role"]=="drawer_bay_divider")
        if divs:
            width = cb.derived("construction_assumption",[width,cb.stock(SHEET)],
                               lambda w,t:(w-divs*t)/(divs+1),reason="One shelf bay, layout unconfirmed.")
        from .composition import _shelf_depth
        rows.append(_sheet("cabinet_shelf",width,_shelf_depth(rows,env["depth"]),material=CARCASS,quantity=n,
                           count_refs=[role+".shelves"]))
        block["issues"].append("shelf_positions")
    return rows


def _panels(g, block):
    rows = []
    for fid, f in block["fields"].items():
        dims = f["dimensions"]
        if not all(dims.get(k,{}).get("mm") for k in ("width","height")):
            block["issues"].append("missing_panel_span:"+fid)
            continue
        owner = g["elements"].get(f["owner"],{})
        if owner.get("role") in ("mirror","glass","glazing"):
            block["issues"].append("separate_glass_or_mirror:"+fid)
            continue
        door = block["family"]=="door"
        panel = _sheet("door_front" if door else "fixed_panel",dims["width"],dims["height"],
                       thickness=dims.get("thickness"),instance_ref=_field_ref(fid,f))
        if door:
            block["issues"].append("door_hardware:"+f["motion"])
        for evidence in g["overlap_evidence"]:
            if fid not in evidence["hosts"]:
                continue
            if evidence["action"]=="frame_opening":
                panel.setdefault("openings",[]).append(dict(element=evidence["element"],
                    view=evidence["view"], box=evidence["opening"], unit=evidence["unit"],
                    boundary=evidence.get("boundary"), approved_for_cutting=False))
                block["issues"].append("service_cutout_verify:"+fid)
            elif evidence.get("service"):
                block["issues"].append("access_review:"+fid)
        rows.append(panel)
    if not rows:
        block["issues"].append("unresolved_panel_layout")
    return rows


def _shelves(g, block):
    env = block["envelope"]
    root, = block["roots"]
    role = g["elements"][root]["role"]
    zone = g["spatial"]["zones"].get(role,{})
    if block["fields"]:
        return _casework(g,block)
    n = zone.get("visible_horizontal_rows")
    if not n and block["family"]=="hanging_shelf":
        n = 1
    if not n or not all(k in env for k in ("width","depth")):
        block["issues"].append("shelf_count_or_span")
        return []
    block["issues"].append("shelf_thickness_mounting_and_outline")
    thickness = env.get("thickness")
    owner = thickness["owner"] if thickness else root
    material = "steel" if g["elements"][owner]["role"] == "steel_shelves" else SURFACE
    return [_sheet("fixed_open_shelf",env["width"],env["depth"],quantity=n,count_refs=[role],
                   thickness=thickness,material=material,element_id=owner)]


def _linked_wardrobe(g, block):
    geo = block["linked_geometry"]
    parts, _ = wardrobe.parts(g,geo)
    body, = parts["blocks"]
    block["review"] = body["review"]
    block["opening_assumptions"] = geo["assumptions"]
    block["interior_layout"] = geo["block"]["interior_layout"]
    block["rails"] = geo["rails"]
    # Keep the original contour reference, with the field ID as a separate link.
    refs = {d["view_id"]+":"+d["contour_id"]:d["field"] for d in geo["block"]["interior_drawers"]}
    for row in body["parts"]:
        if row.get("instance_ref") in refs:
            row["field_id"] = refs[row["instance_ref"]]
    return body["parts"]


def _recipe(g, block):
    family = block["family"]
    if family=="standard" and len(block["roots"])==1:
        env = block["envelope"]
        claim = g["elements"][block["roots"][0]].get("proposal") or {}
        typed = claim.get("typed")
        if (typed and claim["kind"]=="slab" and claim.get("scope")=="make"
                and all(env.get(k,{}).get("mm") for k in ("width","depth"))):
            # A built-up edge height does not say how thick the stock is.
            thickness = env.get("thickness")
            if not thickness:
                block["issues"].append("slab_stock_thickness_unknown")
            return [_sheet("tabletop",env["width"],env["depth"],
                           material=claim.get("material") or "unspecified slab",
                           thickness=thickness or cb.dimension(None,"unresolved"),
                           element_id=block["roots"][0])]
        if ("thickness" in env and not block["fields"] and
                (not typed or claim["kind"]=="fixed_panel") and
                all(env.get(k,{}).get("mm") for k in ("height","width"))):
            block["issues"].append("verify_standard_panel")
            return [_sheet("fixed_panel",env["height"],env["width"],thickness=env["thickness"])]
        # The standard path also receives non-body features. Three dimensions
        # alone must never turn a slab, opening or mechanism into a cabinet.
        if typed:
            block["issues"].append("unsupported_construction")
            return []
        if all(env.get(k,{}).get("mm") for k in ("height","depth","width")):
            block["issues"].append("verify_standard_carcass")
            return _casework(g,block)
        block["issues"].extend(["standard_dimensions_unresolved","unsupported_construction"])
        return []
    if family in geometry.PANELS:
        return _panels(g,block)
    if len(block["roots"]) != 1:
        block["issues"].append("ambiguous_primary_owner")
        return []
    if family in ("hanging_shelf","shelving"):
        return _shelves(g,block)
    if family in geometry.CASEWORK:
        if "linked_geometry" in block:
            return _linked_wardrobe(g,block)
        return _casework(g,block)
    block["issues"].append("unsupported_construction")
    return []


_PRIMARY = {"door_front","drawer_front","lift_up_front","fixed_panel","unresolved_front",
            "fixed_open_shelf","pull_out_shelf"}


def _verify(stage):
    require(stage["sha256"] == snapshot_digest({k:v for k,v in stage.items() if k != "sha256"}),
            "modified stage")


def _link_fields(block, rows):
    refs = {_field_ref(fid,f):fid for fid,f in block["fields"].items()}
    links = {}
    for row in rows:
        fid = row.get("field_id") or refs.get(row.get("instance_ref"))
        if not fid:
            continue
        require(fid in block["fields"], "part linked to a foreign field")
        row["field_id"] = fid
        if row["role"] not in _PRIMARY:
            continue
        require(fid not in links, "field counted twice")
        links[fid] = dict(part_id=row["part_id"], role=row["role"])
    for fid, f in block["fields"].items():
        if fid not in links:
            links[fid] = dict(status="pending", reason=f.get("pending","unresolved_geometry_or_recipe"))
        else:
            uncertain = f.get("role_status") in ("assumed","candidate") or links[fid]["role"]=="unresolved_front"
            links[fid]["status"] = "provisional" if uncertain else "represented"
    return links


def _handle_fields(g,eid,parent):
    direct=[k for k,f in g["fields"].items() if f["evidence"].get("claim")==parent]
    if direct:return direct
    # A fitting can be assigned to the whole case. Only select leaves touched
    # by its own local region on that same elevation, never every door by default.
    def regions(key):
        return [g["observations"][k] for k in g["elements"].get(key,{}).get("source_observations",())]
    matches=[]
    for h in regions(eid):
        if not h.get("box"):continue
        x,y,r,b=h["box"]
        ids=[]
        for k,field in g["fields"].items():
            f=field["evidence"]
            if f.get("owner")!=parent or f.get("role") not in ("door","drawer"):continue
            for c in regions(f.get("claim")):
                if c["view"]!=h["view"] or c.get("unit")!=h.get("unit") or not c.get("box"):continue
                a,t,u,d=c["box"]
                if t<=(y+b)/2<=d and min(r,u)>max(a,x):
                    ids.append(k)
                    break
        if ids:matches.append(ids)
    return matches[0] if matches and all(ids==matches[0] for ids in matches) else []


def front_requirements(g):
    """A selector applies only to its carriers. An equivalent brand keeps the required finish."""
    import re
    from use_cases.estimation_cb_material_demand import _ACRYLIC_FINISH, _ACRYLIC_PAINT

    notes = []
    requests = g["source_requirements"]
    from ..source_requirements import HANDLE
    handles = [r for r in requests.values() if r["selector"] == "handle"]
    # When a handle is explicitly assigned to a door group, keep that scope.
    # Other tiers of the same cabinet may have a different opening mechanism.
    owners = [(eid, (e.get("proposal") or {}).get("parent")) for eid,e in g.get("elements",{}).items()
              if (e.get("proposal") or {}).get("scope")=="make"
              and re.fullmatch(HANDLE,e["proposal"]["kind"],re.I)]
    for key, r in requests.items():
        if not r.get("refs"):
            continue
        if (r["selector"] == "handle" and len(handles) == 1 and r["status"] == "selector"
                and r["polarity"] == "required" and "hardware" in r["kinds"]
                and ("hardware.handle" in r["terms"] or owners)):
            if owners and (len(owners)!=1 or not owners[0][1] or owners[0][1] not in g["elements"]):
                continue
            kind, roles = "hardware", ["handle"]
        elif (r["selector"] == "drawer" and r["status"] == "selector" and r["polarity"] == "required"
              and "hardware" in r["kinds"] and any(t.startswith("brand.") for t in r["terms"])):
            kind, roles = "hardware", ["drawer_slide"]
        elif (r["selector"] == "fronts" and r["status"] == "selector" and "finish" in r["kinds"]
              and r["polarity"]=="required" and _ACRYLIC_FINISH.search(r["quote"])
              and not _ACRYLIC_PAINT.search(r["quote"])
              and sum(n["selector"]=="fronts" and "finish" in n["kinds"] for n in requests.values())==1):
            kind, roles = "finish", ["door_front","drawer_front","lift_up_front"]
        elif (r["selector"] == "item" and r["status"] == "review"
              and set(r.get("reasons", ())) <= {"unspecified_scope"} and "finish" in r["kinds"]
              and r["polarity"] == "alternative" and "qualifier.equivalent" in r["terms"]
              and _ACRYLIC_FINISH.search(r["quote"]) and not _ACRYLIC_PAINT.search(r["quote"])
              and len(re.findall(r"\b(?:or|или|או)\b", r["quote"], re.I)) == 1
              and re.search(r"\b(?:or equivalent|или (?:аналог|эквивалент)|או שווה ערך)\b", r["quote"], re.I)
              and not any(other["selector"] in {"item","fronts"} and "finish" in other["kinds"]
                          and k != key for k,other in requests.items())):
            kind, roles = "finish", ["door_front","drawer_front","lift_up_front"]
        else:
            continue
        notes.append(dict(id=key, kind=kind, scope="all_matching_parts", roles=roles,
                          polarity="required", quote=r["quote"], value=r["quote"],
                          source_ref=r["refs"][0], source_refs=r["refs"], quantity=None,
                          thickness_mm=None, concepts=r["terms"]))
        if roles==["handle"] and owners:
            eid, parent = owners[0]
            notes[-1].update(scope="selected_fields",element=eid,fields=_handle_fields(g,eid,parent))
    return notes


def _push_latches(g, geometry_stage, scopes, input_row):
    """Translate checked leaf identities to the shared 8.11 hardware rule."""
    from use_cases.estimation_door_hardware import _opening_note_refs, append_push_latches

    observations, grounded = defaultdict(set), set()
    for block in geometry_stage["blocks"].values():
        for fid, f in block["fields"].items():
            if f.get("pending") or f["role"]!="door" or f["motion"]!="hinged" or not f.get("box"):
                continue
            ref = _field_ref(fid,f)
            classification = g["fields"][fid]["classification"]
            if "multiple_activation_signals" in classification.get("warnings",()):
                continue
            grounded.add(ref)
            if classification.get("activation")=="touch":
                observations[ref].add("door_without_handle")
            if classification.get("activation")=="handle":
                observations[ref].add("door_with_pull")
    if not grounded:
        return
    notes = _opening_note_refs(input_row) if input_row else []
    starts = [len(scope["parts"]) for scope in scopes]
    append_push_latches(scopes, grounded, observations, notes)
    for scope, start in zip(scopes,starts):
        rows = scope["parts"]
        for row in rows[start:]:
            row.update(block_id=scope.get("block_id"),owner_id=scope.get("block_id") or scope["id"])
        if len(rows)>start:
            issue_part_references(rows)


def compile_parts(g, geometry_stage, *, door_grain=None, input_row=None, shelf_section=None):
    """One bill per instance. Quantity belongs to the item, never to each nested assembly."""
    _verify(g)
    _verify(geometry_stage)
    require(geometry_stage["input"] == g["sha256"] and geometry_stage["blocks"].keys() == g["blocks"].keys(),
            "foreign geometry")
    require(door_grain in (None,"vertical","horizontal"),"invalid door grain")
    oid = g["source"]["item"]
    obj = dict(blocks=[],shared_parts=[],quantity=g["product"].get("quantity"))
    result = dict(stage="CB Parts", version="Labor 9.1", status="preliminary_requires_review",
                  source_audit_sha256=g["sha256"], input=geometry_stage["sha256"], provider_calls=0,
                  objects={oid:obj}, source=g["source"], assumptions=g["assumptions"],
                  source_requirements=g["source_requirements"], door_grain=door_grain,
                  readiness="ready_with_assumptions", approved_for_cutting=False)
    # Surface zones are footprints, not a count of blanks. One registry per item.
    result["surface_regions"] = {k:v for k,v in g["spatial"]["zones"].items()
                                 if v.get("kind") == "surface_region"}
    result["review"] = {k:g[k] for k in ("front_pending","block_pending","coverage_gaps","scope_coverage",
                         "unassigned_fields","assumed_scope","interfaces","feature_links","content_links")}
    from use_cases.estimation_requirements import append_front_handle
    handles = [r for r in front_requirements(g) if "handle" in r["roles"]]
    issued = set()
    for bid, src in geometry_stage["blocks"].items():
        block = deepcopy(src)
        rows = _recipe(g,block)
        for row in rows:
            row.update(block_id=bid,owner_id=row.get("inventory_item_id",bid))
        issue_part_references(rows)
        for row in rows:
            require(row["part_id"] not in issued,"duplicate part ID")
            issued.add(row["part_id"])
        links = _link_fields(block,rows)
        obj["blocks"].append(dict(block_id=bid,construction=block["family"],roots=block["roots"],
            members=block["members"],envelope=block["envelope"],parts=rows,field_links=links,
            issues=list(dict.fromkeys(block["issues"])),review=block.get("review",[]),
            opening_assumptions=block.get("opening_assumptions",[])))
    from .composition import complete, scope_links
    complete(g,geometry_stage,obj)
    scopes = [*obj["blocks"],*obj["shared_parts"]]
    # Issue accessory references after existing construction has stable IDs.
    for req in handles:
        for scope in scopes:
            rows = scope["parts"]
            start = len(rows)
            for front in rows[:start]:
                if "fields" in req and front.get("field_id") not in req["fields"]:
                    continue
                if (front["role"] in {"door_front", "drawer_front", "lift_up_front"}
                        or front["role"]=="unresolved_front" and req.get("element")
                        and g["fields"].get(front.get("field_id"),{}).get("classification",{}).get("role")=="door"):
                    append_front_handle(rows, front, req)
            for row in rows[start:]:
                if req.get("element"):
                    row["element_id"]=req["element"]
                row.update(block_id=scope.get("block_id"), owner_id=scope.get("block_id") or scope["id"])
            if len(rows) > start:
                issue_part_references(rows)
    _push_latches(g,geometry_stage,scopes,input_row)
    obj["supplementary_scope"] = scope_links(g,geometry_stage,obj)
    if shelf_section:
        shelves = [p for b in scopes for p in b["parts"] if p["role"]=="cabinet_shelf"]
        if (len({(p.get("block_id"),p.get("material_hint")) for p in shelves})==1
                and all(p["dimensions"].get("thickness",{}).get("mm") in (None,shelf_section["mm"])
                        for p in shelves)):
            for shelf in shelves:
                if not shelf["dimensions"].get("thickness",{}).get("mm"):
                    shelf["dimensions"]["thickness"] = dict(shelf_section)
    all_ids = [row["part_id"] for scope in scopes for row in scope["parts"]]
    require(len(set(all_ids)) == len(all_ids),"duplicate final part ID")
    # Restrict the legacy estimator's peer lookup to one physical assembly.
    for block in scopes:
        scoped = dict(objects={oid:dict(blocks=[block],shared_parts=[])})
        cb.finalize_part_dimensions(scoped)
        result["geometry_finalization"] = scoped["geometry_finalization"]
        for row in block["parts"]:
            wardrobe._orient_blank(row,door_grain)
            missing = [k for k,d in row["dimensions"].items() if not d.get("mm") or d["mm"] <= 0]
            status = "provisional" if row.get("construction_basis") else "represented"
            row.update(missing_dimensions=missing,status="pending" if missing else status)
            if row.get("field_id") and row["status"] == "represented":
                row["status"] = block["field_links"][row["field_id"]]["status"]
            if missing:
                block["issues"].append("incomplete_dimensions:"+row["part_id"])
    result["review"]["without_direct_part_link"] = sorted(obj["supplementary_scope"])
    return deepcopy(dict(result,sha256=snapshot_digest(result)))
