"""One physical inventory per selected unit. Only arithmetic expands the supplied members."""
from collections import Counter, defaultdict
from math import isfinite

from use_cases.estimation_node_contract import issue_part_references
from .requests import NATURAL_STONE

FITTINGS = dict(hinge="hinge", handle="handle", slide="drawer_slide", mount="mounting_kit",
                light="light_fixture", leg="support_leg", hardware="hardware", rail="wardrobe_rail")
PANELS = dict(side="carcass_side", top="carcass_top", bottom="carcass_bottom", back="carcass_back",
              divider="carcass_divider", shelf="cabinet_shelf", tray="pull_out_shelf",
              fixed_panel="fixed_panel", panel="panel", drawer_front="drawer_front", worktop="tabletop",
              slab="platform_slab", plinth="plinth_visible_run", glass="glass_panel",
              mirror="mirror_glass", frame="frame", other="other")
STONE_PROFILE_MM = 40  # Preliminary build-up convention, overridden by a specified solid member.
HORIZONTAL = {"top", "bottom", "worktop", "slab", "shelf", "tray"}
SPATIAL = {"case", "bay", "level", "group", "opening", "drawer"}


def member_dimensions(e):
    """Spatial assemblies have three extents. Cut sheets have two, plus stock thickness."""
    mm = [positive(x) for x in e["mm"]]
    k = e["kind"]
    if len(mm) == 3 and k not in SPATIAL:
        across, along, t = mm
        if k in ("side","divider"):
            return None, along, across, t
        if k in HORIZONTAL:
            return across, positive(e.get("profile_mm")), along, t
        return across, along, None, t
    w,h,d,t = (mm + [None]*4)[:4]
    # A thickness entered as a spatial axis cannot also be the side's depth.
    if k in ("side","divider") and w and (not d or d == t):
        d = w
    return w,h,d,t


def positive(n):
    return n if type(n) in (int, float) and isfinite(n) and n > 0 else None


def clear(span, allowance):
    return positive(span - allowance) if span else None


