"""One physical inventory per selected unit. Only arithmetic expands the supplied members."""
from collections import Counter, defaultdict
from math import isfinite

from use_cases.estimation_node_contract import issue_part_references

FITTINGS = dict(hinge="hinge", handle="handle", slide="drawer_slide", mount="mounting_kit",
                light="light_fixture", leg="support_leg", hardware="hardware", rail="wardrobe_rail")
PANELS = dict(side="carcass_side", top="carcass_top", bottom="carcass_bottom", back="carcass_back",
              divider="carcass_divider", shelf="cabinet_shelf", tray="pull_out_shelf",
              fixed_panel="fixed_panel", panel="panel", drawer_front="drawer_front", worktop="tabletop",
              slab="platform_slab", plinth="plinth_visible_run", glass="glass_panel",
              mirror="mirror_glass", frame="frame", other="other")


def positive(n):
    return n if type(n) in (int, float) and isfinite(n) and n > 0 else None


def clear(span, allowance):
    return positive(span - allowance) if span else None


def face_size(e, peers, width, height):
    """A missing leaf size divides the span. A crop is never a presence test."""
    n = positive(e["quantity"]) or 1
    boxes = [p["box"] for p in peers]
    if (len(peers)>1 and e["view"] and all(p["view"]==e["view"] for p in peers)
            and all(len(b)==4 and b[2]>b[0] and b[3]>b[1] for b in boxes)):
        x,y,r,b = e["box"]
        dx = max(v[2] for v in boxes)-min(v[0] for v in boxes)
        dy = max(v[3] for v in boxes)-min(v[1] for v in boxes)
        return width and width*(r-x)/dx/n, height and height*(b-y)/dy
    leaves = sum(positive(p["quantity"]) or 1 for p in peers)
    return width and width/leaves, height


