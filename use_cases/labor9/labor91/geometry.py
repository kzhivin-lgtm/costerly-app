"""Resolve dimensions for owned blocks. Keep model proposals separate from measured spans."""
from collections import defaultdict
from math import isfinite
from statistics import median

from use_cases.estimation_cb_geometry_parts import dimension, derived
from use_cases.estimation_object_to_estimate import _DEFAULT_DIMENSIONS_MM
from ..lab import require, snapshot_digest, digest
from . import geometry_input, wardrobe

CASEWORK = frozenset({"cabinet", "wardrobe", "kitchen", "vanity", "sideboard", "dresser",
                      "display_cabinet", "tv_unit"})
ELEVATIONS = {"Front elevation", "Rear view", "Side view"}
PANELS = {"door", "door_cladding", "wall_panels"}


def extent(boxes):
    if boxes:
        return [min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _valid(box):
    return (box and len(box) == 4 and all(isfinite(v) for v in box)
            and box[2] > box[0] and box[3] > box[1])


def _size(g, key, owner=None):
    d = g["dimensions"].get(key)
    if d and d.get("status") in ("conflicting","rejected"):
        return
    if d and (owner is None or d.get("element") == owner) and d.get("mm") and d["mm"] > 0:
        refs = [key, *d["refs"]]
        if key in g["confirmed_bindings"]:
            return dimension(d["mm"], "printed_dimension", refs)
        if d["status"] in ("confirmed", "derived", "approximate"):
            basis = "scaled_projection" if d["status"] == "approximate" else "derived_dimension"
            return dict(dimension(d["mm"], basis, refs), reason=d.get("method") or d["status"])
    assumption = g["assumptions"].get(key)
    if (assumption and assumption["unit"] == "mm" and isinstance(assumption.get("working"),(float,int))
            and assumption["working"] > 0
            and (owner is None or not d or d.get("element") in (None, owner))):
        return dict(dimension(assumption["working"], "construction_assumption", [key]),
                    reason=assumption["basis"], range=assumption.get("range"))


def _by_role(g, eid, *axes):
    role = g["elements"][eid]["role"]
    for axis in axes:
        value = _size(g, f"{role}.{axis}", eid) or _size(g, f"{eid}.envelope.{axis}", eid)
        if value:
            return value


def _span(box, axis):
    return box[axis+2] - box[axis]


def _scale(value, ratio, source):
    return derived("scaled_projection", [value], lambda v: v*ratio, reason=source)


def _outlines(g, block, fields):
    boxes = {}
    for vid, outline in block["outlines"].items():
        if g["view_roles"].get(vid) not in ELEVATIONS or outline.get("unit") != "package_pixels":
            continue
        box = outline.get("box") or extent(outline.get("regions", []))
        if _valid(box):
            boxes[vid] = box
    grouped = defaultdict(list)
    for field in fields.values():
        if field["layer"] != "Interior" and field["box"] and g["view_roles"][field["view"]] in ELEVATIONS:
            grouped[field["view"]].append(field["box"])
    for vid, group in grouped.items():
        boxes.setdefault(vid, extent(group))
    return boxes


def _partial_outlines(g,fields,boxes,env):
    """An incomplete column is not the full height. Use only a neighbouring
    contour that closes the printed ratio. It cannot create a field or part."""
    if not all(env.get(k,{}).get("basis")=="printed_dimension" and env[k].get("mm")
               for k in ("width","height")):
        return
    ratio=env["width"]["mm"]/env["height"]["mm"]
    for v,box in boxes.items():
        if _span(box,0)/_span(box,1)<=ratio*1.06:continue
        cells=[f["box"] for f in fields.values() if f["view"]==v and f.get("box") and
               f["layer"]=="Exterior" and f["role"]=="door"]
        if not cells or extent(cells)!=box:continue
        alternatives=set()
        continuation=False
        for z in g.get("unassigned_faces",{}).get(v,()):
            if not _valid(z) or not any(abs(z[0]-c[0])<=3 and abs(z[2]-c[2])<=3 and
                    (0<=z[1]-c[3]<=6 or 0<=c[1]-z[3]<=6) for c in cells):
                continue
            continuation=True
            enlarged=extent([box,z])
            if abs(_span(enlarged,0)/_span(enlarged,1)/ratio-1)<=.06:
                alternatives.add(tuple(enlarged))
        if len(alternatives)==1:
            boxes[v]=list(next(iter(alternatives)))
        elif continuation:
            # The row visibly continues, but no measured outline closes the
            # elevation. A row of adjacent columns gives a width scale only.
            row=sorted(cells)
            if (len(row)>1 and all(abs(a[1]-b[1])<=3 and abs(a[3]-b[3])<=3
                                   and 0<=b[0]-a[2]<=6 for a,b in zip(row,row[1:]))):
                for f in fields.values():
                    if f["view"]==v and f["box"] in cells and f["role"]=="door":
                        f["partial_elevation"]=True


def _height_chain(g, role):
    rows = [key for key in g["dimensions"] if key.startswith(role+".row.") and key.endswith(".height")]
    values = [_size(g, k) for k in rows]
    if values and all(values):
        return derived("derived_dimension", values, lambda *mm: sum(mm),
                       reason="Sum of the registered drawer row heights.")
    if role and role.startswith("base."):
        for band in g["spatial"]["vertical_bands"]:
            if band.get("zone") == "front_row":
                return _size(g, "front_row.height")


def _bands(g, role):
    return [b for b in g["spatial"]["vertical_bands"]
            if role in b.get("zones", ()) or b.get("zone") == role]


def _envelope(g, block, fields, boxes, notes):
    family = block["family"]
    roots = block["roots"]
    if len(roots) != 1 or family == "wall_panels":
        return {}
    eid, = roots
    role = g["elements"][eid]["role"] or ""
    # A disagreement is not an omitted size. Only an actual binding may
    # supersede it, never a scale, stock depth, or construction assumption.
    disputed = {d["axis"] for d in g["elements"][eid].get("declared",())
                if d.get("status")=="conflicting"}
    disputed.update(d["role"] for d in g["dimensions"].values()
                    if d.get("element")==eid and d.get("role") and
                    d.get("status") in ("conflicting","rejected"))
    width = _by_role(g, eid, "width", "body_span", "run_span", "plan_width", "zone_width")
    height = _by_role(g, eid, "height") or _height_chain(g, role)
    depth = _by_role(g, eid, "depth")
    if not depth and "depth" not in disputed and family in CASEWORK and len(g["blocks"])==1:
        from ..measured_case import depth_note
        labels = [(k,t) for k,v,_,t in g.get("evidence",{}).get("labels",[]) if v in boxes]
        note = depth_note(["p1 "+t for _,t in labels],{1})
        if note:
            refs = [labels[int(s["source_id"].split(".")[1].split(":")[0])][0] for s in note["sources"]]
            depth = dict(dimension(note["value_mm"],"printed_dimension",refs),
                         includes_fronts=note["includes_fronts"])
    if depth and g["dimensions"].get(role+".depth",{}).get("includes_fronts"):
        depth["includes_fronts"] = True
    if family == "standard":
        thickness = _by_role(g,eid,"thickness")
        if thickness and width and (height or depth):
            return dict(width=width,height=height or depth,thickness=thickness)
        if not (width and height and depth):
            notes.append("standard_unresolved_envelope")
    if not height and family in PANELS and len(bands := _bands(g, role)) == 1:
        height = dimension(bands[0]["interval_mm"], "derived_dimension", bands[0]["refs"])
    if family == "display_cabinet" and not height:
        levels = [b for b in g["spatial"]["vertical_bands"] if role in b.get("members", [])]
        if levels:
            upper = max(levels, key=lambda b: b["upper_mm"])
            height = dict(dimension(upper["upper_mm"], "construction_assumption", upper["refs"]),
                          reason="Highest registered level, overall height unconfirmed.")
    if family == "door_cladding" and not width:
        candidates = [r for r,z in g["spatial"]["zones"].items() if z.get("kind") == "door_cladding"]
        if len(candidates) == 1:
            width = _size(g, candidates[0]+".width")
    if (family in CASEWORK or (family == "shelving" and fields)) and not height and width and boxes:
        # The envelope is calibrated only on its own elevation, never a plan or a render.
        ratios = [_span(box,1)/_span(box,0) for box in boxes.values()]
        if max(ratios) <= min(ratios)*1.06:
            height = _scale(width, median(ratios), "Elevation aspect at the bound width.")
            height["refs"].extend(boxes)
        else:
            notes.append("inconsistent_elevation_proportions")
    env = {axis:d for axis,d in (("width",width),("height",height),("depth",depth)) if d}
    for axis in sorted(disputed & {"width","height","depth"}):
        if env.get(axis,{}).get("basis")!="printed_dimension":
            env.pop(axis,None)
            notes.append("conflicting_"+axis)
    if family in CASEWORK and (len(env)==2 or (width and (boxes or fields))):
        for axis in ("width","height","depth"):
            if axis not in env and axis not in disputed:
                mm, rule = _DEFAULT_DIMENSIONS_MM[axis]
                env[axis] = dict(dimension(mm, "construction_assumption"), reason=rule)
                notes.append(rule)
    if family in ("shelving","hanging_shelf") and not fields:
        shelves = [k for k,e in g["elements"].items()
                   if e.get("parent") == eid and e["scope"] == "make"
                   and (e.get("role") or "").endswith("shelves")]
        target = shelves[0] if len(shelves)==1 else eid
        # The registered key need not end in the physical axis.
        bound = [k for k,d in g["dimensions"].items() if d.get("element") == target
                 and d.get("role") == "thickness" and d["status"] == "confirmed"]
        if len(bound) == 1 and (t := _size(g,bound[0],target)):
            env["thickness"] = dict(t,owner=target)
    if family == "door" and (thickness := _by_role(g, eid, "thickness")):
        env["thickness"] = thickness
    return env


def _calibrations(g, blocks):
    """Only sibling references on the very same orthographic view can lend a scale."""
    anchors = defaultdict(list)
    for block in blocks.values():
        if block["family"] == "display_cabinet":
            continue
        for vid, box in block["outlines"].items():
            for axis, key in enumerate(("width","height")):
                if key=="height" and any(f["view"]==vid and f.get("partial_elevation")
                                         for f in block.get("fields",{}).values()):
                    continue
                d = block["envelope"].get(key)
                if d and d["basis"] in ("printed_dimension","derived_dimension"):
                    anchors[vid].append((d["mm"]/_span(box,axis), d["refs"]))
    # Two labelled levels on the same wall offer an independent vertical scale.
    # Use only registered bands; OCR in the margin is approximate, not a cutting dimension.
    measured_views = set(anchors)
    for band in g["spatial"]["vertical_bands"]:
        vid = band.get("view")
        if vid not in g["frames"] or vid in measured_views or len(band["refs"]) != 2:
            continue
        marks = [g["readings"].get(k,{}) for k in band["refs"]]
        if not all(m.get("unit")=="relative_1000" and m["views"] == [vid] and m.get("box") for m in marks):
            continue
        if {m.get("source_mm") for m in marks} != {band["lower_mm"],band["upper_mm"]}:
            continue
        y1,y2 = (sum(m["box"][1::2])/2 for m in marks)
        distance = abs(y2-y1)*g["frames"][vid]["height"]/1000
        if distance > 0:
            anchors[vid].append((band["interval_mm"]/distance,band["refs"]))
    for vid, group in anchors.items():
        scales = [s for s, refs in group]
        if min(scales) > 0 and max(scales) <= 1.08*min(scales):
            yield vid, (median(scales), list(dict.fromkeys(r for s,refs in group for r in refs)))


def _panel(g, field, scales, peers):
    eid, vid, box = field["owner"], field["view"], field["box"]
    if not eid or not box:
        return {}
    role = g["elements"][eid]["role"]
    candidates = [f["box"] for f in peers if f["view"] == vid and f["owner"] == eid and f["box"]]
    group = extent(candidates)
    dims = {}
    # Runs do not automatically describe every individual sheet.
    if (width := _by_role(g,eid,"width")) and len(candidates) >= 1:
        dims["width"] = width if len(candidates)==1 else _scale(
            width, _span(box,0)/_span(group,0), "Share of the registered panel run.")
    bands = _bands(g,role)
    if len(bands)==1 and _span(box,1) >= .98*_span(group,1):
        dims["height"] = dimension(bands[0]["interval_mm"],"derived_dimension", bands[0]["refs"])
    if vid in scales:
        scale, refs = scales[vid]
        # A run can cover just one column of a wider wall. Snap only
        # when the independently scaled field agrees with that run.
        if (run := _by_role(g,eid,"run_width")) and abs(_span(box,0)*scale/run["mm"]-1) < .035:
            dims["width"] = dict(run, basis="derived_dimension", reason="Aligned with measured run.")
        # A level above a floor is a span only when the field also reaches
        # that floor. Check the baseline of a registered wall, not just a number.
        for band in bands:
            mm = band["interval_mm"]
            if mm and abs(_span(box,1)*scale/mm-1)<.025:
                dims.setdefault("height", dimension(mm,"derived_dimension",band["refs"]))
            level = band["lower_mm"]
            if (level and band["upper_mm"] > 0 and abs(_span(box,1)*scale/level-1)<.025
                    and abs(box[3]-group[3])*scale < .025*level
                    and abs(_span(group,1)*scale/band["upper_mm"]-1)<.025):
                dims.setdefault("height", dimension(level,"derived_dimension",band["refs"]))
        for axis, key in enumerate(("width","height")):
            dims.setdefault(key, dimension(_span(box,axis)*scale,"scaled_projection",[vid,*refs]))
    return dims


def _face_dimensions(g, block, f, scales):
    vid, box, env = f["view"], f["box"], block["envelope"]
    outline = block["outlines"].get(vid)
    if not box or not outline:
        return {}
    if block["family"] in PANELS:
        dims = _panel(g, f, scales, block["fields"].values())
        if block["family"] != "wall_panels":
            dims.update(env)
        return dims
    if len(block["roots"]) != 1 or not env.get("width"):
        return {}
    if block["family"] == "display_cabinet":
        # A shelf band on a partial elevation is not the product height.
        scale = env["width"]["mm"] / _span(outline,0)
        return {k:dimension(_span(box,a)*scale,"scaled_projection",[vid,*env["width"]["refs"]])
                for a,k in enumerate(("width","height"))}
    result = {}
    root, = block["roots"]
    cells = g["elements"].get(f["owner"],{}).get("cells",[])
    refs = [c["width_ref"] for c in cells if c.get("width_ref") and c.get("view")==vid
            and c["unit"]=="package_pixels" and list(c["box"])==list(box)]
    if len(refs)==1 and (leaf := _size(g,refs[0],f["owner"])):
        result["width"] = leaf
    for axis,key in enumerate(("width","height")):
        if key in result:
            continue
        if (d := _by_role(g, root, "front_"+key)) and _span(box,axis) >= .9*_span(outline,axis):
            result[key] = d
            continue
        if f["owner"] and (d := _by_role(g, f["owner"], "front_"+key)):
            if (_span(box,axis) >= .9*_span(outline,axis) or key == "height"
                    or (g["elements"][f["owner"]]["role"] or "").startswith("door.")
                    and len(g["elements"][f["owner"]]["cells"])==1):
                result[key] = d
                continue
        if key=="height" and f.get("partial_elevation"):
            dim = _scale(env["width"],_span(box,1)/_span(outline,0),
                         "Partial elevation. Row height estimated at the measured width scale.")
            dim["refs"].append(vid)
            result[key] = dim
        elif key in env:
            dim = _scale(env[key],_span(box,axis)/_span(outline,axis),"Field within registered elevation.")
            dim["refs"].append(vid)
            result[key] = dim
    return result


def _printed_face_grid(g, block, eid):
    """Recover a full measured grid even when a face chain omits the surrounding frame."""
    root = g["elements"][eid]
    if root.get("quantity_status") != "measured_with_faces":
        return False
    cells = {(c["view"],tuple(c["box"])):c for c in root["cells"]}
    if not cells or len(cells)!=len(block["fields"]):
        return False
    updates, rows = [], defaultdict(list)
    for field in block["fields"].values():
        view, box = field["view"], field["box"]
        if not box or field["role"]!="drawer" or field["owner"]!=eid:
            return False
        cell = cells.get((view,tuple(box)))
        if not cell:
            return False
        frame = g["frames"][view]
        def center(b):
            return ((b[0]+b[2])*frame["width"]/2000,(b[1]+b[3])*frame["height"]/2000)
        def inside(point):
            return box[0]<point[0]<box[2] and box[1]<point[1]<box[3]
        marks = [(ref,center(b)) for ref,v,b,t in g["evidence"]["labels"]
                 if v==view and t.strip().lower() in {"x","х","×","*"} and inside(center(b))]
        if len(marks)!=1:
            return False
        ref,(x,y) = marks[0]
        values = []
        for key, reading in g["readings"].items():
            if (reading["views"]!=[view] or reading["unit"]!="relative_1000"
                    or not reading.get("source_mm") or reading["source_mm"]<=0
                    or reading["proposal"]["status"] in ("context","rejected")):
                continue
            point = center(reading["box"])
            if inside(point) and abs(point[1]-y)<.1*_span(box,1):
                values.append((point[0],key,reading["source_mm"]))
        if len(values)!=2:
            return False
        (a,left,w),(b,right,h) = sorted(values)
        height = g["dimensions"][cell["height_ref"]]
        if not (a<x<b and h==height["mm"] and height["status"]=="confirmed"
                and .9 < (w/h)/(_span(box,0)/_span(box,1)) < 1.1):
            return False
        rows[cell["row"]].append((w,h))
        updates.append((field,dict(width=dimension(w,"printed_dimension",[left,ref]),
                                   height=dimension(h,"printed_dimension",[right,ref,*height["refs"]]))))
    if (not block["envelope"].get("width") or
            any(not .85 <= sum(w for w,h in row)/block["envelope"]["width"]["mm"] <= 1
                for row in rows.values())):
        return False
    for field, dims in updates:
        field["dimensions"].update(dims)
    block["issues"].append("verify_frame_and_clearances")
    return True


def _door_chain(g, block):
    """A vertical chain closes against the measured envelope, including gaps.
    Use a span only between registered endpoints in that same elevation."""
    height = block["envelope"]["height"]
    if height.get("basis") != "printed_dimension" or not height.get("mm"):
        return
    for v,outline in block.get("outlines",{}).items():
        leaves = [f for f in block["fields"].values() if f["view"]==v and f.get("box")
                  and f["role"]=="door" and f["layer"]=="Exterior" and not f.get("pending")]
        if not leaves or not _valid(outline) or not g.get("frames",{}).get(v):
            continue
        h,span = height["mm"],_span(outline,1)
        lanes = defaultdict(list)
        for key,r in g.get("readings",{}).items():
            if (r.get("views")!=[v] or not r.get("box") or r.get("unit")!="relative_1000"
                    or not 0 < (r.get("source_mm") or 0) < h):
                continue
            d = r.get("decision") or {}
            if d.get("status")!="unresolved" and not (d.get("status")=="confirmed"
                    and d.get("role") in ("height","front_height")):
                continue
            x,y = (sum(r["box"][a::2])*g["frames"][v][k]/2000
                   for a,k in enumerate(("width","height")))
            if (outline[0]<x<outline[2] or not outline[1]<y<outline[3]
                    or min(abs(x-outline[a]) for a in (0,2))>_span(outline,0)*.5):
                continue
            lane = next((x0 for x0 in lanes if abs(x0-x)<=3),x)
            lanes[lane].append((y,r["source_mm"],key))
        candidates = []
        for chain in lanes.values():
            if len(chain)<2 or sum(n for _,n,_ in chain)!=h:
                continue
            bounds = [0]
            for y,n,key in sorted(chain):
                if abs((y-outline[1])/span - (bounds[-1]+n/2)/h)>.06:
                    break
                bounds.append(bounds[-1]+n)
            else:
                candidates.append((bounds,[k for _,_,k in sorted(chain)]))
        if len({tuple(c[0]) for c in candidates})!=1:
            continue
        bounds,refs = candidates[0]
        def matched(y):
            hits = [i for i,n in enumerate(bounds) if abs(y-outline[1]-n*span/h)<=max(3,.012*span)]
            return hits[0] if len(hits)==1 else None
        for f in leaves:
            a,b = map(matched,f["box"][1::2])
            if a is None or b is None or a>=b or f["dimensions"].get("height",{}).get("basis")!="scaled_projection":
                continue
            f["dimensions"]["height"] = dimension(bounds[b]-bounds[a],
                "printed_dimension" if b==a+1 else "derived_dimension",[v,*refs[a:b],*height["refs"]])


def _row_chain(g, block):
    """Apply a complete labelled row chain, once per tier across columns."""
    if len(block["roots"]) != 1 or "height" not in block["envelope"]:
        return
    if _printed_face_grid(g,block,block["roots"][0]):
        return
    _door_chain(g,block)
    role = g["elements"][block["roots"][0]]["role"] or ""
    rows = [k for k in g["dimensions"] if k.startswith(role+".row.") and k.endswith(".height")]
    if not rows:
        return
    by_view = defaultdict(list)
    for key in rows:
        d = g["dimensions"][key]
        if len(d["refs"]) != 1 or d["status"] != "confirmed":
            return
        mark = g["readings"].get(d["refs"][0], {})
        if (mark.get("unit") != "relative_1000" or not mark.get("box")
                or len(mark["views"]) != 1 or mark.get("source_mm") != d["mm"]):
            return
        vid = mark["views"][0]
        if vid not in g["frames"]:
            return
        y = sum(mark["box"][1::2])*g["frames"][vid]["height"]/2000
        by_view[vid].append((y, dimension(d["mm"], "printed_dimension", [key,*d["refs"]])))
    for vid, labels in by_view.items():
        if sum(d["mm"] for _,d in labels) != block["envelope"]["height"]["mm"]:
            block["issues"].append("row_sum_conflict:"+vid)
            continue
        matches = []
        for f in block["fields"].values():
            if f["view"] != vid or f["role"] != "drawer" or not f["box"]:
                continue
            hits = [d for y,d in labels if f["box"][1] <= y < f["box"][3]]
            if len(hits) != 1:
                break
            matches.append((f,hits[0]))
        else:
            if len({d["refs"][0] for f,d in matches}) == len(labels):
                for f,d in matches:
                    f["dimensions"]["height"] = d
                continue
        block["issues"].append("row_registration_conflict:"+vid)


def _mark_shared_candidates(g, blocks):
    """A caption repeated across projections cannot establish a new physical count."""
    for block in blocks.values():
        for fid, f in block["fields"].items():
            if f.get("role_status") != "candidate":
                continue
            for src in g["fields"][fid]["evidence"]["sources"]:
                if src[0] != "labelled_in_bay":
                    continue
                evidence = g["elements"].get(src[1],{}).get("evidence",{})
                views = {o["view"] for o in evidence.get("outlines",[])}
                if f["view"] in views and any(
                        other["view"] in views - {f["view"]} and other["role"] == f["role"]
                        and other.get("role_status") == "registered"
                        for b in blocks.values() for other in b["fields"].values()):
                    f["pending"] = "cross_view_quantity"
                    block["issues"].append("cross_view_quantity:"+fid)


def resolve(stages, images=None):
    g = geometry_input.build(stages)
    if images is not None:
        for vid, blob in images.items():
            require(g["evidence"]["images"].get(vid) == digest(blob), "different view image")
    blocks = {}
    seen = {}
    for bid, b in g["blocks"].items():
        fields, notes = {}, []
        for fid in b["field_refs"]:
            src = g["fields"][fid]
            vid = src["evidence"]["view"]
            box = src["placement"]
            require(not box or _valid(box), "invalid field coordinates")
            if box:
                identity = (vid,src["layer"],tuple(box))
                require(identity not in seen, "same physical field claimed twice")
                seen[identity] = fid
            fields[fid] = dict(view=vid,box=box,owner=src["evidence"]["owner"],layer=src["layer"],
                               **src["classification"])
        boxes = _outlines(g,b,fields)
        env = _envelope(g,b,fields,boxes,notes)
        if b["family"] in CASEWORK and g.get("unassigned_faces"):
            _partial_outlines(g,fields,boxes,env)
        blocks[bid] = dict(family=b["family"], roots=b["roots"], members=b["members"],
                           outlines=boxes,envelope=env,fields=fields,issues=notes)
        if b["family"] == "display_cabinet" and len(b["roots"]) == 1 and "height" in env:
            role = g["elements"][b["roots"][0]]["role"]
            key = (role or "") + ".base_height"
            base = g["assumptions"].get(key, {})
            if base.get("basis") == "continuous_recessed_base":
                detail = base["details"]
                rise = _size(g, key)
                require(role in detail["roles"] and 0 < rise["mm"] < env["height"]["mm"],
                        "inconsistent case support")
                info = dict(rise=rise, view=detail["view"], roles=detail["roles"],
                            body=derived("construction_assumption", [env["height"],rise],
                                         lambda h,z:h-z, reason="Overall height less the visible base."))
                if detail["issue_run"]:
                    info["length"] = dict(dimension(detail["length"], "scaled_projection",
                                                   [key, detail["view"]]),
                                          reason="One continuous run between visible returns.")
                blocks[bid]["base"] = info
    from .projected import panel_spans, shelf_bays
    scales = dict(_calibrations(g,blocks))
    for bid, block in blocks.items():
        recovered = {}
        # Retain physical identity even if the drawing groups several shelves in one element.
        for row in g.get("front_components",()):
            if row["block"]==bid and row["role"]=="internal_shelf" and row["label"]:
                labels = block.setdefault("shelf_labels",{}).setdefault(row["view"],{})
                labels.setdefault(row["label"],row["index"])
        if block["family"]=="wall_panels":
            for view in block["outlines"]:
                if view not in scales:
                    recovered.update(panel_spans(g,block,view))
        if block["family"] in CASEWORK and (bays := shelf_bays(g,block,images)):
            block["shelf_bays"] = bays
        for fid, field in block["fields"].items():
            field["dimensions"] = _face_dimensions(g,block,field,scales) or recovered.get(fid,{})
            if block["family"] in PANELS and field["view"] not in scales and not field["dimensions"]:
                key = "missing_or_conflicting_scale:"+field["view"]
                if key not in block["issues"]:
                    block["issues"].append(key)
        if len(block["fields"]) == 1 and block["family"] in ("door","door_cladding"):
            block["envelope"].update(next(iter(block["fields"].values()))["dimensions"])
        _row_chain(g,block)
    _mark_shared_candidates(g,blocks)
    for bid, block in blocks.items():
        inside = [f for f in block["fields"].values() if f["layer"] == "Interior"]
        if block["family"] == "wardrobe" and inside and any(
                (g["views"][f["view"]].get("registration") or {}).get("method") == "shared_envelope"
                for f in inside):
            require(images and all(f["view"] in images for f in block["fields"].values()),
                    "linked wardrobe requires saved view images")
            try:
                block["linked_geometry"] = wardrobe.geometry(g,images,block_id=bid)
            except wardrobe.UnresolvedBays as exc:
                # The linked adapter already checked unique closed drawer cells,
                # ownership and registration. Preserve those independent fields
                # only when their own interior has a physical frame for scaling.
                block["issues"].append("unresolved_linkage:"+str(exc))
                for f in inside:
                    dims = f["dimensions"]
                    frame = g["blocks"][bid]["outlines"].get(f["view"],{})
                    if (frame.get("basis")=="closed_with_matching_aspect"
                            and all(dims.get(axis,{}).get("mm",0)>0 for axis in ("width","height"))):
                        f["role_status"]="assumed"
                        block["issues"].append("independent_drawer_span")
                    else:
                        f["pending"]="unresolved_linkage"
            except ValueError as exc:
                block["issues"].append("unresolved_linkage:"+str(exc))
                for f in inside:
                    f["pending"] = "unresolved_linkage"
            for f in block["fields"].values():
                if "linked_geometry" in block or (f in inside and f.get("pending")):
                    f["projection_spans"] = f.pop("dimensions")
                    f["dimensions"] = {}
    # A door insert and adjacent wall share a tier only if both edges coincide.
    for b in blocks.values():
        if b["family"] != "door_cladding" or len(b["fields"]) != 1:
            continue
        face, = b["fields"].values()
        if not face["box"] or face["dimensions"].get("height",{}).get("basis") != "scaled_projection":
            continue
        peers = [other["dimensions"]["height"] for wall in blocks.values() if wall["family"] == "wall_panels"
                 for other in wall["fields"].values() if other["view"] == face["view"] and other["box"]
                 and other["dimensions"].get("height",{}).get("basis") in ("printed_dimension","derived_dimension")
                 and max(abs(a-c) for a,c in zip(face["box"][1::2],other["box"][1::2])) <= 1]
        if len({p["mm"] for p in peers}) == 1:
            b["envelope"]["height"] = face["dimensions"]["height"] = dict(
                peers[0],basis="derived_dimension",reason="Both edges align with a registered wall tier.")
    from .projected import panel_stacks
    for bid, panels in panel_stacks(g,blocks).items():
        blocks[bid]["end_panels"] = panels
    result = dict(stage="Block Geometry", version="Labor 9.1", input=g["sha256"],
                  source_audit_sha256=g["sha256"], blocks=blocks, provider_calls=0)
    from .feature_instances import register
    if slots := register(g,blocks,images):
        result["feature_instances"] = slots
    return g, dict(result,sha256=snapshot_digest(result))