def face_size(e, peers, width, height):
    """Divide only the remaining span of one local level, once per physical leaf."""
    known, missing = 0, []
    for peer in peers:
        span = member_dimensions(peer)[0]
        if span:
            known += span * (positive(peer["quantity"]) or 1)
        else:
            missing.append(peer)
    available = clear(width,known)
    if not available or not missing or member_dimensions(e)[0]:
        return None, height
    # Boxes describe one leaf. Ignore gaps and outer margins when splitting a span.
    proportional = e["view"] and all(
        p["view"] == e["view"] and len(p["box"]) == 4 and p["box"][2] > p["box"][0]
        for p in missing)
    def weight(p):
        return p["box"][2]-p["box"][0] if proportional else 1
    total = sum(weight(p)*(positive(p["quantity"]) or 1) for p in missing)
    return available * weight(e) / total, height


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
            gaps[-1].update(quantity=obs.get("count", 1) or None,view=obs["view"],box=obs["box"])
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
        mm = member_dimensions(e)
        if len(e["mm"]) not in (3,4) or (k in SPATIAL and len(e["mm"])!=4) or any(x < 0 for x in e["mm"]):
            gap(ref, "Incomplete or invalid dimension tuple")
        w, h, d, t = mm
        features = set(e.get("features", ()))
        stock, finish = material if e["stock"] == "inherit" else (e["stock"], "")
        finish = e["material"] or finish
        if e["stock"] in ("veneer","acrylic_one_sided","acrylic_two_sided"):
            base = e["base"]
            if base and base != "mdf":
                stock = f"{stock}_on_{base}"
                gap(ref, f"Specified {stock} needs a composite board quote")
            else:
                if not base:
                    gap(ref, f"Assumed MDF base for specified {stock} finish")
                if stock == "veneer":
                    stock = "veneered_mdf"
        if k in ("mirror", "glass") and e["stock"] in ("unknown", "inherit"):
            stock = k
        default_t = {"veneered_mdf":18, "glass":6, "mirror":5, "stone":None,
                     "engineered_stone":None, "solid_wood":None, "metal":None}.get(stock, 17)
        stone = stock in NATURAL_STONE or stock in ("stone","engineered_stone")
        thickness = t or (None if stone else default_t)
        shell = pt or 17
        width, height, depth = w or pw, h or ph, d or pd
        profile = max(h or 0,t or 0) if k in ("slab","worktop") else t
        built = stone and k in PANELS and (profile or 0)>STONE_PROFILE_MM and "solid_stone" not in features
        if built:
            thickness = t if t and t<=STONE_PROFILE_MM else None
            if k in ("slab","worktop"):
                height = profile
            gap(ref, f"Estimated built-up stone profile {profile:g} mm. Top and stated exposed faces only.")
        elif stone and k in ("slab","worktop") and not t and "solid_stone" in features:
            thickness = h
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

        def emit(role, number=1, size=(), board=None, hint=None, label=None):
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
            parts.append(dict(role=role, element_id=ref, block_id=block, owner_id=block, name=label or e["name"],
                              quantity=repeat*number, quantity_pending=bool(pending), dimensions=dims,
                              stock=stock if board is None else board, material_hint=finish if hint is None else hint,
                              missing_dimensions=missing, owner_source_refs=source, note=e["note"],
                              status="review_required" if missing or pending else "represented"))
            if parts[-1]["stock"] in NATURAL_STONE:
                parts[-1].update(stock="stone", stone_type=stock)
            if role=="mounting_kit" and ("wall_hung" in features or common.get(ref,{}).get("wall_hung")
                    or common.get(parents[ref],{}).get("wall_hung")
                    or "wall_hung" in elements.get(parents[ref],{}).get("features",())):
                parts[-1]["wall_mount"] = True

        inside = clear(width, 2*shell)
        bay_ids = [c for c in children[ref] if elements[c]["kind"]=="bay"]
        bays = sum(count(elements[c]) for c in bay_ids)
        # Full-width levels have no space for another bay beside them.
        stacked = bool(width and len(bay_ids)>1 and
                       all(member_dimensions(elements[c])[0]==width for c in bay_ids))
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
            if bays > 1 and not stacked and "divider" not in direct:
                emit("carcass_divider", bays-1, (clear(height,2*shell), depth, shell))
        elif k in ("bay","level","group","opening"):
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
                if not h and "opening" in direct:
                    recess = max(member_dimensions(elements[c])[1] or 0 for c in children[ref]
                                 if elements[c]["kind"]=="opening")
                    fh = clear(fh,recess)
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
            if built and "top_only" not in features:
                length, breadth = size
                if (k in ("slab","worktop") and len(e["mm"]) == 3
                        and not any(f.startswith("exposed_") for f in features)
                        and not direct.intersection(PANELS)):
                    features.add("exposed_front")
                    gap(ref, "Assumed a front return on the built-up stone profile")
                for edge, span in (("front",length),("back",length),("left",breadth),("right",breadth)):
                    if "exposed_"+edge in features:
                        emit("stone_return", size=(span,profile,thickness), label=f"{e['name']} {edge}")
                if "exposed_bottom" in features:
                    emit("stone_underside", size=(length,breadth,thickness), label=f"{e['name']} underside")
        if (("wall_hung" in features or common.get(ref,{}).get("wall_hung")) and "mount" not in direct
                and common.get(ref,{}).get("owner",pack["card"]["object_id"])==pack["card"]["object_id"]):
            emit("mounting_kit", board="hardware", hint="Suspension kit", label="Suspension kit")
            gap(ref, "One provisional suspension kit per wall-hung body")
        def remaining(ids, extent, axis):
            given, missing = 0, 0
            for child in ids:
                member = elements[child]
                span = member_dimensions(member)[axis]
                if span:
                    given += count(member) * span
                else:
                    missing += count(member)
            available = clear(extent, given)
            return given, available / missing if missing and available else None

        # Section widths and row heights have independent partitions. A recess is
        # consumed only by its leaf, never by the row or by the adjacent section.
        level_ids = [c for c in children[ref] if elements[c]["kind"]=="level"]
        given, split = remaining(bay_ids, width, 0)
        _, level_height = remaining(level_ids, height, 1)
        if width and given > width and not stacked and all(not elements[c]["mm"][2:3] or not elements[c]["mm"][2]
                                           or elements[c]["mm"][2]==depth for c in bay_ids):
            gap(ref, "Specified bays exceed parent width")
        for c in children[ref]:
            span = split if c in bay_ids else width
            rise = level_height if c in level_ids else height
            expand(c, repeat, (span,rise,depth,shell), (stock,finish), block, source, pending)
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