def inventory(raw, observations, pack, common=None):
    """Keep the source unchanged. Broken local links affect only the corresponding member."""
    gaps, parts, blocks = [], [], []
    assembly = defaultdict(Counter)
    elements, children, parents, links = {}, defaultdict(list), {}, {}
    common = common or {}
    refs = pack["mapping"]
    views = set(pack["frames"])
    labels = {row[0] for row in pack["evidence"]["labels"]}

    def gap(ref, reason):
        gaps.append(dict(element=ref, reason=reason))

    for message in raw["issues"]:
        gap("", message)
    covered = set(raw["context"])
    for index, e in enumerate(raw["elements"]):
        ref = e["ref"]
        if ref and ref in elements:
            previous = elements[ref]
            if previous == e:
                continue
            if (previous["parent"],previous["kind"]) == (e["parent"],e["kind"]):
                gap(ref, f"Conflicting duplicate identity at source row {index + 1}. Counted once.")
                gaps[-1].update(source_index=index,quantity=e["quantity"],name=e["name"])
                continue
            ref = ""
        if not ref:
            ref = f"@{index}"
            while ref in elements or any(x["ref"] == ref for x in raw["elements"]):
                ref += "_"
            gap(ref, "Missing or reused source identity. Retained separately.")
        elements[ref] = e
        covered.update(e["front"])
        if any(i < 0 or i >= len(observations) for i in e["front"]):
            gap(ref, "Unknown Front reference")
        if e["view"] and e["view"] not in views:
            gap(ref, "Unlocated source view")
    for i, obs in enumerate(observations):
        if i not in covered:
            gap(f"Front {i}", f"Unassigned observation: {obs['role']} {obs['cue']}")
            gaps[-1].update(quantity=obs["count"] or None,view=obs["view"],box=obs["box"])
    for ref, e in elements.items():
        parent = e["parent"]
        if parent and parent not in elements:
            gap(ref, "Missing parent. Retained as an independent group.")
            parent = ""
        parents[ref] = parent
    # Break only the invalid edge. Keep descendants in their original group.
    visited = set()
    for ref in elements:
        path, cursor = set(), ref
        while cursor and cursor not in visited:
            path.add(cursor)
            if parents[cursor] in path:
                gap(cursor, "Circular parent link. Counted this member at the root.")
                parents[cursor] = ""
                break
            cursor = parents[cursor]
        visited.update(path)
        children[parents[ref]].append(ref)

    def count(e):
        return positive(e["quantity"]) or 1

    def expand(ref, scope, parent_size, material, block, inherited, quantity_pending):
        e = elements[ref]
        k, n = e["kind"], count(e)
        repeat = n * scope
        pending = quantity_pending or not positive(e["quantity"])
        if not positive(e["quantity"]):
            gap(ref, "Unknown count. One per parent provisionally.")
        source = [*inherited]
        if e["view"] in views:
            source.append(e["view"])
        for key in e["refs"]:
            if key in refs:
                source.append("measurement:" + refs[key])
            elif key in labels:
                source.append(key)
        source = list(dict.fromkeys(source))
        pw, ph, pd, pt = parent_size
        mm = [positive(x) for x in (e["mm"] + [0]*4)[:4]]
        if len(e["mm"]) != 4 or any(x < 0 for x in e["mm"]):
            gap(ref, "Incomplete or invalid dimension tuple")
        w, h, d, t = mm
        stock, finish = material if e["stock"] == "inherit" else (e["stock"], "")
        finish = e["material"] or finish
        if k in ("mirror", "glass") and e["stock"] in ("unknown", "inherit"):
            stock = k
        default_t = {"veneered_mdf":18, "glass":6, "mirror":5, "stone":None,
                     "engineered_stone":None, "solid_wood":None, "metal":None}.get(stock, 17)
        thickness = t or default_t
        shell = pt or 17
        width, height, depth = w or pw, h or ph, d or pd
        if k == "case":
            shell = thickness or 17
            if not depth:
                depth = 600
                gap(ref, "Case depth assumed 600 mm")
        if not block or k == "case":
            block = f"B{len(blocks)+1:03d}"
            blocks.append(dict(id=block, element_id=ref, basis="cabinet_kit" if k=="case" else k,
                               name=e["name"], quantity=repeat, source_refs=source,
                               envelope={a:dict(mm=x, basis="inventory" if x else "unresolved", refs=source)
                                         for a,x in zip(("width","height","depth"),(width,height,depth))}))
        links[ref] = dict(block_id=block, part_ids=[], children=children[ref], quantity=repeat,
                          kind=k, parent=parents[ref], note=e["note"])
        if ref in common:
            links[ref]["shell_owner"] = common[ref]["owner"]
        counts = assembly[block]
        direct = {elements[c]["kind"] for c in children[ref]}
        shared_owner = common.get(parents[ref],{}).get("explicit",{}).get(k)
        start = len(parts)

        def emit(role, number=1, size=(), board=None, hint=None):
            def dimension(x):
                if not x:
                    return dict(mm=None, basis="unresolved", refs=source)
                literal = x in mm
                return dict(mm=round(x, 4), basis="inventory" if literal else "construction_assumption",
                            refs=source, reason=e["note"] if literal else "Preliminary construction dimensions")
            dims = {a:dimension(x) for a,x in zip(("length","width","thickness"), size)}
            missing = [a for a,v in dims.items() if not v["mm"]]
            if missing:
                gap(ref, f"{role} missing {', '.join(missing)}")
            counts[role] += repeat*number
            parts.append(dict(role=role, element_id=ref, block_id=block, owner_id=block, name=e["name"],
                              quantity=repeat*number, quantity_pending=bool(pending), dimensions=dims,
                              stock=stock if board is None else board, material_hint=finish if hint is None else hint,
                              missing_dimensions=missing, owner_source_refs=source, note=e["note"],
                              status="review_required" if missing or pending else "represented"))

        inside = clear(width, 2*shell)
        bay_ids = [c for c in children[ref] if elements[c]["kind"]=="bay"]
        bays = sum(count(elements[c]) for c in bay_ids)
        if shared_owner and shared_owner != pack["card"]["object_id"]:
            links[ref].update(shell_owner=shared_owner)
        elif k == "case":
            direct.update(common.get(ref,{}).get("explicit",{}))
            if ref in common and common[ref]["owner"] != pack["card"]["object_id"]:
                direct.update(("side","top","bottom","back","divider"))
            else:
                counts["case"] += repeat
            if "side" not in direct:
                emit("carcass_side", 2, (height, depth, shell))
            for role in ("top","bottom"):
                if role not in direct:
                    emit("carcass_"+role, 1, (inside, depth, shell))
            if "back" not in direct:
                emit("carcass_back", 1, (height, width, 5), "mdf", "Backing")
            if bays > 1 and "divider" not in direct:
                emit("carcass_divider", bays-1, (clear(height,2*shell), depth, shell))
        elif k in ("bay","group","opening"):
            if not children[ref] and k != "opening":
                gap(ref, "Empty group")
        elif k in ("door","fixed_panel"):
            lift = e["motion"] == "lift_up"
            fixed = k=="fixed_panel" or e["motion"] == "fixed"
            role = "fixed_panel" if fixed else "lift_up_front" if lift else "door_front"
            if not w or not h:
                peers = [elements[c] for c in children[parents[ref]]
                         if elements[c]["kind"] in ("door","fixed_panel")]
                fw,fh = face_size(e,peers,pw,ph)
                width, height = w or fw, h or fh
                gap(ref,"Provisional face size from enclosing span")
            emit(role, 1, (height, width, thickness))
            if not fixed and e["motion"] != "sliding" and "hinge" not in direct:
                hinges = 2 if lift or not height or height <= 900 else 3 if height <= 1600 else 4 if height <= 2400 else 5
                emit("hinge", hinges, board="hardware", hint="")
            if lift and not fixed and "hardware" not in direct:
                emit("gas_lift", 2, board="hardware", hint="")
            if not fixed and e["motion"] in ("unknown",""):
                gap(ref, "Assumed hinged motion")
        elif k == "drawer":
            counts["drawer"] += repeat
            height = h or (ph/n if ph else None)
            if "drawer_front" not in direct:
                emit("drawer_front", 1, (height,width,thickness))
            # The front finish does not specify the drawer box.
            box_stock = material[0] if material[0] != "unknown" else "ldsp"
            box_depth = clear(depth,50)
            box_height = clear(height,40)
            if "side" not in direct:
                emit("drawer_box_side", 2, (box_depth,box_height,17), box_stock, material[1])
            if "back" not in direct:
                emit("drawer_box_end", 2, (clear(inside,60),box_height,17), box_stock, material[1])
            if "bottom" not in direct:
                emit("drawer_box_bottom", 1, (clear(inside,26),box_depth,5), "mdf","Backing")
            if "slide" not in direct:
                emit("drawer_slide", 2, board="hardware", hint="")
        elif k in FITTINGS:
            role = FITTINGS[k]
            if k=="slide" and elements.get(parents[ref],{}).get("kind")=="tray":
                role = "pull_out_shelf_slide"
            emit(role, size=(w or inside,) if k=="rail" else (), board="hardware", hint=e["material"])
        else:
            role = PANELS.get(k, "other")
            if k in ("side","divider"):
                size = (height if k=="side" else h or clear(ph,2*shell),depth)
            elif k in ("top","bottom","worktop","slab"):
                size = (w or (inside if k in ("top","bottom") else pw),depth)
            elif k in ("shelf","tray"):
                size = (w or inside, d or clear(pd,5))
                if k=="tray" and "slide" not in direct:
                    emit("pull_out_shelf_slide", 2, board="hardware", hint="")
            elif k=="other" or k not in PANELS:
                size = (w,h or d)
                gap(ref,"Unclassified supply")
            else:
                size = (width,h if k=="plinth" else height)
            emit(role, 1, (*size, thickness))
        given, missing = 0, 0
        for c in bay_ids:
            bay = elements[c]
            span = positive(next(iter(bay["mm"]),None))
            if span:
                given += count(bay) * span
            else:
                missing += count(bay)
        split = clear(width,given)/missing if missing and clear(width,given) else None
        if width and given > width and all(not elements[c]["mm"][2:3] or not elements[c]["mm"][2]
                                           or elements[c]["mm"][2]==depth for c in bay_ids):
            gap(ref, "Specified bays exceed parent width")
        for c in children[ref]:
            span = split if c in bay_ids else width
            expand(c, repeat, (span,height,depth,shell), (stock,finish), block, source, pending)
        links[ref]["status"] = ("represented" if len(parts)>start else "shared" if "shell_owner" in links[ref] else
                                "void" if k=="opening" else "pending")

    for ref in children[""]:
        expand(ref, 1, (None,None,None,None), ("unknown",""), None, [], False)
    if not parts and not common:
        gap("", "No physical supply represented")
    issue_part_references(parts)
    for part in parts:
        part["instance_ref"] = part["part_id"]
        links[part["element_id"]]["part_ids"].append(part["part_id"])
    # A case travels once. Independent flat pieces use their actual cut dimensions.
    by_block = defaultdict(list)
    for part in parts:
        if part["stock"] != "hardware":
            by_block[part["block_id"]].append(part)
    units = []
    for b in blocks:
        rows = by_block[b["id"]]
        if not rows or (b["element_id"] in common and not assembly[b["id"]]["case"]):
            continue
        dims = {axis:v["mm"] for axis,v in b["envelope"].items()}
        if len(rows)==1 and b["basis"]!="cabinet_kit":
            cut = rows[0]["dimensions"]
            dims = dict(width=cut["length"]["mm"],height=cut["width"]["mm"],
                        depth=dims["height"] if b["basis"]=="slab" and dims["height"]
                        else cut["thickness"]["mm"])
        units.append(dict(id=b["id"],kind="block",quantity=b["quantity"],dimensions_mm=dims,
                          basis="physical_inventory",source_refs=b["source_refs"]))
    return dict(status="gaps_found" if gaps else "complete", blocks=blocks, parts=parts,
                packing_units=units,
                assembly_counts={k:dict(v) for k,v in assembly.items()},
                physical_inventory=raw, front_observations=observations, element_links=links,
                composition_check=dict(complete=not gaps, gaps=gaps))
